import * as THREE from 'three';
import { FogState, MILLI_TILE, SIM_TPS, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import { roleName } from '../app/entity-presentation.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { drawCaptureProgress, drawGoldBadge } from './building-lifecycle-fx.js';
import { drawVeteranBadge } from './ability-fx.js';
import type { FogSubject } from './scenery-fog.js';
import { drawCombatHealthBar } from './combat-health-overlay.js';
import { NavalCombatFx } from './naval-combat-fx.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';

export interface HoverBadgeInfo {
  entityId: EntityId;
  title: string;
  subtitle: string;
  accentColor: string;
}

interface OverlayNode {
  root: THREE.Group;
  entity: EntityRenderState;
  modelHeight: number;
  fog: FogSubject;
  factionColorIndex: number | undefined;
}

interface TacticalNode extends OverlayNode { groundMarks: THREE.Group }

const visionShader = `
  uniform sampler2D vision;
  varying vec3 fieldPosition;
  bool inSight() { return texelFetch(vision, ivec2(floor(fieldPosition.xz)), 0).b > 0.5; }`;
const fieldFragment = (inputs: string, shade: string) => `${visionShader}
  ${inputs}
  void main() { if (!inSight()) discard;
    ${shade}
    #include <colorspace_fragment>
  }`;

const PUFF = {
  powder: { color: 0x48403b, alpha: 0.63, rise: 0.37, life: 0.66, from: 0.48, to: 1.45, aspect: 0.9 },
  flash:  { color: 0xff7737, alpha: 0.96, rise: 0.25, life: 0.22, from: 3.7, to: 0.7, aspect: 1.25 },
  muzzle: { color: 0xffdb99, alpha: 0.99, rise: 0.04, life: 0.10, from: 0.93, to: 0.18, aspect: 0.78 },
  smoke:  { color: 0xe2dbc9, alpha: 0.62, rise: 0.36, life: 0.82, from: 0.52, to: 1.56, aspect: 0.92 },
  hearth: { color: 0xd8cfc0, alpha: 0.27, rise: 0.50, life: 1.85, from: 0.48, to: 1.45, aspect: 1.15 },
  ash:    { color: 0xaaa59d, alpha: 0.42, rise: 0.64, life: 1.55, from: 0.72, to: 1.95, aspect: 1.16 },
  soot:   { color: 0x393432, alpha: 0.68, rise: 0.88, life: 1.80, from: 1.05, to: 2.60, aspect: 1.12 },
  flame:  { color: 0xffa32e, alpha: 0.91, rise: 1.27, life: 0.48, from: 1.05, to: 0.18, aspect: 2.25 },
  dust:   { color: 0xa99677, alpha: 0.52, rise: 0.35, life: 1.10, from: 1.75, to: 3.30, aspect: 0.68 },
  hoof:   { color: 0xcbb48e, alpha: 0.32, rise: 0.36, life: 0.52, from: 0.60, to: 1.60, aspect: 0.58 },
};
type PuffKind = keyof typeof PUFF;
type WorkKind = 'wood' | 'mine' | 'food' | 'build' | 'repair';
type ImpactKind = 'arrow' | 'siege' | 'cannonball';
type Fragment = 'wood' | 'leaf' | 'stone' | 'grain' | 'berry' | 'dust' | 'spark' | 'foil';
const workFragments = {
  wood: [['wood', 0xb78351, 3], ['leaf', 0x768357, 1]],
  mine: [['spark', 0xffa32e, 2], ['spark', 0xffe7ae, 1], ['stone', 0x665e54, 2]],
  food: [['grain', 0xcca35f, 4]], berry: [['berry', 0x84434d, 4]],
  build: [['wood', 0xbd8f5c, 2], ['dust', 0xc6ac84, 2]],
} as const;
type ParticleMaterial = THREE.MeshBasicMaterial | THREE.MeshStandardMaterial;

// Older event producers supply pigment only (resource collapse, death, completion).
const BURST_FRAGMENTS: Partial<Record<number, [Fragment, number]>> = {
  [0xdc2626]: ['dust', 0xb59e7c], [0x2f855a]: ['leaf', 0x79805a],
  [0x83994e]: ['leaf', 0x83994e], [0xa77842]: ['wood', 0xa77842],
  [0x795637]: ['wood', 0x795637], [0x9b8e75]: ['stone', 0x9b8e75],
  [0xf2c573]: ['spark', 0xffa32e], [0xa69b89]: ['stone', 0x827a6c],
  [0xf6e05e]: ['foil', 0xeac578], [0xe9c97b]: ['foil', 0xe9c97b],
};

interface Particle {
  mesh: THREE.Mesh<THREE.BufferGeometry, ParticleMaterial>;
  vx: number; vy: number; vz: number;
  gravity: number;
  age: number; life: number;
  startScale: number; endScale: number;
  puff?: PuffKind;
}

interface RingWave {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
  age: number;
  life: number;
  maxScale: number;
  startedAt?: number;
  beam?: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
}

function releaseSprite(mesh?: THREE.Mesh<THREE.BufferGeometry, THREE.Material>): void {
  mesh?.removeFromParent();
  mesh?.material.dispose();
}

export class VfxSystem {
  readonly naval: NavalCombatFx;
  private readonly particles: Particle[] = [];
  private readonly waves: RingWave[] = [];
  private readonly fragments = {
    wood: new THREE.BoxGeometry(0.16, 0.03, 0.04),
    leaf: new THREE.OctahedronGeometry(1).scale(0.058, 0.009, 0.032),
    stone: new THREE.DodecahedronGeometry(1).scale(0.045, 0.032, 0.039),
    grain: new THREE.OctahedronGeometry(1).scale(0.050, 0.021, 0.017),
    berry: new THREE.IcosahedronGeometry(0.034, 0),
    dust: new THREE.IcosahedronGeometry(1, 0).scale(0.062, 0.036, 0.051),
    spark: new THREE.IcosahedronGeometry(1, 0).scale(0.019, 0.093, 0.019),
    foil: new THREE.CylinderGeometry(0.065, 0.061, 0.009, 6),
  };
  private readonly fragmentMaterials = new Map<string, ParticleMaterial>();
  private readonly flareRing = new THREE.RingGeometry(0.46, 0.49, 48).rotateX(-Math.PI / 2);
  private readonly beamGeo = new THREE.CylinderGeometry(0.07, 0.21, 3.4, 20, 6, true).translate(0, 1.7, 0);
  private readonly sparePuffs: Particle['mesh'][] = [];
  private readonly puffGeo = new THREE.IcosahedronGeometry(0.15, 0);
  private readonly pulseGeo = new THREE.RingGeometry(0.18, 0.34, 20).rotateX(-Math.PI / 2);
  private readonly chantGeo = new THREE.PlaneGeometry(1, 1, 1, 16);
  private readonly chants = new Map<EntityId, { caster: TacticalNode; target: TacticalNode; ribbon: THREE.Mesh }>();
  private readonly guards = new Map<EntityId, THREE.Mesh>();
  private readonly siteMotes = new Map<EntityId, THREE.Points>();
  private readonly moteGeo = new THREE.BufferGeometry();
  private readonly moteInk: THREE.ShaderMaterial;
  private readonly chantInk: THREE.ShaderMaterial;
  private readonly guardInk: THREE.ShaderMaterial;
  private readonly chantDirection = new THREE.Vector3();
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly arrow = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.45, 5),
    new THREE.MeshStandardMaterial({ color: 0xfde047, emissive: 0x4a3b00 }));
  private readonly boulder = new THREE.Mesh(new THREE.DodecahedronGeometry(0.18),
    new THREE.MeshStandardMaterial({ color: 0x6b7280 }));
  private readonly cannonball = new THREE.Mesh(new THREE.IcosahedronGeometry(.19, 1),
    new THREE.MeshStandardMaterial({ color: 0x291f1c, roughness: .46, metalness: .64, emissive: 0x3a0e06 }));
  private readonly bolt = new THREE.Mesh(new THREE.CylinderGeometry(.035, .046, .92, 7),
    new THREE.MeshStandardMaterial({ color: 0x644233 }));
  private readonly projectiles = new Map<number, {
    mesh: THREE.Mesh; tick: number; end: THREE.Vector3; velocity: THREE.Vector3; trail: number;
    kind: RenderSnapshot['projectiles'][number]['kind'] | 'matchlock'; source?: THREE.Vector3;
  }>();
  private readonly labels: Array<{ x: number; y: number; z: number; text: string; color: string; age: number; gameTime: boolean }> = [];
  private readonly overlayPoint = new THREE.Vector3();
  private fogGrid?: Uint8Array;
  private lastImpactTick = -1;
  private readonly ringGeo = new THREE.RingGeometry(0.45, 0.72, 28).rotateX(-Math.PI / 2);
  private readonly stepGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  private readonly spareSteps: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>[] = [];
  private readonly footsteps: Array<{ mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>; age: number; water: boolean }> = [];
  private readonly stepInk = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, water: { value: 0 } },
    transparent: true, depthWrite: false, toneMapped: false,
    vertexShader: `varying vec2 vStep; void main(){
      vStep = uv * 2.0 - 1.0;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
    fragmentShader: `uniform float time; uniform float water; varying vec2 vStep;
      void main() {
        float radius = length(vStep);
        float ring = 1.0 - smoothstep(0.035, 0.15 + fwidth(radius), abs(radius - 0.79));
        float dust = pow(max(0.0, 1.0 - radius), 1.5);
        float alpha = mix(dust * 0.31, ring * 0.41, water) * (1.0 - time);
        if (alpha < 0.012) discard;
        gl_FragColor = vec4(mix(vec3(0.53, 0.38, 0.19), vec3(0.66, 0.80, 0.66), water), alpha);
        #include <colorspace_fragment>
      }`,
  });

  constructor(private readonly scene: THREE.Scene, private readonly fogTexture: THREE.DataTexture) {
    this.naval = new NavalCombatFx(scene, fogTexture);
    this.cannonball.add(new THREE.Mesh(new THREE.TorusGeometry(.178, .022, 5, 16).rotateX(.8),
      new THREE.MeshBasicMaterial({ color: 0xff7135 })));
    this.bolt.add(new THREE.Mesh(new THREE.ConeGeometry(.088, .28, 4).translate(0, .54, 0),
      new THREE.MeshStandardMaterial({ color: 0xd9e7ef, metalness: .70, roughness: .25 })));
    this.bolt.add(new THREE.Mesh(new THREE.ConeGeometry(.054, .60, 5).rotateZ(Math.PI).translate(0, -.70, 0),
      new THREE.MeshBasicMaterial({ color: 0xcae9fa, transparent: true, opacity: .52, depthWrite: false })));
    for (const template of [this.bolt, this.cannonball]) template.traverse(part => {
      if (part instanceof THREE.Mesh) this.maskByVision(part.material);
    });
    const vision = { value: fogTexture };
    this.chantInk = new THREE.ShaderMaterial({
      uniforms: { vision, time: { value: 0 } },
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      vertexShader: `uniform float time; varying vec2 strip; varying vec3 fieldPosition;
        void main() {
          strip = uv;
          vec2 axis = modelViewMatrix[1].xy;
          vec2 side = vec2(-axis.y, axis.x) / max(length(axis), .001);
          fieldPosition = (modelMatrix * vec4(0., position.y, 0., 1.)).xyz;
          fieldPosition.y += sin(3.14159 * uv.y) * (.16 + .025 * sin(time * 3.));
          fieldPosition += transpose(mat3(viewMatrix)) * vec3(side * position.x * .15, 0.);
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition, 1.);
        }`,
      fragmentShader: fieldFragment('uniform float time; varying vec2 strip;', `
          float r = abs(strip.x * 2. - 1.);
          float core = 1. - smoothstep(.04, .32, r);
          float wave = .5 + .5 * cos(16. * strip.y - time * 4.);
          float alpha = (.32 + .54 * wave) * (core + .27 * (1. - r));
          gl_FragColor = vec4(mix(vec3(.85,.42,.10), vec3(1.,.83,.48), core), alpha);`),
    });
    this.guardInk = new THREE.ShaderMaterial({
      uniforms: { vision }, transparent: true, depthWrite: false,
      vertexShader: `varying vec2 mark; varying vec3 fieldPosition;
        void main() {
          mark = uv * 2. - 1.;
          fieldPosition = (modelMatrix * vec4(position, 1.)).xyz;
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition, 1.);
        }`,
      fragmentShader: fieldFragment('varying vec2 mark;', `
          float r = length(mark), aa = max(.016, fwidth(r));
          float rim = 1. - smoothstep(.008, aa + .025, abs(r - .78));
          float glow = 1. - smoothstep(.012, .14, abs(r - .78));
          gl_FragColor = vec4(.32,.56,.72, .46 * rim + .22 * glow);`),
    });
    const motes: number[] = [];
    for (let i = 0; i < 14; i++) {
      const angle = i * 2.39996, radius = 1.05 + .85 * ((i * 7 % 13) / 13);
      motes.push(Math.cos(angle) * radius, i / 14, Math.sin(angle) * radius);
    }
    this.moteGeo.setAttribute('position', new THREE.Float32BufferAttribute(motes, 3));
    this.moteGeo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 1, 0), 2.5);
    this.moteInk = new THREE.ShaderMaterial({
      uniforms: this.chantInk.uniforms, transparent: true, depthWrite: false,
      vertexShader: `uniform float time; varying float fade; varying vec3 fieldPosition;
        void main() {
          float t = fract(position.y + time*.28 + modelMatrix[3].x*.071);
          vec3 p = vec3(position.x + .12*sin(t*6.28+position.z), .16 + t*1.9, position.z);
          fieldPosition = (modelMatrix * vec4(p,1.)).xyz;
          fade = smoothstep(0., .18, t) * (1. - smoothstep(.55,1.,t));
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition,1.);
          gl_PointSize = 2. + 2.*position.y;
        }`,
      fragmentShader: fieldFragment('varying float fade;', `
          float glow = 1.-smoothstep(.10,.49,length(gl_PointCoord-.5));
          gl_FragColor = vec4(1.,.77,.36,glow*fade*.85);`),
    });
    const positions = this.beamGeo.getAttribute('position');
    const colors: number[] = [];
    for (let i = 0; i < positions.count; i++) {
      const light = Math.pow(Math.max(0, 1 - positions.getY(i) / 3.4), 1.5);
      colors.push(light, light, light);
    }
    this.beamGeo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  }

  spawnFootstep(x: number, surface: number, z: number, water: boolean, yaw: number, charging = false): void {
    if (charging && !water) this.spawnSmokePuff(x, surface + 0.09, z, 'hoof');
    if (this.footsteps.length >= 48) return;
    const mesh = this.spareSteps.pop() ?? new THREE.Mesh(this.stepGeo, this.stepInk.clone());
    mesh.material.uniforms.water!.value = water ? 1 : 0;
    mesh.material.uniforms.time!.value = 0;
    mesh.renderOrder = water ? 2 : 0;
    mesh.rotation.y = yaw;
    mesh.scale.setScalar(0.13);
    mesh.position.set(x, surface + (water ? 0.025 : 0.047), z);
    this.scene.add(mesh);
    this.footsteps.push({ mesh, age: 0, water });
  }

  spawnWorkBurst(x: number, y: number, z: number, kind: WorkKind, berry = false): void {
    const recipe = kind === 'repair' ? 'build' : kind === 'food' && berry ? 'berry' : kind;
    for (const [shape, color, count] of workFragments[recipe]) this.scatter(x, y, z, shape, color, count, .80, .46);
    if (kind === 'repair') this.scatter(x, y, z, 'spark', 0xffe7ae, 1, .80, .46);
  }

  spawnGoldDust(x: number, y: number, z: number, count = 2): void {
    this.scatter(x, y, z, 'dust', 0xffcf6e, count, .35, .72);
  }

  spawnPetardBlast(x: number, groundY: number, z: number, normal?: THREE.Vector3): void {
    if (this.isVisible(x, z)) this.spawnCombatHit(x, groundY + .20, z, 'petard', normal);
  }

  spawnMatchlock(x: number, y: number, z: number, yaw: number): void {
    const dx = Math.sin(yaw), dz = Math.cos(yaw);
    if (!this.isVisible(x, z) || !this.isVisible(x + .46 * dx, z + .46 * dz)) return;
    this.spawnSmokePuff(x + .46 * dx, y, z + .46 * dz, 'muzzle');
    for (const reach of [.48, .62]) this.spawnSmokePuff(x + reach * dx, y, z + reach * dz, 'smoke', dx, dz);
  }

  spawnCombatHit(x: number, y: number, z: number, kind: ImpactKind | 'sword' | 'petard', normal?: THREE.Vector3): void {
    if (kind === 'cannonball' || kind === 'petard') {
      const keg = kind === 'petard';
      this.spawnSmokePuff(x, y + .18, z, 'flash');
      if (keg) {
        this.scatter(x, y, z, 'wood', 0xb78351, 10, 3.8, .89);
        for (let i = 0; i < 5; i++) this.spawnSmokePuff(x + .4*Math.cos(i*2.4), y + .27, z + .4*Math.sin(i*2.4), 'flash');
      }
      this.scatter(x, y, z, 'spark', 0xff9c31, 12, 2.4, .73);
      this.scatter(x, y, z, 'stone', 0x58473d, keg ? 10 : 6, keg ? 2.8 : 1.7, .68);
      for (let i = 0; i < (keg ? 9 : 5); i++) this.spawnSmokePuff(x + .36*Math.cos(i*2.4), y, z + .36*Math.sin(i*2.4), 'soot');
      this.spawnWave(x, y - .14, z, 0xff9754, this.flareRing, .66, keg ? 8 : 5.6, normal);
    } else if (kind === 'siege') {
      this.scatter(x, y, z, 'stone', 0x786e61, 4, 1.32, 0.54);
      this.scatter(x, y, z, 'dust', 0xc6ac84, 4, 0.88, 0.69);
    } else if (kind === 'arrow') {
      this.scatter(x, y, z, 'wood', 0xb78351, 2, 0.65, 0.32);
    } else {
      this.scatter(x, y, z, 'spark', 0xffe7ae, 3, 0.97, 0.31);
    }
  }

  spawnBurst(x: number, y: number, z: number, colorHex: number, count = 10, speed = 1.6, life = 0.75): void {
    const [shape, color] = BURST_FRAGMENTS[colorHex] ?? ['stone', colorHex];
    this.scatter(x, y + 0.15, z, shape, color, count, speed, life);
  }

  private scatter(x: number, y: number, z: number, shape: Fragment, color: number, count: number,
    speed: number, life: number): void {
    const key = shape + color;
    let material = this.fragmentMaterials.get(key);
    if (!material) {
      material = shape === 'spark' || shape === 'dust'
        ? new THREE.MeshBasicMaterial({ color, transparent: true, depthWrite: false, opacity: shape === 'dust' ? 0.32 : 0.91 })
        : new THREE.MeshStandardMaterial({ color, roughness: shape === 'foil' ? 0.24 : 0.82,
          metalness: shape === 'foil' ? 0.77 : 0, flatShading: true });
      this.fragmentMaterials.set(key, this.maskByVision(material));
    }
    const drifting = shape === 'foil' || shape === 'dust' || shape === 'leaf';
    for (let i = 0; i < count && this.particles.length < 200; i++) {
      const mesh = new THREE.Mesh(this.fragments[shape], material);
      const angle = ((i + Math.random() * 0.6) / count) * Math.PI * 2;
      const spread = speed * (0.48 + Math.random() * 0.58);
      mesh.position.set(x + (Math.random() - 0.5) * 0.15, y, z + (Math.random() - 0.5) * 0.15);
      if (!this.isVisible(mesh.position.x, mesh.position.z)) continue;
      mesh.rotation.set(Math.random() * 2.2, angle, Math.random() * 2.4);
      const startScale = 0.82 + Math.random() * 0.50;
      mesh.scale.setScalar(startScale);
      this.scene.add(mesh);
      this.particles.push({ mesh, vx: Math.cos(angle) * spread, vz: Math.sin(angle) * spread,
        vy: (drifting ? 0.65 : 1.1) + Math.random() * 0.75, gravity: drifting ? 1.0 : 4.4,
        age: 0, life: life * (0.86 + Math.random() * 0.25), startScale, endScale: 0.04 });
    }
  }

  spawnSmokePuff(x: number, y: number, z: number, kind: PuffKind, dx = 0, dz = 0): void {
    if (this.particles.length >= 200 || !this.isVisible(x, z)) return;
    const style = PUFF[kind];
    const mesh = this.sparePuffs.pop() ?? new THREE.Mesh(this.puffGeo,
      this.maskByVision(new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false })));
    mesh.material.color.setHex(kind === 'flame' && Math.random() > 0.5 ? 0xf6641c : style.color);
    mesh.material.opacity = kind === 'flash' || kind === 'muzzle' ? style.alpha : 0;
    mesh.visible = true;
    mesh.scale.set(style.from, style.from * style.aspect, style.from);
    mesh.position.set(x, y, z);
    mesh.rotation.y = Math.random() * 6.28;
    this.scene.add(mesh);
    const drift = kind === 'dust' ? 1.1 : 0.18;
    this.particles.push({
      mesh, vx: dx + 0.10 + (Math.random() - 0.5) * drift, vz: dz + (Math.random() - 0.5) * drift,
      vy: style.rise, gravity: 0, age: 0, life: style.life * (0.85 + Math.random() * 0.3),
      startScale: style.from, endScale: style.to, puff: kind,
    });
  }

  private isVisible(x: number, z: number): boolean {
    if (!this.fogGrid) return true;
    const tx = Math.floor(x), tz = Math.floor(z), { width } = this.fogTexture.image;
    return tx >= 0 && tx < width && this.fogGrid[tz * width + tx] === FogState.VISIBLE;
  }

  private visibleFlight(from: THREE.Vector3, toX: number, toZ: number): boolean {
    const dx = toX - from.x, dz = toZ - from.z, sx = Math.sign(dx), sz = Math.sign(dz);
    let x = Math.floor(from.x), z = Math.floor(from.z);
    while (this.isVisible(x, z)) {
      if (x === Math.floor(toX) && z === Math.floor(toZ)) return true;
      const tx = dx ? (x + (sx > 0 ? 1 : 0) - from.x) / dx : Infinity;
      const tz = dz ? (z + (sz > 0 ? 1 : 0) - from.z) / dz : Infinity;
      if (tx <= tz) x += sx;
      if (tz <= tx) z += sz;
    }
    return false;
  }

  syncProjectiles(snapshot: ClientBattleSnapshot, onImpact?: (x: number, z: number, kind: ImpactKind | 'fire_stream') => void,
    heightAt?: (x: number, z: number) => number, matchlockIds?: ReadonlySet<number>): void {
    this.fogGrid = snapshot.fogGrid;
    if (snapshot.artilleryImpacts && this.lastImpactTick !== snapshot.tick) {
      for (const hit of snapshot.artilleryImpacts) onImpact?.(hit.x/MILLI_TILE, hit.y/MILLI_TILE, hit.kind);
      this.lastImpactTick = snapshot.tick;
    }
    const live = new Set<number>();
    for (const shot of snapshot.projectiles) {
      const x = shot.x / MILLI_TILE, y = shot.z / MILLI_TILE, z = shot.y / MILLI_TILE;
      let track = this.projectiles.get(shot.id);
      if (!this.isVisible(x, z)) {
        track?.mesh.removeFromParent();
        this.projectiles.delete(shot.id);
        continue;
      }
      live.add(shot.id);
      if (!track) {
        const template = shot.kind === 'fire_stream' ? this.naval.stream : shot.kind === 'spear' ? this.arrow : this[shot.kind];
        const kind = matchlockIds?.has(shot.id) ? 'matchlock' : shot.kind;
        const mesh = template.clone(kind !== 'matchlock');
        if (kind === 'matchlock') mesh.scale.setScalar(.17);
        mesh.position.set(x, y, z);
        track = { mesh, tick: snapshot.tick, kind, end: mesh.position.clone(), trail: 0,
          source: kind === 'fire_stream' ? mesh.position.clone() : undefined,
          velocity: new THREE.Vector3(shot.vx, shot.vz, shot.vy).divideScalar(MILLI_TILE) };
        if (track.source) mesh.scale.y = .15;
        this.projectiles.set(shot.id, track);
        this.scene.add(mesh);
      } else if (snapshot.tick > track.tick) {
        track.velocity.set(x, y, z).sub(track.end).divideScalar(snapshot.tick - track.tick);
      }
      track.end.set(x, y, z);
      track.tick = snapshot.tick;
      if (track.velocity.lengthSq() > 0 && (track.source || shot.kind === 'bolt' || shot.kind === 'arrow' || shot.kind === 'spear'))
        track.mesh.quaternion.setFromUnitVectors(this.up, this.chantDirection.copy(track.velocity).normalize());
    }
    for (const [id, track] of this.projectiles) {
      if (live.has(id)) continue;
      const ticks = snapshot.tick - track.tick, { x, z } = track.end;
      const step = track.velocity, firstX = x + step.x, firstZ = z + step.z;
      let hitX = firstX, hitZ = firstZ, known = step.x !== 0 || step.z !== 0;
      if (ticks > 1 && (track.kind === 'cannonball' || track.kind === 'fire_stream') && heightAt) {
        // A fast snapshot may span the final approach. Follow the observed descent to ground level.
        for (let t = 1; t < ticks && this.isVisible(hitX, hitZ); t++) {
          if (track.end.y + step.y * t <= heightAt(hitX, hitZ) + .4) break;
          hitX += step.x; hitZ += step.z;
        }
      } else if (ticks > 1) {
        const lastX = x + ticks * step.x, lastZ = z + ticks * step.z;
        if (Math.floor(firstX) !== Math.floor(lastX) || Math.floor(firstZ) !== Math.floor(lastZ)) known = false;
        else { hitX = (firstX + lastX) / 2; hitZ = (firstZ + lastZ) / 2; }
      }
      const resolvedByWorker = snapshot.artilleryImpacts && (track.kind === 'cannonball' || track.kind === 'fire_stream');
      if (!resolvedByWorker && ticks > 0 && known && track.kind !== 'matchlock' && this.visibleFlight(track.end, hitX, hitZ)) {
        const kind = track.kind === 'cannonball' || track.kind === 'fire_stream' ? track.kind : track.kind === 'boulder' ? 'siege' : 'arrow';
        onImpact?.(hitX, hitZ, kind);
      }
      track.mesh.removeFromParent();
      this.projectiles.delete(id);
    }
  }

  private advanceShots(dt: number): void {
    if (!dt) return;
    for (const shot of this.projectiles.values()) {
      const p = shot.mesh.position;
      const distance = p.distanceTo(shot.end);
      if (distance < .001) continue;
      p.lerp(shot.end, Math.min(1, dt * SIM_TPS * shot.velocity.length() / distance));
      shot.mesh.visible = this.isVisible(p.x, p.z);
      if (shot.source && shot.mesh.visible) {
        shot.mesh.scale.y = Math.max(.15, Math.min(3.8, p.distanceTo(shot.source)));
        shot.trail -= dt;
        if (shot.trail <= 0) { this.naval.embers(p.x,p.y,p.z); shot.trail = .055; }
      }
      if (shot.kind !== 'cannonball' || !shot.mesh.visible) continue;
      shot.trail -= dt;
      if (shot.trail <= 0) {
        this.spawnSmokePuff(p.x, p.y, p.z, 'powder');
        this.scatter(p.x, p.y, p.z, 'spark', 0xff962e, 2, .27, .34);
        shot.trail = .065;
      }
    }
  }

  spawnOrderPulse(x: number, y: number, z: number, color: number): void {
    this.spawnWave(x, y, z, color, this.pulseGeo, .55, 2.1, undefined, performance.now());
  }

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string, gameTime = false): void {
    this.labels.push({ x, y, z, text, color, age: 0, gameTime });
  }

  spawnAgeUpCelebration(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.6, wz, 0xf6e05e, 24, 3.0, 1.3);
    this.spawnWave(wx, wy + .12, wz, 0xf6e05e, this.ringGeo, 1.25, 6.5);
  }

  spawnBuildingComplete(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.3, wz, 0xe9c97b, 14, 2.0, 0.85);
    this.spawnWave(wx, wy + .1, wz, 0xfde68a, this.ringGeo, .7, 3.4);
  }

  private spawnWave(x: number, y: number, z: number, color: number, geo: THREE.BufferGeometry,
    life: number, maxScale: number, normal?: THREE.Vector3, startedAt?: number): THREE.Mesh {
    const ink = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: .9, side: THREE.DoubleSide, depthWrite: false });
    if (startedAt === undefined) this.maskByVision(ink);
    const mesh = new THREE.Mesh(geo, ink);
    mesh.position.set(x, y, z);
    if (normal) mesh.quaternion.setFromUnitVectors(this.up, normal);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life, maxScale, startedAt });
    return mesh;
  }

  private maskByVision<T extends ParticleMaterial>(material: T): T {
    material.onBeforeCompile = shader => {
      shader.uniforms.vision = { value: this.fogTexture };
      shader.vertexShader = 'varying vec3 fieldPosition;\n' + shader.vertexShader.replace('#include <project_vertex>',
        '#include <project_vertex>\n fieldPosition = (modelMatrix * vec4(transformed, 1.)).xyz;');
      shader.fragmentShader = visionShader + '\n' + shader.fragmentShader.replace('#include <clipping_planes_fragment>',
        '#include <clipping_planes_fragment>\n if (!inSight()) discard;');
    };
    return material;
  }

  spawnMapFlare(wx: number, wy: number, wz: number, colorHex = 0xf6e05e, capture = false): void {
    const material = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true,
      depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, opacity: 0.85 });
    const ring = new THREE.Mesh(this.flareRing, material);
    const beamMaterial = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true,
      vertexColors: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.46 });
    const beam = new THREE.Mesh(this.beamGeo, beamMaterial);
    if (capture) {
      this.maskByVision(material);
      this.maskByVision(beamMaterial);
    }
    ring.position.set(wx, wy + 0.07, wz);
    beam.position.copy(ring.position);
    this.scene.add(ring, beam);
    this.waves.push({ mesh: ring, beam, age: 0, life: capture ? 1.65 : 4, maxScale: capture ? 4.6 : 3.6,
      startedAt: capture ? undefined : performance.now() });
  }

  spawnTradeCoins(wx: number, wy: number, wz: number): void {
    this.scatter(wx, wy + 0.45, wz, 'foil', 0xedc36f, 5, 0.42, 0.95);
  }

  syncTactics(snapshot: RenderSnapshot, nodes: ReadonlyMap<EntityId, TacticalNode>,
    heightAt: (x: number, z: number) => number): void {
    for (const [id, motes] of this.siteMotes) {
      const node = nodes.get(id);
      if (node && motes.parent === node.root && node.fog.state === FogState.VISIBLE && (node.entity.sacredOwnerId ?? -1) >= 0) continue;
      motes.removeFromParent();
      this.siteMotes.delete(id);
    }
    for (const [id, chant] of this.chants) {
      const caster = nodes.get(id), targetId = caster?.entity.convertingTargetId;
      if (caster === chant.caster && targetId !== undefined && nodes.get(targetId) === chant.target &&
          caster.fog.state === FogState.VISIBLE && chant.target.fog.state === FogState.VISIBLE) continue;
      chant.ribbon.removeFromParent();
      this.chants.delete(id);
    }
    for (const [id, guard] of this.guards) {
      const node = nodes.get(id);
      if (node?.entity.bracing && node.fog.state === FogState.VISIBLE && guard.parent === node.groundMarks) continue;
      guard.removeFromParent();
      this.guards.delete(id);
    }
    for (const e of snapshot.entities) {
      const node = nodes.get(e.id);
      if (!node || node.fog.state !== FogState.VISIBLE) continue;
      if (e.defId === 'sacred_site' && (e.sacredOwnerId ?? -1) >= 0 && !this.siteMotes.has(e.id)) {
        const motes = new THREE.Points(this.moteGeo, this.moteInk);
        node.root.add(motes);
        this.siteMotes.set(e.id, motes);
      }
      if (e.bracing && !this.guards.has(e.id)) {
        const guard = new THREE.Mesh(this.stepGeo, this.guardInk);
        guard.position.y = .012;
        guard.scale.setScalar(Math.max(.87, (e.radiusMilli ?? 300) * 2.4 / MILLI_TILE));
        node.groundMarks.add(guard);
        this.guards.set(e.id, guard);
      }
      if (e.convertingTargetId === undefined || this.chants.has(e.id)) continue;
      const target = nodes.get(e.convertingTargetId);
      if (!target || target.fog.state !== FogState.VISIBLE) continue;
      const ribbon = new THREE.Mesh(this.chantGeo, this.chantInk);
      this.scene.add(ribbon);
      this.chants.set(e.id, { caster: node, target, ribbon });
    }
    for (const event of snapshot.events) {
      if (event.type !== 'unit_converted' && event.type !== 'sacred_site_captured' && event.type !== 'civ_bonus_triggered') continue;
      if (event.x === undefined || event.y === undefined) continue;
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      if (!this.isVisible(x, z)) continue;
      const y = heightAt(x, z);
      if (event.type === 'sacred_site_captured') {
        this.spawnMapFlare(x, y, z, 0xffda84, true);
        continue;
      }
      if (event.type === 'civ_bonus_triggered') {
        const reward = /^(食物|木材|黄金|石料)\s*\+(\d+)$/.exec(event.detail.trim());
        const label = reward ? `+${reward[2]}${reward[1] === '黄金' ? '金' : reward[1]}` : event.title;
        if (/金|掠夺|贸易|商贸|返|税|战利/.test(event.title + event.detail)) this.spawnTradeCoins(x, y, z);
        this.spawnFloatingLabel(x, y + 1.15, z, label, '#ffdb8e', true);
        continue;
      }
      this.scatter(x, y + .12, z, 'spark', 0xffdb87, 12, 1.15, .69);
      const ring = this.spawnWave(x, y + .065, z, 0xffd789, this.flareRing, .88, 2.4);
      const node = nodes.get(event.entityId);
      if (node) ring.quaternion.copy(node.groundMarks.quaternion);
    }
  }

  update(dtSec: number, realDt = dtSec): void {
    this.naval.update(dtSec);
    this.advanceShots(dtSec);
    this.chantInk.uniforms.time!.value += dtSec;
    for (const { caster, target, ribbon } of this.chants.values()) {
      const a = caster.root.position, b = target.root.position;
      const fromY = a.y + caster.modelHeight * .72, toY = b.y + target.modelHeight * .55;
      const direction = this.chantDirection.set(b.x - a.x, toY - fromY, b.z - a.z);
      const length = direction.length();
      ribbon.visible = length > .03 && this.isVisible(a.x, a.z) && this.isVisible(b.x, b.z);
      if (!ribbon.visible) continue;
      ribbon.position.set((a.x + b.x) / 2, (fromY + toY) / 2, (a.z + b.z) / 2);
      ribbon.quaternion.setFromUnitVectors(this.up, direction.multiplyScalar(1 / length));
      ribbon.scale.y = length;
    }
    for (let i = this.labels.length - 1; i >= 0; i--) {
      const label = this.labels[i]!;
      label.age += label.gameTime ? dtSec : realDt;
      if (label.age >= 1.35) this.labels.splice(i, 1);
    }
    for (let i = this.footsteps.length - 1; i >= 0; i--) {
      const step = this.footsteps[i]!;
      step.age += dtSec;
      const t = step.age / (step.water ? 0.60 : 0.43);
      if (t >= 1) {
        this.scene.remove(step.mesh);
        this.spareSteps.push(step.mesh);
        this.footsteps.splice(i, 1);
      } else {
        step.mesh.scale.setScalar(0.13 + t * (step.water ? 0.56 : 0.41));
        step.mesh.material.uniforms.time!.value = t;
        if (!step.water) step.mesh.position.y += dtSec * 0.12;
      }
    }
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i]!;
      p.age += dtSec;
      const t = p.age / p.life;
      if (t >= 1) {
        this.scene.remove(p.mesh);
        if (p.puff) this.sparePuffs.push(p.mesh);
        this.particles.splice(i, 1);
      } else {
        p.vy -= p.gravity * dtSec;
        p.mesh.position.x += p.vx * dtSec;
        p.mesh.position.y = Math.max(0.1, p.mesh.position.y + p.vy * dtSec);
        p.mesh.position.z += p.vz * dtSec;
        const sc = p.startScale + (p.endScale - p.startScale) * t;
        p.mesh.visible = this.isVisible(p.mesh.position.x, p.mesh.position.z);
        if (p.puff) {
          const style = PUFF[p.puff];
          p.mesh.scale.set(sc, sc * style.aspect, sc);
          p.mesh.material.opacity = style.alpha * (p.puff === 'flash' || p.puff === 'muzzle' ? 1 : Math.min(1, t * 8)) * (1 - t);
        } else {
          p.mesh.rotation.x += dtSec * 3.5;
          p.mesh.rotation.y += dtSec * 2.7;
          p.mesh.scale.setScalar(sc);
        }
      }
    }

    for (let i = this.waves.length - 1; i >= 0; i--) {
      const w = this.waves[i]!;
      w.age = w.startedAt === undefined ? w.age + dtSec : (performance.now() - w.startedAt) / 1000;
      const t = w.age / w.life;
      if (t >= 1) {
        releaseSprite(w.mesh);
        releaseSprite(w.beam);
        this.waves.splice(i, 1);
      } else if (w.beam) {
        const capture = w.startedAt === undefined;
        if (capture) w.mesh.visible = w.beam.visible = this.isVisible(w.mesh.position.x, w.mesh.position.z);
        const cycle = capture ? t : (t * 3) % 1;
        w.mesh.scale.setScalar(1 + cycle * w.maxScale);
        w.mesh.material.opacity = (1 - cycle) * (1 - t) * 0.88;
        w.beam.scale.y = capture ? .40 + t * 1.20 : 0.83 + Math.min(1, t * 6) * 0.17;
        w.beam.material.opacity = (0.40 + 0.08 * Math.cos(t * Math.PI * 6)) * (1 - t);
      } else {
        w.mesh.scale.setScalar(1 + t * w.maxScale);
        w.mesh.material.opacity = (1 - t) * (w.startedAt === undefined ? 0.85 : 0.9);
      }
    }
  }

  drawOverlay(ctx: CanvasRenderingContext2D, viewportRect: DOMRect, cameraRig: IsometricCameraRig,
    nodes: ReadonlyMap<EntityId, OverlayNode>, selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null, hoveredId: EntityId | null | undefined = hoverBadge?.entityId): void {
    const { width, height, left, top } = viewportRect;
    const dpr = ctx.canvas.width / Math.max(1, width);
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.scale(dpr, dpr);
    const tmp = this.overlayPoint;

    for (const [id, node] of nodes) {
      const { entity } = node;
      const isSelected = selectedIds.has(id);
      if (!node.root.visible || node.fog.state !== FogState.VISIBLE || entity.kind === 'resource') continue;

      const progress = entity.constructionProgress ?? 1;
      const underBuild = entity.kind === 'building' && progress < 1;
      const showBar = isSelected || underBuild || entity.hp < entity.maxHp ||
        (entity.kind === 'unit' && entity.action === 'attacking');
      const rank = entity.kind === 'unit' ? entity.veteranRank ?? 0 : 0;
      const bonus = entity.kind === 'building' && (isSelected || hoveredId === id) ? entity.influenceBonusPct ?? 0 : 0;
      const capture = entity.defId === 'sacred_site' ? entity.sacredCaptureProgress ?? 0 : 0;
      const capturing = capture > 0 && capture < 1;
      const crew = entity.kind === 'unit' ? entity.garrisonCount ?? 0 : 0;
      if (!showBar && !rank && !bonus && !capturing && !crew) continue;

      tmp.copy(node.root.position);
      tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      const w = entity.kind === 'building' ? 51 : 27;
      const h = entity.kind === 'building' ? 4 : 3;
      const x = Math.round(sp.x - left - w * 0.5);
      const y = Math.round(sp.y - top);
      if (x < -w || x > width || y < 0 || y > height) continue;

      if (capturing) {
        drawCaptureProgress(ctx, Math.round(sp.x - left), y, capture);
        continue;
      }
      if (bonus || crew) drawGoldBadge(ctx, x, y, w, showBar, crew ? `⚔×${crew}` : `+${bonus}%`);
      if (rank) drawVeteranBadge(ctx, x + w / 2, y - (showBar ? 5 : 0), rank);
      if (!showBar) continue;
      drawCombatHealthBar(ctx, x, y, w, h, entity, underBuild ? progress : undefined, node.factionColorIndex);
    }

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 13px Georgia, "Microsoft YaHei", sans-serif';
    for (const lbl of this.labels) {
      if (!this.isVisible(lbl.x, lbl.z)) continue;
      const t = lbl.age / 1.35;
      tmp.set(lbl.x, lbl.y + t * 1.15, lbl.z);
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.globalAlpha = Math.max(0, 1 - t * t);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = '#273027';
      ctx.strokeText(lbl.text, sp.x - left, sp.y - top);
      ctx.fillStyle = lbl.color;
      ctx.fillText(lbl.text, sp.x - left, sp.y - top);
    }
    ctx.globalAlpha = 1;

    const hovered = hoverBadge && nodes.get(hoverBadge.entityId);
    if (hoverBadge && hovered?.root.visible) {
      tmp.copy(hovered.root.position);
      tmp.y += hovered.modelHeight * Math.max(0.18, hovered.entity.constructionProgress ?? 1) + 0.18;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      const titleWidth = ctx.measureText(hoverBadge.title).width;
      const subtitle = hovered.entity.defId === 'villager' && hovered.entity.ownerId > 0
        ? `${roleName(undefined, hovered.entity)} · ${hoverBadge.subtitle}`
        : hoverBadge.subtitle;
      ctx.font = '11px "Microsoft YaHei", sans-serif';
      const detailWidth = subtitle ? ctx.measureText(subtitle).width + 9 : 0;
      const w = Math.ceil(titleWidth + detailWidth + 25);
      const x = Math.round(Math.max(6, Math.min(width - w - 6, sp.x - left - w / 2)));
      const y = Math.round(Math.max(42, Math.min(height - 32, sp.y - top - 32)));
      ctx.fillStyle = 'rgba(19, 34, 30, 0.96)';
      ctx.fillRect(x, y, w, 23);
      ctx.strokeStyle = '#8f805e';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, 22);
      ctx.fillStyle = hoverBadge.accentColor;
      ctx.fillRect(x + 3, y + 4, 2, 15);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#f7eac5';
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      ctx.fillText(hoverBadge.title, x + 11, y + 12);
      if (subtitle) {
        ctx.font = '11px "Microsoft YaHei", sans-serif';
        ctx.fillStyle = '#c8cbb6';
        ctx.fillText(subtitle, x + 20 + titleWidth, y + 12);
      }
    }
    ctx.restore();
  }

  dispose(): void {
    this.naval.dispose();
    for (const motes of this.siteMotes.values()) motes.removeFromParent();
    this.siteMotes.clear();
    for (const { ribbon } of this.chants.values()) ribbon.removeFromParent();
    for (const guard of this.guards.values()) guard.removeFromParent();
    this.chants.clear();
    this.guards.clear();
    for (const { mesh } of this.projectiles.values()) this.scene.remove(mesh);
    this.projectiles.clear();
    for (const template of [this.arrow, this.boulder, this.bolt, this.cannonball]) template.traverse(part => {
      if (part instanceof THREE.Mesh) { part.material.dispose(); part.geometry.dispose(); }
    });
    this.labels.length = 0;
    for (const { beam } of this.waves) releaseSprite(beam);
    for (const { mesh } of [...this.footsteps, ...this.waves]) releaseSprite(mesh);
    for (const p of this.particles) {
      this.scene.remove(p.mesh);
      if (p.puff) p.mesh.material.dispose();
    }
    this.footsteps.length = this.waves.length = this.particles.length = 0;
    for (const mesh of [...this.spareSteps, ...this.sparePuffs]) mesh.material.dispose();
    this.spareSteps.length = this.sparePuffs.length = 0;
    for (const resource of [this.moteInk, this.moteGeo, this.chantInk, this.chantGeo, this.guardInk,
      this.stepGeo, this.stepInk, this.flareRing, this.beamGeo, this.ringGeo, this.puffGeo, this.pulseGeo,
      ...Object.values(this.fragments), ...this.fragmentMaterials.values()]) resource.dispose();
    this.fragmentMaterials.clear();
  }
}

import * as THREE from 'three';
import { FogState, MILLI_TILE, type EntityId, type RenderSnapshot } from '@empire/contracts';
import { getGamePreferences } from '../app/game-preferences.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { ProjectileVisuals, type ProjectileImpact } from './projectile-visuals.js';
import { BattlefieldOverlay, type OverlayNode, type HoverBadgeInfo, type LabelKind } from './battle-overlay.js';
import { gildProjectileTrail, muzzleFlame, powderCloud, trailStrength } from './battle-smoke-fx.js';
import { BattleEmbers } from './battle-embers.js';
import { fireModelPorts } from './artillery-muzzles.js';
import { NavalCombatFx } from './naval-combat-fx.js';
import { SolidDebrisBatch } from './solid-debris-batch.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';

export type { HoverBadgeInfo } from './battle-overlay.js';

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
  parry:  { color: 0xbda280, alpha: 0.39, rise: 0.17, life: 0.25, from: 0.34, to: 1.10, aspect: 0.48 },
  spray:  { color: 0xd2ede6, alpha: 0.49, rise: 0.53, life: 0.30, from: 0.40, to: 0.95, aspect: 1.24 },
  powder: { color: 0x9f9686, alpha: 0.67, rise: 0.42, life: 0.76, from: 0.64, to: 1.9, aspect: 0.91 },
  flash:  { color: 0xff7737, alpha: 0.96, rise: 0.25, life: 0.22, from: 3.7, to: 0.7, aspect: 1.25 },
  muzzle: { color: 0xfff9dc, alpha: 0.99, rise: 0.04, life: 0.11, from: 1.05, to: 0.18, aspect: 0.88 },
  salvo:  { color: 0xfff3c7, alpha: 0.98, rise: 0.03, life: 0.15, from: 1.50, to: 0.34, aspect: 1.12 },
  smoke:  { color: 0xe2dbc9, alpha: 0.62, rise: 0.36, life: 0.82, from: 0.52, to: 1.56, aspect: 0.92 },
  hearth: { color: 0xd8cfc0, alpha: 0.27, rise: 0.50, life: 1.85, from: 0.48, to: 1.45, aspect: 1.15 },
  ash:    { color: 0xaaa59d, alpha: 0.42, rise: 0.64, life: 1.55, from: 0.72, to: 1.95, aspect: 1.16 },
  soot:   { color: 0x393432, alpha: 0.68, rise: 0.88, life: 1.80, from: 1.05, to: 2.60, aspect: 1.12 },
  flame:  { color: 0xffa32e, alpha: 0.91, rise: 1.27, life: 0.48, from: 1.05, to: 0.18, aspect: 2.25 },
  dust:   { color: 0xa99677, alpha: 0.52, rise: 0.35, life: 1.10, from: 1.75, to: 3.30, aspect: 0.68 },
  hoof:   { color: 0xcbb48e, alpha: 0.32, rise: 0.36, life: 0.52, from: 0.60, to: 1.60, aspect: 0.58 },
};
type PuffKind = keyof typeof PUFF;
const MAX_PARTICLES = 199;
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
  batch?: SolidDebrisBatch;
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
  private readonly matteDebris = this.maskByVision(new THREE.MeshStandardMaterial({ roughness: .82, flatShading: true }));
  private readonly foilDebris = this.maskByVision(new THREE.MeshStandardMaterial({ roughness: .24, metalness: .77, flatShading: true }));
  private readonly debrisBatches = new Map<Fragment, SolidDebrisBatch>();
  private readonly spareSolidDebris: Particle['mesh'][] = [];
  private readonly flareRing = new THREE.RingGeometry(0.46, 0.49, 48).rotateX(-Math.PI / 2);
  private readonly beamGeo = new THREE.CylinderGeometry(0.07, 0.21, 3.4, 20, 6, true).translate(0, 1.7, 0);
  private readonly sparePuffs: Particle['mesh'][] = [];
  private readonly puffGeo = new THREE.IcosahedronGeometry(0.15, 0);
  private readonly cloudGeo = powderCloud();
  private readonly jetGeo = muzzleFlame();
  private readonly gilt = { value: trailStrength[getGamePreferences().graphicsQuality] };
  private embers?: BattleEmbers;
  private readonly jetAxis = new THREE.Vector3();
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
  private readonly shots: ProjectileVisuals;
  private readonly overlay = new BattlefieldOverlay((x, z) => this.isVisible(x, z));
  private fogGrid?: Uint8Array;
  private readonly ringGeo = new THREE.RingGeometry(0.45, 0.72, 28).rotateX(-Math.PI / 2);
  private readonly stepGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  private readonly spareSteps: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>[] = [];
  private readonly footsteps: Array<{ mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>; age: number; water: boolean; size: number }> = [];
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

  /** Compile the four programs first hit by moving/bracing troops without submitting any fake particles. */
  prepareBattlePrograms(compile: (templates: THREE.Object3D) => void): void {
    const templates = new THREE.Group();
    const debris = new THREE.InstancedMesh(this.fragments.stone, this.matteDebris, 1);
    debris.setColorAt(0, this.matteDebris.color); // USE_INSTANCING_COLOR must match the live batch.
    const puff = this.sparePuffs.pop() ?? this.createPuff();
    templates.add(debris, puff, new THREE.Mesh(this.stepGeo, this.stepInk), new THREE.Mesh(this.stepGeo, this.guardInk));
    try {
      compile(templates);
    } finally {
      templates.clear();
      debris.dispose();
      this.sparePuffs.push(puff);
    }
  }

  constructor(private readonly scene: THREE.Scene, private readonly fogTexture: THREE.DataTexture) {
    this.naval = new NavalCombatFx(scene, fogTexture);
    this.puffGeo.setAttribute('color', new THREE.Float32BufferAttribute(
      new Float32Array(this.puffGeo.getAttribute('position').count * 3).fill(1), 3));
    this.shots = new ProjectileVisuals(scene, this.naval, m => gildProjectileTrail(this.maskByVision(m), this.gilt), (x, z) => this.isVisible(x, z),
      (x, y, z) => {
        this.spawnSmokePuff(x, y, z, 'powder');
        this.scatter(x, y, z, 'spark', 0xff962e, 2, .27, .34);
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

  spawnFootstep(x: number, surface: number, z: number, water: boolean, yaw: number, heavy = false): void {
    if (this.footsteps.length >= 48 || !this.isVisible(x, z)) return;
    if (heavy) {
      this.spawnSmokePuff(x, surface + .06, z, water ? 'spray' : 'hoof', -.36 * Math.sin(yaw), -.36 * Math.cos(yaw));
      this.scatter(x, surface + .07, z, water ? 'grain' : 'stone', water ? 0xc8ecea : 0x99744d, 2,
        water ? .78 : .52, water ? .23 : .29);
    }
    const mesh = this.spareSteps.pop() ?? new THREE.Mesh(this.stepGeo, this.stepInk.clone());
    mesh.name = 'VFX footstep';
    mesh.material.uniforms.water!.value = water ? 1 : 0;
    mesh.material.uniforms.time!.value = 0;
    mesh.renderOrder = water ? 2 : 0;
    mesh.rotation.y = yaw;
    const size = heavy ? 1.4 : 1;
    mesh.scale.setScalar(0.13 * size);
    mesh.position.set(x, surface + (water ? 0.025 : 0.047), z);
    this.scene.add(mesh);
    this.footsteps.push({ mesh, age: 0, water, size });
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
    this.spawnSmokePuff(x + .46 * dx, y, z + .46 * dz, 'muzzle', dx, dz);
    this.spawnSmokePuff(x + .55 * dx, y, z + .55 * dz, 'smoke', dx * .78, dz * .78);
    if (getGamePreferences().graphicsQuality !== 'low') {
      this.spawnSmokePuff(x + .47 * dx, y, z + .47 * dz, 'powder', dx * .34, dz * .34);
    }
  }

  private readonly flashBarrel = (x: number, y: number, z: number, dx: number, dy: number, dz: number): void => {
    this.spawnSmokePuff(x, y, z, 'salvo', dx, dz, dy);
    this.spawnSmokePuff(x + dx * .09, y + dy * .09, z + dz * .09, 'powder', dx, dz);
  };

  spawnCannonVolley(x: number, y: number, z: number, yaw: number, rounds: number, radius: number,
    hullYaw?: number, model?: THREE.Group): void {
    if (!this.isVisible(x, z)) return;
    if (model && fireModelPorts(model, hullYaw !== undefined, yaw, rounds, this.flashBarrel)) return;
    const dx = Math.sin(yaw), dz = Math.cos(yaw);
    let muzzleX = x + dx * radius * .86, muzzleZ = z + dz * radius * .86;
    let rowX = dz * radius * .48, rowZ = -dx * radius * .48;
    if (hullYaw !== undefined) {
      const forwardX = Math.sin(hullYaw), forwardZ = Math.cos(hullYaw);
      const across = dx * forwardZ - dz * forwardX;
      if (Math.abs(across) > .4) {
        const beam = Math.sign(across) * radius * .45;
        muzzleX = x + forwardZ * beam; muzzleZ = z - forwardX * beam;
        rowX = forwardX * radius * .46; rowZ = forwardZ * radius * .46;
      }
    }
    const count = Math.min(rounds, 5);
    for (let i = 0; i < count; i++) {
      const lane = count === 1 ? 0 : 2 * i / (count - 1) - 1;
      const mx = muzzleX + rowX * lane, mz = muzzleZ + rowZ * lane;
      this.flashBarrel(mx, y, mz, dx, 0, dz);
    }
    this.spawnSmokePuff(muzzleX + dx * .34, y + .03, muzzleZ + dz * .34, 'smoke', dx, dz);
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
      this.scatter(x, y, z, 'spark', 0xfff3cf, 1, .44, .085);
    } else {
      this.scatter(x, y, z, 'spark', 0xffc75a, 2, 1.16, .28);
      this.scatter(x, y, z, 'spark', 0xfffaf0, 2, .82, .16);
      this.spawnSmokePuff(x, Math.max(.05, y - .20), z, 'parry');
    }
  }

  spawnBurst(x: number, y: number, z: number, colorHex: number, count = 10, speed = 1.6, life = 0.75): void {
    const [shape, color] = BURST_FRAGMENTS[colorHex] ?? ['stone', colorHex];
    this.scatter(x, y + 0.15, z, shape, color, count, speed, life);
  }

  private scatter(x: number, y: number, z: number, shape: Fragment, color: number, count: number,
    speed: number, life: number): void {
    const key = shape + color;
    const solidInk = shape === 'foil' ? this.foilDebris : this.matteDebris;
    let material = this.fragmentMaterials.get(key);
    if (!material) {
      material = shape === 'spark' || shape === 'dust'
        ? new THREE.MeshBasicMaterial({ color, transparent: true, depthWrite: false, opacity: shape === 'dust' ? 0.32 : 0.91 })
        : solidInk.clone();
      material.color.setHex(color);
      this.fragmentMaterials.set(key, this.maskByVision(material));
    }
    let batch = this.debrisBatches.get(shape);
    if (!batch && material instanceof THREE.MeshStandardMaterial) {
      batch = new SolidDebrisBatch(this.scene, shape, this.fragments[shape], solidInk, MAX_PARTICLES);
      this.debrisBatches.set(shape, batch);
    }
    const drifting = shape === 'foil' || shape === 'dust' || shape === 'leaf';
    const available = MAX_PARTICLES - (this.embers?.count ?? 0);
    for (let i = 0; i < count && this.particles.length < available; i++) {
      const angle = ((i + Math.random() * 0.6) / count) * Math.PI * 2;
      const spread = speed * (0.48 + Math.random() * 0.58);
      const px = x + (Math.random() - 0.5) * 0.15, pz = z + (Math.random() - 0.5) * 0.15;
      if (!this.isVisible(px, pz)) continue;
      const mesh = (batch && this.spareSolidDebris.pop()) ?? new THREE.Mesh(this.fragments[shape], material);
      mesh.material = material;
      mesh.position.set(px, y, pz);
      mesh.rotation.set(Math.random() * 2.2, angle, Math.random() * 2.4);
      const startScale = 0.82 + Math.random() * 0.50;
      mesh.scale.setScalar(startScale);
      if (batch) batch.add(mesh);
      else {
        mesh.name = 'VFX ' + shape;
        this.scene.add(mesh);
      }
      this.particles.push({ mesh, batch, vx: Math.cos(angle) * spread, vz: Math.sin(angle) * spread,
        vy: (drifting ? 0.65 : 1.1) + Math.random() * 0.75, gravity: drifting ? 1.0 : 4.4,
        age: 0, life: life * (0.86 + Math.random() * 0.25), startScale, endScale: 0.04 });
    }
    batch?.flush();
  }

  private createPuff(): Particle['mesh'] {
    return new THREE.Mesh(this.puffGeo, this.maskByVision(new THREE.MeshBasicMaterial({
      transparent: true, vertexColors: true, depthWrite: false,
    })));
  }

  spawnSmokePuff(x: number, y: number, z: number, kind: PuffKind | 'ember', dx = 0, dz = 0, dy = 0): void {
    if (this.particles.length + (this.embers?.count ?? 0) >= MAX_PARTICLES || !this.isVisible(x, z)) return;
    const quality = getGamePreferences().graphicsQuality;
    if (kind === 'ember') {
      this.embers ??= new BattleEmbers(this.scene, this.fogTexture);
      this.embers.spawn(x, y, z, dx, dz, quality);
      return;
    }
    const style = PUFF[kind];
    const mesh = this.sparePuffs.pop() ?? this.createPuff();
    const jet = kind === 'salvo' || kind === 'muzzle';
    const billow = kind === 'powder' || kind === 'smoke' || kind === 'soot' || kind === 'ash';
    mesh.geometry = jet ? this.jetGeo : billow && quality !== 'low' ? this.cloudGeo : this.puffGeo;
    mesh.name = 'VFX ' + kind;
    mesh.material.color.setHex(kind === 'flame' && Math.random() > 0.5 ? 0xf6641c : style.color);
    mesh.material.opacity = kind === 'flash' || kind === 'muzzle' || kind === 'salvo' ? style.alpha : 0;
    mesh.visible = true;
    mesh.scale.set(style.from, style.from * style.aspect, style.from);
    mesh.position.set(x, y, z);
    if (jet) mesh.quaternion.setFromUnitVectors(this.up, this.jetAxis.set(dx, dy, dz).normalize());
    else mesh.rotation.set(0, Math.random() * 6.28, 0);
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

  syncProjectiles(snapshot: ClientBattleSnapshot, onImpact?: ProjectileImpact, heightAt?: (x: number, z: number) => number): void {
    this.fogGrid = snapshot.fogGrid;
    this.gilt.value = trailStrength[getGamePreferences().graphicsQuality];
    this.shots.sync(snapshot, onImpact, heightAt);
  }

  spawnOrderPulse(x: number, y: number, z: number, color: number): void {
    this.spawnWave(x, y, z, color, this.pulseGeo, .55, 2.1, undefined, performance.now());
  }

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string, kind: LabelKind = 'tactical'): void {
    this.overlay.spawnFloatingLabel(x, y, z, text, color, kind);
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
    const ink = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: .9, side: THREE.DoubleSide, forceSinglePass: true, depthWrite: false });
    if (startedAt === undefined) this.maskByVision(ink);
    const mesh = new THREE.Mesh(geo, ink);
    mesh.name = 'VFX ring';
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
        `#include <project_vertex>
         vec4 fieldVertex = vec4(transformed, 1.);
         #ifdef USE_INSTANCING
           fieldVertex = instanceMatrix * fieldVertex;
         #endif
         fieldPosition = (modelMatrix * fieldVertex).xyz;`);
      shader.fragmentShader = visionShader + '\n' + shader.fragmentShader.replace('#include <clipping_planes_fragment>',
        '#include <clipping_planes_fragment>\n if (!inSight()) discard;');
    };
    return material;
  }

  spawnMapFlare(wx: number, wy: number, wz: number, colorHex = 0xf6e05e, capture = false): void {
    const material = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true,
      depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, forceSinglePass: true, opacity: 0.85 });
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
        this.spawnFloatingLabel(x, y + 1.15, z, label, '#ffdb8e', 'civBonus');
        continue;
      }
      this.scatter(x, y + .12, z, 'spark', 0xffdb87, 12, 1.15, .69);
      const ring = this.spawnWave(x, y + .065, z, 0xffd789, this.flareRing, .88, 2.4);
      const node = nodes.get(event.entityId);
      if (node) ring.quaternion.copy(node.groundMarks.quaternion);
    }
  }

  update(dtSec: number, realDt = dtSec): void {
    this.embers?.update(dtSec);
    this.naval.update(dtSec);
    this.shots.advance(dtSec);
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
    this.overlay.update(dtSec, realDt);
    for (let i = this.footsteps.length - 1; i >= 0; i--) {
      const step = this.footsteps[i]!;
      step.age += dtSec;
      const t = step.age / (step.water ? 0.60 : 0.43);
      if (t >= 1) {
        this.scene.remove(step.mesh);
        this.spareSteps.push(step.mesh);
        this.footsteps.splice(i, 1);
      } else {
        step.mesh.scale.setScalar(step.size * (0.13 + t * (step.water ? 0.56 : 0.41)));
        step.mesh.material.uniforms.time!.value = t;
        if (!step.water) step.mesh.position.y += dtSec * 0.12;
      }
    }
    for (const batch of this.debrisBatches.values()) batch.reset();
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i]!;
      p.age += dtSec;
      const t = p.age / p.life;
      if (t >= 1) {
        if (p.batch) this.spareSolidDebris.push(p.mesh);
        else this.scene.remove(p.mesh);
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
          const ignition = p.puff === 'flash' || p.puff === 'muzzle' || p.puff === 'salvo';
          p.mesh.material.opacity = style.alpha * (ignition ? 1 : Math.min(1, t * 8)) * (1 - t);
        } else {
          p.mesh.rotation.x += dtSec * 3.5;
          p.mesh.rotation.y += dtSec * 2.7;
          p.mesh.scale.setScalar(sc);
          if (p.mesh.visible) p.batch?.add(p.mesh);
        }
      }
    }
    for (const batch of this.debrisBatches.values()) batch.flush();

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
    nodes: Iterable<OverlayNode>, selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null, hoveredId?: EntityId | null, hovered?: OverlayNode | null): void {
    this.overlay.drawOverlay(ctx, viewportRect, cameraRig, nodes, selectedIds, hoverBadge, hoveredId, hovered);
  }

  dispose(): void {
    this.embers?.dispose();
    this.naval.dispose();
    for (const motes of this.siteMotes.values()) motes.removeFromParent();
    this.siteMotes.clear();
    for (const { ribbon } of this.chants.values()) ribbon.removeFromParent();
    for (const guard of this.guards.values()) guard.removeFromParent();
    this.chants.clear();
    this.guards.clear();
    this.shots.dispose();
    this.overlay.clear();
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
      this.stepGeo, this.stepInk, this.flareRing, this.beamGeo, this.ringGeo, this.puffGeo, this.cloudGeo, this.jetGeo, this.pulseGeo,
      this.matteDebris, this.foilDebris, ...Object.values(this.fragments), ...this.fragmentMaterials.values()]) resource.dispose();
    this.fragmentMaterials.clear();
    for (const batch of this.debrisBatches.values()) batch.dispose();
    this.debrisBatches.clear();
    this.spareSolidDebris.length = 0;
  }
}

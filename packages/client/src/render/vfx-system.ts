import * as THREE from 'three';
import { FogState, MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import { roleName } from '../app/entity-presentation.js';
import type { IsometricCameraRig } from './camera-rig.js';
import type { FogSubject } from './scenery-fog.js';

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
}

interface TacticalNode extends OverlayNode {
  groundMarks: THREE.Group;
}

const visionShader = `
  uniform sampler2D vision;
  varying vec3 fieldPosition;
  bool inSight() {
    return texelFetch(vision, ivec2(floor(fieldPosition.xz)), 0).b > 0.5;
  }`;

const PUFF = {
  hearth: { color: 0xd8cfc0, alpha: 0.27, rise: 0.50, life: 1.85, from: 0.48, to: 1.45, aspect: 1.15 },
  ash:    { color: 0xaaa59d, alpha: 0.42, rise: 0.64, life: 1.55, from: 0.72, to: 1.95, aspect: 1.16 },
  soot:   { color: 0x393432, alpha: 0.68, rise: 0.88, life: 1.80, from: 1.05, to: 2.60, aspect: 1.12 },
  flame:  { color: 0xffa32e, alpha: 0.91, rise: 1.27, life: 0.48, from: 1.05, to: 0.18, aspect: 2.25 },
  dust:   { color: 0xa99677, alpha: 0.52, rise: 0.35, life: 1.10, from: 1.75, to: 3.30, aspect: 0.68 },
  hoof:   { color: 0xcbb48e, alpha: 0.32, rise: 0.36, life: 0.52, from: 0.60, to: 1.60, aspect: 0.58 },
};
type PuffKind = keyof typeof PUFF;
type WorkKind = 'wood' | 'mine' | 'food' | 'build' | 'repair';
type HitKind = 'sword' | 'arrow' | 'siege';
type Fragment = 'wood' | 'leaf' | 'stone' | 'grain' | 'berry' | 'dust' | 'spark' | 'foil';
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
  vx: number;
  vy: number;
  vz: number;
  gravity: number;
  age: number;
  life: number;
  startScale: number;
  endScale: number;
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

export class VfxSystem {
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
  private readonly projectiles = new Map<number, {
    mesh: THREE.Mesh; tick: number; dx?: number; dz?: number; kind: 'arrow' | 'siege';
  }>();
  private readonly labels: Array<{ x: number; y: number; z: number; text: string; color: string; age: number; gameTime: boolean }> = [];
  private readonly overlayPoint = new THREE.Vector3();
  private fogGrid?: Uint8Array;
  private mapWidth = 0;
  private readonly ringGeo: THREE.RingGeometry;
  private readonly stepGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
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
      fragmentShader: `${visionShader}
        uniform float time; varying vec2 strip;
        void main() {
          if (!inSight()) discard;
          float r = abs(strip.x * 2. - 1.);
          float core = 1. - smoothstep(.04, .32, r);
          float wave = .5 + .5 * cos(16. * strip.y - time * 4.);
          float alpha = (.32 + .54 * wave) * (core + .27 * (1. - r));
          gl_FragColor = vec4(mix(vec3(.85,.42,.10), vec3(1.,.83,.48), core), alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.guardInk = new THREE.ShaderMaterial({
      uniforms: { vision }, transparent: true, depthWrite: false,
      vertexShader: `varying vec2 mark; varying vec3 fieldPosition;
        void main() {
          mark = uv * 2. - 1.;
          fieldPosition = (modelMatrix * vec4(position, 1.)).xyz;
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition, 1.);
        }`,
      fragmentShader: `${visionShader}
        varying vec2 mark; void main() {
          if (!inSight()) discard;
          float r = length(mark), aa = max(.016, fwidth(r));
          float rim = 1. - smoothstep(.008, aa + .025, abs(r - .78));
          float glow = 1. - smoothstep(.012, .14, abs(r - .78));
          gl_FragColor = vec4(.32,.56,.72, .46 * rim + .22 * glow);
          #include <colorspace_fragment>
        }`,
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
      fragmentShader: `${visionShader}
        varying float fade; void main() {
          if (!inSight()) discard;
          float glow = 1.-smoothstep(.10,.49,length(gl_PointCoord-.5));
          gl_FragColor = vec4(1.,.77,.36,glow*fade*.85);
          #include <colorspace_fragment>
        }`,
    });
    this.ringGeo = new THREE.RingGeometry(0.45, 0.72, 28);
    this.ringGeo.rotateX(-Math.PI / 2);
    const positions = this.beamGeo.getAttribute('position');
    const colors: number[] = [];
    for (let i = 0; i < positions.count; i++) {
      const light = Math.pow(Math.max(0, 1 - positions.getY(i) / 3.4), 1.5);
      colors.push(light, light, light);
    }
    this.beamGeo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  }

  spawnFootstep(x: number, surface: number, z: number, water: boolean, yaw: number, charging = false): void {
    if (charging && !water && this.isVisible(x, z)) this.spawnSmokePuff(x, surface + 0.09, z, 'hoof');
    if (this.footsteps.length >= 48) return;
    const material = this.stepInk.clone();
    material.uniforms.water!.value = water ? 1 : 0;
    const mesh = new THREE.Mesh(this.stepGeo, material);
    if (water) mesh.renderOrder = 2;
    mesh.rotation.y = yaw;
    mesh.scale.setScalar(0.13);
    mesh.position.set(x, surface + (water ? 0.025 : 0.047), z);
    this.scene.add(mesh);
    this.footsteps.push({ mesh, age: 0, water });
  }

  spawnWorkBurst(x: number, y: number, z: number, kind: WorkKind, berry = false): void {
    const emit = (shape: Fragment, color: number, count: number) =>
      this.scatter(x, y, z, shape, color, count, 0.80, 0.46);
    switch (kind) {
      case 'wood':
        emit('wood', 0xb78351, 3);
        emit('leaf', 0x768357, 1);
        break;
      case 'mine':
        emit('spark', 0xffa32e, 2);
        emit('spark', 0xffe7ae, 1);
        emit('stone', 0x665e54, 2);
        break;
      case 'food':
        emit(berry ? 'berry' : 'grain', berry ? 0x84434d : 0xcca35f, 4);
        break;
      case 'repair':
      case 'build':
        emit('wood', 0xbd8f5c, 2);
        emit('dust', 0xc6ac84, 2);
        if (kind === 'repair') emit('spark', 0xffe7ae, 1);
        break;
    }
  }

  spawnCombatHit(x: number, y: number, z: number, kind: HitKind): void {
    if (kind === 'siege') {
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
      this.fragmentMaterials.set(key, material);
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

  spawnSmokePuff(x: number, y: number, z: number, kind: PuffKind): void {
    if (this.particles.length >= 200) return;
    const style = PUFF[kind];
    const color = kind === 'flame' && Math.random() > 0.5 ? 0xf6641c : style.color;
    const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false });
    const mesh = new THREE.Mesh(this.puffGeo, mat);
    mesh.position.set(x, y, z);
    mesh.rotation.y = Math.random() * 6.28;
    this.scene.add(mesh);
    const drift = kind === 'dust' ? 1.1 : 0.18;
    this.particles.push({
      mesh, vx: 0.10 + (Math.random() - 0.5) * drift, vz: (Math.random() - 0.5) * drift,
      vy: style.rise, gravity: 0, age: 0, life: style.life * (0.85 + Math.random() * 0.3),
      startScale: style.from, endScale: style.to, puff: kind,
    });
  }

  private isVisible(x: number, z: number): boolean {
    if (!this.fogGrid) return true;
    const tx = Math.floor(x), tz = Math.floor(z);
    return tx >= 0 && tx < this.mapWidth && this.fogGrid[tz * this.mapWidth + tx] === FogState.VISIBLE;
  }

  syncProjectiles(snapshot: RenderSnapshot, onImpact?: (x: number, z: number, kind: 'arrow' | 'siege') => void): void {
    this.fogGrid = snapshot.fogGrid;
    this.mapWidth = snapshot.mapWidth;
    const live = new Set<number>();
    for (const shot of snapshot.projectiles) {
      live.add(shot.id);
      const x = shot.x / MILLI_TILE, z = shot.y / MILLI_TILE;
      let track = this.projectiles.get(shot.id);
      if (!this.isVisible(x, z)) {
        if (track) this.scene.remove(track.mesh);
        this.projectiles.delete(shot.id);
        continue;
      }
      if (!track) {
        const mesh = (shot.kind === 'boulder' ? this.boulder : this.arrow).clone();
        track = { mesh, tick: snapshot.tick, kind: shot.kind === 'boulder' ? 'siege' : 'arrow' };
        this.projectiles.set(shot.id, track);
        this.scene.add(mesh);
      } else if (snapshot.tick > track.tick) {
        // The snapshot currently exports zero velocities. The sim's horizontal path is linear.
        track.dx = (x - track.mesh.position.x) / (snapshot.tick - track.tick);
        track.dz = (z - track.mesh.position.z) / (snapshot.tick - track.tick);
      }
      track.mesh.position.set(x, shot.z / MILLI_TILE, z);
      track.tick = snapshot.tick;
    }
    for (const [id, track] of this.projectiles) {
      if (live.has(id)) continue;
      const ticks = snapshot.tick - track.tick;
      const { x, z } = track.mesh.position;
      if (onImpact && ticks > 0 && track.dx !== undefined && track.dz !== undefined && this.isVisible(x, z)) {
        // At fast-forward the impact can occur between snapshots. Require its tile to be unambiguous.
        const firstX = x + track.dx, firstZ = z + track.dz;
        const lastX = x + ticks * track.dx, lastZ = z + ticks * track.dz;
        if (Math.floor(firstX) === Math.floor(lastX) && Math.floor(firstZ) === Math.floor(lastZ) &&
            this.isVisible(firstX, firstZ)) onImpact((firstX + lastX) / 2, (firstZ + lastZ) / 2, track.kind);
      }
      this.scene.remove(track.mesh);
      this.projectiles.delete(id);
    }
  }

  spawnOrderPulse(x: number, y: number, z: number, color: number): void {
    const material = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.92, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(this.pulseGeo, material);
    mesh.position.set(x, y, z);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 0.55, maxScale: 2.1, startedAt: performance.now() });
  }

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string, gameTime = false): void {
    this.labels.push({ x, y, z, text, color, age: 0, gameTime });
  }

  spawnAgeUpCelebration(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.6, wz, 0xf6e05e, 24, 3.0, 1.3);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xf6e05e,
      transparent: true,
      opacity: 0.95,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(this.ringGeo, mat);
    mesh.position.set(wx, wy + 0.12, wz);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 1.25, maxScale: 6.5 });
  }

  spawnBuildingComplete(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.3, wz, 0xe9c97b, 14, 2.0, 0.85);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xfde68a,
      transparent: true,
      opacity: 0.85,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(this.ringGeo, mat);
    mesh.position.set(wx, wy + 0.1, wz);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 0.7, maxScale: 3.4 });
  }

  spawnMapFlare(wx: number, wy: number, wz: number, colorHex = 0xf6e05e): void {
    this.spawnBeacon(wx, wy, wz, colorHex, false);
  }

  private maskByVision(material: THREE.MeshBasicMaterial): void {
    material.onBeforeCompile = shader => {
      shader.uniforms.vision = { value: this.fogTexture };
      shader.vertexShader = 'varying vec3 fieldPosition;\n' + shader.vertexShader.replace('#include <project_vertex>',
        '#include <project_vertex>\n fieldPosition = (modelMatrix * vec4(transformed, 1.)).xyz;');
      shader.fragmentShader = visionShader + shader.fragmentShader.replace('#include <clipping_planes_fragment>',
        '#include <clipping_planes_fragment>\n if (!inSight()) discard;');
    };
  }

  private spawnBeacon(wx: number, wy: number, wz: number, colorHex: number, capture: boolean): void {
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
      if (e.defId === 'sacred_site' && (e.sacredOwnerId ?? -1) >= 0 && !this.siteMotes.has(e.id)) {
        const site = nodes.get(e.id);
        if (site?.fog.state === FogState.VISIBLE) {
          const motes = new THREE.Points(this.moteGeo, this.moteInk);
          site.root.add(motes);
          this.siteMotes.set(e.id, motes);
        }
      }
      if (!e.bracing && e.convertingTargetId === undefined) continue;
      const node = nodes.get(e.id);
      if (!node || node.fog.state !== FogState.VISIBLE) continue;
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
        this.spawnBeacon(x, y, z, 0xffda84, true);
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
      const ink = new THREE.MeshBasicMaterial({ color: 0xffd789, transparent: true, depthWrite: false, opacity: .86 });
      this.maskByVision(ink);
      const ring = new THREE.Mesh(this.flareRing, ink);
      ring.position.set(x, y + .065, z);
      const node = nodes.get(event.entityId);
      if (node) ring.quaternion.copy(node.groundMarks.quaternion);
      this.scene.add(ring);
      this.waves.push({ mesh: ring, age: 0, life: .88, maxScale: 2.4 });
    }
  }

  update(dtSec: number, realDt = dtSec): void {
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
        step.mesh.material.dispose();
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
        if (p.puff) p.mesh.material.dispose();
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
          p.mesh.material.opacity = style.alpha * Math.min(1, t * 8) * (1 - t);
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
        this.scene.remove(w.mesh);
        w.mesh.material.dispose();
        if (w.beam) {
          this.scene.remove(w.beam);
          w.beam.material.dispose();
        }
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

  drawOverlay(
    ctx: CanvasRenderingContext2D,
    viewportRect: DOMRect,
    cameraRig: IsometricCameraRig,
    nodes: ReadonlyMap<EntityId, OverlayNode>,
    selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null,
    hoveredId: EntityId | null | undefined = hoverBadge?.entityId,
  ): void {
    const { width, height, left, top } = viewportRect;
    const dpr = ctx.canvas.width / Math.max(1, width);
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.scale(dpr, dpr);
    const tmp = this.overlayPoint;

    for (const [id, node] of nodes) {
      const { entity } = node;
      const isSelected = selectedIds.has(id);
      if (node.fog.state !== FogState.VISIBLE || entity.kind === 'resource') continue;

      const progress = entity.constructionProgress ?? 1;
      const underBuild = entity.kind === 'building' && progress < 1;
      const showBar = isSelected || underBuild || entity.hp < entity.maxHp;
      const rank = entity.kind === 'unit' ? entity.veteranRank ?? 0 : 0;
      const bonus = entity.kind === 'building' && (isSelected || hoveredId === id) ? entity.influenceBonusPct ?? 0 : 0;
      const capture = entity.defId === 'sacred_site' ? entity.sacredCaptureProgress ?? 0 : 0;
      const capturing = capture > 0 && capture < 1;
      if (!showBar && !rank && !bonus && !capturing) continue;

      tmp.copy(node.root.position);
      tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      const w = entity.kind === 'building' ? 51 : 27;
      const h = entity.kind === 'building' ? 4 : 3;
      const x = Math.round(sp.x - left - w * 0.5);
      const y = Math.round(sp.y - top);
      if (x < -w || x > width || y < 0 || y > height) continue;

      if (capturing) {
        const sx = Math.round(sp.x - left), bar = 72;
        ctx.fillStyle = 'rgba(42, 35, 24, .93)';
        ctx.fillRect(sx - bar/2, y - 6, bar, 19);
        ctx.strokeStyle = '#bb9b62'; ctx.lineWidth = 1;
        ctx.strokeRect(sx - bar/2 + .5, y - 5.5, bar - 1, 18);
        ctx.font = 'bold 11px "Microsoft YaHei", sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#ffe2a3';
        ctx.fillText(`占领中 ${Math.min(99, Math.round(capture * 100))}%`, sx, y + 1);
        ctx.fillStyle = '#e5b95f';
        ctx.fillRect(sx - bar/2 + 3, y + 9, (bar - 6) * capture, 2);
        continue;
      }
      if (bonus > 0) {
        const label = `+${bonus}%`;
        ctx.font = 'bold 11px Georgia, "Microsoft YaHei", serif';
        const bw = Math.ceil(ctx.measureText(label).width) + 9;
        const bx = showBar ? x + w + 4 : x + (w - bw) / 2;
        ctx.fillStyle = 'rgba(53,42,25,.94)'; ctx.fillRect(bx, y - 4, bw, 14);
        ctx.strokeStyle = '#ab8c52'; ctx.lineWidth = 1; ctx.strokeRect(bx + .5, y - 3.5, bw - 1, 13);
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = '#f7d88c';
        ctx.fillText(label, bx + bw / 2, y + 3);
      }
      if (rank) {
        const stars = rank === 2 ? '★★' : '★';
        const sx = x + w / 2, sy = y - (showBar ? 5 : 0);
        ctx.font = 'bold 11px Georgia, "Microsoft YaHei", serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.lineWidth = 2;
        ctx.strokeStyle = '#554125';
        ctx.strokeText(stars, sx, sy);
        ctx.fillStyle = '#f9d88d';
        ctx.fillText(stars, sx, sy);
      }
      if (!showBar) continue;
      const ratio = underBuild ? progress : Math.max(0, Math.min(1, entity.hp / Math.max(1, entity.maxHp)));
      ctx.fillStyle = 'rgba(25, 33, 28, 0.94)';
      ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
      ctx.fillStyle = underBuild ? '#e5bc6c' : ratio < 0.28 ? '#df8065'
        : ratio < 0.55 ? '#dfbc65' : entity.ownerId === 0 ? '#b5d29c' : '#d98d79';
      ctx.fillRect(x, y, Math.round(w * ratio), h);
      ctx.fillStyle = 'rgba(255, 244, 201, 0.42)';
      ctx.fillRect(x, y, Math.round(w * ratio), 1);
      if (entity.kind === 'building') {
        ctx.fillStyle = 'rgba(34, 42, 34, 0.58)';
        for (let j = 1; j < 4; j++) ctx.fillRect(x + Math.round(w * j / 4), y + 1, 1, h - 1);
      }
      ctx.fillStyle = '#beab7d';
      ctx.fillRect(x - 2, y, 1, h);
      ctx.fillRect(x + w + 1, y, 1, h);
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
    for (const motes of this.siteMotes.values()) motes.removeFromParent();
    this.siteMotes.clear();
    this.moteInk.dispose();
    this.moteGeo.dispose();
    for (const { ribbon } of this.chants.values()) ribbon.removeFromParent();
    for (const guard of this.guards.values()) guard.removeFromParent();
    this.chants.clear();
    this.guards.clear();
    this.chantInk.dispose();
    this.chantGeo.dispose();
    this.guardInk.dispose();
    for (const { mesh } of this.projectiles.values()) this.scene.remove(mesh);
    this.projectiles.clear();
    for (const template of [this.arrow, this.boulder]) {
      template.material.dispose();
      template.geometry.dispose();
    }
    this.labels.length = 0;
    for (const { beam } of this.waves) {
      if (!beam) continue;
      this.scene.remove(beam);
      beam.material.dispose();
    }
    for (const { mesh } of [...this.footsteps, ...this.waves]) {
      this.scene.remove(mesh);
      mesh.material.dispose();
    }
    for (const p of this.particles) {
      this.scene.remove(p.mesh);
      if (p.puff) p.mesh.material.dispose();
    }
    this.footsteps.length = this.waves.length = this.particles.length = 0;
    this.stepGeo.dispose();
    this.stepInk.dispose();
    for (const geo of Object.values(this.fragments)) geo.dispose();
    for (const mat of this.fragmentMaterials.values()) mat.dispose();
    this.fragmentMaterials.clear();
    this.flareRing.dispose();
    this.beamGeo.dispose();
    this.ringGeo.dispose();
    this.puffGeo.dispose();
    this.pulseGeo.dispose();
  }
}

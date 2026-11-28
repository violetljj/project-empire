import * as THREE from 'three';
import { EffectInstanceBatch, withEffectAlpha } from './solid-debris-batch.js';

type Ring = 'impact' | 'celebration' | 'order' | 'capture' | 'signal';
interface Mark {
  pose: THREE.Object3D;
  color: THREE.Color;
  batch: EffectInstanceBatch;
  beam?: EffectInstanceBatch;
  age: number;
  life: number;
  scale: number;
  start?: number;
  water: boolean;
}

function newSlots(capacity: number, batch: EffectInstanceBatch): Mark[] {
  return Array.from({ length: capacity }, () => ({
    pose: new THREE.Object3D(), color: new THREE.Color(), batch,
    age: 0, life: 0, scale: 1, water: false,
  }));
}

function beamGeometry(): THREE.BufferGeometry {
  const geo = new THREE.CylinderGeometry(.07, .21, 3.4, 20, 6, true).translate(0, 1.7, 0);
  const points = geo.getAttribute('position'), colors = new Float32Array(points.count * 3);
  for (let i = 0; i < points.count; i++) {
    const light = Math.pow(Math.max(0, 1 - points.getY(i) / 3.4), 1.5);
    colors.fill(light, i * 3, i * 3 + 3);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

export class BattleSurfaceMarks {
  private readonly materials: THREE.Material[] = [];
  private readonly batches: EffectInstanceBatch[] = [];
  private readonly rings: Record<Ring, EffectInstanceBatch>;
  private readonly beams: Record<'capture' | 'signal', EffectInstanceBatch>;
  private readonly steps: EffectInstanceBatch;
  private readonly active: Mark[] = [];
  private readonly freeSteps: Mark[];
  private readonly freeWaves: Mark[];
  private readonly freeSignals: Mark[];
  private readonly up = new THREE.Vector3(0, 1, 0);

  constructor(scene: THREE.Scene, fog: THREE.DataTexture, private readonly visible: (x: number, z: number) => boolean,
    mask: (mat: THREE.MeshBasicMaterial) => THREE.MeshBasicMaterial) {
    const batch = (name: string, geometry: THREE.BufferGeometry, material: THREE.Material, capacity: number) => {
      const b = new EffectInstanceBatch(scene, 'VFX ' + name, geometry, material, capacity);
      this.batches.push(b);
      return b;
    };
    const ink = (masked: boolean, additive = false, vertexColors = false) => {
      const mat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide,
        forceSinglePass: true, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending, vertexColors });
      this.materials.push(mat);
      return withEffectAlpha(masked ? mask(mat) : mat);
    };
    const stepInk = new THREE.ShaderMaterial({
      uniforms: { vision: { value: fog } }, transparent: true, depthWrite: false, toneMapped: false,
      vertexShader: `attribute float effectAlpha; varying vec2 mark; varying vec2 ground; varying float water; varying float opacity;
        void main() {
          vec4 p = modelMatrix * instanceMatrix * vec4(position, 1.);
          ground = p.xz; mark = uv * 2. - 1.; water = instanceColor.r; opacity = effectAlpha;
          gl_Position = projectionMatrix * viewMatrix * p;
        }`,
      fragmentShader: `uniform sampler2D vision; varying vec2 mark; varying vec2 ground; varying float water; varying float opacity;
        void main() {
          if (texelFetch(vision, ivec2(floor(ground)), 0).b < .5) discard;
          float r = length(mark);
          float ring = 1. - smoothstep(.035, .15 + fwidth(r), abs(r - .79));
          float dust = pow(max(0., 1. - r), 1.5);
          float alpha = mix(dust * .31, ring * .41, water) * opacity;
          if (alpha < .012) discard;
          gl_FragColor = vec4(mix(vec3(.53,.38,.19),vec3(.66,.80,.66),water), alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.materials.push(stepInk);
    this.steps = batch('footstep', new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), stepInk, 48);
    this.steps.mesh.renderOrder = 2;
    const ring = (inner: number, outer: number, sides: number) => new THREE.RingGeometry(inner, outer, sides).rotateX(-Math.PI / 2);
    const masked = ink(true);
    this.rings = {
      impact: batch('ring', ring(.46, .49, 48), masked, 64),
      celebration: batch('celebration', ring(.45, .72, 28), masked, 64),
      order: batch('order', ring(.18, .34, 20), ink(false), 16),
      capture: batch('capture', ring(.46, .49, 48), ink(true, true), 64),
      signal: batch('signal', ring(.46, .49, 48), ink(false, true), 16),
    };
    this.beams = {
      capture: batch('capture beam', beamGeometry(), ink(true, true, true), 64),
      signal: batch('signal beam', beamGeometry(), ink(false, true, true), 16),
    };
    this.freeSteps = newSlots(48, this.steps);
    this.freeWaves = newSlots(64, this.rings.impact);
    this.freeSignals = newSlots(16, this.rings.signal);
  }

  get stepTemplate(): THREE.InstancedMesh { return this.steps.mesh; }

  step(x: number, surface: number, z: number, water: boolean, yaw: number, heavy: boolean): boolean {
    if (!this.freeSteps.length || !this.visible(x, z)) return false;
    const m = this.freeSteps.pop()!;
    m.batch = this.steps; m.water = water; m.scale = heavy ? 1.4 : 1;
    m.age = 0; m.life = water ? .60 : .43;
    m.color.setRGB(water ? 1 : 0, 0, 0);
    m.pose.rotation.set(0, yaw, 0); m.pose.scale.setScalar(.13 * m.scale);
    m.pose.position.set(x, surface + (water ? .025 : .047), z);
    this.submit(m, 1);
    this.active.push(m);
    return true;
  }

  wave(kind: Ring, x: number, y: number, z: number, color: number, life: number, scale: number,
    slope?: THREE.Vector3 | THREE.Quaternion): void {
    const signal = kind === 'order' || kind === 'signal';
    if (!signal && !this.visible(x, z)) return;
    const pool = signal ? this.freeSignals : this.freeWaves;
    let m = pool.pop();
    if (!m && signal) {
      // A fresh player command supersedes the oldest UI pulse when the reserved slots are full.
      const oldest = this.active.findIndex(mark => mark.start !== undefined);
      if (oldest >= 0) m = this.active.splice(oldest, 1)[0];
      if (m) this.update(0);
    }
    if (!m) return;
    m.batch = this.rings[kind];
    m.beam = kind === 'capture' || kind === 'signal' ? this.beams[kind] : undefined;
    m.age = 0; m.life = life; m.scale = scale; m.start = signal ? performance.now() : undefined;
    m.color.setHex(color); m.pose.position.set(x, y, z); m.pose.scale.setScalar(1);
    if (slope instanceof THREE.Quaternion) m.pose.quaternion.copy(slope);
    else if (slope) m.pose.quaternion.setFromUnitVectors(this.up, slope);
    else m.pose.quaternion.identity();
    this.submit(m, m.beam ? .85 : .9);
    if (m.beam) {
      m.beam.add(m.pose, m.color, .46);
      m.beam.flush();
    }
    this.active.push(m);
  }

  private submit(m: Mark, opacity: number): void {
    m.batch.add(m.pose, m.color, opacity);
    m.batch.flush();
  }

  update(dt: number): void {
    if (!this.active.length) return;
    const now = performance.now();
    for (const b of this.batches) b.reset();
    for (let i = this.active.length - 1; i >= 0; i--) {
      const m = this.active[i]!;
      m.age = m.start === undefined ? m.age + dt : (now - m.start) / 1000;
      const t = m.age / m.life;
      if (t >= 1) {
        const pool = m.batch === this.steps ? this.freeSteps : m.start !== undefined ? this.freeSignals : this.freeWaves;
        pool.push(m);
        this.active[i] = this.active[this.active.length - 1]!;
        this.active.pop();
      } else if (m.start !== undefined || this.visible(m.pose.position.x, m.pose.position.z)) {
        if (m.batch === this.steps) {
          m.pose.scale.setScalar(m.scale * (.13 + t * (m.water ? .56 : .41)));
          if (!m.water) m.pose.position.y += dt * .12;
          m.batch.add(m.pose, m.color, 1 - t);
        } else if (m.beam) {
          const capture = m.start === undefined;
          const cycle = capture ? t : (t * 3) % 1;
          m.pose.scale.setScalar(1 + cycle * m.scale);
          m.batch.add(m.pose, m.color, (1 - cycle) * (1 - t) * .88);
          m.pose.scale.set(1, capture ? .40 + t * 1.20 : .83 + Math.min(1, t * 6) * .17, 1);
          m.beam.add(m.pose, m.color, (.40 + .08 * Math.cos(t * Math.PI * 6)) * (1 - t));
        } else {
          m.pose.scale.setScalar(1 + t * m.scale);
          m.batch.add(m.pose, m.color, (1 - t) * (m.start === undefined ? .85 : .9));
        }
      }
    }
    for (const b of this.batches) b.flush();
  }

  dispose(): void {
    for (const batch of this.batches) batch.dispose();
    for (const mat of this.materials) mat.dispose();
    this.active.length = 0;
  }
}

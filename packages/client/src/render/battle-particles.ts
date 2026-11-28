import * as THREE from 'three';
import { getGamePreferences } from '../app/game-preferences.js';
import { BattleEmbers } from './battle-embers.js';
import { muzzleFlame, powderCloud } from './battle-smoke-fx.js';
import { EffectInstanceBatch, withEffectAlpha, type ParticleMaterial } from './solid-debris-batch.js';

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
export type PuffKind = keyof typeof PUFF;
const MAX_PARTICLES = 199;

export type Fragment = 'wood' | 'leaf' | 'stone' | 'grain' | 'berry' | 'dust' | 'spark' | 'foil';

interface Particle {
  pose: THREE.Object3D;
  color: THREE.Color;
  batch: EffectInstanceBatch;
  vx: number; vy: number; vz: number; gravity: number;
  age: number; life: number; startScale: number; endScale: number;
  opacity: number; puff?: PuffKind;
}

function puffShape(): THREE.BufferGeometry {
  const g = new THREE.IcosahedronGeometry(.15, 0);
  g.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(g.getAttribute('position').count * 3).fill(1), 3));
  return g;
}

export class BattleParticles {
  private readonly batches: EffectInstanceBatch[] = [];
  private readonly materials: THREE.Material[] = [];
  private readonly fragments: Record<Fragment, EffectInstanceBatch>;
  private readonly embers: BattleEmbers;
  private readonly active: Particle[] = [];
  private readonly free: Particle[] = [];
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly axis = new THREE.Vector3();
  private readonly puff: EffectInstanceBatch;
  private readonly soot: EffectInstanceBatch;
  private readonly flame: EffectInstanceBatch;
  private readonly jet: EffectInstanceBatch;
  private readonly lowSoot: EffectInstanceBatch;

  constructor(scene: THREE.Scene, fog: THREE.DataTexture, private readonly visible: (x: number, z: number) => boolean,
    mask: <T extends ParticleMaterial>(material: T) => T) {
    this.embers = new BattleEmbers(scene, fog);
    const matte = mask(new THREE.MeshStandardMaterial({ roughness: .82, flatShading: true }));
    const foil = mask(new THREE.MeshStandardMaterial({ roughness: .24, metalness: .77, flatShading: true }));
    const tint = withEffectAlpha(mask(new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false })));
    const smoke = withEffectAlpha(mask(new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, vertexColors: true })));
    this.materials.push(matte, foil, tint, smoke);
    const batch = (name: string, geometry: THREE.BufferGeometry, material: ParticleMaterial): EffectInstanceBatch => {
      const b = new EffectInstanceBatch(scene, name, geometry, material, MAX_PARTICLES);
      this.batches.push(b);
      return b;
    };
    this.fragments = {
      wood: batch('VFX debris: wood', new THREE.BoxGeometry(.16, .03, .04), matte),
      leaf: batch('VFX debris: leaf', new THREE.OctahedronGeometry(1).scale(.058, .009, .032), matte),
      stone: batch('VFX debris: stone', new THREE.DodecahedronGeometry(1).scale(.045, .032, .039), matte),
      grain: batch('VFX debris: grain', new THREE.OctahedronGeometry(1).scale(.050, .021, .017), matte),
      berry: batch('VFX debris: berry', new THREE.IcosahedronGeometry(.034, 0), matte),
      dust: batch('VFX dust', new THREE.IcosahedronGeometry(1, 0).scale(.062, .036, .051), tint),
      spark: batch('VFX spark', new THREE.IcosahedronGeometry(1, 0).scale(.019, .093, .019), tint),
      foil: batch('VFX debris: foil', new THREE.CylinderGeometry(.065, .061, .009, 6), foil),
    };
    this.puff = batch('VFX puff', puffShape(), smoke);
    this.soot = batch('VFX soot', powderCloud(), smoke);
    this.lowSoot = batch('VFX soot', puffShape(), smoke);
    this.flame = batch('VFX flame', puffShape(), smoke);
    this.jet = batch('VFX muzzle', muzzleFlame(), smoke);
    for (let i = 0; i < MAX_PARTICLES; i++) this.free.push({
      pose: new THREE.Object3D(), color: new THREE.Color(), batch: this.puff,
      vx: 0, vy: 0, vz: 0, gravity: 0, age: 0, life: 0, startScale: 0, endScale: 0, opacity: 0,
    });
  }

  get stoneTemplate(): THREE.InstancedMesh { return this.fragments.stone.mesh; }
  get puffTemplate(): THREE.InstancedMesh { return this.flame.mesh; }

  scatter(x: number, y: number, z: number, shape: Fragment, tint: number, count: number, speed: number, life: number): void {
    if (this.free.length <= this.embers.count) return;
    const batch = this.fragments[shape];
    const previous = batch.mesh.count;
    const drifting = shape === 'foil' || shape === 'dust' || shape === 'leaf';
    for (let i = 0; i < count && this.free.length > this.embers.count; i++) {
      const angle = ((i + Math.random() * .6) / count) * Math.PI * 2;
      const spread = speed * (.48 + Math.random() * .58);
      const px = x + (Math.random() - .5) * .15, pz = z + (Math.random() - .5) * .15;
      if (!this.visible(px, pz)) continue;
      const p = this.free.pop()!;
      p.age = 0; p.puff = undefined; p.batch = batch;
      p.color.setHex(tint);
      p.pose.position.set(px, y, pz);
      p.pose.rotation.set(Math.random() * 2.2, angle, Math.random() * 2.4);
      p.startScale = .82 + Math.random() * .50; p.endScale = .04;
      p.pose.scale.setScalar(p.startScale);
      p.opacity = shape === 'dust' ? .32 : shape === 'spark' ? .91 : 1;
      p.vx = Math.cos(angle) * spread; p.vz = Math.sin(angle) * spread;
      p.vy = (drifting ? .65 : 1.1) + Math.random() * .75; p.gravity = drifting ? 1 : 4.4;
      p.life = life * (.86 + Math.random() * .25);
      batch.add(p.pose, p.color, p.opacity);
      this.active.push(p);
    }
    if (batch.mesh.count !== previous) batch.flush();
  }

  spawn(x: number, y: number, z: number, kind: PuffKind | 'ember', dx: number, dz: number, dy: number): void {
    if (this.free.length <= this.embers.count || !this.visible(x, z)) return;
    const quality = getGamePreferences().graphicsQuality;
    if (kind === 'ember') {
      this.embers.spawn(x, y, z, dx, dz, quality);
      return;
    }
    const p = this.free.pop()!;
    const style = PUFF[kind];
    const jet = kind === 'salvo' || kind === 'muzzle';
    const cloud = kind === 'powder' || kind === 'smoke' || kind === 'soot' || kind === 'ash';
    p.batch = jet ? this.jet : cloud ? (quality === 'low' ? this.lowSoot : this.soot)
      : kind === 'flame' || kind === 'flash' ? this.flame : this.puff;
    p.color.setHex(kind === 'flame' && Math.random() > .5 ? 0xf6641c : style.color);
    p.pose.position.set(x, y, z);
    p.pose.scale.set(style.from, style.from * style.aspect, style.from);
    if (jet) p.pose.quaternion.setFromUnitVectors(this.up, this.axis.set(dx, dy, dz).normalize());
    else p.pose.rotation.set(0, Math.random() * 6.28, 0);
    const drift = kind === 'dust' ? 1.1 : .18;
    p.vx = dx + .10 + (Math.random() - .5) * drift; p.vz = dz + (Math.random() - .5) * drift;
    p.vy = style.rise; p.gravity = 0; p.age = 0; p.life = style.life * (.85 + Math.random() * .3);
    p.startScale = style.from; p.endScale = style.to; p.puff = kind;
    p.opacity = jet || kind === 'flash' ? style.alpha : 0;
    p.batch.add(p.pose, p.color, p.opacity);
    p.batch.flush();
    this.active.push(p);
  }

  update(dt: number): void {
    this.embers.update(dt);
    if (!this.active.length) return;
    for (const batch of this.batches) batch.reset();
    for (let i = this.active.length - 1; i >= 0; i--) {
      const p = this.active[i]!;
      p.age += dt;
      const t = p.age / p.life;
      if (t >= 1) {
        this.active[i] = this.active[this.active.length - 1]!;
        this.active.pop();
        this.free.push(p);
        continue;
      }
      p.vy -= p.gravity * dt;
      const pose = p.pose;
      pose.position.x += p.vx * dt;
      pose.position.y = Math.max(.1, pose.position.y + p.vy * dt);
      pose.position.z += p.vz * dt;
      const scale = p.startScale + (p.endScale - p.startScale) * t;
      if (p.puff) {
        const style = PUFF[p.puff];
        pose.scale.set(scale, scale * style.aspect, scale);
        const ignition = p.puff === 'flash' || p.puff === 'muzzle' || p.puff === 'salvo';
        p.opacity = style.alpha * (ignition ? 1 : Math.min(1, t * 8)) * (1 - t);
      } else {
        pose.rotation.x += dt * 3.5; pose.rotation.y += dt * 2.7;
        pose.scale.setScalar(scale);
      }
      if (this.visible(pose.position.x, pose.position.z)) p.batch.add(pose, p.color, p.opacity);
    }
    for (const batch of this.batches) batch.flush();
  }

  dispose(): void {
    this.embers.dispose();
    for (const batch of this.batches) batch.dispose();
    for (const material of this.materials) material.dispose();
    this.active.length = this.free.length = 0;
  }
}

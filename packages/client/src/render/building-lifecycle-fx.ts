import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import type { EntitySurface } from './entity-death-fx.js';
import type { VfxSystem } from './vfx-system.js';

// Linear multipliers preserve the painted differences between masonry, timber and team cloth.
const CHAR = [
  new THREE.Color(1, 1, 1), new THREE.Color(0.80, 0.73, 0.63),
  new THREE.Color(0.49, 0.40, 0.32), new THREE.Color(0.30, 0.23, 0.19),
] as const;

function constructionSite(assets: AssetManager, width: number, depth: number, height: number) {
  const group = new THREE.Group();
  const box = new THREE.BoxGeometry();
  const soil = new THREE.MeshStandardMaterial({ color: 0x927653, roughness: 1 });
  const slab = new THREE.Mesh(box, soil);
  slab.scale.set(width * 0.99, 0.10, depth * 0.99);
  slab.position.y = 0.035;
  slab.receiveShadow = true;
  group.add(slab);

  // The production prop is a hollow four-sided frame measured at 1.8 × 1.6 × 1.8.
  const frame = assets.createPropVisual('prop_scaffold_frame');
  const timber = frame ? null : new THREE.MeshStandardMaterial({ color: 0x8a633d, roughness: 1 });
  const railHeight = THREE.MathUtils.clamp(height * 0.64, 0.48, 2.4);
  if (frame) {
    frame.scale.set(width / 1.8, railHeight / 1.6, depth / 1.8);
    group.add(frame);
  } else if (timber) {
    const beam = (x: number, y: number, z: number, w: number, h: number, d: number) => {
      const part = new THREE.Mesh(box, timber);
      part.position.set(x, y, z);
      part.scale.set(w, h, d);
      group.add(part);
    };
    for (const sign of [-1, 1]) {
      beam(0, railHeight * 0.82, sign * depth / 2, width, 0.08, 0.14);
      beam(sign * width / 2, railHeight * 0.79, 0, 0.14, 0.08, depth);
      for (const side of [-1, 1]) beam(sign * width / 2, railHeight / 2, side * depth / 2, 0.08, railHeight, 0.08);
    }
  }
  return {
    group,
    dispose() {
      group.removeFromParent();
      box.dispose();
      soil.dispose();
      timber?.dispose();
    },
  };
}

export class BuildingLifecycleFx {
  private site?: ReturnType<typeof constructionSite>;
  private clip?: THREE.Plane;
  private progress = 1;
  private damage = 0;
  private clock = 0;
  private nextPuff: number;
  private readonly phase: number;
  private readonly chimney: THREE.Object3D | undefined;
  private readonly emitter = new THREE.Vector3();
  private readonly width: number;
  private readonly depth: number;
  private readonly hearth: boolean;
  private readonly smithy: boolean;
  private collapseTilt = 0;
  private impact = false;

  constructor(e: EntityRenderState, private readonly root: THREE.Group, private readonly model: THREE.Group,
    private readonly modelHeight: number, private readonly assets: AssetManager,
    private readonly vfx: VfxSystem, private readonly surface: EntitySurface) {
    this.width = e.footprintTilesX ?? 2;
    this.depth = e.footprintTilesY ?? 2;
    this.phase = (e.id * 0.61803398875) % 1;
    this.nextPuff = 1.2 + 4 * this.phase;
    this.smithy = e.defId === 'blacksmith';
    this.hearth = this.smithy || e.defId === 'town_center' || e.defId === 'house';
    this.chimney = model.getObjectByName('SOCKET_FIRE_01');
  }

  sync(e: EntityRenderState, visible: boolean): void {
    const progress = e.constructionProgress ?? 1;
    if (progress < 1) {
      if (!this.site) {
        this.site = constructionSite(this.assets, this.width, this.depth, this.modelHeight);
        this.root.add(this.site.group);
        this.clip = new THREE.Plane(new THREE.Vector3(0, -1, 0));
        this.surface.setClipPlane(this.clip);
      }
      this.site.group.visible = visible;
      this.clip!.constant = this.root.position.y + 0.085 + progress * this.modelHeight;
    } else if (this.site) {
      this.site.dispose();
      this.site = undefined;
      this.clip = undefined;
      this.surface.setClipPlane(null);
      // The local player's completion event already supplies its gold dust and sound.
      if (visible && e.ownerId !== 0) {
        const { x, y, z } = this.root.position;
        this.vfx.spawnBuildingComplete(x, y, z);
      }
    }
    this.progress = progress;

    const ratio = progress < 1 ? 1 : e.hp / Math.max(1, e.maxHp);
    const stage = ratio >= 0.75 ? 0 : ratio >= 0.5 ? 1 : ratio >= 0.25 ? 2 : 3;
    if (stage === this.damage) return;
    this.damage = stage;
    this.surface.setTint(CHAR[stage]);
    if (stage < 3) this.model.rotation.z = 0;
    this.nextPuff = stage ? this.phase * 0.24 : 2 + 4 * this.phase;
  }

  frame(dt: number, visible: boolean): void {
    if (!visible || this.progress < 1 || (!this.damage && !this.hearth)) return;
    this.clock += dt;
    if (this.damage === 3) {
      this.model.rotation.z = (0.042 + 0.008 * Math.sin(this.clock * 3 + this.phase)) * (this.phase < 0.5 ? -1 : 1);
    }
    this.nextPuff -= dt;
    if (this.nextPuff > 0) return;

    const { x, y, z } = this.root.position;
    if (!this.damage) {
      if (this.chimney) {
        this.chimney.getWorldPosition(this.emitter);
        // The smithy's fire socket is in the firebox below the roof outlet.
        if (this.smithy) this.emitter.y = y + this.modelHeight * 0.98;
      } else {
        this.emitter.set(x + 0.15 * this.width, y + 0.90 * this.modelHeight, z - 0.19 * this.depth);
      }
      this.vfx.spawnSmokePuff(this.emitter.x, this.emitter.y, this.emitter.z, 'hearth');
      this.nextPuff = 4.5 + Math.random() * 2.7;
      return;
    }

    const fx = x + Math.sin(this.clock * 3) * this.width * 0.19;
    const fz = z + Math.cos(this.clock * 2 + this.phase) * this.depth * 0.19;
    const fy = y + this.modelHeight * (0.66 + Math.random() * 0.12);
    this.vfx.spawnSmokePuff(fx, fy, fz, this.damage === 1 ? 'ash' : 'soot');
    if (this.damage >= 2) this.vfx.spawnSmokePuff(fx, fy - 0.08, fz, 'flame');
    this.nextPuff = this.damage === 1 ? 1.45 : this.damage === 2 ? 0.36 : 0.15;
  }

  startCollapse(): void {
    this.collapseTilt = this.model.rotation.z;
    if (this.root.visible) this.throwDebris(0.5);
  }

  collapse(t: number): void {
    const drop = t * t * (this.modelHeight + 0.22);
    const lean = (this.phase < 0.5 ? -1 : 1) * 0.16 * t;
    this.model.position.y = -drop;
    this.model.rotation.z = this.collapseTilt + lean;
    if (this.site && this.clip) {
      this.site.group.position.y = -drop;
      this.site.group.rotation.z = lean;
      this.clip.constant = this.root.position.y + 0.085 + this.progress * this.modelHeight - drop;
    }
    if (!this.impact && t >= 0.58) {
      this.impact = true;
      if (this.root.visible) this.throwDebris(1);
    }
  }

  private throwDebris(strength: number): void {
    const { x, y, z } = this.root.position;
    this.vfx.spawnBurst(x, y + 0.12, z, 0x795637, Math.round(9 * strength), 2.6, 0.82);
    this.vfx.spawnBurst(x, y, z, 0x9b8e75, Math.round(12 * strength), 2.2, 0.65);
    for (let i = 0; i < 8 * strength; i++) {
      const a = i * Math.PI / (4 * strength) + this.phase;
      this.vfx.spawnSmokePuff(x + Math.sin(a) * this.width * 0.39, y + 0.12, z + Math.cos(a) * this.depth * 0.39, 'dust');
    }
  }

  dispose(): void {
    this.site?.dispose();
    if (this.clip) this.surface.setClipPlane(null);
  }
}

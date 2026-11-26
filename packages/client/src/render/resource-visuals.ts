import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import type { EntitySurface } from './entity-death-fx.js';
import type { VfxSystem } from './vfx-system.js';

const trees = new Set(['pine_tree', 'oak_tree', 'palm_tree']);
const mines = new Set(['gold_mine', 'stone_mine']);
const fallDuration = 0.65;
const shakeDuration = 0.14;
const cutWood = new THREE.MeshStandardMaterial({ color: 0x975d36, flatShading: true });
const stumpShape = new THREE.CylinderGeometry(0.15, 0.23, 0.24, 8).translate(0, 0.12, 0);

interface WheatPatch {
  mesh: THREE.Mesh;
  full: THREE.BufferGeometry;
  cut: THREE.BufferGeometry;
}

export class ResourceVisual {
  static supports(defId: string): boolean {
    return trees.has(defId) || mines.has(defId) || defId === 'berry_bush' ||
      defId === 'farm' || defId === 'sheep' || defId === 'deer';
  }

  readonly isAnimal: boolean;
  isFelled = false;
  private readonly defId: string;
  private readonly phase: number;
  private readonly baseScale: THREE.Vector3;
  private readonly shakePart?: THREE.Object3D;
  private readonly wheat: WheatPatch[] = [];
  private readonly tint = new THREE.Color();
  private readonly impactPoint = new THREE.Vector3();
  private initial: number;
  private ratio = 1;
  private fallTime = 0;
  private shakeTime = 0;
  private lastHarvestStep = 32;
  private wasVisible = false;
  private stump: THREE.Object3D | null = null;

  constructor(
    entity: EntityRenderState,
    private readonly root: THREE.Group,
    private readonly model: THREE.Group,
    private readonly assets: AssetManager,
    private readonly vfx: VfxSystem,
    private readonly surface: EntitySurface,
  ) {
    this.defId = entity.defId;
    this.isAnimal = this.defId === 'sheep' || this.defId === 'deer';
    this.initial = entity.resourceInitial ?? entity.resourceRemaining ?? 1;
    this.phase = entity.id * 2.39996;
    this.baseScale = model.scale.clone();
    this.shakePart = this.defId === 'farm' ? model.getObjectByName('Amber_ribbons_and_awns') : model;
  }

  sync(entity: EntityRenderState, visible: boolean): void {
    if (this.stump) this.stump.visible = visible;
    if (!visible) {
      this.wasVisible = false;
      if (this.shakeTime && this.shakePart && !trees.has(this.defId)) this.shakePart.position.x = 0;
      this.shakeTime = 0;
      if (this.isFelled) this.fallTime = fallDuration;
      return;
    }
    this.initial = entity.resourceInitial ?? Math.max(this.initial, entity.resourceRemaining ?? 0);
    const ratio = this.initial > 0 && entity.resourceRemaining !== undefined
      ? THREE.MathUtils.clamp(entity.resourceRemaining / this.initial, 0, 1) : 1;
    if (!this.isFelled && (trees.has(this.defId) || this.isAnimal) && (entity.resourceFelled || ratio < 1)) {
      this.isFelled = true;
      // A previously felled resource first encountered by a scout is already on the ground.
      this.fallTime = this.wasVisible ? 0 : fallDuration;
      if (!this.isAnimal) this.createStump();
    }
    this.wasVisible = true;
    if (ratio === this.ratio) return;
    this.ratio = ratio;
    if (mines.has(this.defId)) {
      const width = 0.62 + 0.38 * ratio;
      this.model.scale.set(this.baseScale.x * width, this.baseScale.y * (0.25 + 0.75 * ratio), this.baseScale.z * width);
      this.model.position.y = -0.12 * (1 - ratio);
    } else if (this.defId === 'berry_bush') {
      this.model.scale.copy(this.baseScale).multiplyScalar(0.56 + 0.44 * ratio);
      const dry = 1 - ratio;
      this.surface.setTint(this.tint.setRGB(1 - 0.12 * dry, 1 - 0.33 * dry, 1 - 0.49 * dry));
    } else if (this.defId === 'farm') {
      this.harvestRows(Math.round(ratio * 32));
    }
  }

  hit(): void {
    if (!this.wasVisible) return;
    this.shakeTime = shakeDuration;
    if (mines.has(this.defId)) {
      const { x, y, z } = this.root.position;
      this.vfx.spawnBurst(x, y + 0.15, z, this.defId === 'gold_mine' ? 0xf2c573 : 0xa69b89, 3, 0.55, 0.31);
    }
  }

  frame(dt: number, elapsed: number, visible: boolean): void {
    if (!visible) return;
    const shaking = this.shakeTime > 0;
    if (!this.isFelled && !trees.has(this.defId) && !shaking) return;
    this.shakeTime = Math.max(0, this.shakeTime - dt);
    const shake = shaking ? Math.sin((shakeDuration - this.shakeTime) * 92) * this.shakeTime / shakeDuration : 0;
    if (shaking && this.shakePart && !trees.has(this.defId)) {
      this.shakePart.position.x = shake * (this.isAnimal || this.defId === 'farm' ? 0.017 : 0.042);
    }
    if (this.isFelled) {
      const before = this.fallTime;
      this.fallTime = Math.min(fallDuration, before + dt);
      const t = this.fallTime / fallDuration;
      if (this.isAnimal) {
        const settle = t * t * (3 - 2 * t);
        this.model.rotation.z = Math.PI * 0.46 * settle;
        this.model.position.y = (this.defId === 'sheep' ? 0.105 : 0.055) * settle;
        this.model.scale.copy(this.baseScale).multiplyScalar(0.79 + 0.21 * this.ratio);
      } else {
        const lean = t * t * (2 - t);
        this.model.rotation.z = THREE.MathUtils.degToRad(82) * lean + shake * 0.025;
        this.model.position.y = 0.14 * lean;
        const length = 1 - lean * (1 - this.ratio);
        const girth = 1 - lean * (1 - Math.sqrt(this.ratio));
        this.model.scale.set(this.baseScale.x * girth, this.baseScale.y * length, this.baseScale.z * girth);
        if (this.stump) this.stump.scale.setScalar(0.12 + 0.88 * lean);
        if (before < fallDuration && this.fallTime === fallDuration) {
          const p = this.model.localToWorld(this.impactPoint.set(0, 1.1, 0));
          this.vfx.spawnBurst(p.x, p.y, p.z, 0x83994e, 6, 0.92, 0.51);
          this.vfx.spawnBurst(p.x, p.y, p.z, 0xa77842, 4, 0.74, 0.37);
        }
      }
    } else if (trees.has(this.defId)) {
      this.model.rotation.z = Math.sin(elapsed * 1.3 + this.phase) * 0.014 + shake * 0.055;
    }
  }

  private createStump(): void {
    this.stump = this.assets.createPropVisual('prop_tree_stump') ?? new THREE.Mesh(stumpShape, cutWood);
    this.stump.rotation.y = this.phase;
    this.stump.scale.setScalar(this.fallTime === fallDuration ? 1 : 0.12);
    this.root.add(this.stump);
  }

  detachStump(depleted = false): THREE.Object3D | null {
    if (!this.stump && depleted && trees.has(this.defId)) this.createStump();
    const stump = this.stump;
    if (!stump) return null;
    this.stump = null;
    stump.scale.setScalar(1);
    stump.updateWorldMatrix(true, false);
    stump.removeFromParent();
    stump.matrixWorld.decompose(stump.position, stump.quaternion, stump.scale);
    return stump;
  }

  private harvestRows(step: number): void {
    if (step === this.lastHarvestStep) return;
    this.lastHarvestStep = step;
    if (!this.wheat.length) {
      this.model.traverse((mesh) => {
        if (!(mesh instanceof THREE.Mesh) || !/farm|awn|wheat/i.test(mesh.name)) return;
        const full = mesh.geometry;
        const cut = full.clone();
        mesh.geometry = cut;
        this.wheat.push({ mesh, full, cut });
      });
    }
    // The authored field has eight rows along local X. Reap from the existing cut corner,
    // leaving its earthen bank and furrows (below 0.094 m) at their original heights.
    const edge = THREE.MathUtils.lerp(-1.55, 1.55, step / 32);
    for (const { full, cut } of this.wheat) {
      const rest = full.getAttribute('position');
      const pos = cut.getAttribute('position');
      for (let i = 0; i < pos.count; i++) {
        const height = rest.getY(i);
        if (height <= 0.094) continue;
        const standing = THREE.MathUtils.smoothstep(edge - rest.getX(i), -0.11, 0.11);
        pos.setY(i, THREE.MathUtils.lerp(0.075, height, standing));
      }
      pos.needsUpdate = true;
    }
  }

  dispose(): void {
    this.stump?.removeFromParent();
    for (const { mesh, full, cut } of this.wheat) {
      mesh.geometry = full;
      cut.dispose();
    }
  }
}

import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';

type BankInk = (material: THREE.Material) => THREE.Material;

/** The authored primitives and their fixed world poses are shared by every capture. */
export class StaticRiverbank {
  private readonly bounds: THREE.Box3[];
  private readonly tiles: Uint32Array;
  private readonly visible: Uint8Array;
  private readonly parts: { geometry: THREE.BufferGeometry; ink: THREE.Material | THREE.Material[];
    world: Float32Array; batch?: THREE.InstancedMesh }[] = [];
  count = 0;

  constructor(private readonly scene: THREE.Scene, template: THREE.Group, poses: THREE.Matrix4[],
    width: number, bankInk: BankInk) {
    template.updateWorldMatrix(true, true);
    const box = new THREE.Box3().setFromObject(template).expandByScalar(.22);
    this.bounds = poses.map(pose => box.clone().applyMatrix4(pose));
    this.tiles = Uint32Array.from(poses, pose =>
      Math.floor(pose.elements[12]!) + width * Math.floor(pose.elements[14]!));
    this.visible = new Uint8Array(poses.length);
    const temp = new THREE.Matrix4();
    template.traverse(mesh => {
      if (!isModelMesh(mesh) || !mesh.visible) return;
      const world = new Float32Array(16 * poses.length);
      for (let i = 0; i < poses.length; i++)
        temp.multiplyMatrices(poses[i]!, mesh.matrixWorld).toArray(world, i * 16);
      const ink = Array.isArray(mesh.material) ? mesh.material.map(bankInk) : bankInk(mesh.material);
      this.parts.push({ geometry: mesh.geometry, ink, world });
    });
  }

  collect(pixels: Uint8Array, touchesWater: (tile: number, box: THREE.Box3) => boolean): boolean {
    let changed = false;
    this.count = 0;
    for (let i = 0; i < this.tiles.length; i++) {
      const tile = this.tiles[i]!;
      const on = pixels[4 * tile + 2] === 255 && touchesWater(tile, this.bounds[i]!) ? 1 : 0;
      if (on !== this.visible[i]) changed = true;
      this.visible[i] = on;
      this.count += on;
    }
    if (!changed) return false;
    for (const part of this.parts) {
      if (!part.batch) {
        const mesh = part.batch = new THREE.InstancedMesh(part.geometry, part.ink, this.tiles.length);
        mesh.name = 'Static riverbank reflection';
        mesh.frustumCulled = mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        this.scene.add(mesh);
      }
      const mesh = part.batch;
      mesh.count = this.count;
      mesh.visible = this.count !== 0;
      if (!this.count) continue;
      const array = mesh.instanceMatrix.array;
      let to = 0;
      for (let i = 0; i < this.tiles.length; i++) {
        if (!this.visible[i]) continue;
        for (let k = 0; k < 16; k++) array[to++] = part.world[16*i+k]!;
      }
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0, to);
      mesh.instanceMatrix.needsUpdate = true;
    }
    return true;
  }

  collectVisibleTiles(record: (bounds: THREE.Box3, centre: number) => void): void {
    for (let i = 0; i < this.tiles.length; i++) if (this.visible[i]) record(this.bounds[i]!, this.tiles[i]!);
  }

  dispose(): void {
    for (const { batch } of this.parts) if (batch) batch.removeFromParent().dispose();
  }
}

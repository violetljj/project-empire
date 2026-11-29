import * as THREE from 'three';

const batches = new WeakMap<THREE.Scene, TimberPileBatch>();
const wood = new THREE.Color(0xc5945e), bamboo = new THREE.Color(0xc5bd72);

export function sameMatrixSlot(array: ArrayLike<number>, offset: number, matrix: THREE.Matrix4): boolean {
  for (let i = 0; i < 16; i++) if (array[offset + i] !== Math.fround(matrix.elements[i]!)) return false;
  return true;
}

interface Pile {
  segments: readonly THREE.Matrix4[];
  color: THREE.Color;
  world: THREE.Matrix4;
  visible: boolean;
}

/** Settled timber shares a scene draw. Each pile keeps its own terrain fit and recoil. */
export class TimberPileBatch {
  private readonly geometry = new THREE.CylinderGeometry(.91, 1, 1, 8);
  private readonly material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .91, flatShading: true });
  private readonly depth = new THREE.MeshDepthMaterial({ side: THREE.BackSide, depthPacking: THREE.RGBADepthPacking });
  private readonly piles = new Map<THREE.Object3D, Pile>();
  private readonly matrix = new THREE.Matrix4();
  private readonly inverse = new THREE.Matrix4();
  private readonly segment = new THREE.Matrix4();
  private mesh?: THREE.InstancedMesh;
  private dirty = false;

  private constructor(private readonly scene: THREE.Scene) {
    const position = this.geometry.getAttribute('position');
    const colors = new Float32Array(position.count * 3);
    for (const group of this.geometry.groups) {
      const shade = [0.36, 1, .84][group.materialIndex ?? 0]!;
      for (let i = group.start; i < group.start + group.count; i++) {
        const vertex = this.geometry.index!.getX(i) * 3;
        colors.fill(shade, vertex, vertex + 3);
      }
    }
    this.geometry.clearGroups();
    this.geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  }

  static acquire(parent: THREE.Object3D): TimberPileBatch | undefined {
    let scene: THREE.Object3D | null = parent;
    while (scene && !(scene instanceof THREE.Scene)) scene = scene.parent;
    if (!scene) return;
    let batch = batches.get(scene);
    if (!batch) batches.set(scene, batch = new TimberPileBatch(scene));
    return batch;
  }

  static forScene(scene: THREE.Scene): TimberPileBatch | undefined { return batches.get(scene); }

  private makeMesh(capacity: number, material: THREE.Material): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(this.geometry, material, capacity);
    mesh.name = 'Bucked logs';
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    if (material === this.material) mesh.customDepthMaterial = this.depth;
    mesh.setColorAt(0, wood); // Compile USE_INSTANCING_COLOR even before any trees are felled.
    for (const attribute of [mesh.instanceMatrix, mesh.instanceColor!]) {
      attribute.setUsage(THREE.DynamicDrawUsage).onUpload(() => attribute.clearUpdateRanges());
    }
    return mesh;
  }

  prewarm(stage: THREE.Group): void {
    stage.add(this.makeMesh(1, this.material), this.makeMesh(1, this.depth));
  }

  set(anchor: THREE.Object3D, segments: readonly THREE.Matrix4[], isBamboo: boolean): void {
    const color = isBamboo ? bamboo : wood;
    const pile = this.piles.get(anchor);
    if (pile) pile.segments = segments;
    else this.piles.set(anchor, { segments, color, world: new THREE.Matrix4(), visible: false });
    this.dirty = true;
  }

  remove(anchor: THREE.Object3D): void {
    if (this.piles.delete(anchor)) this.dirty = true;
    if (!this.piles.size && this.mesh) {
      this.mesh.count = 0;
      this.mesh.visible = false;
    }
  }

  frame(): void {
    let count = 0;
    for (const [anchor, pile] of this.piles) {
      let branch: THREE.Object3D | null = anchor;
      while (branch && branch !== this.scene && branch.visible) branch = branch.parent;
      const visible = branch === this.scene;
      this.dirty ||= visible !== pile.visible;
      pile.visible = visible;
      if (!visible) continue;
      count += pile.segments.length;
      if (!pile.world.equals(anchor.matrixWorld)) {
        pile.world.copy(anchor.matrixWorld);
        this.dirty = true;
      }
    }
    if (!this.dirty) return;
    this.dirty = false;
    if (count && (!this.mesh || count > this.mesh.instanceMatrix.count)) {
      this.mesh?.removeFromParent().dispose();
      this.mesh = this.makeMesh(THREE.MathUtils.ceilPowerOfTwo(Math.max(32, count)), this.material);
      this.scene.add(this.mesh);
    }
    const mesh = this.mesh;
    if (!mesh) return;
    mesh.count = count;
    mesh.visible = count > 0;
    const matrix = mesh.instanceMatrix, color = mesh.instanceColor!;
    this.inverse.copy(this.scene.matrixWorld).invert();
    let i = 0, matrixChanged = false, colorChanged = false;
    for (const pile of this.piles.values()) {
      if (!pile.visible) continue;
      const world = this.matrix.multiplyMatrices(this.inverse, pile.world);
      for (const segment of pile.segments) {
        this.segment.multiplyMatrices(world, segment);
        const matrixOffset = i * 16, colorOffset = i * 3;
        if (!sameMatrixSlot(matrix.array, matrixOffset, this.segment)) {
          mesh.setMatrixAt(i, this.segment);
          matrix.addUpdateRange(matrixOffset, 16);
          matrixChanged = true;
        }
        if (color.array[colorOffset] !== Math.fround(pile.color.r) || color.array[colorOffset + 1] !== Math.fround(pile.color.g) ||
            color.array[colorOffset + 2] !== Math.fround(pile.color.b)) {
          mesh.setColorAt(i, pile.color);
          color.addUpdateRange(colorOffset, 3);
          colorChanged = true;
        }
        i++;
      }
    }
    if (matrixChanged) matrix.needsUpdate = true;
    if (colorChanged) color.needsUpdate = true;
  }

  dispose(): void {
    this.mesh?.removeFromParent().dispose();
    this.piles.clear();
    this.geometry.dispose();
    this.material.dispose();
    this.depth.dispose();
    batches.delete(this.scene);
  }
}

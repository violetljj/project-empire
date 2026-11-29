import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import { buildProjectedGeometry } from './scenery-instances.js';

const simplified = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
const batches = new WeakMap<THREE.Scene, Map<string, StumpBatch>>();
const stumps = new WeakMap<THREE.Object3D, StumpVisual>();
const pose = new THREE.Matrix4();
const inverseScene = new THREE.Matrix4();
const triangleCount = (geometry: THREE.BufferGeometry) =>
  (geometry.index?.count ?? geometry.getAttribute('position').count) / 3;

function stumpGeometry(source: THREE.BufferGeometry): THREE.BufferGeometry {
  const cached = simplified.get(source);
  if (cached) return cached;
  if (triangleCount(source) <= 350) return source;
  source.computeBoundingBox();
  const size = source.boundingBox!.getSize(new THREE.Vector3());
  const span = Math.max(size.x, size.y, size.z);
  for (const bins of [6, 7, 8, 5, 4]) {
    if (!span) break;
    const lod = buildProjectedGeometry(source, span / bins)?.geometry;
    if (!lod) continue;
    const triangles = triangleCount(lod);
    if (triangles >= 200 && triangles <= 350) {
      simplified.set(source, lod);
      source.addEventListener('dispose', function release() {
        source.removeEventListener('dispose', release);
        simplified.delete(source);
        lod.dispose();
      });
      return lod;
    }
    lod.dispose();
  }
  simplified.set(source, source);
  return source;
}

interface StumpPart {
  source: THREE.Mesh;
  batch: StumpBatch;
  layers: number;
  slot: number;
}

/** One render item per stump geometry/material, with dense slots for visible stumps. */
export class StumpBatch {
  private readonly slots: StumpPart[] = [];
  private mesh?: THREE.InstancedMesh;
  private references = 0;

  private constructor(private readonly scene: THREE.Scene, private readonly key: string,
    private readonly geometry: THREE.BufferGeometry, private readonly material: THREE.Material) {}

  static acquire(scene: THREE.Scene, geometry: THREE.BufferGeometry, material: THREE.Material): StumpBatch {
    let pool = batches.get(scene);
    if (!pool) batches.set(scene, pool = new Map());
    const key = `${geometry.id}/${material.id}`;
    let batch = pool.get(key);
    if (!batch) pool.set(key, batch = new StumpBatch(scene, key, stumpGeometry(geometry), material));
    batch.references++;
    return batch;
  }

  private buffer(): THREE.InstancedMesh {
    const previous = this.mesh;
    if (previous && previous.instanceMatrix.count >= this.slots.length) return previous;
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, previous ? previous.instanceMatrix.count * 2 : 32);
    mesh.name = 'Tree stumps';
    mesh.castShadow = false;
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    // The initial GL upload already includes every pre-populated slot.
    mesh.instanceMatrix.onUpload(() => mesh.instanceMatrix.clearUpdateRanges());
    if (previous) {
      mesh.instanceMatrix.array.set(previous.instanceMatrix.array);
      previous.removeFromParent();
      previous.dispose();
    }
    this.scene.add(mesh);
    return this.mesh = mesh;
  }

  write(part: StumpPart, matrix: THREE.Matrix4): void {
    const added = part.slot < 0;
    if (added) {
      part.slot = this.slots.length;
      this.slots.push(part);
    }
    const mesh = this.buffer(), offset = part.slot * 16;
    mesh.count = this.slots.length;
    mesh.visible = true;
    const attribute = mesh.instanceMatrix;
    if (!added && matrix.elements.every((value, i) => Math.fround(value) === attribute.array[offset + i])) return;
    mesh.setMatrixAt(part.slot, matrix);
    attribute.addUpdateRange(offset, 16);
    attribute.needsUpdate = true;
  }

  hide(part: StumpPart): void {
    if (part.slot < 0) return;
    const mesh = this.mesh!, slot = part.slot, last = this.slots.pop()!;
    if (last !== part) {
      this.slots[slot] = last;
      const attribute = mesh.instanceMatrix, offset = last.slot * 16;
      attribute.array.copyWithin(slot * 16, offset, offset + 16);
      attribute.addUpdateRange(slot * 16, 16);
      attribute.needsUpdate = true;
      last.slot = slot;
    }
    part.slot = -1;
    mesh.count = this.slots.length;
    mesh.visible = mesh.count > 0;
  }

  release(part: StumpPart): void {
    this.hide(part);
    if (--this.references > 0) return;
    this.mesh?.removeFromParent();
    this.mesh?.dispose();
    batches.get(this.scene)?.delete(this.key);
  }
}

/** The same handle survives reparenting from the resource to the retiring FX. */
export class StumpVisual {
  private constructor(private readonly scene: THREE.Scene, private readonly root: THREE.Object3D,
    private readonly parts: StumpPart[]) {}

  static track(root: THREE.Object3D): StumpVisual | undefined {
    const tracked = stumps.get(root);
    if (tracked) return tracked;
    let scene: THREE.Object3D | null = root.parent;
    while (scene && !(scene instanceof THREE.Scene)) scene = scene.parent;
    if (!scene) return;
    const sources: THREE.Mesh[] = [];
    root.traverse(part => { if (isModelMesh(part)) sources.push(part); });
    if (!sources.length || sources.some(part => Array.isArray(part.material) ||
      !part.geometry.getAttribute('position')?.count)) return;
    const visual = new StumpVisual(scene, root, sources.map(source => {
      const batch = StumpBatch.acquire(scene, source.geometry, source.material as THREE.Material);
      return { source, batch, layers: source.layers.mask, slot: -1 };
    }));
    stumps.set(root, visual);
    for (const { source } of visual.parts) source.layers.disableAll();
    return visual;
  }

  static untrack(root: THREE.Object3D): void { stumps.get(root)?.dispose(); }

  sync(visible: boolean): void {
    if (visible) {
      this.scene.updateWorldMatrix(true, false);
      inverseScene.copy(this.scene.matrixWorld).invert();
    }
    for (const part of this.parts) {
      if (visible) {
        part.source.updateWorldMatrix(true, false);
        part.batch.write(part, pose.multiplyMatrices(inverseScene, part.source.matrixWorld));
      } else part.batch.hide(part);
    }
  }

  private dispose(): void {
    for (const part of this.parts) {
      part.batch.release(part);
      part.source.layers.mask = part.layers;
    }
    stumps.delete(this.root);
  }
}

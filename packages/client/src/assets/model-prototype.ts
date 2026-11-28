import * as THREE from 'three';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { isModelMesh, isModelSkin } from './model-nodes.js';

export interface CachedModel {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
  skinned: boolean;
  bounds: THREE.Box3;
  textures: THREE.Texture[];
}

// These nodes are addressed by the gate, harvest and construction systems, even in GLBs without clips.
const articulated = /^(?:SOCKET_|Canopy_|Ore_Tier_|Rock_Tier_|Mineral_Surface_|Berry_Cluster_|gate_leaf|portcullis|Mill_Axle|Canvas_Sails)/i;

// Serialize the two downloads' parser/CPU continuations across painted frames.
let nextStreamSlice = Promise.resolve();
const maxStreamSliceWait = 120;
export function yieldStreamSlice(): Promise<void> {
  nextStreamSlice = nextStreamSlice.then(() => new Promise<void>(resume => {
    if (typeof requestAnimationFrame !== 'function' || globalThis.document?.hidden) { setTimeout(resume, 0); return; }
    let frame: number | undefined;
    let idleRequest: number | undefined;
    const finish = () => {
      clearTimeout(timeout);
      if (frame !== undefined) globalThis.cancelAnimationFrame?.(frame);
      if (idleRequest !== undefined) globalThis.cancelIdleCallback?.(idleRequest);
      resume();
    };
    // The timer also covers a tab hidden between enqueueing and the next paint.
    const timeout = setTimeout(finish, maxStreamSliceWait);
    const idle = (deadline: IdleDeadline) => {
      idleRequest = undefined;
      if (deadline.timeRemaining() >= 1.4) finish();
      else idleRequest = requestIdleCallback(idle);
    };
    frame = requestAnimationFrame(() => {
      frame = undefined;
      if (typeof requestIdleCallback === 'function') idleRequest = requestIdleCallback(idle);
      else setTimeout(finish, 0);
    });
  }));
  return nextStreamSlice;
}

/** Bake rigid, opaque primitives with the same material into prototype space once, before any clones exist. */
export async function batchStaticModel(root: THREE.Group, streamed: boolean): Promise<void> {
  const batches = new Map<string, THREE.Mesh[]>();
  const chunks = new Map<string, { index: number; vertices: number }>();
  root.updateWorldMatrix(true, true);
  const inverse = root.matrixWorld.clone().invert(), relative = new THREE.Matrix4(), identity = new THREE.Matrix4();
  function collect(node: THREE.Object3D): void {
    if (!node.visible || articulated.test(node.name)) return;
    if (isModelMesh(node) && !node.children.length && !('isInstancedMesh' in node) &&
        !Array.isArray(node.material) && !node.material.transparent && !node.morphTargetInfluences?.length &&
        node.matrixWorld.determinant() > 0 && !node.geometry.groups.length &&
        node.geometry.drawRange.start === 0 && node.geometry.drawRange.count === Infinity) {
      const geo: THREE.BufferGeometry = node.geometry;
      const layout = Object.keys(geo.attributes).sort().map(name => {
        const a = geo.getAttribute(name);
        return [name, a.itemSize, a.normalized, a.array.constructor.name].join(':');
      });
      let key = [node.material.uuid, !!geo.index, node.renderOrder, node.layers.mask, ...layout].join('/');
      if (streamed) {
        const count = geo.getAttribute('position').count;
        if (count > 8192) return; // Already one draw. Avoid transforming a whole palace in one CPU slice.
        let chunk = chunks.get(key);
        if (!chunk) chunks.set(key, chunk = { index: 0, vertices: 0 });
        if (chunk.vertices + count > 8192) { chunk.index++; chunk.vertices = 0; }
        chunk.vertices += count;
        key += '/' + chunk.index;
      }
      const list = batches.get(key);
      if (list) list.push(node); else batches.set(key, [node]);
    }
    for (const child of node.children) collect(child);
  }
  collect(root);
  let started = streamed ? performance.now() : 0;
  for (const list of batches.values()) {
    if (list.length < 2) continue;
    const bounds = new THREE.Box3();
    const parts: THREE.BufferGeometry[] = [];
    for (const mesh of list) {
      if (streamed && performance.now() - started >= 1.4) {
        await yieldStreamSlice();
        started = performance.now();
      }
      relative.multiplyMatrices(inverse, mesh.matrixWorld);
      // Authored prototype-space geometry needs no transform before merging.
      const part = relative.equals(identity) ? mesh.geometry : mesh.geometry.clone().applyMatrix4(relative);
      if (!part.boundingBox) part.computeBoundingBox();
      bounds.union(part.boundingBox!);
      parts.push(part);
    }
    const geometry = mergeGeometries(parts);
    if (!geometry) continue;
    geometry.boundingBox = bounds;
    geometry.boundingSphere = bounds.getBoundingSphere(new THREE.Sphere());
    const first = list[0]!, combined = new THREE.Mesh(geometry, first.material);
    combined.name = first.name;
    combined.renderOrder = first.renderOrder;
    combined.layers.mask = first.layers.mask;
    root.add(combined);
    for (const mesh of list) mesh.removeFromParent();
  }
}

export async function prototypeBounds(root: THREE.Group, streamed: boolean): Promise<THREE.Box3> {
  root.updateMatrixWorld(true);
  const result = new THREE.Box3(), part = new THREE.Box3();
  const inverse = root.matrixWorld.clone().invert(), relative = new THREE.Matrix4();
  const point = new THREE.Vector3(), meshes: THREE.Mesh[] = [];
  root.traverse(mesh => { if (isModelMesh(mesh)) meshes.push(mesh); });
  let started = streamed ? performance.now() : 0;
  for (const mesh of meshes) {
    const geometry = mesh.geometry;
    if (!geometry.boundingBox) geometry.computeBoundingBox();
    if (!geometry.boundingSphere) geometry.computeBoundingSphere();
    let bounds = geometry.boundingBox!;
    if (isModelSkin(mesh)) {
      if (!mesh.boundingBox && streamed) {
        mesh.boundingBox = new THREE.Box3();
        for (let i = 0, count = geometry.getAttribute('position').count; i < count; i++) {
          if ((i & 127) === 0 && performance.now() - started >= 1.4) {
            await yieldStreamSlice();
            started = performance.now();
          }
          mesh.boundingBox.expandByPoint(mesh.getVertexPosition(i, point));
        }
      } else if (!mesh.boundingBox) mesh.computeBoundingBox();
      bounds = mesh.boundingBox!;
      mesh.boundingSphere ??= bounds.getBoundingSphere(new THREE.Sphere());
    } else if ('isInstancedMesh' in mesh) {
      const instances = mesh as THREE.InstancedMesh;
      if (!instances.boundingBox) instances.computeBoundingBox();
      bounds = instances.boundingBox!;
    }
    result.union(part.copy(bounds).applyMatrix4(relative.multiplyMatrices(inverse, mesh.matrixWorld)));
  }
  // Object3D.copy JSON-serializes enumerable userData and would turn a Box3 into a plain object.
  Object.defineProperty(root.userData, 'cachedBounds', { value: result, configurable: true });
  return result;
}

export function cloneModel(proto: CachedModel, scale: number): THREE.Group {
  const clone = proto.skinned ? SkeletonUtils.clone(proto.scene) as THREE.Group : proto.scene.clone(true);
  if (scale !== 1) clone.scale.setScalar(scale);
  const bounds = new THREE.Box3();
  Object.defineProperty(clone.userData, 'cachedBounds', { configurable: true, get() {
    // Gate yaw and per-entity scale/tilt are applied after cloning. Transform just the eight
    // cached corners into parent space, keeping those variations in culling and selection bounds.
    if (clone.matrixAutoUpdate) clone.updateMatrix();
    return bounds.copy(proto.bounds).applyMatrix4(clone.matrix);
  } });
  if (!proto.skinned) return clone;
  // glTF primitives can share a skin. SkeletonUtils binds each mesh separately,
  // preserving the inverse-bind array but allocating another matrix palette.
  const palettes = new Map<THREE.Matrix4[], THREE.Skeleton>();
  clone.traverse(mesh => {
    if (!isModelSkin(mesh)) return;
    const skin = mesh.skeleton, shared = palettes.get(skin.boneInverses);
    if (shared && shared.bones.length === skin.bones.length && shared.bones.every((bone, i) => bone === skin.bones[i])) {
      mesh.skeleton = shared;
    } else palettes.set(skin.boneInverses, skin);
  });
  return clone;
}

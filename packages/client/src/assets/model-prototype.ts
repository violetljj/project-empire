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
  buildingLod?: ReadonlyMap<THREE.Mesh, THREE.BufferGeometry>;
}

// These nodes are addressed by the gate, harvest and construction systems, even in GLBs without clips.
const articulated = /^(?:SOCKET_|Ore_Tier_|Rock_Tier_|Mineral_Surface_|Berry_Cluster_|gate_leaf|portcullis|Mill_Axle|Canvas_Sails)|canopy|crown|frond|blossom|leaf.cluster|pennant|banner|flag/i;

function animatedNodes(root: THREE.Group, clips: readonly THREE.AnimationClip[]): Set<object> {
  const targets = new Set<object>(), names = new Set<string>();
  for (const clip of clips) for (const track of clip.tracks) {
    const binding = THREE.PropertyBinding.parseTrackName(track.name);
    if (names.has(binding.nodeName)) continue;
    names.add(binding.nodeName);
    const node = THREE.PropertyBinding.findNode(root, binding.nodeName);
    if (node) targets.add(node);
  }
  return targets;
}

function rigidPrimitive(node: THREE.Object3D): node is THREE.Mesh<THREE.BufferGeometry, THREE.Material> {
  if (!isModelMesh(node) || isModelSkin(node) || 'isInstancedMesh' in node || node.children.length ||
      Array.isArray(node.material) || node.material.transparent || node.material.opacity !== 1 ||
      ('transmission' in node.material && typeof node.material.transmission === 'number' && node.material.transmission > 0) ||
      node.morphTargetInfluences?.length || node.customDepthMaterial || node.customDistanceMaterial ||
      node.matrixWorld.determinant() <= 0) return false;
  const geometry = node.geometry;
  return geometry.hasAttribute('position') && !geometry.groups.length && !Object.keys(geometry.morphAttributes).length &&
    geometry.drawRange.start === 0 && geometry.drawRange.count === Infinity;
}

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

/** Merge only branches that share a transform throughout every animation. */
export async function batchStaticModel(root: THREE.Group, streamed: boolean, clips: readonly THREE.AnimationClip[] = []): Promise<void> {
  const moving = animatedNodes(root, clips);
  const batches = new Map<string, { scope: THREE.Object3D; meshes: THREE.Mesh<THREE.BufferGeometry, THREE.Material>[] }>();
  root.updateWorldMatrix(true, true);
  const inverse = new THREE.Matrix4(), relative = new THREE.Matrix4(), identity = new THREE.Matrix4();
  function collect(node: THREE.Object3D, scope: THREE.Object3D): void {
    if (!node.visible || articulated.test(node.name)) return;
    if (moving.has(node) || 'isGroup' in node && node.renderOrder !== 0) scope = node;
    if (node !== scope && rigidPrimitive(node)) {
      const { geometry, material } = node;
      const layout = Object.keys(geometry.attributes).sort().map(name => {
        const a = geometry.getAttribute(name);
        if (!('gpuType' in a) || 'isFloat16BufferAttribute' in a) return '';
        return [name, a.itemSize, a.normalized, a.array.constructor.name, a.gpuType].join(':');
      });
      if (layout.every(Boolean)) {
        const key = [scope.id, material.uuid, !!geometry.index, node.renderOrder, node.layers.mask,
          node.castShadow, node.receiveShadow, node.frustumCulled, ...layout].join('/');
        const batch = batches.get(key);
        if (batch) batch.meshes.push(node); else batches.set(key, { scope, meshes: [node] });
      }
    }
    for (const child of node.children) collect(child, scope);
  }
  for (const child of root.children) collect(child, root);
  let started = streamed ? performance.now() : 0;
  for (const { scope, meshes: list } of batches.values()) {
    if (list.length < 2 || scope.matrixWorld.determinant() <= 0) continue;
    inverse.copy(scope.matrixWorld).invert();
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
    combined.castShadow = first.castShadow;
    combined.receiveShadow = first.receiveShadow;
    combined.frustumCulled = first.frustumCulled;
    scope.add(combined);
    for (const mesh of list) mesh.removeFromParent();
  }
}

interface LodPrimitive {
  mesh: THREE.Mesh;
  points: Float64Array;
  fromModel: THREE.Matrix4;
  count: number;
}

type YieldIfBusy = () => Promise<void> | undefined;

/** Per-model lattice keeps coincident points in different material slots coincident. */
async function clusterBuilding(parts: readonly LodPrimitive[], bounds: THREE.Box3, divisions: number, yieldIfBusy: YieldIfBusy) {
  const span = bounds.getSize(new THREE.Vector3());
  const cells = span.clone().multiplyScalar(divisions / Math.max(span.x, span.y, span.z)).round().max(new THREE.Vector3(1, 1, 1));
  const step = span.divide(cells), min = bounds.min, row = cells.x + 1, plane = row * (cells.y + 1);
  const simplified: { part: LodPrimitive; vertexCells: Uint32Array; indices: Uint16Array | Uint32Array; kept: number }[] = [];
  let removed = 0;
  for (const part of parts) {
    const { mesh, points, count } = part;
    const source = mesh.geometry, vertexCount = points.length / 3;
    const vertexCells = new Uint32Array(vertexCount);
    for (let i = 0; i < vertexCount; i++) {
      if ((i & 2047) === 0) { const pause = yieldIfBusy(); if (pause) await pause; }
      const offset = i * 3;
      const x = step.x ? Math.round((points[offset]! - min.x) / step.x) : 0;
      const y = step.y ? Math.round((points[offset + 1]! - min.y) / step.y) : 0;
      const z = step.z ? Math.round((points[offset + 2]! - min.z) / step.z) : 0;
      vertexCells[i] = x + row * y + plane * z;
    }
    const index = source.index;
    const indices = vertexCount <= 65535 ? new Uint16Array(count) : new Uint32Array(count);
    let kept = 0;
    for (let i = 0; i < count; i += 3) {
      if (i % 6144 === 0) { const pause = yieldIfBusy(); if (pause) await pause; }
      const a = index?.getX(i) ?? i, b = index?.getX(i + 1) ?? i + 1, c = index?.getX(i + 2) ?? i + 2;
      if (vertexCells[a] === vertexCells[b] || vertexCells[b] === vertexCells[c] || vertexCells[c] === vertexCells[a]) continue;
      indices[kept++] = a; indices[kept++] = b; indices[kept++] = c;
    }
    if (!kept || kept === count) continue;
    simplified.push({ part, vertexCells, indices, kept });
    removed += count - kept;
  }
  return { simplified, removed, step, row, plane };
}

/** Allocate GPU geometry only for the chosen lattice. Keep the original UV, tangent, normal and AO corners. */
async function bakeBuildingLod(cluster: Awaited<ReturnType<typeof clusterBuilding>>, min: THREE.Vector3, yieldIfBusy: YieldIfBusy) {
  const { step, row, plane } = cluster;
  const result = new Map<THREE.Mesh, THREE.BufferGeometry>(), point = new THREE.Vector3();
  for (const { part, vertexCells, indices, kept } of cluster.simplified) {
    const source = part.mesh.geometry, positions = new Float32Array(part.points.length);
    const bounds = source.boundingBox!.clone();
    for (let i = 0; i < vertexCells.length; i++) {
      if ((i & 2047) === 0) { const pause = yieldIfBusy(); if (pause) await pause; }
      const cell = vertexCells[i]!;
      const x = cell % row, y = Math.floor((cell % plane) / row), z = Math.floor(cell / plane);
      point.set(min.x + x * step.x, min.y + y * step.y, min.z + z * step.z).applyMatrix4(part.fromModel);
      point.toArray(positions, i * 3);
      bounds.expandByPoint(point);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.attributes = { ...source.attributes, position: new THREE.BufferAttribute(positions, 3) };
    geometry.setIndex(new THREE.BufferAttribute(indices.slice(0, kept), 1));
    geometry.boundingBox = bounds;
    geometry.boundingSphere = bounds.getBoundingSphere(new THREE.Sphere());
    result.set(part.mesh, geometry);
  }
  return result;
}

/** Prepare one reduced beauty variant per heavy building, before linking any instance. */
export async function prepareBuildingLod(root: THREE.Group, bounds: THREE.Box3, clips: readonly THREE.AnimationClip[],
                                         streamed: boolean): Promise<ReadonlyMap<THREE.Mesh, THREE.BufferGeometry> | undefined> {
  if (bounds.isEmpty() || bounds.min.equals(bounds.max)) return;
  const moving = animatedNodes(root, clips), meshes: THREE.Mesh[] = [];
  let triangles = 0;
  root.traverseVisible(node => {
    if (!isModelMesh(node)) return;
    const count = node.geometry.index?.count ?? node.geometry.getAttribute('position')?.count ?? 0;
    triangles += count / 3;
    if (count < 768 || !rigidPrimitive(node)) return;
    for (let ancestor: THREE.Object3D | null = node; ancestor; ancestor = ancestor.parent) {
      if (moving.has(ancestor) || articulated.test(ancestor.name)) return;
    }
    meshes.push(node);
  });
  if (triangles <= 12000 || !meshes.length) return;
  let started = streamed ? performance.now() : 0;
  const yieldIfBusy = () => {
    if (!streamed || performance.now() - started < 1.4) return;
    return yieldStreamSlice().then(() => { started = performance.now(); });
  };
  const inverse = root.matrixWorld.clone().invert(), point = new THREE.Vector3();
  const parts: LodPrimitive[] = [];
  for (const mesh of meshes) {
    const toModel = new THREE.Matrix4().multiplyMatrices(inverse, mesh.matrixWorld);
    const position = mesh.geometry.getAttribute('position');
    const points = new Float64Array(position.count * 3);
    for (let i = 0; i < position.count; i++) {
      if ((i & 2047) === 0) { const pause = yieldIfBusy(); if (pause) await pause; }
      point.fromBufferAttribute(position, i).applyMatrix4(toModel).toArray(points, i * 3);
    }
    parts.push({ mesh, points, fromModel: toModel.invert(), count: mesh.geometry.index?.count ?? position.count });
  }
  // Find the fine lattice that cuts roughly 50–70% of the model, including unchanged trim.
  let fine = 150, coarse = 34, divisions = 74;
  let closest: Awaited<ReturnType<typeof clusterBuilding>> | undefined;
  let closestError = Infinity;
  for (let trial = 0; coarse <= fine && trial < 6; trial++) {
    const cluster = await clusterBuilding(parts, bounds, divisions, yieldIfBusy);
    const fraction = cluster.removed / (3 * triangles);
    if (fraction >= .5 && fraction <= .7) return bakeBuildingLod(cluster, bounds.min, yieldIfBusy);
    const error = Math.abs(fraction - .6);
    if (cluster.removed > 0 && (error < closestError || error === closestError && cluster.removed < closest!.removed)) {
      closest = cluster;
      closestError = error;
    }
    if (fraction > .7) coarse = divisions + 1;
    else fine = divisions - 1;
    divisions = (coarse + fine) >>> 1;
  }
  return closest ? bakeBuildingLod(closest, bounds.min, yieldIfBusy) : new Map();
}

interface BuildingLodState { reduced: boolean; parts: { full: THREE.Mesh; lod: THREE.Mesh }[] }
const buildingLods = new WeakMap<THREE.Group, BuildingLodState>();

export function buildingLodState(model: THREE.Group): BuildingLodState | undefined { return buildingLods.get(model); }

export function setBuildingLod(state: BuildingLodState, reduced: boolean): void {
  if (state.reduced === reduced) return;
  state.reduced = reduced;
  for (const { full, lod } of state.parts) {
    full.visible = !reduced;
    lod.visible = reduced;
  }
}

function linkBuildingLod(proto: CachedModel, clone: THREE.Group): void {
  if (!proto.buildingLod?.size) return;
  const parts: BuildingLodState['parts'] = [];
  function link(source: THREE.Object3D, target: THREE.Object3D): void {
    const geometry = isModelMesh(source) ? proto.buildingLod!.get(source) : undefined;
    if (geometry && isModelMesh(target)) {
      // Register both geometries before fog, shadow and masonry batching cache their meshes.
      const lod = target.clone(false);
      lod.name = '';
      lod.geometry = geometry;
      lod.visible = false;
      lod.raycast = () => {}; // Roof and turret anchor queries use the exact original mesh.
      target.parent!.add(lod);
      parts.push({ full: target, lod });
    }
    for (let i = 0; i < source.children.length; i++) link(source.children[i]!, target.children[i]!);
  }
  link(proto.scene, clone);
  buildingLods.set(clone, { reduced: false, parts });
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

export function cloneModel(proto: CachedModel, scale: number, withBuildingLod = false): THREE.Group {
  const clone = proto.skinned ? SkeletonUtils.clone(proto.scene) as THREE.Group : proto.scene.clone(true);
  if (scale !== 1) clone.scale.setScalar(scale);
  const bounds = new THREE.Box3();
  Object.defineProperty(clone.userData, 'cachedBounds', { configurable: true, get() {
    // Gate yaw and per-entity scale/tilt are applied after cloning. Transform just the eight
    // cached corners into parent space, keeping those variations in culling and selection bounds.
    if (clone.matrixAutoUpdate) clone.updateMatrix();
    return bounds.copy(proto.bounds).applyMatrix4(clone.matrix);
  } });
  if (withBuildingLod) linkBuildingLod(proto, clone);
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

interface LeafCard {
  indices: number[];
  bounds: THREE.Box3;
  centre: THREE.Vector3;
  size: number;
  distance: number;
}

/** Retain complete UV islands for foliage built from overlapping cutout cards. */
function sampleLeafCards(source: THREE.BufferGeometry, index: THREE.BufferAttribute, maximum: number): number[] | undefined {
  const position = source.getAttribute('position'), uv = source.getAttribute('uv');
  if (!uv) return;
  const corners = new Map<string, number>(), parent = new Int32Array(position.count);
  const round = (value: number) => Math.round(value * 100000);
  for (let i = 0; i < parent.length; i++) {
    const key = [round(position.getX(i)), round(position.getY(i)), round(position.getZ(i)),
      round(uv.getX(i)), round(uv.getY(i))].join('/');
    const previous = corners.get(key);
    if (previous === undefined) corners.set(key, i);
    parent[i] = previous ?? i;
  }
  const root = (index: number): number => {
    while (parent[index] !== index) {
      parent[index] = parent[parent[index]!]!;
      index = parent[index]!;
    }
    return index;
  };
  for (let i = 0; i < index.count; i += 3) {
    const first = root(index.getX(i));
    parent[root(index.getX(i + 1))] = first;
    parent[root(index.getX(i + 2))] = first;
  }
  const cards = new Map<number, LeafCard>(), point = new THREE.Vector3();
  for (let i = 0; i < index.count; i += 3) {
    const id = root(index.getX(i));
    let card = cards.get(id);
    if (!card) cards.set(id, card = { indices: [], bounds: new THREE.Box3(), centre: new THREE.Vector3(), size: 0, distance: Infinity });
    for (let corner = i; corner < i + 3; corner++) {
      const vertex = index.getX(corner);
      card.indices.push(vertex);
      card.bounds.expandByPoint(point.fromBufferAttribute(position, vertex));
    }
  }
  // Long curved fronds are tessellated UV islands. Simplify the surface instead
  // of removing an entire frond to meet the card budget.
  const pending = [...cards.values()];
  if (pending.some(card => card.indices.length > 18)) return;
  const span = source.boundingBox!.getSize(new THREE.Vector3());
  const scale = new THREE.Vector3(1 / (span.x || 1), 1 / (span.y || 1), 1 / (span.z || 1));
  for (const card of pending) {
    card.bounds.getCenter(card.centre).multiply(scale);
    card.size = card.bounds.getSize(point).multiply(scale).lengthSq();
  }
  const kept: number[] = [], coverage = new THREE.Box3(), expanded = new THREE.Box3();
  while (kept.length < maximum) {
    let choice = -1, best = -1;
    for (let i = 0; i < pending.length; i++) {
      const card = pending[i]!;
      if (kept.length + card.indices.length > maximum) continue;
      const extendsSilhouette = expanded.copy(coverage).union(card.bounds).getSize(point).multiply(scale).lengthSq();
      const score = extendsSilhouette + (kept.length ? card.distance : card.size);
      if (score > best) { best = score; choice = i; }
    }
    if (choice < 0) break;
    const [card] = pending.splice(choice, 1);
    kept.push(...card!.indices);
    coverage.union(card!.bounds);
    for (const other of pending) other.distance = Math.min(other.distance, other.centre.distanceToSquared(card!.centre));
  }
  return kept;
}

/** Thin opaque twigs, bark and the curved leaf strips without changing the
 * authored texture coordinates, normals or baked pigment at surviving corners. */
function clusterForestPrimitive(source: THREE.BufferGeometry, index: THREE.BufferAttribute, maximum: number) {
  const position = source.getAttribute('position'), { min, max } = source.boundingBox!;
  const span = new THREE.Vector3().subVectors(max, min), extent = Math.max(span.x, span.y, span.z);
  if (!extent) return;
  const cells = new Uint32Array(position.count);
  let best: { indices: number[]; positions: Float32Array } | undefined;
  const tried = new Set<number>();
  function sample(bins: number): number {
    tried.add(bins);
    const sx = Math.max(1, Math.round(bins * span.x / extent)), sy = Math.max(1, Math.round(bins * span.y / extent));
    const sz = Math.max(1, Math.round(bins * span.z / extent)), row = sx + 1, plane = row * (sy + 1);
    const dx = span.x / sx, dy = span.y / sy, dz = span.z / sz;
    for (let i = 0; i < cells.length; i++) {
      const x = dx ? Math.round((position.getX(i) - min.x) / dx) : 0;
      const y = dy ? Math.round((position.getY(i) - min.y) / dy) : 0;
      const z = dz ? Math.round((position.getZ(i) - min.z) / dz) : 0;
      cells[i] = x + y * row + z * plane;
    }
    const indices: number[] = [];
    const faces = new Set<string>();
    for (let i = 0; i < index.count; i += 3) {
      const a = index.getX(i), b = index.getX(i + 1), c = index.getX(i + 2);
      const u = cells[a]!, v = cells[b]!, w = cells[c]!;
      if (u === v || v === w || u === w) continue;
      // Separate bark and branch faces can snap onto the same triangle, with
      // different UVs or normals. Keep one face in its original winding.
      const first = Math.min(u, v, w), last = Math.max(u, v, w);
      const face = first + '/' + (u + v + w - first - last) + '/' + last;
      if (faces.has(face)) continue;
      faces.add(face);
      indices.push(a, b, c);
      if (indices.length > maximum) return indices.length;
    }
    if (!indices.length || best && indices.length <= best.indices.length) return indices.length;
    const positions = new Float32Array(cells.length * 3);
    for (let i = 0; i < cells.length; i++) {
      const cell = cells[i]!;
      positions[3 * i] = min.x + cell % row * dx;
      positions[3 * i + 1] = min.y + Math.floor(cell % plane / row) * dy;
      positions[3 * i + 2] = min.z + Math.floor(cell / plane) * dz;
    }
    best = { indices, positions };
    return indices.length;
  }
  // Tall bamboo culms need more vertical cells before their thin strips survive.
  const maxBins = span.y >= 2.5 && span.y > 2 * Math.max(span.x, span.z) ? 64 : 32;
  let coarse = 2, fine = maxBins;
  while (coarse <= fine) {
    const bins = (coarse + fine) >>> 1;
    if (sample(bins) > maximum) fine = bins - 1;
    else coarse = bins + 1;
  }
  // Adjacent grids can differ substantially when several thin stems fall on a cell edge.
  if (!best || best.indices.length < maximum * .9) {
    for (let bins = Math.max(2, fine - 3); bins <= Math.min(maxBins, coarse + 3); bins++) {
      if (!tried.has(bins)) sample(bins);
    }
  }
  return best;
}

/** Shared beauty geometry for stationary forest batches. Source meshes retain their harvest rig. */
export function forestPrimitiveLod(source: THREE.BufferGeometry, cutout: boolean): THREE.BufferGeometry {
  const { index } = source;
  if (!index || index.count < 96 || source.drawRange.start !== 0 || source.drawRange.count !== Infinity) return source;
  if (!source.boundingBox) source.computeBoundingBox();
  // Small leaf clusters need whole sheets at the tips.
  const fraction = cutout && index.count <= 120 ? .40 : .30;
  const maximum = Math.floor(index.count / 3 * fraction) * 3;
  const cards = cutout ? sampleLeafCards(source, index, maximum) : undefined;
  const cluster = cards?.length ? undefined : clusterForestPrimitive(source, index, maximum);
  const indices = cards?.length ? cards : cluster?.indices;
  if (!indices?.length) return source;
  const geometry = new THREE.BufferGeometry();
  geometry.attributes = { ...source.attributes };
  if (cluster) geometry.setAttribute('position', new THREE.BufferAttribute(cluster.positions, 3));
  geometry.setIndex(indices);
  geometry.boundingBox = source.boundingBox!.clone();
  geometry.boundingSphere = geometry.boundingBox.getBoundingSphere(new THREE.Sphere());
  return geometry;
}

import * as THREE from 'three';
import { isModelSkin } from '../assets/model-nodes.js';
import { yieldStreamSlice } from '../assets/model-prototype.js';

type Attribute = THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
const prepared = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
const pending = new WeakMap<THREE.BufferGeometry, Promise<THREE.BufferGeometry>>();
let preparationTail = Promise.resolve();

/** Compact original corners without interpolating across atlas, hard-normal, colour or weight seams. */
function* copyCorners(src: Attribute, corners: number[]): Generator<void, THREE.BufferAttribute> {
  const stride = 'data' in src ? src.data.stride : src.itemSize;
  const offset = 'offset' in src ? src.offset : 0;
  const array = new (src.array.constructor as THREE.TypedArrayConstructor)(corners.length * src.itemSize);
  for (let i = 0; i < corners.length; i++) {
    if (i && i % 256 === 0) yield;
    const base = corners[i]! * stride + offset;
    for (let c = 0; c < src.itemSize; c++) array[i * src.itemSize + c] = src.array[base + c]!;
  }
  // The loader stores byte joint IDs as half floats to match the shader's vec4 input.
  // A plain Uint16 attribute would sample bone 15360 for encoded joint 1.
  const out = 'isFloat16BufferAttribute' in src
    ? new (src.constructor as typeof THREE.Float16BufferAttribute)(array, src.itemSize, src.normalized)
    : new THREE.BufferAttribute(array, src.itemSize, src.normalized);
  if ('gpuType' in src) out.gpuType = src.gpuType;
  return out;
}

interface Reduction {
  corners: number[];
  indices: number[];
  positions: Float32Array;
}

interface Topology {
  index: THREE.BufferAttribute;
  joints: Attribute;
  reduction: Reduction | null;
}
const topologyCache = new WeakMap<Attribute, Topology[]>();

function canReduce(source: THREE.BufferGeometry): boolean {
  return !!source.attributes.position && !!source.attributes.skinIndex && !!source.index &&
    source.index.count >= 900 && !source.groups.length &&
    source.drawRange.start === 0 && source.drawRange.count === Infinity;
}

/** Fit a small voxel grid per connected piece, so long narrow spear shafts, feathers
 * and shield edges keep a cross-section. Only the far animated draw uses this geometry. */
function* reduce(source: THREE.BufferGeometry): Generator<void, Reduction | null> {
  const pos = source.attributes.position!, joints = source.attributes.skinIndex!, idx = source.index!;
  if (!source.boundingBox) source.computeBoundingBox();
  const { min, max } = source.boundingBox!;
  const sx = max.x - min.x, sy = max.y - min.y, sz = max.z - min.z;
  const extent = Math.max(sx, sy, sz);
  if (!extent) return null;

  const n = pos.count, parent = new Int32Array(n), point = new Uint32Array(n);
  const unique = new Map<number, number>();
  const kx = 16383 / (sx || 1), ky = 16383 / (sy || 1), kz = 16383 / (sz || 1);
  // Weld only for connectivity. Render corners still retain separate authored UVs/normals.
  for (let i = 0; i < n; i++) {
    if (i && i % 256 === 0) yield;
    const x = Math.round((pos.getX(i) - min.x) * kx), y = Math.round((pos.getY(i) - min.y) * ky);
    const z = Math.round((pos.getZ(i) - min.z) * kz), key = (x * 16384 + y) * 16384 + z;
    let vertex = unique.get(key);
    if (vertex === undefined) { unique.set(key, vertex = i); parent[i] = i; }
    point[i] = vertex;
  }
  function root(i: number): number {
    while (parent[i] !== i) { parent[i] = parent[parent[i]!]!; i = parent[i]!; }
    return i;
  }
  for (let i = 0; i < idx.count; i += 3) {
    if (i && i % 768 === 0) yield;
    const a = root(point[idx.getX(i)]!);
    parent[root(point[idx.getX(i + 1)]!)] = a;
    parent[root(point[idx.getX(i + 2)]!)] = a;
  }
  interface Island { x: number; y: number; z: number; mx: number; my: number; mz: number; id: number }
  const islands = new Map<number, Island>();
  for (let i = 0; i < n; i++) {
    if (i && i % 256 === 0) yield;
    const id = point[i] = root(point[i]!);
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    let box = islands.get(id);
    if (!box) islands.set(id, box = { x, y, z, mx: x, my: y, mz: z, id: islands.size });
    box.x = Math.min(box.x, x); box.y = Math.min(box.y, y); box.z = Math.min(box.z, z);
    box.mx = Math.max(box.mx, x); box.my = Math.max(box.my, y); box.mz = Math.max(box.mz, z);
  }
  // At strategic framing an actor spans a few dozen pixels. Protect the narrow dimension
  // of each separate part and preserve extrema at the outermost grid planes.
  const density = 18 / extent;
  const rate = (span: number, minimum: number) => span ? Math.max(minimum, Math.round(span * density)) / span : 0;
  let islandCount = 0;
  for (const b of islands.values()) {
    if (++islandCount % 256 === 0) yield;
    const dx = b.mx - b.x, dy = b.my - b.y, dz = b.mz - b.z;
    const minimum = Math.max(dx, dy, dz) * density < 1.5 ? 1 : 2;
    b.mx = rate(dx, minimum); b.my = rate(dy, minimum); b.mz = rate(dz, minimum);
  }
  const cells = new Map<number, number>(), cell = new Uint32Array(n);
  const anchor: number[] = [], best: number[] = [];
  for (let i = 0; i < n; i++) {
    if (i && i % 256 === 0) yield;
    const box = islands.get(point[i]!)!, bone = joints.getX(i);
    const x = (pos.getX(i) - box.x) * box.mx, y = (pos.getY(i) - box.y) * box.my, z = (pos.getZ(i) - box.z) * box.mz;
    const gx = Math.round(x), gy = Math.round(y), gz = Math.round(z);
    const key = (((box.id * 65536 + bone) * 32 + gx) * 32 + gy) * 32 + gz;
    const d = (x-gx)*(x-gx) + (y-gy)*(y-gy) + (z-gz)*(z-gz);
    let id = cells.get(key);
    if (id === undefined) { id = anchor.length; cells.set(key, id); anchor.push(i); best.push(d); }
    else if (d < best[id]!) { anchor[id] = i; best[id] = d; }
    cell[i] = id;
  }
  const corners: number[] = [], indices: number[] = [], remap = new Int32Array(n).fill(-1);
  function corner(i: number): number {
    if (remap[i] === -1) { remap[i] = corners.length; corners.push(i); }
    return remap[i]!;
  }
  for (let i = 0; i < idx.count; i += 3) {
    if (i && i % 768 === 0) yield;
    const a = idx.getX(i), b = idx.getX(i + 1), c = idx.getX(i + 2);
    if (cell[a] !== cell[b] && cell[b] !== cell[c] && cell[c] !== cell[a]) {
      indices.push(corner(a), corner(b), corner(c));
    }
  }
  if (indices.length < 3 || indices.length > idx.count * .86) return null;
  const coords = new Float32Array(corners.length * 3);
  for (let i = 0; i < corners.length; i++) {
    if (i && i % 256 === 0) yield;
    const v = anchor[cell[corners[i]!]!]!;
    coords[3*i] = pos.getX(v); coords[3*i+1] = pos.getY(v); coords[3*i+2] = pos.getZ(v);
  }
  return { corners, indices, positions: coords };
}

function* buildGeometry(source: THREE.BufferGeometry): Generator<void, THREE.BufferGeometry> {
  if (!canReduce(source)) return source;
  const position = source.attributes.position!, joints = source.attributes.skinIndex!, index = source.index!;
  let layouts = topologyCache.get(position);
  if (!layouts) topologyCache.set(position, layouts = []);
  const cached = layouts.find(layout => layout.index === index && layout.joints === joints);
  const reduction = cached ? cached.reduction : yield* reduce(source);
  // Runtime coat/weapon variants can share topology while keeping their own render attributes.
  if (!cached) layouts.push({ index, joints, reduction });
  if (!reduction) return source;
  const result = new THREE.BufferGeometry();
  result.setAttribute('position', new THREE.BufferAttribute(reduction.positions.slice(), 3));
  for (const [name, attribute] of Object.entries(source.attributes)) {
    if (name !== 'position') result.setAttribute(name, yield* copyCorners(attribute, reduction.corners));
  }
  result.setIndex(reduction.indices);
  result.boundingBox = source.boundingBox?.clone() ?? null;
  result.boundingSphere = source.boundingSphere?.clone() ?? null;
  return result;
}

export function crowdSkinGeometry(source: THREE.BufferGeometry): THREE.BufferGeometry {
  const work = buildGeometry(source);
  let step = work.next();
  while (!step.done) step = work.next();
  return step.value;
}

export function getPreparedCrowdSkinGeometry(source: THREE.BufferGeometry): THREE.BufferGeometry | undefined {
  return prepared.get(source);
}

/** The same source shared by all model clones is prepared once, outside the render loop. */
export function prepareCrowdSkinGeometry(source: THREE.BufferGeometry): Promise<THREE.BufferGeometry> {
  const ready = prepared.get(source);
  if (ready) return Promise.resolve(ready);
  const requested = pending.get(source);
  if (requested) return requested;
  if (!canReduce(source)) {
    prepared.set(source, source);
    return Promise.resolve(source);
  }
  let released = false;
  const release = () => {
    released = true;
    const lod = prepared.get(source);
    if (lod && lod !== source) {
      prepared.delete(lod);
      lod.dispose();
    }
    prepared.delete(source);
    pending.delete(source);
    source.removeEventListener('dispose', release);
  };
  source.addEventListener('dispose', release);
  const task = preparationTail.then(async () => {
    const work = buildGeometry(source);
    while (!released) {
      await yieldStreamSlice();
      if (released) break;
      const deadline = performance.now() + 1.4;
      do {
        const step = work.next();
        if (step.done) {
          prepared.set(source, step.value);
          prepared.set(step.value, step.value);
          if (step.value === source) source.removeEventListener('dispose', release);
          return step.value;
        }
      } while (performance.now() < deadline);
    }
    return source;
  });
  const result = task.finally(() => { if (pending.get(source) === result) pending.delete(source); });
  pending.set(source, result);
  preparationTail = result.then(() => {}, () => {});
  return result;
}

export async function prepareCrowdSkinModels(root: THREE.Object3D): Promise<void> {
  const sources = new Set<THREE.BufferGeometry>();
  root.traverse(mesh => { if (isModelSkin(mesh)) sources.add(mesh.geometry); });
  await Promise.all([...sources].map(prepareCrowdSkinGeometry));
}

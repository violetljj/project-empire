import { closeSync, fstatSync, openSync, readFileSync, readSync } from 'node:fs';
import { ASSET_TRI_BUDGETS, TEAM_COLOR_MATERIAL_NAME, type ModelAssetEntry } from '@empire/contracts';
import { mapPropSpecs } from './map-landmark-props.js';

type Accessor = { count: number; min?: number[]; max?: number[] };
type Primitive = { attributes: Record<string, number> & { POSITION: number }; indices?: number; mode?: number; material?: number };
interface Glb {
  asset: { version: string };
  buffers: { byteLength: number; uri?: string }[];
  bufferViews: { buffer: number; byteOffset?: number; byteLength: number }[];
  accessors: Accessor[];
  meshes: { primitives: Primitive[] }[];
  nodes: { mesh?: number; children?: number[] }[];
  scenes: { nodes?: number[] }[];
  scene?: number;
  materials?: { name?: string }[];
  animations?: { name?: string }[];
}

function invalid(file: string, reason: string): never {
  throw new Error(`${file}: ${reason}`);
}

const MAX_JSON_BYTES = 64 * 1024 * 1024;

function readGlb(file: string): Glb {
  const fd = openSync(file, 'r');
  let gltf: Glb;
  let binLength: number;
  try {
    const size = fstatSync(fd).size;
    function readRange(offset: number, length: number): Buffer {
      const bytes = Buffer.allocUnsafe(length);
      for (let done = 0; done < length;) {
        const count = readSync(fd, bytes, done, length - done, offset + done);
        if (count === 0) invalid(file, 'truncated GLB');
        done += count;
      }
      return bytes;
    }
    if (size < 28) invalid(file, 'invalid GLB 2 header or declared file length');
    const header = readRange(0, 20);
    if (header.readUInt32LE(0) !== 0x46546c67 ||
        header.readUInt32LE(4) !== 2 || header.readUInt32LE(8) !== size) {
      invalid(file, 'invalid GLB 2 header or declared file length');
    }
    const jsonLength = header.readUInt32LE(12);
    const jsonEnd = 20 + jsonLength;
    if (!jsonLength || jsonLength % 4 || jsonLength > MAX_JSON_BYTES ||
        jsonEnd + 8 > size || header.readUInt32LE(16) !== 0x4e4f534a) {
      invalid(file, 'invalid JSON chunk');
    }
    // Validate the embedded BIN header and its extent without loading any of its payload.
    const binHeader = readRange(jsonEnd, 8);
    binLength = binHeader.readUInt32LE(0);
    if (binHeader.readUInt32LE(4) !== 0x004e4942 || binLength % 4 || jsonEnd + 8 + binLength !== size) {
      invalid(file, 'invalid or truncated embedded BIN chunk');
    }
    gltf = JSON.parse(readRange(20, jsonLength).toString('utf8')) as Glb;
  } finally {
    closeSync(fd);
  }
  const buffer = gltf.buffers?.[0];
  if (gltf.asset?.version !== '2.0' || gltf.buffers?.length !== 1 || !buffer || buffer.uri !== undefined ||
      !Number.isSafeInteger(buffer.byteLength) || buffer.byteLength <= 0 ||
      binLength < buffer.byteLength || binLength - buffer.byteLength > 3) {
    invalid(file, 'embedded buffer length or glTF version is invalid');
  }
  for (const view of gltf.bufferViews) {
    const start = view.byteOffset ?? 0;
    if (view.buffer !== 0 || !Number.isSafeInteger(start) || start < 0 ||
        !Number.isSafeInteger(view.byteLength) || view.byteLength <= 0 || start + view.byteLength > buffer.byteLength) {
      invalid(file, 'buffer view lies outside embedded data');
    }
  }
  return gltf;
}

export function modelBudget(entry: ModelAssetEntry) {
  if (entry.url.startsWith('/assets/models/v2/')) {
    const limit = entry.category === 'building_landmark' ? 25_000
      : entry.category === 'building_standard' ? (entry.logicalKey === 'house' ? 8_000 : 14_000)
      : entry.category === 'resource' ? 4_500 : 6_000;
    return { targetMax: limit, hardLimit: limit };
  }
  const budget = ASSET_TRI_BUDGETS[entry.category];
  const spec = mapPropSpecs.get(entry.id);
  return spec ? { targetMax: Math.min(budget.targetMax, spec.hardLimit), hardLimit: spec.hardLimit } : budget;
}

export function checkModelOutput(file: string, entry: ModelAssetEntry): void {
  const gltf = readGlb(file);
  const roots = gltf.scenes?.[gltf.scene ?? 0]?.nodes;
  if (!roots?.length) invalid(file, 'missing active scene roots');
  const pending = [...roots];
  const visited = new Set<number>();
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  let triangles = 0;
  let teamColor = false;
  const verticalSlice = entry.url.startsWith('/assets/models/v2/');
  const v2Building = verticalSlice && entry.category.startsWith('building_');

  // A mesh referenced by two distinct nodes will draw twice. Armature joints and
  // orphan datablocks do not contribute to the active scene's triangle budget.
  while (pending.length) {
    const index = pending.pop()!;
    const node = gltf.nodes?.[index];
    if (!node || visited.has(index)) invalid(file, 'invalid node hierarchy in active scene');
    visited.add(index);
    pending.push(...(node.children ?? []));
    if (node.mesh === undefined) continue;
    const primitives = gltf.meshes?.[node.mesh]?.primitives;
    if (!primitives?.length) invalid(file, 'missing mesh primitives');
    for (const prim of primitives) {
      if (verticalSlice) {
        const uv = Object.keys(prim.attributes).filter(key => key.startsWith('TEXCOORD_')).sort();
        if (uv[0] !== 'TEXCOORD_0' || uv.length > 2 || (uv.length === 2 && uv[1] !== 'TEXCOORD_1')) {
          invalid(file, `v2 primitive has unsupported UV sets ${uv.join(', ')}`);
        }
        if (entry.expectedAnimations.length && 'COLOR_0' in prim.attributes) {
          invalid(file, 'v2 animated models use textured wear instead of vertex color');
        }
      }
      const pos = gltf.accessors[prim.attributes.POSITION];
      if (pos?.min?.length !== 3 || pos.max?.length !== 3) invalid(file, 'missing POSITION bounds');
      for (let axis = 0; axis < 3; axis++) {
        const lo = pos.min[axis]!, hi = pos.max[axis]!;
        if (!Number.isFinite(lo) || !Number.isFinite(hi) || lo > hi) invalid(file, 'invalid POSITION bounds');
        min[axis] = Math.min(min[axis]!, lo);
        max[axis] = Math.max(max[axis]!, hi);
      }
      if ((prim.mode ?? 4) === 4) {
        const count = (prim.indices === undefined ? pos : gltf.accessors[prim.indices])?.count;
        if (!count || !Number.isSafeInteger(count) || count < 0 || count % 3) invalid(file, 'invalid triangle count');
        triangles += count / 3;
      }
      if (prim.material !== undefined && gltf.materials?.[prim.material]?.name === TEAM_COLOR_MATERIAL_NAME) teamColor = true;
    }
  }
  const limit = modelBudget(entry).hardLimit;
  if (!triangles) invalid(file, 'empty triangle geometry');
  if (triangles > limit) {
    if (!verticalSlice) invalid(file, `triangle count ${triangles} outside 1–${limit}`);
    console.warn(`[art-review] ${entry.id}: ${triangles} triangles vs ${limit} reference`);
  }
  // Match the repository validator's POSITION-accessor envelope and tolerances.
  // These are the exported bind-space coordinates for the animated miniatures.
  if (min[1]! < -.15 || min[1]! > .12) invalid(file, `ungrounded minimum Y ${min[1]}`);
  if (max[0]! - min[0]! > entry.footprintTiles[0] + .35 ||
      max[2]! - min[2]! > entry.footprintTiles[1] + .35) invalid(file, 'exceeds footprint envelope');
  if (v2Building && (Math.abs(max[0]! - min[0]! - entry.footprintTiles[0]) > .001 ||
      Math.abs(max[2]! - min[2]! - entry.footprintTiles[1]) > .001)) {
    invalid(file, 'v2 building footprint differs from its exact tile bounds');
  }
  if (v2Building && (!entry.expectsTeamColor || Math.abs(max[0]! + min[0]!) > .001 || Math.abs(max[2]! + min[2]!) > .001)) {
    invalid(file, 'v2 building requires a centered ground pivot and team material');
  }
  if (entry.expectsTeamColor && !teamColor) invalid(file, `missing assigned ${TEAM_COLOR_MATERIAL_NAME}`);
  const clips = new Set(gltf.animations?.map(clip => clip.name));
  for (const clip of entry.expectedAnimations) {
    if (!clips.has(clip)) invalid(file, `missing required animation ${clip}`);
  }
}

export function checkPng(file: string, minSize?: number): void {
  const data = readFileSync(file);
  if (data.length < 45 || data.toString('hex', 0, 8) !== '89504e470d0a1a0a' ||
      data.readUInt32BE(8) !== 13 || data.toString('ascii', 12, 16) !== 'IHDR') invalid(file, 'invalid PNG header');
  const w = data.readUInt32BE(16), h = data.readUInt32BE(20);
  if (!w || !h || (minSize !== undefined && (w !== h || w < minSize))) invalid(file, `unexpected PNG size ${w}×${h}`);
  let hasPixels = false;
  for (let offset = 33; offset + 12 <= data.length;) {
    const length = data.readUInt32BE(offset);
    const type = data.toString('ascii', offset + 4, offset + 8);
    offset += 12 + length;
    if (offset > data.length) break;
    if (type === 'IDAT' && length > 0) hasPixels = true;
    if (type === 'IEND') {
      if (length === 0 && offset === data.length && hasPixels && data.readUInt32BE(offset - 4) === 0xae426082) return;
      break;
    }
  }
  invalid(file, 'missing pixel data or incomplete PNG end chunk');
}

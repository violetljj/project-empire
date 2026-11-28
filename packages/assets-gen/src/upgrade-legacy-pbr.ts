import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs, promisify } from 'node:util';
import { AssetManifestSchema, type ModelAssetEntry } from '@empire/contracts';
import { assetsDir, detectBlenderBinary, packageDir } from './blender-runtime.js';
import { checkModelOutput, modelBudget } from './check-output.js';
import { publish, withAssetLock } from './publish-assets.js';

const run = promisify(execFile);
const script = path.join(packageDir, 'blender', 'upgrade_legacy_pbr_webp.py');
const { values } = parseArgs({ options: {
  only: { type: 'string' }, 'exclude-ids': { type: 'string' }, 'skip-folders': { type: 'string' },
  jobs: { type: 'string', default: '1' }, 'dry-run': { type: 'boolean' },
} });
const ids = (csv = '') => new Set(csv.split(',').map(value => value.trim()).filter(Boolean));
const only = ids(values.only), exclude = ids(values['exclude-ids']), skip = ids(values['skip-folders']);
const jobs = Number(values.jobs);
assert(Number.isSafeInteger(jobs) && jobs > 0, '--jobs must be a positive integer');
if (values.only !== undefined) assert(only.size, '--only needs at least one ID');

// Protect each concurrent remaster even before its first WebP has been published.
const reservations = new Map<string, string>();
for (const [ticket, list] of Object.entries({
  'TASK-173': 'house_west_europe_imperial barracks_west_europe_imperial archery_range_west_europe_castle archery_range_west_europe_imperial stable_west_europe_castle stable_west_europe_imperial blacksmith_west_europe_imperial market_west_europe_imperial mill_castle watch_tower_imperial',
  'TASK-174': 'house_west_europe_dark lumber_camp_dark mining_camp_dark mill_dark farm barracks_west_europe_dark archery_range_west_europe_feudal stable_west_europe_feudal blacksmith_west_europe_feudal siege_workshop_west_europe_castle market_west_europe_feudal monastery_west_europe_castle university_west_europe_castle',
  'TASK-175': 'king trade_cart monk jaguar_warrior petard eagle_scout fishing_boat transport_ship war_galley fire_ship demolition_raft cannon_galleon viking_longboat treasure_junk mamluk_dhow dromon_fire_ship',
  'TASK-177': 'shore_fish deep_fish',
})) for (const id of list.split(' ')) reservations.set(id, ticket);

type Accessor = { bufferView: number; count: number };
type Primitive = { attributes: Record<string, number>; indices?: number; targets?: Record<string, number>[]; mode?: number };
interface Document {
  asset: { extras?: { legacyPbrUpgrade?: number } };
  images?: { mimeType?: string; bufferView: number }[];
  bufferViews: { byteOffset?: number; byteLength: number; byteStride?: number }[];
  accessors: Accessor[];
  meshes: { primitives: Primitive[] }[];
  scenes: unknown[];
  scene?: number;
  nodes: { mesh?: number }[];
  skins?: { inverseBindMatrices?: number }[];
  animations?: { samplers: { input: number; output: number }[] }[];
  materials?: { name?: string }[];
}
function decode(bytes: Buffer) {
  assert(bytes.toString('ascii', 0, 4) === 'glTF' && bytes.readUInt32LE(8) === bytes.length, 'invalid GLB');
  const end = 20 + bytes.readUInt32LE(12);
  const doc: Document = JSON.parse(bytes.toString('utf8', 20, end));
  const payload = (index: number) => {
    const view = doc.bufferViews[index]!;
    const start = end + 8 + (view.byteOffset ?? 0);
    return bytes.subarray(start, start + view.byteLength);
  };
  return { doc, payload };
}
type Asset = { entry: ModelAssetEntry; file: string; folder: string };
function inventory() {
  const manifest = AssetManifestSchema.parse(JSON.parse(fs.readFileSync(path.join(assetsDir, 'manifest.json'), 'utf8')));
  const candidates: Asset[] = [], counts = { models: manifest.models.length, webp: 0, png: 0, noImage: 0, bytes: 0 };
  const held: Record<string, number> = {};
  const remodel: { id: string; triangles: number; target: number }[] = [];
  for (const entry of manifest.models) {
    const match = /^\/assets\/models\/(?:(\w+)\/)?([\w-]+)\.glb$/.exec(entry.url);
    assert(match && match[2] === entry.id, `Unexpected manifest path: ${entry.url}`);
    const folder = match[1] ?? 'units', file = path.join(assetsDir, entry.url.slice('/assets/'.length));
    const bytes = fs.readFileSync(file), { doc } = decode(bytes);
    const types = new Set(doc.images?.map(img => img.mimeType));
    const png = types.has('image/png'), webp = types.has('image/webp');
    counts.bytes += bytes.length;
    counts.png += Number(png); counts.webp += Number(webp); counts.noImage += Number(!types.size);
    const owner = reservations.get(entry.id);
    if (owner && png && !webp) held[owner] = (held[owner] ?? 0) + 1;
    if (owner || exclude.has(entry.id) || skip.has(folder)) continue;
    if (folder === 'buildings' && ((png && !webp) || doc.asset.extras?.legacyPbrUpgrade === 1)) {
      const triangles = doc.nodes.reduce((sum, node) => sum + (node.mesh === undefined ? 0 :
        doc.meshes[node.mesh]!.primitives.reduce((t, p) => t + ((p.mode ?? 4) === 4 ?
          doc.accessors[p.indices ?? p.attributes.POSITION!]!.count / 3 : 0), 0)), 0);
      const target = modelBudget(entry).targetMax;
      if (triangles < target) remodel.push({ id: entry.id, triangles, target });
    }
    if (png && !webp && (!only.size || only.has(entry.id))) candidates.push({ entry, file, folder });
  }
  for (const id of only) assert(manifest.models.some(item => item.id === id), `Unknown --only ID: ${id}`);
  return { candidates, counts, held, remodel };
}

// The material pass may add UVs or bake vertex colors. Original geometry,
// bind matrices and keyframe tracks must survive byte-for-byte.
function verify(source: Buffer, output: Buffer) {
  const a = decode(source), b = decode(output);
  assert(output.length < source.length, `size grew or stayed equal: ${source.length} -> ${output.length}`);
  assert(b.doc.images?.length, 'output is missing WebP images');
  for (const img of b.doc.images) {
    const data = b.payload(img.bufferView);
    assert(img.mimeType === 'image/webp' && data.toString('ascii', 0, 4) === 'RIFF' &&
      data.toString('ascii', 8, 12) === 'WEBP', 'expected embedded WebP');
  }
  for (const key of ['nodes', 'scenes', 'scene', 'skins', 'animations'] as const) assert.deepEqual(b.doc[key], a.doc[key], key);
  assert.deepEqual(b.doc.materials?.map(m => m.name), a.doc.materials?.map(m => m.name), 'material names/slots');
  // New UV/cavity attributes are allowed; even the painter's original UV and pigment stay intact.
  const comparable = b.doc.meshes.map((mesh, mi) => ({ ...mesh, primitives: mesh.primitives.map((p, pi) => {
    const original = a.doc.meshes[mi]?.primitives[pi]?.attributes ?? {};
    const attributes = Object.fromEntries(Object.entries(p.attributes).filter(([name]) =>
      Object.hasOwn(original, name) || !/^(COLOR|TEXCOORD)_\d+$/.test(name)));
    return { ...p, attributes };
  }) }));
  assert.deepEqual(comparable, a.doc.meshes, 'mesh topology/material assignments');
  for (let i = 0; i < a.doc.accessors.length; i++) {
    const { bufferView: av, ...left } = a.doc.accessors[i]!, { bufferView: bv, ...right } = b.doc.accessors[i]!;
    assert.deepEqual(right, left, `accessor ${i}`);
    assert(a.doc.bufferViews[av]!.byteStride === b.doc.bufferViews[bv]!.byteStride &&
      a.payload(av).equals(b.payload(bv)), `changed geometry or animation samples in accessor ${i}`);
  }
}

async function upgrade(assets: Asset[]) {
  const bin = detectBlenderBinary();
  const stage = fs.mkdtempSync(path.join(assetsDir, '.legacy-pbr-'));
  let cursor = 0, upgraded = 0, changed = 0, bytesBefore = 0, bytesAfter = 0, failure: unknown;
  async function worker() {
    while (cursor < assets.length && !failure) {
      const offset = cursor;
      cursor += 4;
      const batch = [];
      for (const asset of assets.slice(offset, cursor)) {
        const id = asset.entry.id, input = path.join(stage, 'inputs', id + '.glb'), output = path.join(stage, id + '.glb');
        const bytes = fs.readFileSync(asset.file);
        const images = decode(bytes).doc.images ?? [];
        if (!images.some(i => i.mimeType === 'image/png') || images.some(i => i.mimeType === 'image/webp')) { changed++; continue; }
        fs.writeFileSync(input, bytes);
        batch.push({ asset, job: { input, output, id, category: asset.folder } });
      }
      if (!batch.length) continue;
      const spec = path.join(stage, `batch-${offset}.json`);
      fs.writeFileSync(spec, JSON.stringify(batch.map(item => item.job)));
      console.log('[upgrade] baking', batch.map(item => item.job.id).join(','));
      const { stdout } = await run(bin, ['--background', '--factory-startup', '--threads', '1', '--python-exit-code', '1',
        '--python-expr', 'import sys; sys.dont_write_bytecode = True', '--python', script, '--', '--batch', spec],
      { windowsHide: true, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
      for (const line of stdout.split(/\r?\n/)) if (line.startsWith('[M18]')) console.log(line);
      for (const { asset, job } of batch) {
        const original = fs.readFileSync(job.input), output = fs.readFileSync(job.output);
        try {
          checkModelOutput(job.output, asset.entry);
          verify(original, output);
        } catch (err) { throw new Error(`${job.id}: ${String(err)}`, { cause: err }); }
        await withAssetLock(assetsDir, () => {
          if (!original.equals(fs.readFileSync(asset.file))) { changed++; return; }
          publish([{ staged: job.output, target: asset.file }]);
          upgraded++;
          bytesBefore += original.length;
          bytesAfter += output.length;
          console.log(`[upgrade] ${job.id} ${original.length} -> ${output.length} bytes`);
        });
        fs.rmSync(job.input);
        if (fs.existsSync(job.output + '.previous')) fs.rmSync(job.output + '.previous');
      }
    }
  }
  try {
    fs.mkdirSync(path.join(stage, 'inputs'));
    // Join every child before disposing of its private staged files.
    await Promise.all(Array.from({ length: Math.min(jobs, Math.ceil(assets.length / 4)) }, async () => {
      try { await worker(); } catch (err) { failure ??= err; }
    }));
    if (failure) throw failure;
    console.log('[upgrade] published', JSON.stringify({ upgraded, bytesBefore, bytesAfter, concurrentlyChanged: changed }));
  } finally {
    fs.rmSync(stage, { recursive: true });
  }
}

const before = inventory();
console.log('before', JSON.stringify(before.counts), 'reserved legacy PNG', JSON.stringify(before.held));
console.log('selected', before.candidates.length, before.candidates.map(asset => asset.entry.id).join(','));
if (!values['dry-run'] && before.candidates.length) await upgrade(before.candidates);
const after = values['dry-run'] || !before.candidates.length ? before : inventory();
console.log('after', JSON.stringify(after.counts));
console.log('under_budget_remodel_queue.json', JSON.stringify(after.remodel));

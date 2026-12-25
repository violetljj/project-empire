import { inspectVat } from '../../../../../qa/vat-bounds.mjs';
import { sheet } from './sheet.mjs';
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const [stage, id, atelier] = process.argv.slice(2);
const base = stage + '/issued/',
  root = base + 'desktop/',
  folder = root + 'vat/' + id;
const model = root + id + '.glb',
  ref = 'sources/form-guard/reference/' + id + '.json';
const sources = [
  'desktop/' + id + '.glb',
  ref,
  ...['vat.json', 'normals.png', 'positions.png'].map((n) => 'desktop/vat/' + id + '/' + n),
];
const files = {};
for (const s of sources)
  files[s] = createHash('sha256')
    .update(await readFile(base + s))
    .digest('hex');
assert.deepEqual(files, JSON.parse(await readFile(stage + '/Audit.json')), 'Re-run the motion audit');
const bytes = await readFile(model);
const doc = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)));
const triangles = doc.meshes.map((m) => doc.accessors[m.primitives[0].indices].count / 3);
assert.equal(triangles.length, 4);
const result = await inspectVat({ id, model, folder });
assert(!result.error, result.error);
const proof = JSON.parse(await readFile(base + ref));
assert.equal(proof.asset, id);
assert.equal(proof.source, files[sources[0]]);
assert.equal(proof.metadata, files[sources[2]]);
assert.equal(proof.normals, files[sources[3]]);
assert.equal(proof.samples.length, result.frames);
const meta = JSON.parse(await readFile(folder + '/vat.json'));
const record = { id, files, triangles, node: doc.nodes[0].name, clips: meta.clips, ...result };
await sheet(stage, doc, bytes, folder, meta, false, atelier);
await writeFile(stage + '/Result.json', JSON.stringify(record, null, 2));
console.log(result.pass, triangles);

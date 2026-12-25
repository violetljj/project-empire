// Compare equivalent one-sided and two-sided projections of the decoded VAT mesh.
// Use ISSUED_CULL=1 after the staging files are retired to reproduce the sheet from the five issue files.
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { sheet } from '../form-porphyry/sheet.mjs';

const [folder, ...tags] = process.argv.slice(2);
const roster = JSON.parse(await readFile(resolve(folder, 'Roster.json')));
for (const tag of tags) {
  const { key } = roster.find((entry) => entry.tag === tag);
  const stage = resolve('tmp/form-crescent/_scratch', tag);
  const root = process.env.ISSUED_CULL === '1'
    ? resolve('packages/assets-gen/blender/v2/authoring/desktop')
    : resolve(stage, 'issued/desktop');
  const vat = resolve(root, 'vat', key);
  const bytes = await readFile(resolve(root, key + '.glb'));
  const doc = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)));
  await sheet(stage, doc, bytes, vat, JSON.parse(await readFile(resolve(vat, 'vat.json'))), true, folder);
}

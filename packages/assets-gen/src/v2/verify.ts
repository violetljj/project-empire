import { readFileSync } from 'node:fs';
import path from 'node:path';
import { AssetManifestSchema } from '@empire/contracts';
import { assetsDir } from '../blender-runtime.js';
import { checkModelOutput } from '../check-output.js';

const root = path.join(assetsDir, 'models', 'v2');
const manifest = AssetManifestSchema.parse(JSON.parse(readFileSync(path.join(root, 'manifest.json'), 'utf8')));
const ids = new Set<string>();
for (const entry of manifest.models) {
  if (!/^v2_[\w]+$/u.test(entry.id) || ids.has(entry.id) ||
      entry.url !== `/assets/models/v2/${entry.id}.glb`) {
    throw new Error(`Invalid v2 model entry ${entry.id}`);
  }
  ids.add(entry.id);
  checkModelOutput(path.join(root, `${entry.id}.glb`), entry);
  console.log(`PASS ${entry.id}`);
}
if (ids.size === 0) throw new Error('No vertical-slice architecture in the v2 manifest');

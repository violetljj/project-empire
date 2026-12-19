import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { AssetManifestSchema } from '@empire/contracts';

// Only the modular in-game kit, never the diorama, camera or scene placements.
export const wardRoot = fileURLToPath(new URL('../blender/v2/authoring/ward/', import.meta.url));
const manifest = AssetManifestSchema.parse(JSON.parse(readFileSync(join(wardRoot, 'assets/manifest.json'), 'utf8')));
export const wardEntries = manifest.models;
export const wardModels = wardEntries.map(({ id, url }) => {
  const path = url.slice('/assets/'.length);
  if (path !== `models/${id}.glb` && path !== `models/props/${id}.glb`) throw new Error('Invalid ward model: ' + url);
  // Shared bridge props retain the existing desktop lookup path.
  return { id, path, file: path.startsWith('models/props/') ? path : 'patina/assets/' + path };
});

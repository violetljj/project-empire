import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { authoredDesktopModel, desktopAuthoring } from '../../../packages/assets-gen/src/desktop-models.js';
import { optionalRead, publish, sha } from './files.js';

export async function syncAuthoredVat(files: readonly string[], target: string, validate: boolean) {
  for (const file of files) {
    const model = authoredDesktopModel(file);
    if (!model) continue;
    const input = join(desktopAuthoring, 'vat', model.id);
    const output = join(target, 'vat', model.id);
    const [glb, positions, normals, metadata] = await Promise.all([
      readFile(model.source),
      readFile(join(input, 'positions.png')),
      readFile(join(input, 'normals.png')),
      readFile(join(input, 'vat.json')),
    ]);
    const bake = JSON.parse(metadata.toString('utf8')) as { assetId?: string; sourceSha256?: string };
    if (bake.assetId !== model.id || bake.sourceSha256 !== sha(glb)) {
      throw new Error(`${model.id}: VAT was baked from a different GLB`);
    }
    for (const [name, bytes] of [['positions.png', positions], ['normals.png', normals], ['vat.json', metadata]] as const) {
      const path = join(output, name);
      const existing = await optionalRead(path);
      if (existing?.equals(bytes)) continue;
      if (validate && existing) throw new Error(`${model.id}: stale desktop VAT ${name}`);
      await publish(path, bytes);
    }
  }
}

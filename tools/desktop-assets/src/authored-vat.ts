import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { authoredDesktopModel, desktopAuthoring } from '../../../packages/assets-gen/src/desktop-models.js';
import { optionalRead, publish, sha } from './files.js';
import { CheckoutPng } from './checkout-png.js';

export async function syncAuthoredVat(files: readonly string[], target: string, validate: boolean) {
  const checkout = new CheckoutPng(target);
  for (const file of files) {
    const model = authoredDesktopModel(file);
    if (!model) continue;
    const input = join(desktopAuthoring, 'vat', model.id);
    const output = join(target, 'vat', model.id);
    const [glb, positions, normals, metadata] = await Promise.all([
      readFile(model.source),
      checkout.read('vat/' + model.id + '/positions.png', join(input, 'positions.png')),
      checkout.read('vat/' + model.id + '/normals.png', join(input, 'normals.png')),
      readFile(join(input, 'vat.json')),
    ]);
    const bake = JSON.parse(metadata.toString('utf8')) as { assetId?: string; sourceSha256?: string };
    if (bake.assetId !== model.id || bake.sourceSha256 !== sha(glb)) {
      throw new Error(`${model.id}: VAT was baked from a different GLB`);
    }
    for (const [name, { png: bytes, virtual }] of [['positions.png', positions], ['normals.png', normals],
      ['vat.json', { png: metadata, virtual: false }]] as const) {
      if (virtual) continue;
      const path = join(output, name);
      const existing = await optionalRead(path);
      if (existing?.equals(bytes)) continue;
      if (validate && existing) throw new Error(`${model.id}: stale desktop VAT ${name}`);
      await publish(path, bytes);
    }
  }
  await checkout.commit(validate);
}

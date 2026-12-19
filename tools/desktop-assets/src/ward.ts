import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { wardModels, wardRoot } from '../../../packages/assets-gen/src/ward-models.js';
import { optionalRead, publish } from './files.js';
export { wardModels, wardRoot };

// These are already desktop GLBs. Re-encoding each one would inline the same
// four external atlases in every house, defeating texture sharing in Bevy.
export async function syncWard(files: Set<string>, target: string, validate: boolean) {
  let converted = 0, cached = 0, bytes = 0;
  const images = new Set<string>();
  async function sync(path: string, file: string) {
    const data = await readFile(join(wardRoot, 'assets', path));
    const out = join(target, file);
    const existing = await optionalRead(out);
    const current = existing?.equals(data);
    if (!current) {
      if (validate && existing) throw new Error('Stale desktop ward asset: ' + file);
      await publish(out, data);
    }
    bytes += data.length;
    return !!current;
  }
  for (const model of wardModels) {
    if (!files.has(model.file)) continue;
    if (model.file.startsWith('patina/')) {
      for (const name of ['botany', 'oak-and-stone', 'relief', 'weather']) images.add(`models/${name}.png`);
    }
    if (await sync(model.path, model.file)) cached++;
    else converted++;
  }
  for (const image of images) await sync(image, 'patina/assets/' + image);
  return { converted, cached, bytes, pixels: 0, checked: 0, failures: [] };
}

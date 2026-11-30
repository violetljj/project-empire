import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/dist/index.js';
import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export function compiledRegistry(packs = [BASE_CONTENT_PACK]) {
  const registry = new ContentRegistry(packs);
  return Object.fromEntries(Object.entries(registry).map(([key, value]) => [
    key, value instanceof Map ? [...value.values()] : value,
  ]));
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  if (!process.argv[2]) throw new Error('Usage: node tools/sim-parity/content.mjs <registry.json>');
  writeFileSync(process.argv[2], JSON.stringify(compiledRegistry()) + '\n');
}

import { build } from 'esbuild';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// Compile the current working tree once per batch. Both local workers and fleet hosts
// execute ordinary JS even when a concurrent sim edit has made workspace dist stale.
export async function bundleBatchEntry(contents: string): Promise<string> {
  const here = fileURLToPath(new URL('.', import.meta.url));
  const result = await build({
    stdin: { contents, resolveDir: here, loader: 'ts' },
    platform: 'node', target: 'node22', format: 'cjs', bundle: true, write: false,
    tsconfig: resolve(here, '../../tsconfig.quick.json'), minifyWhitespace: true,
  });
  return result.outputFiles[0]!.text;
}

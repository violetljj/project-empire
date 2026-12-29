// Reuse the desktop packaging resolution rule; only Node built-ins remain external.
import { isBuiltin } from 'node:module';
import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const root = fileURLToPath(new URL('../../', import.meta.url));
const target = process.argv[2];
if (!target) throw Error('Provide a new output .cjs file');
const { outputFiles, metafile } = await build({
  absWorkingDir: root, entryPoints: ['tools/mp-server/src/hosted.ts'],
  platform: 'node', target: 'node22', format: 'cjs', charset: 'utf8',
  bundle: true, minify: true, write: false, metafile: true,
  plugins: [{ name: 'source-contracts', setup(builder) {
    builder.onResolve({ filter: /^(?:@empire\/contracts|.*\/packages\/contracts\/dist\/index\.js)$/ },
      () => ({ path: join(root, 'packages/contracts/src/index.ts') }));
  } }],
});
if (outputFiles.length !== 1 || Object.values(metafile.outputs).some(
  item => item.imports.some(dep => !isBuiltin(dep.path)))) throw Error('Unexpected external dependency');
await writeFile(target, outputFiles[0].contents, { flag: 'wx' });

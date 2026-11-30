import { spawnSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import { selectAssets } from '../../../packages/assets-gen/src/asset-catalogue.js';
import { repo, syncDesktopAssets } from './pipeline.js';

const args = process.argv.slice(2);
const build = spawnSync(process.execPath, ['--import', 'tsx', 'packages/assets-gen/src/build-assets.ts', ...args],
  { cwd: repo, stdio: 'inherit', windowsHide: true });
if (build.error) throw build.error;
if (build.status !== 0) process.exitCode = build.status ?? 1;
else {
  const { values } = parseArgs({
    args: args[0] === '--' ? args.slice(1) : args,
    options: { only: { type: 'string', multiple: true }, 'skip-previews': { type: 'boolean' },
      list: { type: 'boolean' }, jobs: { type: 'string' } },
  });
  if (!values.list) {
    const terms = (values.only ?? []).flatMap(value => value.split(',').map(term => term.trim()));
    const files = selectAssets(terms).recipes.map(recipe => recipe.model.url.slice('/assets/'.length));
    const result = await syncDesktopAssets({ files });
    if (result.failures.length) process.exitCode = 1;
  }
}

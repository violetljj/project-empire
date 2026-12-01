import { execFileSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

// The data package imports @empire/contracts through its normal built entry.
// A fresh pnpm install has the workspace links, but may not have built contracts yet.
const root = new URL('../../', import.meta.url);
const source = new URL('packages/contracts/src/skeleton.ts', root);
const schema = new URL('packages/contracts/dist/skeleton.js', root);
if (existsSync(source) && (!existsSync(schema) || !existsSync(new URL('packages/contracts/dist/index.js', root))
    || statSync(schema).mtimeMs < statSync(source).mtimeMs)) {
  execFileSync(process.execPath, [fileURLToPath(new URL('node_modules/typescript/bin/tsc', root)),
    '-b', 'packages/contracts'], { cwd: root, stdio: ['ignore', 'inherit', 'inherit'], windowsHide: true });
}
export const { BASE_MAP_SKELETONS } = await import('../../packages/data/src/packs/base/map-skeletons.ts');
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  process.stdout.write(JSON.stringify(BASE_MAP_SKELETONS));
}

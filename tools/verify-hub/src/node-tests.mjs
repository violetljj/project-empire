import { spawnSync } from 'node:child_process';
import { existsSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const root = fileURLToPath(new URL('../../../', import.meta.url));
// This is a fixture program with arguments supplied by share-policy.tests.ps1,
// not a standalone node:test suite.
export const shareFixture = 'tools/desktop-assets/share.test.mjs';

export function matching(dir) {
  const absolute = resolve(root, dir);
  return existsSync(absolute) ? readdirSync(absolute)
    .filter(name => name.endsWith('.test.mjs') && dir + '/' + name !== shareFixture)
    .map(name => './' + dir + '/' + name) : [];
}

export function allSuites() {
  const dirs = readdirSync(resolve(root, 'tools'), { withFileTypes: true })
    .filter(dir => dir.isDirectory()).map(dir => 'tools/' + dir.name);
  dirs.push('tools/sim-arena-rs/lab', 'packages/assets-gen/qa');
  const files = dirs.flatMap(matching).sort();
  if (!files.length) throw new Error('没有找到 Node 工具测试');
  return files;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { values } = parseArgs({ options: { list: { type: 'boolean' } } });
  const files = allSuites();
  if (values.list) console.log(files.join('\n'));
  else {
    const child = spawnSync(process.execPath, ['--test', '--test-concurrency=4', ...files],
      { cwd: root, stdio: 'inherit', windowsHide: true });
    if (child.error) throw child.error;
    process.exitCode = child.status ?? 1;
  }
}

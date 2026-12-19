import { spawnSync } from 'node:child_process';
import { readdir, stat } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

async function modifiedSince(file: string, cutoff: number): Promise<boolean> {
  const info = await stat(file);
  if (info.mtimeMs > cutoff) return true;
  if (!info.isDirectory()) return false;
  const entries = await readdir(file, { withFileTypes: true });
  const changed = await Promise.all(entries.filter(entry => !entry.name.startsWith('.') && !entry.isSymbolicLink())
    .map(entry => modifiedSince(path.join(file, entry.name), cutoff)));
  return changed.some(Boolean);
}

/** Use the same tsc + Vite entry points as the client's build script, from any working directory. */
export async function ensureClientBuild(root: string, force = false, output = path.join(root, 'packages/client/dist')): Promise<string> {
  const client = path.join(root, 'packages/client');
  const index = await stat(path.join(output, 'index.html')).catch(() => undefined);
  if (index?.isFile() && !force) {
    const inputs = ['packages/client/public', 'packages/assets-gen/interface', 'packages/client/index.html', 'packages/client/vite.config.ts',
      'packages/client/web-public-assets.ts',
      'pnpm-lock.yaml', ...['client', 'sim', 'math', 'data', 'contracts'].map(name => `packages/${name}/src`)];
    const changed = await Promise.all(inputs.map(input => modifiedSince(path.join(root, input), index.mtimeMs)));
    if (!changed.some(Boolean)) return output;
  }
  console.log('正在构建游戏客户端…');
  const rootRequire = createRequire(path.join(root, 'package.json'));
  const clientRequire = createRequire(path.join(client, 'package.json'));
  const tsc = rootRequire.resolve('typescript/bin/tsc');
  const vite = path.join(path.dirname(clientRequire.resolve('vite/package.json')), 'bin/vite.js');
  for (const command of [[tsc, '-b'], [vite, 'build', '--outDir', output]]) {
    const result = spawnSync(process.execPath, command, { cwd: client, stdio: 'inherit', windowsHide: true });
    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error('客户端构建失败，请查看上方构建输出。');
  }
  return output;
}

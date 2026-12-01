import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { basename, delimiter, dirname, join, resolve } from 'node:path';

export function cargoEnvironment(checkout, inherited = process.env) {
  const root = resolve(checkout);
  let primary = root;
  try {
    const gitDirectory = execFileSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'], {
      cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true,
    }).trim();
    if (basename(gitDirectory) === '.git') primary = dirname(gitDirectory);
  } catch {
    // Source archives have a single checkout and use its own target directory.
  }
  const target = join(primary, 'target');
  const env = { ...inherited, CARGO_TARGET_DIR: target };
  if (env.RUSTC_WRAPPER) return env;

  const executable = process.platform === 'win32' ? 'sccache.exe' : 'sccache';
  const search = [join(target, '.build-tools', 'sccache'), ...(env.PATH ?? '').split(delimiter).filter(Boolean)];
  const wrapper = search.map(directory => resolve(directory, executable)).find(existsSync);
  if (wrapper) {
    env.RUSTC_WRAPPER = wrapper;
    env.SCCACHE_DIR ??= join(target, '.sccache');
    env.SCCACHE_CACHE_SIZE ??= '3G';
    env.SCCACHE_ALLOW_INCREMENTAL ??= '1';
    env.SCCACHE_BASEDIRS ??= [...new Set([primary, root])].join(delimiter);
  }
  return env;
}

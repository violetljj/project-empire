import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { basename, delimiter, dirname, join, resolve } from 'node:path';
import { isolateWorkspaceArtifacts } from './worktree.mjs';

export function cargoEnvironment(checkout, inherited = process.env) {
  const root = resolve(checkout);
  let primary = root;
  let workspace = root;
  try {
    const [top, common] = execFileSync('git', ['rev-parse', '--path-format=absolute', '--show-toplevel', '--git-common-dir'], {
      cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true,
    }).trim().split(/\r?\n/);
    workspace = resolve(top);
    const gitDirectory = resolve(common);
    if (basename(gitDirectory) === '.git') primary = dirname(gitDirectory);
  } catch {
    // Source archives have a single checkout and use its own target directory.
  }
  return cargoEnvironmentForCheckout({ primary, checkout: workspace }, inherited);
}

export function cargoEnvironmentForCheckout({ primary, checkout: workspace }, inherited, isolate = isolateWorkspaceArtifacts) {
  const target = join(primary, 'target');
  const env = { ...inherited, CARGO_TARGET_DIR: target };
  const executable = process.platform === 'win32' ? 'sccache.exe' : 'sccache';
  const search = [join(target, '.build-tools', 'sccache'), ...(inherited.PATH ?? '').split(delimiter).filter(Boolean)];
  if (env.RUSTC_WRAPPER === undefined && env.CARGO_BUILD_RUSTC_WRAPPER === undefined) {
    const wrapper = search.map(directory => resolve(directory, executable)).find(existsSync);
    if (wrapper) {
      env.RUSTC_WRAPPER = wrapper;
      env.SCCACHE_DIR ??= join(target, '.sccache');
      env.SCCACHE_CACHE_SIZE ??= '3G';
      env.SCCACHE_ALLOW_INCREMENTAL ??= '1';
      env.SCCACHE_BASEDIRS ??= [...new Set([primary, workspace])].join(delimiter);
    }
  }
  if (workspace !== primary) isolate(env, target, workspace);
  return env;
}

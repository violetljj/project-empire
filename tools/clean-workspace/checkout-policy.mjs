import { execFileSync } from 'node:child_process';
import { existsSync, realpathSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';

function empireRoot(cwd) {
  for (let path = realpathSync.native(cwd); ; path = dirname(path)) {
    if (existsSync(join(path, 'crates', 'empire-client', 'Cargo.toml')) &&
        existsSync(join(path, 'pnpm-workspace.yaml')) && existsSync(join(path, 'Cargo.toml'))) return path;
    if (path === dirname(path)) return null;
  }
}

function samePath(left, right) {
  return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right;
}

// Detect an unpacked source copy even when Git finds the enclosing checkout's .git.
export function checkBuildCheckout(cwd, primaryCheckout) {
  const checkout = empireRoot(cwd);
  if (!checkout) return null;
  let repository;
  try {
    repository = execFileSync('git', ['-C', checkout, 'rev-parse', '--path-format=absolute',
      '--show-toplevel', '--git-common-dir'], { encoding: 'utf8', windowsHide: true,
      stdio: ['ignore', 'pipe', 'ignore'] }).trim().split(/\r?\n/);
  } catch {
    throw new Error(`Project Empire source copy at ${checkout}. Run Cargo in a registered development worktree.`);
  }
  const common = realpathSync.native(repository[1]);
  const installed = process.platform === 'win32' && existsSync('E:/rtx/crates/empire-client/Cargo.toml');
  const primary = realpathSync.native(primaryCheckout ?? (installed ? 'E:/rtx' : dirname(common)));
  const art = resolve(dirname(primary), basename(primary) + '-art');
  if (!(samePath(checkout, primary) || samePath(checkout, art)) ||
      !samePath(checkout, realpathSync.native(repository[0])) || !samePath(common, join(primary, '.git'))) {
    throw new Error(`Build Project Empire in ${primary} or ${art}. Move work out of the temporary checkout ${checkout}.`);
  }
  return { primary, checkout };
}

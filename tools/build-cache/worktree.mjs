import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, linkSync, mkdirSync, mkdtempSync, readFileSync, rmdirSync, unlinkSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const windows = process.platform === 'win32';
const source = fileURLToPath(new URL('./worktree-rustc.rs', import.meta.url));
const hash = value => createHash('sha256').update(value).digest('hex').slice(0, 16);

function install(sourcePath, destination) {
  try {
    linkSync(sourcePath, destination);
  } catch (error) {
    if (error.code !== 'EEXIST') throw error;
  }
}

function binary(target, env, cwd) {
  const cache = join(target, '.build-tools', 'worktree-rustc');
  const name = `forward-${hash(readFileSync(source))}${windows ? '.exe' : ''}`;
  const program = join(cache, name);
  if (existsSync(program)) return program;

  mkdirSync(cache, { recursive: true });
  const scratch = mkdtempSync(join(cache, 'build-'));
  const pending = join(scratch, name);
  try {
    const rustc = windows
      ? execFileSync(env.ComSpec ?? 'cmd.exe', ['/d', '/c', 'rustup which rustc'], {
        env, cwd, encoding: 'utf8', windowsHide: true,
      }).trim()
      : 'rustc';
    execFileSync(rustc, [source, '--edition=2024', '--crate-name', 'empire_worktree_rustc',
      '-Cdebuginfo=0', '-Cstrip=debuginfo', '-o', pending], {
      env, cwd: scratch, windowsHide: true, stdio: 'inherit',
    });
    install(pending, program);
  } finally {
    if (existsSync(pending)) unlinkSync(pending);
    const symbols = pending.replace(/\.exe$/i, '.pdb');
    if (windows && existsSync(symbols)) unlinkSync(symbols);
    rmdirSync(scratch);
  }
  return program;
}

export function isolateWorkspaceArtifacts(env, target, checkout) {
  if (env.RUSTC_WORKSPACE_WRAPPER !== undefined || env.CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER !== undefined) return;
  const forwarder = binary(target, env, checkout);
  const identity = `${forwarder}-${hash(windows ? checkout.toLowerCase() : checkout)}${windows ? '.exe' : ''}`;
  if (!existsSync(identity)) install(forwarder, identity);
  const cache = env.RUSTC_WRAPPER ?? env.CARGO_BUILD_RUSTC_WRAPPER;
  if (cache) env.EMPIRE_WORKTREE_RUSTC_CACHE = cache;
  env.EMPIRE_WORKTREE_RUSTC_IDENTITY = identity;
  env.RUSTC_WORKSPACE_WRAPPER = identity;
  env.RUSTC_WRAPPER = forwarder;
}

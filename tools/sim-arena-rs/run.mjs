import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cargoEnvironment } from '../build-cache/env.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const env = cargoEnvironment(root);
function run(program, args) {
  const child = spawnSync(program, args, { cwd: root, env, stdio: 'inherit', windowsHide: true });
  if (child.error) throw child.error;
  return child.status ?? 1;
}

const build = run(process.execPath, [join(root, 'tools/build-cache/cargo.mjs'), 'build',
  '--release', '--locked', '--manifest-path', 'tools/sim-arena-rs/Cargo.toml']);
if (build) process.exitCode = build;
else {
  const binary = process.platform === 'win32' ? 'empire-sim-arena.exe' : 'empire-sim-arena';
  process.exitCode = run(join(env.CARGO_TARGET_DIR, 'release', binary), process.argv.slice(2));
}

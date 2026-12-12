import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { cargoEnvironment } from '../build-cache/env.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
if (!process.env.EMPIRE_JOB_LOCK_LEASE) {
  const { queueJob } = await import('../job-lock/run.mjs');
  process.exitCode = await queueJob('sim-arena-rs', [process.execPath, ...process.argv.slice(1)], { cwd: root, exclusive: true });
} else {
  process.exitCode = launch();
}

function launch() {
  const env = cargoEnvironment(root);
  function run(program, args) {
    const child = spawnSync(program, args, { cwd: root, env, stdio: 'inherit', windowsHide: true });
    if (child.error) throw child.error;
    return child.status ?? 1;
  }

  const build = run(process.execPath, [join(root, 'tools/build-cache/cargo.mjs'), 'build',
    '--release', '--jobs', '8', '--locked', '--manifest-path', 'tools/sim-arena-rs/Cargo.toml']);
  if (build) return build;
  const binary = process.platform === 'win32' ? 'empire-sim-arena.exe' : 'empire-sim-arena';
  return run(join(env.CARGO_TARGET_DIR, 'release', binary), process.argv.slice(2));
}

import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { simulation, withPrepared } from '../job-lock/native.mjs';
import { queueJob } from '../job-lock/run.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const args = process.argv.slice(2);

// Rust owns CLI validation, checkpoint identity, resume and --extend-from.
// Mirror scheduling hints only, including the --name=value form.
function flag(name) {
  const i = args.findIndex(arg => arg === name || arg.startsWith(name + '='));
  if (i >= 0) return args[i] === name ? args[i + 1] : args[i].slice(name.length + 1);
}

function launch({ binary }) {
  const child = spawnSync(binary, args, { cwd: root, stdio: 'inherit', windowsHide: true });
  if (child.error) throw child.error;
  return child.status ?? 1;
}

if (args.length === 1 && ['-h', '--help'].includes(args[0])) {
  // Help is owned by the Rust CLI; check freshness, but reserve no games.
  process.exitCode = await withPrepared('arena', launch);
} else if (!process.env.EMPIRE_JOB_LOCK_LEASE && args.includes('--profile')) {
  process.exitCode = await queueJob('sim-arena-rs', [process.execPath, ...process.argv.slice(1)], { cwd: root, exclusive: true });
} else {
  // --matches counts individual games only in a fresh, non-league run.
  const league = args.includes('--resume') || args.includes('--round-robin') || flag('--ladder') || flag('--extend-from');
  const games = flag('--fixture') !== undefined ? 1 : league ? 8 : Number(flag('--matches') ?? 2);
  const threads = Math.min(8, Number(flag('--workers')) || 8, games || 8);
  const outputs = [flag('--out') ?? 'tmp/sim-arena-rs'];
  process.exitCode = await simulation('sim-arena-rs', 'arena', { cwd: root, threads, outputs }, launch);
}

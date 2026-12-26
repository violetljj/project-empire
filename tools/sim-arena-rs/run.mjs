import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { simulation, withPrepared } from '../job-lock/native.mjs';
import { queueJob } from '../job-lock/run.mjs';
import { prepare, prepared } from './prepared.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const args = process.argv.slice(2);

// Rust owns CLI validation, checkpoint identity, resume and --extend-from.
// Mirror scheduling hints only, including the --name=value form.
function flag(name) {
  const i = args.findIndex(arg => arg === name || arg.startsWith(name + '='));
  if (i >= 0) return args[i] === name ? args[i + 1] : args[i].slice(name.length + 1);
}

function option(name, remove = false) {
  const indices = args.flatMap((arg, i) => arg === name || arg.startsWith(name + '=') ? [i] : []);
  if (!indices.length) return;
  if (indices.length > 1) throw Error('duplicate ' + name);
  const value = flag(name);
  if (!value || value.startsWith('--')) throw Error(name + ' requires a value');
  if (remove) args.splice(indices[0], args[indices[0]] === name ? 2 : 1);
  return value;
}

function count(name, value) {
  if (!/^\+?\d+$/.test(value) || !Number.isSafeInteger(Number(value)) || Number(value) < 1) {
    throw Error(name + ' requires a positive integer');
  }
  return Number(value);
}

const pin = option('--prepared', true);
const pgo = args.includes('--pgo');
if (pgo) {
  args.splice(args.indexOf('--pgo'), 1);
  if (!args.some(arg => arg === '--prepare' || arg.startsWith('--prepare='))) {
    throw Error('--pgo requires --prepare DIR');
  }
}
const background = args.includes('--background');
if (background) {
  args.splice(args.indexOf('--background'), 1);
  if (args.some(arg => ['--background', '--profile', '--min-workers'].includes(arg.split('=')[0]))) {
    throw Error('--background cannot be combined with --min-workers, --profile or another --background');
  }
  if (option('--workers') === undefined) args.push('--workers', '6');
}
const workerArg = option('--workers');
const ceiling = Math.min(8, count('--workers', workerArg ?? '8'));
if (background && ceiling > 6) throw Error('--background supports 1..6 workers');
const minimum = option('--min-workers', true);
const floor = minimum === undefined
  ? (flag('--encounters') && !workerArg ? 2 : undefined)
  : count('--min-workers', minimum);
if (floor > ceiling) throw Error('--min-workers cannot exceed --workers or 8');

function launch(build) {
  const { binary, engine } = pin ? prepared(root, pin) : build;
  const runner = { prepared: !!pin, engine, buildMs: build.buildMs, queueMs: build.queueMs };
  if (background) runner.background = true;
  if (floor !== undefined) {
    const granted = build.workerLimit ?? ceiling;
    Object.assign(runner, { minWorkers: floor, maxWorkers: ceiling, grantedWorkers: granted });
    option('--workers', true);
    args.push('--workers', String(granted));
  }
  const grant = floor === undefined ? '' : ', granted ' + runner.grantedWorkers + ' workers';
  console.error('[arena] queue ' + runner.queueMs + ' ms, build ' + runner.buildMs + ' ms, engine ' + engine.slice(0, 12) + grant);
  const env = { ...process.env, EMPIRE_ARENA_RUNNER: JSON.stringify(runner) };
  const child = spawnSync(binary, args, { cwd: root, env, stdio: 'inherit', windowsHide: true });
  if (child.error) throw child.error;
  return child.status ?? 1;
}

if (args.some(arg => arg === '--prepare' || arg.startsWith('--prepare='))) {
  const target = flag('--prepare');
  if (!target || target.startsWith('--') || pin || minimum !== undefined || args.length !== (args[0] === '--prepare' ? 2 : 1)) {
    throw Error('--prepare DIR is a standalone operation');
  }
  process.exitCode = await prepare(root, target, pgo);
} else if (args.length === 1 && ['-h', '--help'].includes(args[0])) {
  // Help is owned by the Rust CLI; check freshness, but reserve no games.
  process.exitCode = pin ? launch({ buildMs: 0, queueMs: 0 }) : await withPrepared('arena', launch);
  console.log('Runner: --prepare DIR builds once; --prepared DIR runs that pinned executable without a compile job.');
  console.log('  --prepare DIR --pgo  Train a local Windows x64 arena on separate seeds. Needs llvm-tools-preview.');
  console.log('  --min-workers N      Accept N to --workers slots. Encounters default to 2..8 unless --workers is set.');
  console.log('  --background         Use 1..6 workers (default 6); choose --workers 4 alongside a build and GPU job.');
} else if (!process.env.EMPIRE_JOB_LOCK_LEASE && args.includes('--profile')) {
  process.exitCode = await queueJob('sim-arena-rs', [process.execPath, ...process.argv.slice(1)], { cwd: root, exclusive: true });
} else {
  // --matches counts individual games only in a fresh, non-league run.
  const league = args.includes('--resume') || args.includes('--round-robin') || flag('--ladder')
    || flag('--extend-from') || flag('--reuse-from') || flag('--encounters');
  const games = flag('--fixture') !== undefined ? 1 : league ? 8 : Number(flag('--matches') ?? 2);
  const threads = Math.min(ceiling, games || 8);
  const minThreads = floor === undefined ? undefined : Math.min(floor, threads);
  const outputs = [flag('--out') ?? 'tmp/sim-arena-rs'];
  process.exitCode = await simulation('sim-arena-rs', pin ? null : 'arena', { cwd: root, threads, minThreads, outputs, background }, launch);
}

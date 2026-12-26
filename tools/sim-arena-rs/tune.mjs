// Local-only, profile-guided arena. Training replays run in their own
// simulation lease, never on the compiler's CPU budget or in a league's output.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inheritedLease, requireLease } from '../job-lock/queue.mjs';
import { queueJob } from '../job-lock/run.mjs';
import { buildTunedArena } from '../job-lock/native.mjs';
import { prepared } from './prepared.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const entry = fileURLToPath(import.meta.url);
const target = 'x86_64-pc-windows-msvc';
const models = [['blackwood_pass', 89003221], ['twin_river_crossings', 89103221]];
const scratch = join(root, 'tmp/native-jobs');

function profiler() {
  if (process.platform !== 'win32' || process.arch !== 'x64') throw Error('--pgo needs native Windows x64');
  const sysroot = execFileSync('rustc', ['--print', 'sysroot'], { encoding: 'utf8', windowsHide: true }).trim();
  const path = join(sysroot, 'lib/rustlib', target, 'bin/llvm-profdata.exe');
  if (!existsSync(path)) throw Error('Missing matching LLVM tools: rustup component add llvm-tools-preview');
  return path;
}

function digest(path) {
  return createHash('sha256').update(readFileSync(path)).digest('hex');
}

const bundle = () => digest(join(root, 'packages/data/src/packs/desktop/content.json'));

export function checkTraining(timing, granted) {
  if (!Number.isInteger(granted) || granted < 3 || granted > 8 || timing.workers !== granted || timing.completedThisRun !== 8 || timing.replaysThisRun !== 1
    || timing.resumedGames !== 0 || timing.reusedGames !== 0 || !(timing.ticksThisRun > 0)) {
    throw Error('Incomplete PGO training batch');
  }
}

function collect(home, first, lease) {
  const start = performance.now();
  let ticks = 0;
  const exe = prepared(root, first).binary;
  for (const [map, seed] of models) {
    const dir = join(home, map);
    execFileSync(exe, ['--desktop', '--map', map, '--seed', String(seed), '--matches', '8',
      '--workers', String(lease.threads), '--endgame', '--max-ticks', '216000', '--out', dir], {
      cwd: root, stdio: 'inherit', windowsHide: true,
      env: { ...process.env, LLVM_PROFILE_FILE: join(home, 'raw', map + '-%p.profraw') },
    });
    const timing = JSON.parse(readFileSync(join(dir, 'timing.json'), 'utf8'));
    checkTraining(timing, lease.threads);
    ticks += timing.ticksThisRun;
  }
  const raw = join(home, 'raw');
  const runs = readdirSync(raw).filter(file => file.endsWith('.profraw')).sort().map(file => join(raw, file));
  if (runs.length !== models.length) throw Error('Missing LLVM training counters');
  const profile = join(home, 'arena.profdata');
  execFileSync(profiler(), ['merge', '-o', profile, ...runs], { stdio: 'inherit', windowsHide: true });
  if (!statSync(profile).size) throw Error('Empty LLVM profile');
  const training = {
    trainingGames: models.length * 8, ticks, workers: lease.threads,
    trainingMs: Math.round(performance.now() - start), queueMs: lease.waitMs ?? 0,
  };
  writeFileSync(join(home, 'metrics.json'), JSON.stringify(training), { flag: 'wx' });
}

async function worker(step, home, destination, pack) {
  const lease = await requireLease();
  const training = step === 'train';
  if (lease.resource !== (training ? 'sim' : 'compile') || !(training ? lease.threads >= 3 && lease.threads <= 8 : lease.threads === 8)) {
    throw Error('Unexpected PGO worker lease');
  }
  if (!['generate', 'train', 'use'].includes(step) || !home.startsWith(scratch + '\\pgo-') ||
      resolve(home) !== home || bundle() !== pack) throw Error('PGO task or desktop content changed');
  const first = join(home, 'instrumented');
  if (training) {
    collect(home, first, lease);
    return;
  }
  const instrument = step === 'generate';
  const path = instrument ? join(home, 'raw') : join(home, 'arena.profdata');
  if (instrument) {
    mkdirSync(path);
    mkdirSync(first);
  }
  let trainingEngine;
  if (!instrument) {
    const approved = prepared(root, first);
    const prior = JSON.parse(readFileSync(join(first, 'build.json'), 'utf8'));
    const timing = JSON.parse(readFileSync(join(home, 'metrics.json'), 'utf8'));
    trainingEngine = {
      ...approved, ...timing, generateMs: prior.buildMs, queueMs: prior.queueMs + timing.queueMs,
    };
  }
  await buildTunedArena(instrument ? first : destination, {
    target, step, path, pack, trainingEngine,
  });
}

export async function prepareTuned(directory) {
  if (inheritedLease()) throw Error('Run --prepare --pgo directly to queue training');
  profiler();
  const pack = bundle();
  mkdirSync(scratch, {recursive: true});
  const home = mkdtempSync(join(scratch, 'pgo-'));
  try {
    for (const step of ['generate', 'train', 'use']) {
      const outputs = step === 'use' ? [home, directory] : [home];
      const status = await queueJob('arena-pgo-' + step, [process.execPath, entry, step, home, directory, pack], {
        cwd: root, resource: step === 'train' ? 'sim' : 'compile', threads: 8, minThreads: step === 'train' ? 3 : undefined, outputs,
      });
      if (status !== 0) return status;
    }
    const build = JSON.parse(readFileSync(join(directory, 'build.json'), 'utf8'));
    const { generateMs, trainingMs, trainingGames, ticks } = build.pgo;
    console.log('[arena] queue ' + (build.queueMs + build.pgo.queueMs) + ' ms, build ' +
      (generateMs + build.buildMs) + ' ms, PGO training ' + trainingMs + ' ms (' + trainingGames +
      ' games, ' + ticks + ' ticks), engine ' + build.engine.slice(0, 12));
    return 0;
  } finally {
    // This invocation owns exactly one private directory; the user pin is
    // separate. No age-based scavenging and no traversal through junctions.
    execFileSync('pwsh.exe', ['-NoProfile', '-NonInteractive', '-File',
      join(root, 'tools/sim-arena-rs/clear-training.ps1'), home], { windowsHide: true });
  }
}

if (process.argv[1] && resolve(process.argv[1]) === entry) await worker(...process.argv.slice(2));

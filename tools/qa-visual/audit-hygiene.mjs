// Measurement hygiene for golden-audit: one audit at a time, a quiet machine,
// a known source state and visible round-to-round spread.
import { execFileSync } from 'node:child_process';
import { open, readdir, readFile, rm, stat } from 'node:fs/promises';
import { cpus } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

/** Machine-wide CPU busy fraction between two `cpus()` readings. */
export function busyFraction(before, after) {
  let busy = 0, total = 0;
  for (let i = 0; i < Math.min(before.length, after.length); i++) {
    const a = before[i].times, b = after[i].times;
    const idle = b.idle - a.idle;
    const all = (b.user - a.user) + (b.nice - a.nice) + (b.sys - a.sys) + (b.irq - a.irq) + idle;
    busy += all - idle;
    total += all;
  }
  return total > 0 ? busy / total : 0;
}

export async function sampleCpu(ms, read = cpus) {
  const before = read();
  await delay(ms);
  return busyFraction(before, read());
}

/**
 * Wait until other work on the machine falls below `limit`, checked while no
 * audit browser is open. Returns the last reading and whether it stayed high.
 */
export async function waitForQuiet({ limit, timeoutMs, sampleMs = 2000, pollMs = 5000, log = console.log, sample = sampleCpu }) {
  const deadline = Date.now() + timeoutMs;
  let load = await sample(sampleMs);
  while (load > limit && Date.now() < deadline) {
    log(`[golden-audit] background CPU ${(load * 100).toFixed(0)}% > ${(limit * 100).toFixed(0)}%, waiting for a quieter machine`);
    await delay(Math.min(pollMs, Math.max(0, deadline - Date.now())));
    load = await sample(sampleMs);
  }
  return { backgroundCpu: +load.toFixed(3), contended: load > limit };
}

function alive(pid) {
  try { process.kill(pid, 0); return true; }
  catch (error) { return error.code === 'EPERM'; }
}

/** Serialize audits that share this checkout. Stale locks from dead processes are reclaimed. */
export async function acquireLock(path, { tag, timeoutMs, log = console.log, pollMs = 5000 }) {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    try {
      const file = await open(path, 'wx');
      await file.writeFile(JSON.stringify({ pid: process.pid, tag: tag ?? null, since: new Date().toISOString() }));
      await file.close();
      return async () => { await rm(path, { force: true }); };
    } catch (error) {
      if (error.code !== 'EEXIST') throw error;
    }
    const holder = await readFile(path, 'utf8').then(JSON.parse).catch(() => null);
    if (!holder || !alive(holder.pid)) {
      await rm(path, { force: true });
      continue;
    }
    if (Date.now() >= deadline) {
      throw new Error(`Another golden-audit (pid ${holder.pid}, tag ${holder.tag}) has held the lock since ${holder.since}`);
    }
    log(`[golden-audit] waiting for audit pid ${holder.pid} (tag ${holder.tag}) to finish`);
    await delay(pollMs);
  }
}

// The client dev server serves these packages from their compiled dist output.
const libraries = ['contracts', 'math', 'data', 'sim'];
const sourcePaths = ['packages/client/index.html', 'packages/client/src',
  ...libraries.map(name => `packages/${name}/src`)];

async function newest(dir) {
  let latest = 0;
  const entries = await readdir(dir, { withFileTypes: true }).catch(() => []);
  for (const entry of entries) {
    const path = join(dir, entry.name);
    latest = Math.max(latest, entry.isDirectory() ? await newest(path) : (await stat(path)).mtimeMs);
  }
  return latest;
}

/** Libraries whose source is newer than the dist output the browser will actually load. */
export async function staleLibraries(repoDir) {
  const stale = [];
  for (const name of libraries) {
    const [src, dist] = await Promise.all([newest(join(repoDir, 'packages', name, 'src')),
      newest(join(repoDir, 'packages', name, 'dist'))]);
    if (src > dist) stale.push(name);
  }
  return stale;
}

/** What code is being measured: the commit plus any uncommitted runtime source. */
export function sourceState(repoDir) {
  const git = args => execFileSync('git', args, { cwd: repoDir, encoding: 'utf8' });
  const dirtyFiles = git(['status', '--porcelain', '--', ...sourcePaths]).split('\n')
    .map(line => line.slice(3).trim()).filter(Boolean);
  return { dirty: dirtyFiles.length > 0, dirtyFiles: dirtyFiles.slice(0, 30), dirtyFileCount: dirtyFiles.length };
}

/** Min/max per metric across rounds, plus a flag when the spread swamps a 5–10% budget. */
export function roundSpread(rounds, noiseLimit = 0.15) {
  const range = key => {
    const values = rounds.map(r => r[key]).filter(Number.isFinite);
    return values.length ? [Math.min(...values), Math.max(...values)] : null;
  };
  const cpuBusyRange = range('cpuBusyMs'), fpsRange = range('avgFps');
  const relative = cpuBusyRange && cpuBusyRange[0] > 0 ? (cpuBusyRange[1] - cpuBusyRange[0]) / cpuBusyRange[0] : 0;
  return { cpuBusyRange, fpsRange, cpuBusySpread: +relative.toFixed(3), noisy: rounds.length > 1 && relative > noiseLimit };
}

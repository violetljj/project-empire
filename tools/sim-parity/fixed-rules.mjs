import { equal } from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';
import { performance } from 'node:perf_hooks';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { cargoEnvironment } from '../build-cache/env.mjs';
import { queueJob } from '../job-lock/run.mjs';
import { fixtureDirectory, readManifest, readPayload, sha256, traceSummary } from './fixed-rules-fixtures.mjs';

import { receiptKey, readReceipt, saveReceipt } from './receipts.mjs';

const repository = fileURLToPath(new URL('../../', import.meta.url));
const cargoEnv = cargoEnvironment(repository);
const target = cargoEnv.CARGO_TARGET_DIR;
const usage = `node tools/sim-parity/fixed-rules.mjs
  --engine <prebuilt economy-profile>  (defaults to building from the workspace)
  --suite all|short|long|maps|sandbox|endgame|blackwood  (defaults to all)
  --case <fixture id>  (optional, for a focused replay)
  --short-jobs <count> --long-jobs <count>  (default 4 each)
  --progress-every <ticks>  (default 3000 for long cases)
  --reuse-passed  (local iteration only; reuse identical successful native runs)
  --every-tick  (compare every boundary instead of checkpoints)`;
const { values } = parseArgs({ options: {
  engine: { type: 'string' }, suite: { type: 'string', default: 'all' }, case: { type: 'string' },
  'short-jobs': { type: 'string', default: '4' }, 'long-jobs': { type: 'string', default: '4' },
  'progress-every': { type: 'string' },
  'reuse-passed': { type: 'boolean', default: false },
  'every-tick': { type: 'boolean', default: false },
  help: { type: 'boolean' },
} });
let interrupted = false;
const active = new Set();
if (values.help) console.log(usage);
else await main(values);

async function main(options) {
  if (!['all', 'short', 'long', 'maps', 'sandbox', 'endgame', 'blackwood'].includes(options.suite)) {
    throw new Error(usage);
  }
  const shortJobs = positiveInteger(options['short-jobs'], 'short-jobs');
  const longJobs = positiveInteger(options['long-jobs'], 'long-jobs');
  const progressEvery = options['progress-every'] === undefined ? undefined : positiveInteger(options['progress-every'], 'progress-every');
  const manifest = readManifest();
  const selected = manifest.cases.filter(entry => [entry.suite, isShort(entry) ? 'short' : 'long', 'all'].includes(options.suite)
    && (!options.case || entry.id === options.case));
  if (Math.min(shortJobs, selected.filter(isShort).length) + Math.min(longJobs, selected.filter(entry => !isShort(entry)).length) > 8) {
    throw new Error('Use at most 8 simultaneous replays across long and short suites');
  }
  if (!selected.length) throw new Error('No frozen rule fixtures match the requested selection');
  if (!process.env.EMPIRE_JOB_LOCK_LEASE) {
    process.exitCode = await queueJob('固定规则回放', [process.execPath, ...process.argv.slice(1)], { cwd: repository, exclusive: !options.engine });
    return;
  }
  const nativeName = process.platform === 'win32' ? 'economy-profile.exe' : 'economy-profile';
  const engineSource = options.engine === undefined ? join(target, 'release', 'examples', nativeName) : resolve(options.engine);
  const output = fileURLToPath(new URL('./out/fixed-rules/', import.meta.url));
  mkdirSync(output, { recursive: true });
  const logs = mkdtempSync(join(output, 'run-'));
  const scratch = join(logs, 'scratch');
  mkdirSync(scratch);
  const started = performance.now();
  const results = [];
  function interrupt() {
    interrupted = true;
    for (const child of active) child.kill();
  }
  process.on('SIGINT', interrupt);
  process.on('SIGTERM', interrupt);
  try {
    const registry = join(scratch, 'registry.json');
    writeFileSync(registry, readPayload(fixtureDirectory, manifest.registry));
    const jobs = selected;
    const receipts = join(output, 'receipts');
    mkdirSync(receipts, { recursive: true });
    const runner = ['fixed-rules.mjs', 'fixed-rules-fixtures.mjs', 'receipts.mjs']
      .map(name => sha256(readFileSync(new URL(name, import.meta.url))));
    if (options.engine === undefined) await buildEngine();
    // Keep the verified executable stable and leave the Cargo target free for linking.
    const executable = join(scratch, basename(engineSource));
    copyFileSync(engineSource, executable);
    const engineSha256 = sha256(readFileSync(executable));
    console.log(`[fixed-rules] ${jobs.length} cases · short jobs ${shortJobs} · long jobs ${longJobs} · logs ${logs}`);
    console.log(`[fixed-rules] engine SHA-256 ${engineSha256}`);
    const run = async entry => {
      const everyTick = options['every-tick'];
      const key = receiptKey(engineSha256, manifest.registry, entry, everyTick, runner);
      const receipt = join(receipts, entry.id + (everyTick ? '-every' : '') + '.json');
      const bytes = readPayload(fixtureDirectory, entry);
      const summary = traceSummary(entry, JSON.parse(bytes.toString('utf8')));
      for (const [field, value] of Object.entries(summary)) equal(value, entry[field], `${entry.id} manifest ${field}`);
      const cached = options['reuse-passed'] && readReceipt(receipt, key, entry, expectedChecks(entry, everyTick));
      if (cached) {
        results.push(cached);
        console.log(`[fixed-rules] REUSE ${entry.id} · prior ${cached.hashChecks} checks`);
        return;
      }
      // Built-in engines accept a pipe. Preserve the path interface for older --engine binaries.
      const path = options.engine ? join(scratch, `${entry.id}.json`) : '-';
      if (options.engine) writeFileSync(path, bytes);
      if (!isShort(entry)) console.log(`[fixed-rules] START ${entry.id} (${entry.ticks} ticks)`);
      const checked = await replay(executable, registry, { ...entry, path }, bytes,
        progressEvery ?? (isShort(entry) ? undefined : 3000), options['every-tick']);
      writeFileSync(join(logs, `${entry.id}.log`), checked.detail + '\n');
      saveReceipt(receipt, key, checked, logs, scratch);
      const { detail, ...result } = checked;
      results.push(result);
      console.log(`[fixed-rules] ${result.matched ? 'PASS' : 'FAIL'} ${entry.id} ${entry.ticks} ticks in ${(result.elapsedMs / 1000).toFixed(2)} s`);
      if (!result.matched) console.error(detail);
    };
    const outcomes = await Promise.allSettled([
      ...workers(jobs.filter(entry => !isShort(entry)), longJobs, run),
      ...workers(jobs.filter(isShort), shortJobs, run),
    ]);
    for (const outcome of outcomes) if (outcome.status === 'rejected') throw outcome.reason;
    results.sort((a, b) => a.id.localeCompare(b.id));
    const matched = results.filter(result => result.matched);
    const reused = matched.filter(result => result.reused).length;
    const fresh = matched.filter(result => !result.reused);
    const ticks = fresh.reduce((total, result) => total + result.ticks, 0);
    const hashChecks = fresh.reduce((total, result) => total + result.hashChecks, 0);
    const elapsedMs = performance.now() - started;
    const passed = !interrupted && matched.length === selected.length;
    writeFileSync(join(logs, 'result.json'), JSON.stringify({ passed, engineSource, engineSha256,
      registrySha256: manifest.registry.sha256, elapsedMs, hashChecks, reused, cases: results }, null, 2) + '\n');
    console.log(`[fixed-rules] ${matched.length}/${selected.length} passed · ${reused} reused · ${ticks} fresh ticks · ${hashChecks} hash checks · ${(elapsedMs / 1000).toFixed(2)} s`);
    if (!passed) process.exitCode = interrupted ? 130 : 1;
  } finally {
    for (const file of readdirSync(scratch)) unlinkSync(join(scratch, file));
    rmdirSync(scratch);
    process.off('SIGINT', interrupt);
    process.off('SIGTERM', interrupt);
  }
}

function buildEngine() {
  const args = ['build', '-p', 'empire-sim', '--example', 'economy-profile', '--profile', 'release', '--jobs', '8'];
  console.log(`[fixed-rules] cargo ${args.join(' ')}`);
  return new Promise((resolveBuild, rejectBuild) => {
    const windows = process.platform === 'win32';
    const command = windows ? (process.env.ComSpec ?? 'cmd.exe') : 'cargo';
    const commandArgs = windows ? ['/d', '/c', 'cargo', ...args] : args;
    const child = spawn(command, commandArgs, { cwd: repository, env: cargoEnv, stdio: 'inherit', windowsHide: true });
    active.add(child);
    child.once('error', rejectBuild);
    child.once('close', (code, signal) => {
      active.delete(child);
      if (code === 0) resolveBuild();
      else rejectBuild(new Error(`economy-profile build failed (${signal ?? code})`));
    });
  });
}

function isShort(entry) {
  return entry.suite === 'maps' || entry.suite === 'sandbox';
}

function positiveInteger(raw, option) {
  const count = Number(raw);
  if (!/^\d+$/.test(raw) || !Number.isSafeInteger(count) || count < 1) throw new Error(`Invalid --${option}: ${raw}`);
  return count;
}

function workers(entries, jobs, run) {
  let next = 0;
  const ordered = entries.toSorted((a, b) => b.ticks - a.ticks);
  return Array.from({ length: Math.min(jobs, ordered.length) }, async () => {
    while (!interrupted && next < ordered.length) await run(ordered[next++]);
  });
}

function expectedChecks(entry, everyTick) {
  return (everyTick ? entry.ticks : Math.ceil(entry.ticks / 100)) + 1;
}

function replay(executable, registry, entry, bytes, progressEvery, everyTick) {
  const started = performance.now();
  return new Promise(resolveReplay => {
    const env = { ...process.env, EMPIRE_FIXED_RULES_PROGRESS_EVERY: progressEvery?.toString() };
    const args = ['--fail-fast', '--single-threaded'];
    if (!everyTick) args.push('--checkpoints');
    const child = spawn(executable, [...args, registry, entry.path], { env, windowsHide: true });
    active.add(child);
    const output = [];
    let pipeError;
    child.stdin.on('error', error => { pipeError = error; });
    child.stdin.end(entry.path === '-' ? bytes : undefined);
    const stdout = createInterface({ input: child.stdout, crlfDelay: Infinity });
    stdout.on('line', line => {
      output.push(line + '\n');
      const progress = /^FIXED_RULES_PROGRESS (\d+) (\d+) (\d+)$/.exec(line);
      if (progress) {
        const [, ticks, total, millis] = progress;
        console.log(`[fixed-rules] PROGRESS ${entry.id} ${ticks}/${total} ticks · ${(Number(millis) / 1000).toFixed(2)} s`);
      }
    });
    child.stderr.setEncoding('utf8').on('data', chunk => output.push(chunk));
    child.once('error', error => output.push(`${error.message}\n`));
    child.once('close', (code, signal) => {
      active.delete(child);
      if (pipeError) output.push(`stdin: ${pipeError.message}`);
      const detail = output.join('').trim();
      const hashChecks = Number(/^FIXED_RULES_HASH_CHECKS (\d+)$/m.exec(detail)?.[1] ?? 0);

      const complete = detail.includes(`window=[0,${entry.ticks}) ticks=${entry.ticks} `)
        && detail.includes('first_mismatch=None') && detail.includes('official result matches=true')
        && !pipeError && hashChecks === expectedChecks(entry, everyTick);
      const matched = code === 0 && complete;
      resolveReplay({ id: entry.id, suite: entry.suite, ticks: entry.ticks, matched, code, signal, hashChecks,
        finalHash: entry.finalHash, elapsedMs: performance.now() - started,
        detail: detail || 'The native replay produced no output' });
    });
  });
}

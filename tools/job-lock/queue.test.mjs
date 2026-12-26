import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { closeSync, mkdirSync, mkdtempSync, openSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

import { JobQueue, processExists } from './queue.mjs';
import { admissible, describe, grant, request } from './resources.mjs';

const cli = fileURLToPath(new URL('./cli.mjs', import.meta.url));
const queueModule = new URL('./queue.mjs', import.meta.url).href;
const hold = `
import { spawn } from 'node:child_process';
import { appendFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout } from 'node:timers/promises';
const [directory, name, gate, mode] = process.argv.slice(1);
if (mode === 'exclusive') {
  const queue = await import(${JSON.stringify(queueModule)});
  const { waitMs } = queue.inheritedLease();
  if (!Number.isSafeInteger(waitMs) || waitMs < 0) throw Error('missing admission time');
  await queue.requireExclusiveLease();
}
if (mode === 'sim') {
  const { requireLease } = await import(${JSON.stringify(queueModule)});
  const lease = await requireLease();
  appendFileSync(join(directory, 'events'), 'grant ' + name + ' ' + lease.threads + '\\n');
}
if (mode === 'compile') {
  const { requireLease, requireExclusiveLease, LEASE_ENV } = await import(${JSON.stringify(queueModule)});
  const { default: assert } = await import('node:assert/strict');
  const lease = await requireLease();
  assert.equal(lease.resource, 'compile');
  assert.equal(lease.threads, 8);
  assert.ok(lease.waitMs >= 0);
  // Two compatibility slots cannot promote a typed job into a cleanup.
  process.env[LEASE_ENV] = JSON.stringify({ ...lease, exclusive: true });
  await assert.rejects(requireExclusiveLease);
}
const report = kind => appendFileSync(join(directory, 'events'), kind + ' ' + name + ' ' + process.pid + '\\n');
report('enter');
if (mode === 'tree') {
  const grandchildCode = \`require('node:fs').appendFileSync(process.argv[1], 'descendant interrupted ' + process.pid + '\\\\n');
    setInterval(() => {}, 1000);\`;
  spawn(process.execPath, ['-e', grandchildCode, join(directory, 'events')], { stdio: 'inherit' });
}
while (!existsSync(join(directory, gate))) await setTimeout(25);
report('leave');
`;

function openSandbox() {
  const tmp = fileURLToPath(new URL('../../tmp/', import.meta.url));
  mkdirSync(tmp, { recursive: true });
  const directory = mkdtempSync(join(tmp, 'empire-job-lock-'));
  const fd = openSync(join(directory, 'output'), 'a');
  const started = [];

  function get(name) {
    try {
      return readFileSync(join(directory, name), 'utf8');
    } catch (error) {
      if (error.code === 'ENOENT') return '';
      throw error;
    }
  }

  function run(name, program, mode, extra = []) {
    const args = ['run', '--name', name, '--dir', directory];
    if (mode === 'exclusive') args.push('--exclusive');
    else if (mode && !['tree', 'shared'].includes(mode)) args.push('--resource', mode);
    const child = spawn(process.execPath, [cli, ...args, ...extra, '--', process.execPath, ...program], {
      stdio: ['ignore', fd, fd],
      windowsHide: true,
    });
    const done = new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('close', (code, signal) => resolve({ code, signal }));
    });
    started.push({ child, done });
    return { child, done };
  }

  return {
    directory,
    get,
    run,
    hold: (name, gate = 'gate', mode = 'shared', extra) => run(name, [
      '--input-type=module', '-e', hold, directory, name, gate, mode,
    ], mode, extra),
    release: (gate = 'gate') => writeFileSync(join(directory, gate), ''),
    async close() {
      for (const { child } of started) {
        if (child.exitCode === null && child.signalCode === null) child.kill();
      }
      await Promise.allSettled(started.map(({ done }) => done));
      closeSync(fd);
      for (const file of readdirSync(directory)) unlinkSync(join(directory, file));
      rmdirSync(directory);
    },
  };
}

async function eventually(predicate, diagnostics) {
  const deadline = Date.now() + 12_000;
  while (Date.now() < deadline) {
    if (predicate()) return;
    await delay(30);
  }
  assert.fail(diagnostics());
}

const namesIn = (log, action) => log.split(/\r?\n/)
  .filter(line => line.startsWith(`[job-lock] ${action} `))
  .map(line => line.slice(`[job-lock] ${action} `.length));

test('elastic sim takes the largest admissible fixed grant, never skips a barrier or steals a lane', () => {
  const sim = request({ resource: 'sim', threads: 8, minThreads: 2, output: ['tmp/match'] });
  const fixed = request({ resource: 'sim', threads: 8 });
  const active = threads => request({ resource: 'sim', threads });
  const compile = request({ resource: 'compile' });
  const gpu = request({ resource: 'gpu' });
  const light = request({ resource: 'light' });
  assert.equal(grant(sim, [], []), sim);
  assert.equal(grant(sim, [compile, gpu, light], []).threads, 4);
  assert.equal(grant(fixed, [compile, gpu, light], []), null);
  assert.equal(grant(sim, [active(6)], []).threads, 2);
  assert.equal(grant(sim, [active(7)], []), null);
  assert.equal(grant(light, [active(6), compile], [sim]), null);
  assert.equal(grant(compile, [active(6)], [sim]), compile);
  const one = request({ resource: 'light', threads: 1 });
  assert.equal(grant(one, [active(7), compile], [sim]), one);
  assert.equal(grant(sim, [active(4)], [fixed]), null);
  assert.equal(grant(sim, [gpu, light], [compile]).threads, 4);
  assert.equal(grant(sim, [], [{ slots: 2 }]), null);
  assert.equal(grant(sim, [request({ resource: 'light', output: ['tmp/match/sub'] })], []), null);
  assert.equal(sim.threads, 8);
  for (const minThreads of [-1, 0, 1.5, 9, 'bad']) {
    assert.throws(() => request({ resource: 'sim', threads: 8, minThreads }), /min-threads/);
  }
  assert.throws(() => request({ resource: 'compile', minThreads: 2 }), /min-threads/);
});

test('background seasons keep the last two sim slots open through a queue of seasons', () => {
  const season = output => request({ resource: 'sim', threads: 6, background: true, output: [output] });
  const current = season('tmp/season-0');
  const ahead = [season('tmp/season-1'), season('tmp/season-2')];
  const sim = (threads, minThreads, output) => request({ resource: 'sim', threads, minThreads, output });
  const quick = sim(8, 2);
  const build = request({ resource: 'compile' });
  const spare = grant(quick, [current, build], ahead);
  assert.equal(spare.threads, 2);
  assert.equal(grant(ahead[0], [spare, build], []), ahead[0]);
  assert.equal(grant(quick, [current, spare], ahead), null);
  assert.equal(grant(quick, [current], [...ahead, sim(8)]), null);
  assert.equal(grant(quick, [current], [sim(6), ...ahead]), null);
  assert.equal(grant(quick, [current], [...ahead, { slots: 2 }]), null);
  assert.equal(grant(sim(8, 2, ['tmp/season-1/sub']), [current], ahead), null);
  assert.equal(grant(sim(3), [current], ahead), null);
  assert.equal(grant(quick, [current, build, request({ resource: 'gpu' })], ahead), null);
  const combined = [request({ resource: 'sim', threads: 4, background: true }), build, request({ resource: 'gpu' })];
  const pair = request({ resource: 'sim', threads: 2, background: true });
  assert.equal(grant(combined[0], [combined[0]], []), null);
  assert.equal(grant(pair, [combined[0]], []), pair);
  assert.equal(grant(pair, [combined[0], pair], []), null);
  assert.equal(grant(quick, [combined[0], pair], [pair]).threads, 2);
  assert.equal(grant(quick, combined, []).threads, 2);
  assert.equal(grant(quick, combined, [request({ resource: 'sim', threads: 4, background: true })]).threads, 2);
  assert.equal(grant(quick, combined, ahead), null); // preserve a larger waiting season
  for (const options of [{ resource: 'compile' }, { resource: 'sim', threads: 7 },
    { resource: 'sim', threads: 6, minThreads: 2 }, { exclusive: true }]) {
    assert.throws(() => request({ ...options, background: true }), /background/);
  }
});

test('legacy barriers, thread accounting and output claims', () => {
  const shared = { slots: 1 }, exclusive = { slots: 2 };
  const compile = request({ resource: 'compile' });
  const sim = request({ resource: 'sim', threads: 6 });
  const gpu = request({ resource: 'gpu' });
  const light = request({ resource: 'light' });
  assert.equal(compile.slots, 2); // old readers must wait
  assert.deepEqual(describe(exclusive), { resource: 'exclusive', threads: 16 });
  for (const legacy of [shared, exclusive]) {
    assert.equal(admissible(sim, [legacy], []), false);
    assert.equal(admissible(sim, [], [legacy]), false);
    assert.equal(admissible(legacy, [sim], []), false);
  }
  assert.equal(admissible(gpu, [compile, sim], []), true);
  assert.equal(admissible(gpu, [gpu], []), false);
  assert.equal(admissible(light, [compile, sim, gpu], []), false);
  assert.equal(admissible(light, [sim, gpu], [compile]), false);
  assert.equal(admissible(sim, [compile], [compile]), true);
  assert.equal(admissible(sim, [sim], []), false);
  assert.equal(admissible(request({ resource: 'sim', threads: 2 }), [sim, compile], []), true);
  const write = output => request({ resource: 'sim', threads: 1, output: [output] });
  assert.equal(admissible(write('tmp/test'), [write('tmp/sub/../TEST')], []), false);
  assert.equal(admissible(write('tmp/test'), [write('tmp/test2')], []), true);
  const snapshot = write('tmp/test/logs/one.json');
  assert.equal(admissible(write('tmp/TEST'), [snapshot], []), false);
  assert.equal(admissible(snapshot, [write('tmp/test/')], []), false);
  assert.equal(admissible(snapshot, [write('tmp/test/log')], []), true);
  assert.equal(admissible(snapshot, [write('tmp/test/logs/one.json.gz')], []), true);
  const sameOutput = request({ resource: 'gpu', output: ['tmp/result', 'tmp/test'] });
  assert.equal(admissible(sameOutput, [write('tmp/test')], []), false);
  assert.equal(admissible(sameOutput, [], [write('tmp/test')]), false);
  assert.equal(admissible(sameOutput, [], [snapshot]), false);
  const writer = request({ resource: 'light', output: ['tmp/test'] });
  assert.equal(admissible(light, [sameOutput], [writer]), true);
  assert.equal(admissible(writer, [sameOutput], [writer]), false);
  for (const options of [{ resource: 'gpu', exclusive: true }, { resource: 'compile', threads: 1 },
    { resource: 'sim', threads: 9 }, { resource: 'light', threads: 0 }, { resource: 'invalid' }]) {
    assert.throws(() => request(options));
  }
});

test('waiting messages stay short while status retains all legacy tickets', async () => {
  const sandbox = openSandbox();
  const output = () => sandbox.get('output');
  try {
    const queue = await JobQueue.open(sandbox.directory);
    await queue.update(jobs => {
      for (let i = 0; i < 20; i++) jobs.push({ id: String(i), ownerPid: process.pid, name: 'old-' + i, slots: 2 });
    });
    const job = sandbox.hold('later', 'gate', 'sim');
    await eventually(() => output().includes('later waiting'), output);
    assert.match(output(), /old-2 .*20 total.*pnpm jobs:status/);
    assert.doesNotMatch(output(), /old-3 /);
    const report = JSON.parse(execFileSync(process.execPath, [cli, 'status', '--dir', sandbox.directory, '--json'],
      { encoding: 'utf8', windowsHide: true }));
    assert.equal(report.jobs.length, 21);
    assert.equal(report.jobs[19].resource, 'exclusive');
    assert.equal(report.jobs[20].resource, 'sim');
    assert.equal(report.threadBudget, 16);
    assert.equal(report.simBudget, 8);
    sandbox.release();
    await queue.update(jobs => jobs.splice(0, 20));
    assert.deepEqual(await job.done, { code: 0, signal: null }, output());
  } finally {
    await sandbox.close();
  }
});

test('a child sees the exact elastic grant and the next ticket cannot exceed the pool', async () => {
  const sandbox = openSandbox();
  const events = () => sandbox.get('events');
  const log = () => sandbox.get('output');
  try {
    const league = sandbox.hold('league', 'league-gate', 'sim', ['--threads', '5']);
    await eventually(() => events().includes('grant league 5'), log);
    const quick = sandbox.hold('quick', 'quick-gate', 'sim', ['--threads', '8', '--min-threads', '2']);
    await eventually(() => events().includes('grant quick 3'), log);
    const later = sandbox.hold('later', 'gate', 'sim', ['--threads', '1']);
    await eventually(() => log().includes('later waiting'), log);
    assert.deepEqual(namesIn(log(), 'started'), ['league', 'quick']);
    sandbox.release('quick-gate');
    await eventually(() => events().includes('grant later 1'), log);
    sandbox.release('league-gate');
    sandbox.release();
    for (const worker of [league, quick, later]) {
      assert.deepEqual(await worker.done, { code: 0, signal: null }, log());
    }
  } finally {
    await sandbox.close();
  }
});

test('a compiler can start during a full simulation pool, but not a second compiler', async () => {
  const sandbox = openSandbox();
  const log = () => sandbox.get('output');
  try {
    const sim = sandbox.hold('league', 'sim-gate', 'sim');
    await eventually(() => sandbox.get('events').includes('enter league'), log);
    const next = sandbox.hold('replay', 'gate', 'sim');
    await eventually(() => log().includes('replay waiting'), log);
    const compiler = sandbox.hold('check', 'compile-gate', 'compile');
    await eventually(() => sandbox.get('events').includes('enter check'), log);
    const later = sandbox.hold('build', 'gate', 'compile');
    await eventually(() => log().includes('build waiting'), log);
    assert.deepEqual(namesIn(log(), 'started'), ['league', 'check']);
    sandbox.release('compile-gate');
    await eventually(() => sandbox.get('events').includes('enter build'), log);
    assert.deepEqual(namesIn(log(), 'started'), ['league', 'check', 'build']);
    sandbox.release('sim-gate');
    sandbox.release();
    for (const worker of [sim, next, compiler, later]) {
      assert.deepEqual(await worker.done, { code: 0, signal: null }, log());
    }
    assert.deepEqual(JSON.parse(sandbox.get('queue.json')), []);
  } finally {
    await sandbox.close();
  }
});

test('four processes run in ticket order with at most two simultaneous jobs', async () => {
  const sandbox = openSandbox();
  const output = () => `${sandbox.get('output')}\n${sandbox.get('events')}`;
  try {
    const workers = Array.from({ length: 4 }, (_, index) => sandbox.hold(`job-${index + 1}`));
    await eventually(() => {
      const log = sandbox.get('output');
      return namesIn(log, 'queued').length === 4 && namesIn(log, 'started').length === 2 &&
        /waiting for active jobs \[job-\d \(PID \d+\)/.test(log) &&
        sandbox.get('events').split('\n').filter(line => line.startsWith('enter')).length === 2;
    }, output);

    sandbox.release();
    assert.deepEqual(await Promise.all(workers.map(({ done }) => done)),
      Array.from({ length: 4 }, () => ({ code: 0, signal: null })), output());
    const log = sandbox.get('output');
    assert.deepEqual(namesIn(log, 'started'), namesIn(log, 'queued'));
    const events = sandbox.get('events').trim().split('\n');
    assert.equal(events.length, 8, output());
    let live = 0;
    let peak = 0;
    for (const event of events) {
      live += event.startsWith('enter ') ? 1 : -1;
      peak = Math.max(peak, live);
    }
    assert.equal(live, 0);
    assert.equal(peak, 2);
    assert.deepEqual(JSON.parse(sandbox.get('queue.json')), []);
  } finally {
    await sandbox.close();
  }
});

test('exclusive cleanup takes both slots and later jobs stay queued', async () => {
  const sandbox = openSandbox();
  const output = () => sandbox.get('output');
  try {
    const first = sandbox.hold('first', 'first-gate');
    await eventually(() => namesIn(output(), 'started').includes('first'), output);
    const exclusive = sandbox.hold('cleanup', 'cleanup-gate', 'exclusive');
    await eventually(() => namesIn(output(), 'queued').includes('cleanup'), output);
    const later = sandbox.hold('later');
    await eventually(() => output().includes('later waiting for active jobs') && output().includes('earlier tickets [cleanup'), output);
    assert.deepEqual(namesIn(output(), 'started'), ['first']);
    sandbox.release('first-gate');
    await eventually(() => sandbox.get('events').includes('enter cleanup'), output);
    assert.deepEqual(namesIn(output(), 'started'), ['first', 'cleanup']);
    sandbox.release('cleanup-gate');
    sandbox.release();
    for (const worker of [first, exclusive, later]) assert.deepEqual(await worker.done, { code: 0, signal: null }, output());
    assert.deepEqual(namesIn(output(), 'started'), ['first', 'cleanup', 'later']);
    assert.deepEqual(JSON.parse(sandbox.get('queue.json')), []);
  } finally {
    await sandbox.close();
  }
});

test('failure status passes through and stopping one wrapper cancels only its own process tree', async () => {
  const sandbox = openSandbox();
  const output = () => sandbox.get('output');
  try {
    const failure = sandbox.run('failure', ['-e', 'process.exitCode = 23;']);
    assert.deepEqual(await failure.done, { code: 23, signal: null }, output());
    const survivor = sandbox.hold('survivor');
    const stopped = sandbox.hold('interrupted', 'unused-gate', 'tree');
    await eventually(() => sandbox.get('events').includes('descendant interrupted') &&
      sandbox.get('events').includes('enter survivor'), output);
    const pidFor = prefix => Number(sandbox.get('events').split('\n')
      .find(line => line.startsWith(prefix))?.split(' ')[2]);
    const interrupted = pidFor('enter interrupted');
    const descendant = pidFor('descendant interrupted');
    const unrelated = pidFor('enter survivor');
    assert.ok([interrupted, descendant, unrelated].every(processExists));
    stopped.child.kill();
    await stopped.done;
    const recovery = sandbox.hold('recovery');
    await eventually(() => sandbox.get('events').includes('enter recovery'), output);
    assert.ok(!processExists(interrupted));
    assert.ok(!processExists(descendant));
    assert.ok(processExists(unrelated));
    sandbox.release();
    assert.deepEqual(await recovery.done, { code: 0, signal: null }, output());
    assert.deepEqual(await survivor.done, { code: 0, signal: null }, output());
    assert.deepEqual(JSON.parse(sandbox.get('queue.json')), []);
  } finally {
    await sandbox.close();
  }
});

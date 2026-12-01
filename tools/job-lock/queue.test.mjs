import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { closeSync, mkdtempSync, openSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

import { processExists } from './queue.mjs';

const cli = fileURLToPath(new URL('./cli.mjs', import.meta.url));
const queueModule = new URL('./queue.mjs', import.meta.url).href;
const hold = `
import { spawn } from 'node:child_process';
import { appendFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout } from 'node:timers/promises';
const [directory, name, gate, mode] = process.argv.slice(1);
if (mode === 'exclusive') {
  await (await import(${JSON.stringify(queueModule)})).requireExclusiveLease();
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
  const directory = mkdtempSync(join(tmpdir(), 'empire-job-lock-'));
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

  function run(name, program, exclusive = false) {
    const args = ['run', '--name', name, '--dir', directory];
    if (exclusive) args.push('--exclusive');
    const child = spawn(process.execPath, [cli, ...args, '--', process.execPath, ...program], {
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
    get,
    run,
    hold: (name, gate = 'gate', mode = 'shared') => run(name, [
      '--input-type=module', '-e', hold, directory, name, gate, mode,
    ], mode === 'exclusive'),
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

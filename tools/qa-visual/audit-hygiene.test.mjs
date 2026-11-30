import assert from 'node:assert/strict';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { acquireLock, busyFraction, roundSpread, waitForQuiet } from './audit-hygiene.mjs';

const core = (user, idle) => ({ times: { user, nice: 0, sys: 0, irq: 0, idle } });

test('busy fraction spans every core', () => {
  assert.equal(busyFraction([core(0, 0), core(0, 0)], [core(75, 25), core(25, 75)]), 0.5);
});

test('waits for background load to drop, then reports contention honestly', async () => {
  const readings = [0.6, 0.1];
  const quiet = await waitForQuiet({ limit: 0.2, timeoutMs: 60_000, pollMs: 0, log: () => {},
    sample: async () => readings.shift() });
  assert.deepEqual(quiet, { backgroundCpu: 0.1, contended: false });
  const busy = await waitForQuiet({ limit: 0.2, timeoutMs: 0, log: () => {}, sample: async () => 0.7 });
  assert.deepEqual(busy, { backgroundCpu: 0.7, contended: true });
});

test('lock serializes audits and reclaims a dead holder', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'golden-lock-'));
  try {
    const path = join(dir, 'audit.lock');
    const release = await acquireLock(path, { tag: 'a', timeoutMs: 0, log: () => {} });
    await assert.rejects(acquireLock(path, { tag: 'b', timeoutMs: 0, log: () => {} }), /held the lock/);
    await release();
    await writeFile(path, JSON.stringify({ pid: 2 ** 22 + 12345, tag: 'dead', since: 'then' }));
    await (await acquireLock(path, { tag: 'c', timeoutMs: 0, log: () => {} }))();
  } finally { await rm(dir, { recursive: true, force: true }); }
});

test('flags rounds whose CPU spread swamps a small regression budget', () => {
  assert.equal(roundSpread([{ cpuBusyMs: 10, avgFps: 90 }, { cpuBusyMs: 11, avgFps: 85 }]).noisy, false);
  const noisy = roundSpread([{ cpuBusyMs: 9, avgFps: 100 }, { cpuBusyMs: 18, avgFps: 50 }]);
  assert.deepEqual([noisy.noisy, noisy.cpuBusyRange, noisy.fpsRange], [true, [9, 18], [50, 100]]);
});

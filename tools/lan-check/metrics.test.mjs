import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { summarize } from './metrics.mjs';

test('a pinned latency run rejects a directory or ambiguous binary before joining the queue', () => {
  const cli = fileURLToPath(new URL('timing.mjs', import.meta.url));
  for (const args of [['--probe-bin', '.'], ['--built', '--probe-bin', cli]]) {
    const { status, stderr } = spawnSync(process.execPath, [cli, 'direct', ...args], {
      encoding: 'utf8', windowsHide: true,
    });
    assert.equal(status, 1);
    assert.match(stderr, /请单独用 --probe-bin/);
    assert.doesNotMatch(stderr, /job-lock/);
  }
});

const recording = [
  'BEGIN {"mode":"direct","warmMs":1000,"intervalMs":3000}',
  'T 100 0 1 900', 'R 200 1 700',
  'T 1000 0 10 900', 'T 1000 1 10 1200',
  'S 1100 0 10 2000', 'S 1150 1 10 2100',
  'A 1200 0 100 12', 'R 1250 1 40',
  'T 1500 0 20 1200', 'T 2500 0 40 1500',
  'T 3001 1 50 1200', 'S 3050 1 50 1800', 'A 3100 1 50 51',
  'T 3501 0 60 1800', 'T 3501 1 60 1600',
  'END {"hash":123,"turns":25,"sent":[1,2],"acknowledged":[1,1],"committed":[1,1],"disconnects":[0,1]}',
];

test('keeps per-seat discontinuities, excludes warmup and does not acknowledge lost inputs', () => {
  const { host, guest } = summarize(recording);
  assert.deepEqual(host.gapMs, { n: 3, min: 500, median: 1000, mean: 833.7, p95: 1001, p99: 1001, max: 1001 });
  assert.equal(host.longestGapMs, 1001);
  assert.equal(guest.longestGapMs, 2001);
  assert.equal(guest.ackAbove500ms, 0);
  assert.equal(host.above500ms, 2);
  assert.equal(host.above1000ms, 1);
  assert.equal(host.gameMs, 2500);
  assert.equal(host.wallMs, 2501);
  assert.equal(host.tailMs, 499);
  assert.equal(host.heartbeatRTTms, null);
  assert.equal(guest.heartbeatRTTms.median, 40);
  assert.equal(guest.ackMs.n, 1);
  assert.equal(guest.ackMs.median, 50);
  assert.equal(guest.unacknowledged, 1);
});

test('rejects truncated measurements, orphan acknowledgements and missing common orders', () => {
  assert.throws(() => summarize(recording.slice(0, -1)));
  assert.throws(() => summarize(recording.filter(line => !line.startsWith('S 3050'))));
  assert.throws(() => summarize(recording.map(line => line.replace('"committed":[1,1]', '"committed":[1,0]'))));
});

test('distinguishes historical checkpoints, matched worlds, and nonconcurrent exports', () => {
  assert.equal(summarize(recording).hashKind, 'checkpoint');
  const withWorlds = values => summarize([...recording.slice(0, -1), 'END ' + JSON.stringify({
    ...JSON.parse(recording.at(-1).slice(4)), hashKind: 'world', finalTicks: [75, 75],
    finalWorldHashes: [123, 123], ...values,
  })]);
  assert.equal(withWorlds({}).hashKind, 'world');
  assert.throws(() => withWorlds({ hashKind: 'other' }));
  assert.throws(() => withWorlds({ finalTicks: [75] }));
  assert.throws(() => withWorlds({ finalWorldHashes: [123, 124] }));
  assert.throws(() => withWorlds({ finalWorldHashes: [125, 125] }));
  for (const [finalTicks, finalWorldHashes] of [[[75, 78], [123, 124]], [[78, 75], [124, 123]]]) {
    const audited = withWorlds({ finalTicks, finalWorldHashes });
    assert.equal(audited.commonTick, 75);
    assert.equal(audited.commonWorldHash, 123);
    assert.throws(() => withWorlds({ finalTicks, finalWorldHashes: [124, 124] }));
    assert.equal(withWorlds({ hashKind: 'checkpoint', finalTicks, finalWorldHashes }).commonWorldHash, null);
  }
  assert.equal(withWorlds({ hashKind: 'checkpoint', finalWorldHashes: [124, 124] }).commonWorldHash, 124);
});

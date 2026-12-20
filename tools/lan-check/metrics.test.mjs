import assert from 'node:assert/strict';
import test from 'node:test';
import { summarize } from './metrics.mjs';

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
  assert.deepEqual(host.gapMs, { n: 3, min: 500, median: 1000, mean: 833.7, p95: 1001, max: 1001 });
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

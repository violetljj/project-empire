import assert from 'node:assert/strict';
import { test } from 'node:test';
import { intervals, sample } from './timing.mjs';

test('cumulative progress yields intervals even with a partial last block', () => {
  const lines = 'FIXED_RULES_PROGRESS 3000 3500 2000\r\nFIXED_RULES_PROGRESS 3500 3500 3000\n';
  assert.deepEqual(intervals(lines, 3500).at(-1), { from: 3000, to: 3500, ms: 1000, msPerTick: 2 });
  assert.throws(() => intervals(lines, 4000));
  assert.throws(() => intervals(lines + lines, 3500));
});

test('timing uses only freshly executed passing cases, not cached receipts', () => {
  const row = { id: 'a', ticks: 100, matched: true, hashChecks: 2, elapsedMs: 320 };
  const result = { passed: true, cases: [row] };
  assert.equal(sample(result, 'a').caseMs, 320);
  assert.equal(sample({ ...result, passed: false }, 'a'), undefined);
  assert.equal(sample(result, 'b'), undefined);
  assert.equal(sample({ ...result, cases: [{ ...row, reused: true }] }, 'a'), undefined);
});

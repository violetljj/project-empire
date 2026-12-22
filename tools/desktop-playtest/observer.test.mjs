import test from 'node:test';
import assert from 'node:assert/strict';
import './observer/notes.js';

const { schema, clean, summarize, layout, merge, version } = globalThis.FieldNotes;
const build = { revision: 'f'.repeat(40), dirty: true, payloadSha256: 'a'.repeat(64),
  executableSha256: 'b'.repeat(64), sourceSha256: 'c'.repeat(64) };
const first = { code: 'T-01', mode: 'first', cohort: 'new', build, path: 'regular',
  train: 'alone', capture: 'assisted', recover: 'absent', explain: 'failed', help: 'army',
  helpTime: '04:09', stop: 'no', again: 'yes', quote: '举旗前求助' };
const pair = { mode: 'pair', code: 'T-01', cohort: 'new', variable: 'civ', order: 'ba', build,
  completion: 'done', change: 'no', planA: '上桥', planB: '上桥', reason: '守住桥头', motivation: '想练习' };
const bundle = (...observations) => ({ schema, observations });

test('The notebook accepts no raw saves, player profiles or arena reports as observations', () => {
  assert.throws(() => merge([], { matches: [first] }), /只接受/);
  assert.throws(() => version({ ...build, revision: ['abc'] }), /version/);
  assert.throws(() => clean({ ...first, build: { ...build, payloadSha256: '/path' } }), /version/);
  assert.throws(() => clean({ ...first, helpTime: '01:64' }), /03:14/);
  assert.throws(() => clean({ ...first, cohort: '__proto__' }), /经验/);
  assert.throws(() => clean({ ...first, code: 'a@example.test' }), /代号/);
  const row = clean({ ...first, account: 'never export', build: { ...build, path: 'never export' } });
  assert.deepEqual(row.build, build);
  assert.ok(!JSON.stringify(row).includes('never export'));
});

test('Missing exposure, unobserved responses and prompted replay are not independent completions', () => {
  const other = { ...first, code: 'T-02', train: 'skipped', capture: 'absent', again: 'invited' };
  const third = { ...first, code: 'T-03', again: 'unknown', train: 'failed' };
  const rows = merge([], bundle(first, other, third, pair, { ...first, code: 'T-04', cohort: 'city' },
    { ...first, code: 'T-05', path: 'guided' }, { ...first, code: 'T-06', build: { ...build, dirty: false } }));
  const stats = summarize(rows.records);
  assert.equal(stats.length, 5);
  const g = stats[0];
  assert.equal(g.count, 3);
  assert.equal(g.counts.train.observed, 2);
  assert.equal(g.counts.capture.alone, 0);
  assert.equal(g.counts.recover.observed, 0);
  assert.deepEqual(g.replay, { yes: 1, no: 0, invited: 1, unknown: 1 });
  assert.throws(() => clean({ ...first, path: 'none' }), /未进局/);
  assert.throws(() => clean({ ...first, help: 'no' }), /协助/);
});

test('Repeated imports are idempotent, and a conflict does not partially add rows', () => {
  const rows = merge([], bundle(first, pair)).records;
  const next = merge(rows, JSON.parse(JSON.stringify(bundle(...rows))));
  assert.equal(next.repeats, 2);
  assert.deepEqual(next.records, rows);
  assert.throws(() => merge(rows, bundle({ ...pair, code: 'T-04' }, { ...first, code: 't-01', again: 'no' })), /不覆盖/);
  assert.equal(rows.length, 2);
});

test('Paired trials vary exactly one setting and keep declines separate from changed plans', () => {
  for (const factor of ['map', 'civ', 'seed']) {
    const [a, b] = layout(factor, 'ab');
    assert.deepEqual(Object.keys(a).filter(k => a[k] !== b[k]), [factor]);
    assert.deepEqual(layout(factor, 'ba'), [b, a]);
  }
  const [g, h] = summarize(merge([], bundle(pair, { ...pair, code: 'T-02', completion: 'declined', change: 'yes' },
    { ...pair, code: 'T-03', order: 'ab', change: 'yes' })).records);
  assert.equal(g.changed, 0);
  assert.equal(g.done, 1);
  assert.equal(g.outcomes.declined, 1);
  assert.equal(h.changed, 1);
  assert.throws(() => clean({ ...pair, assigned: layout('seed', 'ba') }), /次序不一致/);
  assert.throws(() => clean({ ...pair, reason: '' }), /取舍/);
});

import { strict as assert } from 'node:assert';
import test from 'node:test';
import { compareReports } from './checkpoints.mjs';
import { failureNotice, testOutcome } from './field-player.mjs';
import { describeMatch, portablePacing } from './field-flow.mjs';

const point = seat => 'LAN 2v2 seed=1000 teams=0,0,1,1 seat=' + seat +
  ' tick=90 hash=ba52aef6 tag=46d0bba85bd27c72 orders=ab81ff242552f804 counts=1,1 worlds=' +
  '51bfa00e,'.repeat(29) + 'ba52aef6';
const passed = 'test result: ok. 1 passed; 0 failed; 0 ignored;';
const report = (mode, seat) => ({
  mode, kit: 1, runMode: 'fresh', exeSha256: 'a'.repeat(64), inputSha256: 'b'.repeat(64),
  ...testOutcome([point(seat), passed], mode),
});

test('comparison explains the affected tick without echoing paths, malformed data or private endpoints', () => {
  const host = report('host', 0), guest = report('guest', 1);
  guest.checkpoints[0].worlds[12] = 'aaaaaaaa';
  assert.throws(() => compareReports([host, guest]),
    error => failureNotice(error) === '比对未通过：第 39 刻世界校验不一致。');
  guest.checkpoints[0].tag = 'ZX9WW1';
  assert.throws(() => compareReports([host, guest]),
    error => failureNotice(error) === '比对未通过：来自不同房间，不能跨场比对。');
  const privateError = new Error('ENOENT C:\\Users\\sensitive wss://private/?token=ZX9WW1');
  assert.doesNotMatch(failureNotice(privateError), /Users|sensitive|private|ZX9WW1/);
  for (const key of ['orders', 'tag']) {
    const records = [report('host', 0), report('guest', 1)];
    for (const record of records) record.checkpoints[0][key] = 1234567890123456;
    assert.throws(() => compareReports(records), /回合指令|不同房间/);
  }
});

test('retains fixed, nonsecret receipts, never the endpoint, code or raw log', () => {
  let invitation;
  const result = testOutcome(['LAN ROOM ZX9WW1 (private)', 'bad address: ws://invalid/?token=secret',
    'C:\\Users\\sensitive', point(0), passed], 'host', code => { invitation = code; });
  assert.equal(invitation, 'ZX9WW1');
  assert.equal(result.ok, true);
  assert.doesNotMatch(JSON.stringify(result), /secret|ZX9WW1|sensitive/);
  for (const lines of [[point(0)], [point(1), passed], [passed], [point(0), point(0), passed]]) {
    assert.equal(testOutcome(lines, 'host').ok, false);
  }
  assert.equal(testOutcome(['test result: ok. 6 passed; 0 failed;'], 'storage').ok, true);
  assert.equal(testOutcome(['test result: ok. 5 passed; 0 failed;'], 'storage').ok, false);
  assert.equal(testOutcome([passed], 'storage').ok, false);
});

test('the portable comparator rejects an aborted, repeated or differently built trial', () => {
  const a = report('host', 0), b = report('guest', 1);
  assert.equal(compareReports([a, b]).hash, 'ba52aef6');
  for (const delta of [{ mode: 'host' }, { ok: false }, { kit: undefined }, { runMode: 'reused' },
    { inputSha256: 'c'.repeat(64) }, { exeSha256: 'd'.repeat(64) }]) {
    assert.throws(() => compareReports([a, { ...b, ...delta }]));
  }
  assert.throws(() => compareReports([a, a]));
});

function field(seat, minutes = 1, overrides = {}) {
  const mode = (minutes === 1 ? 'duel' : 'long') + (seat ? 'guest' : 'host');
  const target = 1200 * minutes;
  const worlds = Array.from({ length: target / 3 + 1 }, (_, i) => i + 1);
  const schedule = Array.from({ length: 81 }, (_, i) => [Math.floor(i / 2) * 30 * minutes, i % 2]);
  const point = { seat, victory: !!seat, tick: target + 3, target, hash: worlds.at(-1),
    hashKind: 'world', worlds, schedule, tag: 'c'.repeat(64), orders: 'f'.repeat(64),
    gaps: [worlds.length, 3600, 1, 1], elapsedMs: 60_000 * minutes + 3600, restoredMs: [3512, 3761, 4190], eastMilli: 617,
    receipts: Array.from({ length: 40 }, (_, i) => [i === 10 ? 1001 : 400, i ? 128 : null]),
    private: 'not-exported', ...overrides };
  return { ...report(mode, seat), ...testOutcome(['LAN FIELD RECEIPT ' + JSON.stringify(point), passed], mode) };
}

test('restored turn counts are optional for old reports, numeric, bounded and chronologically ordered', () => {
  const restoredTurns = [[200, 201], [298, 298]];
  const a = field(0), b = field(1, 1, { restoredTurns });
  const result = compareReports([a, b]);
  assert.equal(result.players[0].restoredTurns, undefined);
  assert.deepEqual(result.players[1].restoredTurns, restoredTurns);
  assert.match(describeMatch(result), /重连核对 201 回合，沿用 200，补演 1/);
  assert.equal(field(1, 1, { restoredTurns: [[0, 201]] }).ok, true);
  for (const rows of [null, ['private'], [[0, 'private']], [[1, 2, 'extra']], [[2, 1]], [[1, 402]],
    [[1, 201], [1, 200]], [[-1, 1]], [[1.5, 2]], Array(9).fill([1, 1])]) {
    assert.equal(field(1, 1, { restoredTurns: rows }).ok, false);
  }
});

test('portable timing detects persistent two-turn skew even when both peers replay exactly the same turns', () => {
  const a = field(0), b = field(1);
  for (const point of [a.checkpoints[0], b.checkpoints[0]]) {
    for (let i = 20; i < 30; i++) point.schedule[2 * i][0] += 6;
    point.schedule.sort(([left], [right]) => left - right);
  }
  assert.equal(compareReports([b, a]).turns, 401);
  const intervals = portablePacing([b, a]);
  assert.deepEqual(intervals.map(p => p.sameTurn), [20, 0, 10]);
  assert.equal(intervals[1].hostLate, 10);
  assert.equal(intervals[1].maxShift, 2);
});

test('field test compares every real turn, actual authorship and outcome, not only the finish', () => {
  for (const duration of [1, 20]) {
    const a = field(0, duration), b = field(1, duration);
    assert.equal(a.ok && b.ok, true);
    assert.doesNotMatch(JSON.stringify(a), /not-exported/);
    const result = compareReports([b, a]);
    assert.equal(result.turns, duration * 400 + 1);
    assert.deepEqual(result.players[0].ack, { samples: 40, maxMs: 1001, p95Ms: 400, over500: 1, over1000: 1 });
    assert.equal(result.players[1].rttAtSync.samples, 39);
    assert.match(describeMatch(result), /房主认输，访客胜/);
    assert.match(describeMatch(result), /东移 0.617 格/);
    b.checkpoints[0].worlds[4] = 42;
    assert.throws(() => compareReports([a, b]), /第 15 刻/);
  }
  const a = field(0), b = field(1);
  for (const delta of [{ victory: false }, { restoredMs: [420, 312, 590] }, { receipts: [] },
    { eastMilli: -617 }, { eastMilli: 500 }, { eastMilli: undefined },
    { schedule: [[0, 1]] }, { gaps: [200, 80, 4, 4] }, { tag: 'room-secret' }, { hashKind: 'checkpoint' }]) {
    assert.equal(field(1, 1, delta).ok, false);
  }
  for (const other of [field(1, 20), a, report('guest', 1), field(1, 1, { orders: 'd'.repeat(64) }),
    { ...b, kit: undefined }, { ...b, mode: 'host' }, { ...b, ok: false }]) {
    assert.throws(() => compareReports([a, other]));
  }
});

function audited(seat) {
  const { tick, worlds } = field(seat).checkpoints[0];
  return field(seat, 1, {
    inputs: Array.from({ length: 81 }, (_, i) => i.toString(16).padStart(64, '0')),
    tickHashes: Array.from({ length: tick }, (_, i) => i % 3 === 2 ? worlds[(i - 2) / 3] : i * 17),
  });
}

test('a one-tick deviation cannot disappear before the next turn; name the preceding input, never a future one', () => {
  const a = audited(0), b = audited(1);
  assert.equal(compareReports([a, b]).tickSamples, 1203);
  assert.throws(() => compareReports([a, field(1)]), /不可混比/);
  const g = b.checkpoints[0];
  g.tickHashes[600] += 1;
  assert.throws(() => compareReports([b, a]), e => {
    assert.match(e.message, /第 601 刻.*第 600 刻 · 访客第 21 道移动令/);
    assert.equal(e.detail.world.tick, 601);
    assert.equal(e.detail.world.precedingHostInput, 42);
    assert.equal(e.detail.input, undefined);
    return true;
  });
  g.inputs[41] = 'b'.repeat(64);
  assert.throws(() => compareReports([a, b]), /第 42 条输入指令内容不同.*第 601 刻/);
  g.inputs[41] = 'external string not accepted';
  assert.throws(() => compareReports([a, b]), /不完整/);
  assert.equal(field(1, 1, { tickHashes: g.tickHashes }).ok, false);
  const invalid = audited(1);
  invalid.checkpoints[0].tickHashes[2] += 1;
  assert.throws(() => compareReports([a, invalid]), /不完整/);
});

test('the same turn can still have a different author order, or a later first input', () => {
  const a = audited(0), b = audited(1);
  const { schedule } = b.checkpoints[0];
  [schedule[40], schedule[41]] = [schedule[41], schedule[40]];
  assert.throws(() => compareReports([a, b]), /第 41 条输入席位次序不同.*房主第 21 道移动令.*访客第 21 道移动令/);
  [schedule[40], schedule[41]] = [schedule[41], schedule[40]];
  schedule[41][0] += 3;
  assert.throws(() => compareReports([a, b]), /第 42 条输入执行刻不同.*第 600 刻.*第 603 刻/);
});

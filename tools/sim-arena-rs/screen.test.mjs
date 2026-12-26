import test from 'node:test';
import assert from 'node:assert/strict';
import { gzipSync } from 'node:zlib';
import { digest, options, fixtures, readBatch, compare, halve, screen, verdict } from './screen.mjs';

const civs = Array.from({ length: 8 }, (_, i) => 'realm' + i);
const args = ['--baseline', 'old=old.exe', '--candidate', 'a=a.exe'];
function row(i, seed = 1000) {
  const round = Math.floor(i / 8), gm = (round + i) % 2;
  return { index: i, seed: seed + round * 97,
    map: (round + Math.floor(i / 2)) % 2 ? 'twin_river_crossings' : 'blackwood_pass',
    seats: [0, 1].map(s => ({ civ: civs[i % 8], difficulty: gm === s ? 'grandmaster' : 'hard' })),
    ticks: 108000, stateHash: i, outcome: { kind: 'win', seat: gm },
    ...(i ? {} : { replayCheck: { liveFinalStateHash: 0, replayFinalStateHash: 0 } }) };
}
const batch = (wins, n = 24, seed = 1000) => fixtures(Array.from({ length: n }, (_, i) => {
  const game = row(i, seed);
  if (i >= wins) game.outcome.seat = 1 - game.outcome.seat;
  return game;
}), civs, seed, n / 8, 108000);

test('mixed ladder counts eight mirrors per seed and swaps GM seat and map the following round', () => {
  const rows = Array.from({ length: 16 }, (_, i) => row(i));
  const check = r => fixtures(r, civs, 1000, 2, 108000);
  const games = check(rows.toReversed());
  assert.equal(games.length, 16);
  assert.equal(games.filter(g => g.result === 'W').length, 16);
  assert.deepEqual(games[0].key, [1000, 'blackwood_pass', 'realm0', 0]);
  assert.deepEqual(games[8].key, [1097, 'twin_river_crossings', 'realm0', 1]);
  for (const invalid of [{ index: 1 }, { seed: 1097 }, { map: 'twin_river_crossings' },
    { seats: rows[0].seats.toReversed() }, { replayCheck: null }, { stateHash: 9 }, { outcome: { kind: 'win', seat: 3 } }]) {
    assert.throws(() => check([{ ...rows[0], ...invalid }, ...rows.slice(1)]));
  }
  assert.throws(() => check(rows.slice(1)), /场数/);
  assert.throws(() => compare('a', games, batch(1, 16, 999)), /不同地图/);
});

test('W/L flips exclude draw and timeout transitions, and timeouts are not score wins', () => {
  const rows = Array.from({ length: 8 }, (_, i) => row(i));
  rows[1].outcome.seat = 0;
  rows[2].outcome = { kind: 'draw' };
  rows[3].outcome = { kind: 'timeout' };
  rows[3].finalScores = [1, 9999];
  const games = fixtures(rows, civs, 1000, 1, 108000);
  const baseline = batch(8, 8);
  baseline[0].result = baseline[2].result = 'L';
  const score = compare('a', games, baseline);
  assert.deepEqual([score.wins, score.losses, score.draws, score.timeouts], [5, 1, 1, 1]);
  assert.deepEqual(score.transitions, { LW: 1, WL: 1, LD: 1, WT: 1, WW: 4 });
  assert.deepEqual([score.flips, score.regressions], [1, 1]);
});

test('successive halving uses cumulative rounds; baseline survives, holdout cannot select a runner-up', () => {
  const config = options([...args, '--candidate', 'b=b.exe', '--candidate', 'c=c.exe', '--candidate', 'd=d.exe']);
  const calls = [];
  const report = screen(config, ({ label }, phase, rounds) => {
    calls.push([label, phase, rounds]);
    return phase === 'screen' ? batch({ old: 1, a: 4, b: 18, c: 6, d: 3 }[label])
      : batch(label === 'old' ? 19 : 17, 24, config.holdoutSeed);
  });
  assert.deepEqual(report.stages.map(s => s.eliminated), [['a', 'd'], ['c'], []]);
  assert.equal(calls.filter(([label]) => label === 'old').length, 4);
  assert.deepEqual(calls.filter(([, stage]) => stage === 'holdout').map(([label]) => label), ['old', 'b']);
  assert.equal(report.freshGames, (5 + 3 + 2 + 6) * 8);
  assert.equal(report.verdict.passed, false);
  assert.deepEqual(report.verdict.reasons, ['留出退步']);
});

test('holdout is seed-disjoint, mandatory and evaluated on all games', () => {
  assert.throws(() => options([...args, '--holdout-seed', '1097']), /重叠/);
  assert.throws(() => options([...args, '--candidate', 'old=other.exe']), /重复/);
  assert.throws(() => options([...args, '--rounds', '2,1']), /递增/);
  assert.throws(() => screen(options(args), () => batch(17)), /分组种子不符：holdout/);
  const stage = (wins, n = 24) => halve({ label: 'old', games: batch(5, n) },
    [{ label: 'a', games: batch(wins, n) }], true);
  assert.equal(verdict(stage(17), stage(18), 108000).passed, true);
  for (const testCase of [null, stage(8, 8), stage(16), stage(5)]) {
    assert.equal(verdict(stage(17), testCase, 108000).passed, false);
  }
  assert.equal(verdict(stage(17), stage(18), 600).passed, false);
});

test('reuse accepts native unordered journals, including gzip members, but not stale reports or a different build', () => {
  const config = options(args), entry = { arenaHash: digest(Buffer.from('hello')) };
  assert.equal(entry.arenaHash, 'a430d84680aabd0b');
  const header = { version: 1, civilizations: civs, executable_hash: entry.arenaHash,
    settings: { matches: 1, seed: 1000, maxTicks: 108000, desktop: true, mixedLadder: true, ladder: ['hard', 'grandmaster'] } };
  for (const gzip of [true, false]) {
    const rows = Array.from({ length: 8 }, (_, i) => row(i));
    const pack = data => gzip ? gzipSync(data) : Buffer.from(data);
    const makeJournal = h => Buffer.concat([h, ...rows.toReversed()].map(r => pack(JSON.stringify(r) + '\n')));
    let journal = makeJournal(header);
    const file = 'games.json' + (gzip ? '.gz' : '');
    const read = path => path === file ? pack(JSON.stringify(rows))
      : path === 'timing.json' ? JSON.stringify({ journalDigest: digest(journal) }) : journal;
    assert.equal(readBatch(file, entry, 1000, config, read).games.length, 8);
    assert.throws(() => readBatch(file, { arenaHash: 'other' }, 1000, config, read), /版本/);
    journal = makeJournal({ ...header, settings: { ...header.settings, trialPack: { id: 'desktop' } } });
    assert.throws(() => readBatch(file, entry, 1000, config, read), /版本/);
    journal = makeJournal(header);
    rows[3].stateHash++;
    assert.throws(() => readBatch(file, entry, 1000, config, read), /流水和 games/);
  }
});

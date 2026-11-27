import { expect, it } from 'vitest';
import { calibrate } from '../src/batch/calibration.js';
import { formation } from '../src/batch/deployment.js';
import { makeEngineRunner } from '../src/batch/engine.js';
import { planFixture } from '../src/batch/fixture.js';
import { runBatch } from '../src/batch/pool.js';
import { makeSkirmish } from '../src/batch/skirmish.js';
import type { BatchConfig } from '../src/batch/types.js';

const config: BatchConfig = {
  mode: 'skirmish', matches: 5, seed: 42, workers: 1, ticks: 1, units: ['archer', 'militia'],
  budget: 160, hp: {}, civs: ['aegis_kingdom', 'steppe_khanate'], difficulty: 'standard',
};

it('mirrors each seed and formation, leaving the odd final game in its first seat', () => {
  const fixtures = Array.from({ length: config.matches }, (_, i) => planFixture(config.seed, i));
  expect(fixtures.map(f => [f.seed, f.aWest])).toEqual([
    [42, true], [42, false], [43, true], [43, false], [44, true],
  ]);
  const west = formation(fixtures[0]!, 2, 3);
  const east = formation(fixtures[1]!, 2, 3);
  for (const side of ['a', 'b'] as const) {
    expect(east[side]).toEqual(west[side].map(({ x, y }) => ({ x: 31 - x, y })));
  }
});

it('retains the full summary across worker counts and reports an untouched field as a time-limit tie', async () => {
  const serial = await runBatch(config);
  expect(serial.counts).toEqual({ a: 0, b: 0, draw: 0, limitA: 0, limitB: 0, limitDraw: 5 });
  expect(serial.firstIndex).toEqual({ limitDraw: 0 });
  expect(await runBatch({ ...config, workers: 2 })).toEqual(serial);
}, 20_000);

it('calibrates the same middle mirror pair against both combat runners', () => {
  const battle = { ...config, matches: 7, ticks: 315 };
  const fast = makeSkirmish(battle);
  const authoritative = makeEngineRunner({ ...battle, mode: 'engine' });
  const pair = [2, 3].map(index => {
    const { seed, aWest } = planFixture(battle.seed, index);
    const { ticks: _fastTicks, ...skirmish } = fast(index);
    const { ticks: _engineTicks, ...engine } = authoritative(index);
    return { index, seed, aWest, skirmish, engine };
  });
  const error = (key: 'aRemaining' | 'bRemaining') => pair.reduce(
    (sum, { skirmish, engine }) => sum + Math.abs(skirmish[key] - engine[key]), 0) / pair.length;
  expect(calibrate(battle, 2)).toEqual({
    sampled: 2,
    matchingOutcomes: pair.filter(r => r.skirmish.outcome === r.engine.outcome).length,
    oppositeWinners: pair.filter(({ skirmish, engine }) =>
      (skirmish.outcome === 'a' && engine.outcome === 'b') || (skirmish.outcome === 'b' && engine.outcome === 'a')).length,
    meanAbsoluteRemainingError: { a: error('aRemaining'), b: error('bRemaining') },
    examples: pair.filter(({ skirmish, engine }) => skirmish.outcome !== engine.outcome ||
      skirmish.aRemaining !== engine.aRemaining || skirmish.bRemaining !== engine.bRemaining),
  });
});

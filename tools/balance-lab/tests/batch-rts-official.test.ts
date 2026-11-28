import { expect, it, vi } from 'vitest';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { makeRtsRunner } from '../src/batch/engine.js';
import { runBatch } from '../src/batch/pool.js';
import type { BatchConfig } from '../src/batch/types.js';

const strict: BatchConfig = {
  mode: 'rts', seed: 202611, matches: 4, workers: 1, ticks: null, untilVictory: true,
  units: ['archer', 'militia'], hp: {}, budget: 100, civs: ['aegis_kingdom', 'steppe_khanate'], difficulty: 'standard',
};
const openingGold = (civId: string) => BASE_CONTENT_PACK.civilizations.find(civ => civ.id === civId)!.startingResources.gold;

it('runs simultaneous elimination to the time limit when the engine declares no game_over', () => {
  const step = SimEngine.prototype.step;
  const spy = vi.spyOn(SimEngine.prototype, 'step').mockImplementationOnce(function (this: SimEngine) {
    expect(() => this.exportReplay()).toThrow(/recording SimEngine/);
    const entityIds = [...this.entities.values()].filter(e => e.ownerId === 0 || e.ownerId === 1).map(e => e.id);
    step.call(this, [
      { type: 'debug_grant_resources', playerId: 1, resources: { food: 0, wood: 0, stone: 0, gold: 37 } },
      { type: 'debug_kill_entities', playerId: 0, entityIds },
    ]);
  });
  try {
    const run = makeRtsRunner({
      mode: 'rts', seed: 202611, matches: 1, workers: 1, ticks: 3, units: ['archer', 'militia'],
      hp: {}, budget: 100, civs: ['aegis_kingdom', 'aegis_kingdom'], difficulty: 'standard',
    });
    const gold = openingGold('aegis_kingdom');
    expect(run(0)).toEqual({ outcome: 'limitDraw', ticks: 3, aRemaining: 0, bRemaining: 0, aGold: gold, bGold: gold + 37 });
  } finally {
    spy.mockRestore();
  }
});

it('propagates the watchdog with a global fixture index, its actual seed and the exact tick', async () => {
  await expect(runBatch({ ...strict, ticks: 3, workers: 2 }, undefined, { start: 2, end: 4 }))
    .rejects.toThrow(/--ticks.*index=[23] seed=202612 tick=3/);
});

it('accepts official victory at the watchdog boundary and rejects a provable deadlock without a cap', () => {
  const create = SimEngine.forSettlement;
  const spy = vi.spyOn(SimEngine, 'forSettlement');
  try {
    spy.mockImplementationOnce((registry, init) => create(registry, { ...init, map: {
      ...init.map, playerStarts: [], placements: [{ defId: 'militia', ownerId: 0, tileX: 10, tileY: 10, facingMilliDeg: 0 }],
    } }));
    expect(makeRtsRunner({ ...strict, ticks: 1 })(0)).toEqual({
      outcome: 'a', ticks: 1, aRemaining: 1, bRemaining: 0,
      aGold: openingGold(strict.civs[0]), bGold: openingGold(strict.civs[1]),
    });
    spy.mockImplementationOnce((registry, init) => create(registry, { ...init, map: {
      ...init.map, playerStarts: [], placements: [],
    } }));
    expect(() => makeRtsRunner(strict)(0)).toThrow(/双方都已战败.*index=0 seed=202611 tick=1/);
  } finally {
    spy.mockRestore();
  }
});

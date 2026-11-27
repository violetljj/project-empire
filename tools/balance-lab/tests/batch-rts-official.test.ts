import { expect, it, vi } from 'vitest';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { makeRtsRunner } from '../src/batch/engine.js';

it('runs simultaneous elimination to the time limit when the engine declares no game_over', () => {
  const step = SimEngine.prototype.step;
  const spy = vi.spyOn(SimEngine.prototype, 'step').mockImplementationOnce(function (this: SimEngine) {
    const entityIds = [...this.entities.values()].filter(e => e.ownerId === 0 || e.ownerId === 1).map(e => e.id);
    step.call(this, [{ type: 'debug_kill_entities', playerId: 0, entityIds }]);
  });
  try {
    const run = makeRtsRunner({
      mode: 'rts', seed: 202611, matches: 1, workers: 1, ticks: 3, units: ['archer', 'militia'],
      hp: {}, budget: 100, civs: ['aegis_kingdom', 'aegis_kingdom'], difficulty: 'standard',
    });
    expect(run(0)).toEqual({ outcome: 'limitDraw', ticks: 3, aRemaining: 0, bRemaining: 0 });
  } finally {
    spy.mockRestore();
  }
});

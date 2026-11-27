import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { formatEconomyReport, runEconomyExperiment } from '../src/economy.js';

it('keeps the same ordered results and report when the number of workers changes', async () => {
  const civilizations = BASE_CONTENT_PACK.civilizations.slice(0, 2).reverse();
  const pack = { ...BASE_CONTENT_PACK, civilizations };
  const config = { ticks: 12, difficulty: 'grandmaster' } as const;
  const serial = await runEconomyExperiment(pack, { ...config, workers: 1 });
  const parallel = await runEconomyExperiment(pack, { ...config, workers: 2 });
  expect(JSON.stringify(parallel)).toBe(JSON.stringify(serial));
  expect(formatEconomyReport(parallel)).toBe(formatEconomyReport(serial));
  expect(parallel.civilizations.map(row => row.civId)).toEqual(civilizations.map(civ => civ.id).sort());
  for (const row of parallel.civilizations) {
    const civ = civilizations.find(civ => civ.id === row.civId)!;
    const workers = civ.startingUnits.find(unit => unit.defId === 'villager')!.count;
    expect(row.workerTicks).toBe(config.ticks * workers);
    expect(row.idleWorkerTicks).toBeGreaterThanOrEqual(workers);
    expect(row.idleWorkerTicks).toBeLessThanOrEqual(row.workerTicks);
    expect(row.feudalSeconds).toBeNull();
    expect(row.castleSeconds).toBeNull();
  }
});

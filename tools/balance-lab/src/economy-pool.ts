import { Worker } from 'node:worker_threads';
import type { AIDifficulty } from '../../../packages/contracts/src/ai.js';
import type { ContentPack } from '../../../packages/contracts/src/content.js';
import { ContentRegistry } from '../../../packages/data/src/registry.js';
import type { EconomyRow, TimedEconomy } from './economy-simulation.js';

export const economySeed = 1000;

interface EconomyOptions {
  workers: number;
  ticks: number;
  difficulty: AIDifficulty;
}

export interface EconomyReport {
  seed: number;
  ticks: number;
  difficulty: AIDifficulty;
  civilizations: EconomyRow[];
}

export type Timing = (civId: string, ms: number) => void;

export function makeReport(ticks: number, difficulty: AIDifficulty, measurements: TimedEconomy[], onTiming?: Timing): EconomyReport {
  measurements.sort((a, b) => a.row.civId < b.row.civId ? -1 : a.row.civId > b.row.civId ? 1 : 0);
  for (const { row, elapsedMs } of measurements) onTiming?.(row.civId, elapsedMs);
  return { seed: economySeed, ticks, difficulty, civilizations: measurements.map(m => m.row) };
}

export async function runEconomyExperiment(pack: ContentPack, options: EconomyOptions, onTiming?: Timing): Promise<EconomyReport> {
  const { workers, ticks, difficulty } = options;
  if (!Number.isSafeInteger(workers) || workers < 1) throw new Error('workers must be a positive safe integer');
  const ids = pack.civilizations.map(c => c.id).sort();
  const count = Math.min(workers, ids.length);
  // Let the other isolates load the simulator while the main lane loads its own copy.
  async function local(civIds: string[]) {
    const { simulateEconomies } = await import('./economy-simulation.js');
    return simulateEconomies(new ContentRegistry([pack]), civIds, ticks, difficulty, economySeed);
  }
  if (count <= 1) return makeReport(ticks, difficulty, await local(ids), onTiming);

  // Each lane loads the simulator and generates the map once for its entire batch.
  const batches = Array.from({ length: count }, (_, i) => ids.filter((_, index) => index % count === i));
  const threads: Worker[] = [];
  try {
    const results = batches.slice(1).map(civIds => new Promise<TimedEconomy[]>((resolve, reject) => {
      const thread = new Worker(new URL('./economy-worker.mjs', import.meta.url), {
        workerData: { pack, civIds, ticks, difficulty, seed: economySeed }, execArgv: [],
      });
      threads.push(thread);
      thread.once('message', resolve);
      thread.once('error', reject);
      thread.once('exit', code => reject(new Error(`经济实验线程提前退出 (${code}) · ${civIds.join(', ')}`)));
    }));
    results.push(local(batches[0]!));
    return makeReport(ticks, difficulty, (await Promise.all(results)).flat(), onTiming);
  } finally {
    await Promise.all(threads.map(thread => thread.terminate()));
  }
}

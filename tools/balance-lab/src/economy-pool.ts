import { Worker } from 'node:worker_threads';
import type { AIDifficulty } from '../../../packages/contracts/src/ai.js';
import type { ContentPack } from '../../../packages/contracts/src/content.js';
import { ContentRegistry } from '../../../packages/data/src/registry.js';
import { bundleBatchEntry } from './batch/kernel.js';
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
  if (count <= 1) {
    const { simulateEconomies } = await import('./economy-simulation.js');
    const rows = simulateEconomies(new ContentRegistry([pack]), ids, ticks, difficulty, economySeed);
    return makeReport(ticks, difficulty, rows, onTiming);
  }

  // Bundle the working tree once instead of starting a TS loader per lane.
  // Keep the coordinator free to collect errors and release finished workers.
  const kernel = await bundleBatchEntry("import '../economy-worker.mjs'");
  const batches = Array.from({ length: count }, (_, i) => ids.filter((_, index) => index % count === i));
  const threads: Worker[] = [];
  try {
    const results = batches.map(civIds => new Promise<TimedEconomy[]>((resolve, reject) => {
      const thread = new Worker(kernel, {
        eval: true, workerData: { pack, civIds, ticks, difficulty, seed: economySeed }, execArgv: [],
      });
      threads.push(thread);
      thread.once('message', resolve);
      thread.once('error', reject);
      thread.once('exit', code => reject(new Error(`经济实验线程提前退出 (${code}) · ${civIds.join(', ')}`)));
    }));
    return makeReport(ticks, difficulty, (await Promise.all(results)).flat(), onTiming);
  } finally {
    await Promise.all(threads.map(thread => thread.terminate()));
  }
}

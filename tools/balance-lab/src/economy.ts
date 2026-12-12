import { formatEconomyReport } from './economy-format.js';
import { simulateEconomies, type EconomyRegistry } from './economy-simulation.js';
import { economySeed, makeReport, type Timing } from './economy-pool.js';

export { runEconomyExperiment } from './economy-pool.js';
export { formatEconomyReport } from './economy-format.js';

/** Synchronous API for existing callers with an already resolved registry. */
export function runEconomy(registry: EconomyRegistry, ticks: number, onTiming?: Timing): string {
  const rows = simulateEconomies(registry, [...registry.civilizations.keys()].sort(), ticks, 'standard', economySeed);
  return formatEconomyReport(makeReport(ticks, 'standard', rows, onTiming));
}

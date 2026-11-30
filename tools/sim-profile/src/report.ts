import { stages, type Stage } from './clock.js';

export const TICK_BUDGET_MS = 12.5;
const UNIT_BUCKET_SIZE = 25;

export interface Distribution {
  meanMs: number;
  p50Ms: number;
  p99Ms: number;
  maxMs: number;
}

export function distribution(values: ArrayLike<number>): Distribution {
  const sorted = Array.from(values).sort((a, b) => a - b);
  const quantile = (q: number) => sorted[Math.ceil(q * sorted.length) - 1] ?? 0;
  return { meanMs: sorted.reduce((sum, value) => sum + value, 0) / sorted.length,
    p50Ms: quantile(0.5), p99Ms: quantile(0.99), maxMs: sorted.at(-1) ?? 0 };
}

export function summarizeStages(samples: Float64Array, ticks: number): Record<Stage, Distribution> {
  return Object.fromEntries(stages.map((stage, index) => [stage, distribution(
    Array.from({ length: ticks }, (_, tick) => samples[tick * stages.length + index]!),
  )])) as Record<Stage, Distribution>;
}

export function summarizeTicks(timings: Float64Array, units: Uint32Array) {
  const total = distribution(timings);
  const congested = timings.filter(ms => ms > TICK_BUDGET_MS).length;
  const buckets = new Map<number, number[]>();
  for (const [index, ms] of timings.entries()) {
    const bucket = Math.floor(units[index]! / UNIT_BUCKET_SIZE) * UNIT_BUCKET_SIZE;
    const list = buckets.get(bucket);
    if (list) list.push(ms);
    else buckets.set(bucket, [ms]);
  }
  return {
    total,
    budget: { msPerTick: TICK_BUDGET_MS, overBudgetTicks: congested, fractionWithin: 1 - congested / timings.length,
      measuredTicksPerSecond: 1000 / total.meanMs, p99Within: total.p99Ms <= TICK_BUDGET_MS },
    units: { min: units.reduce((min, count) => Math.min(min, count), Infinity),
      max: units.reduce((max, count) => Math.max(max, count), 0),
      mean: units.reduce((sum, count) => sum + count, 0) / units.length },
    unitCurve: [...buckets.entries()].sort(([a], [b]) => a - b).map(([fromUnits, times]) => ({
      fromUnits, toUnits: fromUnits + UNIT_BUCKET_SIZE - 1, ticks: times.length, ...distribution(times),
    })),
  };
}

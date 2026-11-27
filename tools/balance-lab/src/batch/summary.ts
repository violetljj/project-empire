import { outcomes, type BatchResult, type BatchSummary } from './types.js';
export type { BatchSummary } from './types.js';

export function emptySummary(): BatchSummary {
  return {
    counts: { a: 0, b: 0, draw: 0, limitA: 0, limitB: 0, limitDraw: 0 },
    firstIndex: {}, ticks: 0, aRemaining: 0, bRemaining: 0, checksum: 0,
  };
}

function addGold(summary: BatchSummary, samples: number, a: number, b: number): void {
  const gold = summary.gold ??= { samples: 0, a: 0, b: 0 };
  gold.samples += samples;
  gold.a += a;
  gold.b += b;
}

export function addResult(summary: BatchSummary, index: number, result: BatchResult): void {
  const { outcome, ticks, aRemaining, bRemaining } = result;
  summary.counts[outcome]++;
  summary.firstIndex[outcome] = Math.min(summary.firstIndex[outcome] ?? index, index);
  summary.ticks += ticks;
  summary.aRemaining += aRemaining;
  summary.bRemaining += bRemaining;
  if (result.aGold !== undefined && result.bGold !== undefined) {
    addGold(summary, 1, result.aGold, result.bGold);
  }
  // Hash the indexed result before aggregating. Addition modulo 2^32 keeps
  // dynamic worker scheduling out of this result signature.
  let hash = Math.imul(index ^ 2166136261, 16777619);
  for (const value of [outcomes.indexOf(outcome), ticks, aRemaining, bRemaining]) {
    hash = Math.imul(hash ^ value, 16777619);
  }
  summary.checksum = (summary.checksum + (hash >>> 0)) >>> 0;
}

export function mergeSummary(total: BatchSummary, part: BatchSummary): void {
  for (const outcome of outcomes) {
    total.counts[outcome] += part.counts[outcome];
    const first = part.firstIndex[outcome];
    if (first !== undefined) total.firstIndex[outcome] = Math.min(total.firstIndex[outcome] ?? first, first);
  }
  total.ticks += part.ticks;
  total.aRemaining += part.aRemaining;
  total.bRemaining += part.bRemaining;
  if (part.gold) addGold(total, part.gold.samples, part.gold.a, part.gold.b);
  total.checksum = (total.checksum + part.checksum) >>> 0;
}

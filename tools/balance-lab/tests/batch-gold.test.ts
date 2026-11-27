import { expect, it } from 'vitest';
import { batchReport, checkSummary, compareBatch } from '../src/batch/report.js';
import { addResult, emptySummary, mergeSummary } from '../src/batch/summary.js';
import type { BatchConfig } from '../src/batch/types.js';

const config: BatchConfig = {
  mode: 'rts', matches: 2, seed: 42, ticks: 100, workers: 1, civs: ['aegis_kingdom', 'steppe_khanate'],
  difficulty: 'standard', hp: {}, budget: 100, units: ['archer', 'militia'],
};
const result = { outcome: 'limitA', ticks: 100, aRemaining: 3, bRemaining: 2 } as const;

it('combines measured RTS stockpiles without treating missing legacy samples as zero', () => {
  const first = emptySummary(), second = emptySummary(), legacy = emptySummary();
  addResult(first, 0, { ...result, aGold: 0, bGold: 91 });
  addResult(second, 1, { ...result, aGold: 73, bGold: 16 });
  addResult(legacy, 1, result);
  const mixed = emptySummary();
  mergeSummary(mixed, first);
  mergeSummary(mixed, legacy);
  expect(mixed.gold).toEqual({ samples: 1, a: 0, b: 91 });
  mergeSummary(first, second);
  expect(first.gold).toEqual({ samples: 2, a: 73, b: 107 });
  expect(first.checksum).toEqual(mixed.checksum);
  const current = batchReport(config, first);
  expect(compareBatch(mixed, current)).toEqual([]);
  expect(compareBatch({ ...mixed, gold: undefined }, current)).toEqual([]);
  expect(compareBatch({ ...first, gold: { samples: 2, a: 74, b: 107 } }, current)).toEqual(['A 期末黄金总量  74 → 73']);
  expect(() => checkSummary({ ...first, gold: { samples: 3, a: 73, b: 107 } }, 2)).toThrow(/黄金/);
});

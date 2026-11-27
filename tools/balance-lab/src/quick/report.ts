import { randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import type { QuickCase } from './types.js';

export interface QuickReport {
  version: 1;
  fixture: {
    scenario: string;
    combat?: { units: string[]; budget: number };
    duel?: { seed: number; ticks: number };
  };
  hpOverrides: Record<string, number>;
  cases: QuickCase[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function hasNumericMetrics(value: unknown): value is Record<string, number> {
  return isRecord(value) && Object.values(value).every(n => typeof n === 'number' && Number.isFinite(n));
}

export async function loadBaseline(path: string, fixture: QuickReport['fixture']): Promise<QuickReport> {
  const data: unknown = JSON.parse(await readFile(path, 'utf8'));
  if (!isRecord(data) || data.version !== 1 || !Array.isArray(data.cases) || !hasNumericMetrics(data.hpOverrides)) {
    throw new Error('基线不是 sim:quick v1 报告');
  }
  if (!isDeepStrictEqual(data.fixture, fixture)) throw new Error('基线赛程不一致，请核对场景、兵种顺序、预算、种子和时长');
  const cases = data.cases.map((row: unknown): QuickCase => {
    if (!isRecord(row) || typeof row.id !== 'string' || !hasNumericMetrics(row.metrics) ||
        !Array.isArray(row.failures) || !row.failures.every((s: unknown) => typeof s === 'string')) {
      throw new Error('基线含有无效场景或指标');
    }
    return { id: row.id, metrics: row.metrics, failures: row.failures };
  });
  return { version: 1, fixture, hpOverrides: data.hpOverrides, cases };
}

export function compareCases(before: QuickCase[], after: QuickCase[]): string[] {
  const previous = new Map(before.map(row => [row.id, row]));
  const currentIds = new Set(after.map(row => row.id));
  if (previous.size !== before.length || currentIds.size !== after.length ||
      previous.size !== currentIds.size || after.some(row => !previous.has(row.id))) {
    throw new Error('两次运行的场景 ID 不一致');
  }
  const lines: string[] = [];
  for (const row of after) {
    const old = previous.get(row.id)!;
    if (!isDeepStrictEqual(Object.keys(old.metrics).sort(), Object.keys(row.metrics).sort())) {
      throw new Error(`${row.id} 的指标集合已变化，请重新生成基线`);
    }
    for (const [key, value] of Object.entries(row.metrics)) {
      const original = old.metrics[key]!;
      if (original === value) continue;
      const delta = Number((value - original).toFixed(4));
      lines.push(`  ${row.id}  ${key}: ${original} → ${value} (${delta > 0 ? '+' : ''}${delta})`);
    }
    if (!isDeepStrictEqual(old.failures, row.failures)) {
      lines.push(`  ${row.id}  checks: ${old.failures.join(', ') || 'PASS'} → ${row.failures.join(', ') || 'PASS'}`);
    }
  }
  return lines;
}

export async function writeJsonReport(path: string, report: object): Promise<void> {
  await mkdir(dirname(path), { recursive: true });
  const temp = path + '.' + randomUUID() + '.tmp';
  try {
    await writeFile(temp, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
    await rename(temp, path);
  } finally {
    await rm(temp, { force: true });
  }
}

export function saveReport(path: string, report: QuickReport): Promise<void> {
  return writeJsonReport(path, report);
}

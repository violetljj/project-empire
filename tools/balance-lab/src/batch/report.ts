import { readFile } from 'node:fs/promises';
import { isDeepStrictEqual } from 'node:util';
import { writeJsonReport } from '../quick/report.js';
import { outcomes, type BatchConfig, type BatchSummary, type Outcome } from './types.js';

export function scheduleConfig(config: BatchConfig) {
  const { mode, matches, seed, ticks, civs, difficulty, units, budget } = config;
  const base = { matches, seed, ticks };
  return mode === 'rts' ? { mode, ...base, civs, difficulty, ...(config.untilVictory && { untilVictory: true as const }) }
    : { mode, ...base, units, budget };
}

export function batchReport(config: BatchConfig, summary: BatchSummary) {
  if (config.untilVictory) checkOfficialOnly(summary);
  return { version: 1 as const, fixture: scheduleConfig(config), hp: config.hp, summary };
}

export function checkOfficialOnly(summary: BatchSummary): void {
  const { limitA, limitB, limitDraw } = summary.counts;
  if (limitA || limitB || limitDraw) throw new Error('自然终局报告包含到时未完赛的对局');
}

type BatchReport = ReturnType<typeof batchReport>;

export function saveBatchReport<T extends BatchReport>(path: string, report: T): Promise<void> {
  return writeJsonReport(path, report);
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function nonnegativeInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export function checkSummary(value: unknown, matches: number, start = 0): asserts value is BatchSummary {
  if (!record(value) || !record(value.counts) || !record(value.firstIndex) ||
      !nonnegativeInteger(value.checksum) || value.checksum > 0xffffffff ||
      ![value.ticks, value.aRemaining, value.bRemaining].every(nonnegativeInteger)) {
    throw new Error('批次报告的汇总数据无效');
  }
  const counts = value.counts;
  let total = 0;
  for (const outcome of outcomes) {
    const count = counts[outcome];
    if (!nonnegativeInteger(count)) throw new Error(`批次报告的 ${outcome} 计数无效`);
    total += count;
  }
  if (total !== matches) throw new Error(`批次报告记录了 ${total} 局，赛程要求 ${matches} 局`);
  const gold = value.gold;
  if (gold !== undefined && (!record(gold) || !nonnegativeInteger(gold.samples) || gold.samples < 1 ||
      gold.samples > matches || !nonnegativeInteger(gold.a) || !nonnegativeInteger(gold.b))) {
    throw new Error('批次报告的期末黄金或样本数无效');
  }
  for (const [outcome, index] of Object.entries(value.firstIndex)) {
    if (!Object.hasOwn(counts, outcome) || !nonnegativeInteger(index) || index < start || index >= start + matches) {
      throw new Error('批次报告的样例对局编号无效');
    }
  }
}

const outcomeLabels: Record<Outcome, string> = {
  a: 'A 正式胜', b: 'B 正式胜', draw: '正式平局',
  limitA: 'A 到时领先', limitB: 'B 到时领先', limitDraw: '到时同分',
};

const averages = { ticks: '平均 ticks', aRemaining: 'A 平均生还', bRemaining: 'B 平均生还' } as const;

export async function readBatchBaseline(path: string, fixture: BatchReport['fixture']): Promise<BatchSummary> {
  const input: unknown = JSON.parse(await readFile(path, 'utf8'));
  if (!record(input) || input.version !== 1 || !record(input.hp) ||
      !Object.values(input.hp).every(hp => nonnegativeInteger(hp) && hp > 0)) {
    throw new Error('基线不是有效的 sim:batch v1 报告');
  }
  if (!isDeepStrictEqual(input.fixture, fixture) || input.shard !== undefined) {
    throw new Error('批次赛程不一致，请核对模式、局数、种子、时限、对阵和配置');
  }
  const before = input.summary;
  checkSummary(before, fixture.matches);
  if (fixture.mode === 'rts' && fixture.untilVictory) checkOfficialOnly(before);
  return before;
}

export function compareBatch(before: BatchSummary, current: BatchReport): string[] {
  const matches = current.fixture.matches;
  const after = current.summary;
  checkSummary(after, matches);
  const lines: string[] = [];
  for (const outcome of outcomes) {
    if (before.counts[outcome] !== after.counts[outcome]) {
      lines.push(`${outcomeLabels[outcome]}  ${before.counts[outcome]} → ${after.counts[outcome]}`);
    }
  }
  for (const key of ['ticks', 'aRemaining', 'bRemaining'] as const) {
    if (before[key] === after[key]) continue;
    const oldMean = Number((before[key] / matches).toFixed(4));
    const newMean = Number((after[key] / matches).toFixed(4));
    const detail = oldMean === newMean ? `（总数 ${before[key]} → ${after[key]}）` : '';
    lines.push(`${averages[key]}  ${oldMean} → ${newMean}${detail}`);
  }
  if (before.gold?.samples === matches && after.gold?.samples === matches) {
    for (const side of ['a', 'b'] as const) {
      if (before.gold[side] === after.gold[side]) continue;
      lines.push(`${side.toUpperCase()} 期末黄金总量  ${before.gold[side]} → ${after.gold[side]}`);
    }
  }
  if (before.checksum !== after.checksum) {
    const hex = (checksum: number) => checksum.toString(16).padStart(8, '0');
    lines.push(`逐局结果指纹  ${hex(before.checksum)} → ${hex(after.checksum)}`);
  }
  return lines;
}

import { readFile } from 'node:fs/promises';
import { isDeepStrictEqual } from 'node:util';
import { AIDifficultySchema } from '../../../../packages/contracts/src/ai.js';
import { type batchReport, checkOfficialOnly, checkSummary } from './report.js';
import { emptySummary, mergeSummary } from './summary.js';
import { outcomes } from './types.js';

type BatchReport = ReturnType<typeof batchReport>;
export interface ShardRange { start: number; end: number }
export type MergedBatchReport = BatchReport & { sourceDigest: string };
export type BatchShardReport = MergedBatchReport & { shard: ShardRange };

function integer(value: unknown, min = 0): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= min;
}

/** Half-open range of global match indices. An odd final match keeps its own seed. */
export function shardRange(matches: number, spec: string): ShardRange {
  const match = /^([1-9]\d*)\/([1-9]\d*)$/.exec(spec);
  if (!integer(matches, 1) || !match) throw new Error('分片使用 1/4 这样的编号，赛程须至少包含一局');
  const index = Number(match[1]), total = Number(match[2]);
  const seeds = Math.ceil(matches / 2);
  if (!integer(index, 1) || !integer(total, 1) || index > total || total > seeds) {
    throw new Error(`分片编号或数量无效：${spec}，本赛程共有 ${seeds} 个种子`);
  }
  const size = Math.floor(seeds / total), extra = seeds % total;
  const boundary = (i: number) => Math.min(matches, 2 * (size * i + Math.min(i, extra)));
  return { start: boundary(index - 1), end: boundary(index) };
}

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function pair(value: unknown): value is [string, string] {
  return Array.isArray(value) && value.length === 2 && value.every(s => typeof s === 'string' && s.length > 0);
}

function isFixture(value: unknown): value is BatchReport['fixture'] {
  if (!record(value) || !integer(value.matches, 1) || !integer(value.seed) || value.seed > 0xffffffff) return false;
  if (value.untilVictory !== undefined && !(value.untilVictory === true && value.mode === 'rts')) return false;
  if (!integer(value.ticks, 1) && !(value.untilVictory === true && value.ticks === null)) return false;
  if (value.mode === 'rts') return pair(value.civs) && AIDifficultySchema.safeParse(value.difficulty).success;
  return (value.mode === 'skirmish' || value.mode === 'engine') && pair(value.units) && integer(value.budget, 1);
}

function isHp(value: unknown): value is Record<string, number> {
  return record(value) && Object.entries(value).every(([id, hp]) => id.length > 0 && integer(hp, 1));
}

function readShard(input: unknown): BatchShardReport {
  if (!record(input) || input.version !== 1 || !isFixture(input.fixture) || !isHp(input.hp)) {
    throw new Error('不是有效的 sim:batch v1 分片报告');
  }
  if (!record(input.shard)) throw new Error('缺少 shard 区间，不能将整批报告当作分片');
  if (typeof input.sourceDigest !== 'string' || !/^[a-f0-9]{64}$/.test(input.sourceDigest)) {
    throw new Error('分片缺少有效的源码摘要 sourceDigest');
  }
  const { start, end } = input.shard;
  const { matches } = input.fixture;
  if (!integer(start) || !integer(end, 1) || start >= end || end > matches ||
      start % 2 !== 0 || (end !== matches && end % 2 !== 0)) {
    throw new Error('分片区间越界、为空或拆开了同一种子的换边对局');
  }
  const summary = input.summary;
  checkSummary(summary, end - start, start);
  if (input.fixture.mode === 'rts' && input.fixture.untilVictory) checkOfficialOnly(summary);
  const indexSet = new Set(Object.values(summary.firstIndex));
  if (Object.keys(summary.counts).length !== outcomes.length ||
      outcomes.some(key => (summary.counts[key] > 0) !== Object.hasOwn(summary.firstIndex, key)) ||
      Object.keys(summary.firstIndex).length !== indexSet.size || !indexSet.has(start)) {
    throw new Error('分片样例编号须与出现的结果对应，且从分片的全局起始编号算起');
  }
  return { version: 1, fixture: input.fixture, hp: input.hp, summary, sourceDigest: input.sourceDigest, shard: { start, end } };
}

export async function mergeShardFiles(paths: string[]): Promise<MergedBatchReport> {
  if (!paths.length) throw new Error('至少需要一份分片报告');
  const ranges: ShardRange[] = [];
  let first: BatchShardReport | undefined;
  const summary = emptySummary();
  for (const path of paths) {
    const input: unknown = JSON.parse(await readFile(path, 'utf8'));
    const report = readShard(input);
    first ??= report;
    if (!isDeepStrictEqual(report.fixture, first.fixture) || !isDeepStrictEqual(report.hp, first.hp)) {
      throw new Error(`分片赛程或生命值覆盖不一致：${path}`);
    }
    if (report.sourceDigest !== first.sourceDigest) throw new Error(`分片源码摘要不一致：${path}`);
    ranges.push(report.shard);
    mergeSummary(summary, report.summary);
  }
  const { fixture, hp, sourceDigest } = first!;
  let next = 0;
  for (const { start, end } of ranges.sort((a, b) => a.start - b.start)) {
    if (start < next) throw new Error(`分片重复或重叠：期望编号 ${next}，收到 ${start}`);
    if (start > next) throw new Error(`缺少分片区间 [${next}, ${start})`);
    next = end;
  }
  if (next !== fixture.matches) throw new Error(`缺少分片区间 [${next}, ${fixture.matches})`);
  checkSummary(summary, fixture.matches);
  return { version: 1, fixture, hp, summary, sourceDigest };
}

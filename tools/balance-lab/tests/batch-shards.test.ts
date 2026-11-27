import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, it } from 'vitest';
import { runBatch } from '../src/batch/pool.js';
import { batchReport, saveBatchReport } from '../src/batch/report.js';
import { mergeShardFiles, shardRange, type BatchShardReport } from '../src/batch/shards.js';
import { makeSkirmish } from '../src/batch/skirmish.js';
import { addResult, emptySummary } from '../src/batch/summary.js';
import type { BatchConfig } from '../src/batch/types.js';

const config: BatchConfig = {
  mode: 'skirmish', matches: 7, seed: 51, ticks: 200, workers: 1, units: ['archer', 'militia'],
  budget: 160, hp: { militia: 44 }, civs: ['aegis_kingdom', 'steppe_khanate'], difficulty: 'standard',
};

it('keeps mirrored games together across nonempty shards, including the odd last game', () => {
  expect(['1/3', '2/3', '3/3'].map(spec => shardRange(7, spec))).toEqual([
    { start: 0, end: 4 }, { start: 4, end: 6 }, { start: 6, end: 7 },
  ]);
  expect(shardRange(1, '1/1')).toEqual({ start: 0, end: 1 });
  for (const spec of ['0/2', '3/2', '1/5', '1.5/2', '1/0']) expect(() => shardRange(7, spec)).toThrow();
});

it('restores the full batch from unordered shards and rejects gaps, overlaps and incompatible parts', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'empire-batch-shards-'));
  try {
    const run = makeSkirmish(config);
    const reports: BatchShardReport[] = [];
    const paths: string[] = [];
    for (const spec of ['1/3', '2/3', '3/3']) {
      const shard = shardRange(config.matches, spec);
      const summary = emptySummary();
      for (let i = shard.start; i < shard.end; i++) addResult(summary, i, run(i));
      const report = { ...batchReport(config, summary), shard, sourceDigest: 'a'.repeat(64) };
      const path = join(dir, `part-${shard.start}.json`);
      await saveBatchReport(path, { ...report, timing: { batchSeconds: 1 } });
      reports.push(report);
      paths.push(path);
    }
    const full = batchReport(config, await runBatch(config));
    const [head, middle, tail] = paths as [string, string, string];
    expect(await mergeShardFiles([tail, head, middle])).toEqual({ ...full, sourceDigest: 'a'.repeat(64) });
    await expect(mergeShardFiles([head, middle, middle, tail])).rejects.toThrow(/重复或重叠/);
    await expect(mergeShardFiles([head, tail])).rejects.toThrow(/缺少分片/);
    await expect(mergeShardFiles([head, middle])).rejects.toThrow(/缺少分片/);
    const invalid = join(dir, 'invalid.json');
    const part = reports[1]!;
    const outcome = Object.keys(part.summary.firstIndex)[0]!;
    const corrupted = [
      full, { ...part, version: 2 }, { ...part, hp: {} }, { ...part, fixture: { ...part.fixture, ticks: 199 } },
      { ...part, sourceDigest: 'b'.repeat(64) }, { ...part, sourceDigest: undefined },
      { ...part, sourceDigest: 'not-a-digest' }, { ...part, shard: { start: 3, end: 6 } },
      { ...part, summary: full.summary },
      { ...part, summary: { ...part.summary, firstIndex: { ...part.summary.firstIndex, [outcome]: 1 } } },
    ];
    for (const bad of corrupted) {
      await writeFile(invalid, JSON.stringify(bad));
      await expect(mergeShardFiles([head, invalid, tail])).rejects.toThrow();
    }
  } finally {
    await rm(dir, { recursive: true });
  }
});

it('preserves uncapped official-victory schedules and rejects mixed limits or nonterminal counts', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'empire-rts-shards-'));
  try {
    const natural: BatchConfig = { ...config, mode: 'rts', matches: 4, untilVictory: true, ticks: null };
    const write = async (start: number, cfg: BatchConfig, corrupt = false) => {
      const summary = emptySummary();
      for (let i = start; i < start + 2; i++) addResult(summary, i, { outcome: 'a', ticks: 7, aRemaining: 1, bRemaining: 0 });
      const report = { ...batchReport(cfg, summary), shard: { start, end: start + 2 }, sourceDigest: 'a'.repeat(64) };
      if (corrupt) {
        summary.counts.a = 0; summary.counts.limitA = 2;
        summary.firstIndex = { limitA: start };
      }
      const path = join(dir, String(start) + '.json');
      await saveBatchReport(path, report);
      return path;
    };
    const first = await write(0, natural);
    const second = await write(2, natural);
    expect((await mergeShardFiles([first, second])).fixture).toMatchObject({ untilVictory: true, ticks: null });
    await write(2, { ...natural, ticks: 500 });
    await expect(mergeShardFiles([first, second])).rejects.toThrow(/分片赛程/);
    await write(2, { ...natural, ticks: 500, untilVictory: false });
    await expect(mergeShardFiles([first, second])).rejects.toThrow(/分片赛程/);
    await write(2, natural, true);
    await expect(mergeShardFiles([first, second])).rejects.toThrow(/未完赛/);
  } finally {
    await rm(dir, { recursive: true });
  }
});

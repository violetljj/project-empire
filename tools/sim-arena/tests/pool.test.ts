import { availableParallelism } from 'node:os';
import { expect, it } from 'vitest';
import { options } from '../src/options.js';
import { runFixtures } from '../src/pool.js';

it('reserves two available CPUs by default and respects the eight-lane ceiling and fixture count', () => {
  const args = ['--matches', '24'];
  expect(options(args)?.workers).toBe(Math.min(8, Math.max(1, availableParallelism() - 2)));
  expect(options([...args, '--workers', '18'])?.workers).toBe(8);
  expect(options([...args, '--workers', '5'])?.workers).toBe(5);
  expect(options(['--matches', '2', '--workers', '18'])?.workers).toBe(2);
});

it('reports each completed match and preserves fixture order across worker counts', async () => {
  const { jobs } = options(['--matches', '2', '--ticks', '1', '--size', '48', '--fast'])!;
  const hashes: number[][] = [];
  for (const lanes of [1, 2]) {
    const progress: { count: number; index: number; ticks: number }[] = [];
    const results = await runFixtures(jobs, lanes, (count, match) => {
      progress.push({ count, index: match.index, ticks: match.ticksPlayed });
    });
    expect(progress.map(row => row.count)).toEqual([1, 2]);
    expect(progress.map(row => row.index).sort()).toEqual([0, 1]);
    expect(progress.map(row => row.ticks)).toEqual([1, 1]);
    expect(results.map(match => match.index)).toEqual([0, 1]);
    hashes.push(results.map(match => match.finalHash));
  }
  expect(hashes[1]).toEqual(hashes[0]);
}, 20_000);

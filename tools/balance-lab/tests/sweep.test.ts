import { expect, it } from 'vitest';
import { runBatch } from '../src/batch/pool.js';
import { parseSweep } from '../src/batch/sweep-args.js';
import { runSweep } from '../src/batch/sweep.js';
import type { BatchConfig } from '../src/batch/types.js';

async function compareStandalone(args: string[], points?: number[]) {
  const { config } = parseSweep(args)!;
  const { axis, ...base } = config;
  const report = await runSweep(config);
  let next = axis.from;
  for (const band of report.bands) {
    expect(band.from).toBe(next);
    expect(band.to).toBeGreaterThanOrEqual(next);
    next = band.to + 1;
  }
  expect(next).toBe(axis.to + 1);
  for (const value of points ?? Array.from({ length: axis.to - axis.from + 1 }, (_, i) => i + axis.from)) {
    const variant = axis.kind === 'budget' ? { budget: value } : { hp: { ...base.hp, [axis.unit]: value } };
    const fixture: BatchConfig = { ...base, ...variant, workers: 1, civs: ['', ''], difficulty: 'standard' };
    expect(report.bands.find(b => b.from <= value && b.to >= value)!.summary).toEqual(await runBatch(fixture));
  }
  return report;
}

it('rescoring timeouts can split one hits-to-kill band', async () => {
  const report = await compareStandalone(['--units', 'knight,templar_paladin', '--hp', 'knight=144:154', '--matches', '512'],
    [144, 148, 154]);
  expect(report.evaluated).toBe(1);
  expect(report.bands.length).toBeGreaterThan(1);
});

it('handles a variable defender, projectile impacts, and the same unit on both sides', async () => {
  await compareStandalone(['--units', 'archer,militia', '--hp', 'militia=44:46', '--hp', 'archer=36', '--matches', '5']);
  await compareStandalone(['--units', 'archer,archer', '--hp', 'archer=29:31', '--matches', '7', '--budget', '1']);
});

it('groups whole squads at the floor, normal cost step and cap without changing the real engine', async () => {
  const report = await compareStandalone(['--budget', '1:4000', '--matches', '1', '--ticks', '3'], [1, 119, 120, 1199, 1200, 2700, 4000]);
  expect(report.bands.at(-1)).toMatchObject({ from: 2700, to: 4000, aCount: 20, bCount: 20 });
  await compareStandalone(['--mode', 'engine', '--budget', '119:121', '--matches', '2', '--ticks', '40']);
});

it('rejects ambiguous, reversed, unsupported or absent ranges', () => {
  for (const args of [[], ['--hp', 'knight=9:1'], ['--mode', 'engine', '--hp', 'knight=1:3'],
    ['--budget', '1:2', '--hp', 'knight=1:3'], ['--hp', 'militia=1:3'], ['--budget', '1:2:3']]) {
    expect(() => parseSweep(args)).toThrow();
  }
});

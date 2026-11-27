import { performance } from 'node:perf_hooks';
import { resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { compareCases, loadBaseline, saveReport, type QuickReport } from './report.js';
import type { QuickCase } from './types.js';

const help = `pnpm sim:quick [all|combat|nav|ai|duel] [选项]
  all     运行 combat、nav、ai（默认）
  combat  等预算换边交战，可用 --units spearman,knight --budget 600（默认值）
          --hp knight=150 可按兵种重复；未提供 --compare 时自动与原生命值对照
  nav     12 名长枪兵穿过偏置门洞
  ai      比较宗师 AI 发现敌枪兵前后的增援选择
  duel    标准难度两局换边，--seed 202611 --ticks 600（默认值）
  --json 文件        写入本次完整报告
  --compare 文件     与同配置的基线报告逐项比较
  --expect-same      对比出现差异时返回失败；配合 --compare 或 --hp 使用`;

function integer(value: string, option: string, minimum = 1): number {
  const n = Number(value);
  if (!value.trim() || !Number.isSafeInteger(n) || n < minimum) {
    throw new Error(`--${option} 需要大于等于 ${minimum} 的整数`);
  }
  return n;
}

function parseHp(entries: string[]): Record<string, number> {
  const overrides = new Map<string, number>();
  for (const entry of entries) {
    const match = /^([^=\s]+)=([0-9]+)$/.exec(entry);
    if (!match) throw new Error('--hp 格式为 兵种ID=正整数，例如 knight=150');
    const id = match[1]!;
    if (overrides.has(id)) throw new Error(`--hp 重复指定了 ${id}`);
    overrides.set(id, integer(match[2]!, 'hp'));
  }
  return Object.fromEntries(overrides);
}

async function main(): Promise<void> {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      units: { type: 'string' }, budget: { type: 'string' }, hp: { type: 'string', multiple: true },
      seed: { type: 'string' }, ticks: { type: 'string' },
      json: { type: 'string' }, compare: { type: 'string' }, 'expect-same': { type: 'boolean' },
      help: { type: 'boolean', short: 'h' },
    },
  });
  if (values.help) { console.log(help); return; }
  const scenario = positionals[0] ?? 'all';
  if (positionals.length > 1 || !['all', 'combat', 'nav', 'ai', 'duel'].includes(scenario)) {
    throw new Error('请选择一个场景：all、combat、nav、ai 或 duel');
  }
  const combat = scenario === 'all' || scenario === 'combat';
  if (!combat && (values.units !== undefined || values.budget !== undefined || values.hp !== undefined)) {
    throw new Error('--units、--budget、--hp 仅用于 combat 或 all');
  }
  if (scenario !== 'duel' && (values.seed !== undefined || values.ticks !== undefined)) {
    throw new Error('--seed、--ticks 仅用于 duel');
  }
  for (const option of ['json', 'compare'] as const) {
    if (values[option] !== undefined && !values[option].trim()) throw new Error(`--${option} 需要文件路径`);
  }
  if (values.json && values.compare && resolve(values.json) === resolve(values.compare)) {
    throw new Error('请分别指定基线与输出文件');
  }
  if (values['expect-same'] && !values.compare && !values.hp?.length) {
    throw new Error('--expect-same 需要 --compare 基线或 --hp 对照');
  }

  const fixture: QuickReport['fixture'] = { scenario };
  if (combat) {
    fixture.combat = {
      units: (values.units ?? 'spearman,knight').split(',').map(id => id.trim()),
      budget: integer(values.budget ?? '600', 'budget'),
    };
  }
  if (scenario === 'duel') {
    fixture.duel = { seed: integer(values.seed ?? '202611', 'seed', 0), ticks: integer(values.ticks ?? '600', 'ticks') };
  }
  const hpOverrides = parseHp(values.hp ?? []);
  const baseline = values.compare ? await loadBaseline(values.compare, fixture) : undefined;
  const started = performance.now();
  const cases: QuickCase[] = [];
  let unmodified: QuickCase[] | undefined;
  if (fixture.combat) {
    const { runCombat } = await import('./combat.js');
    const { units, budget } = fixture.combat;
    cases.push(...runCombat(units, budget, hpOverrides));
    if (values.hp?.length && !baseline) unmodified = runCombat(units, budget);
  }
  if (scenario === 'nav' || scenario === 'ai' || scenario === 'all') {
    const { runAi, runNav } = await import('./algorithms.js');
    const algorithms: QuickCase[] = [];
    if (scenario !== 'ai') algorithms.push(...runNav());
    if (scenario !== 'nav') algorithms.push(...runAi());
    cases.push(...algorithms);
    // HP overrides only affect combat. The algorithm fixtures use their own base registry.
    unmodified?.push(...algorithms);
  }
  if (fixture.duel) {
    const { runDuel } = await import('./duel.js');
    cases.push(...runDuel(fixture.duel.seed, fixture.duel.ticks));
  }

  for (const row of cases) {
    console.log(`${row.failures.length ? 'FAIL' : 'PASS'} ${row.id}  ${Object.entries(row.metrics).map(([k, v]) => `${k}=${v}`).join(' ')}`);
    for (const failure of row.failures) console.error(`  ${failure}`);
  }
  const previous = baseline?.cases ?? unmodified;
  const differences = previous ? compareCases(previous, cases) : [];
  if (previous) {
    console.log(`对比${baseline ? '文件基线' : '原生命值'}，${differences.length} 项差异`);
    for (const line of differences) console.log(line);
  }
  if (values.json) await saveReport(values.json, { version: 1, fixture, hpOverrides, cases });
  const failed = cases.filter(row => row.failures.length).length;
  console.error(`[sim:quick] ${scenario} · ${cases.length} 个用例 · ${failed} 项失败 · ${(performance.now() - started).toFixed(1)} ms`);
  if (values['expect-same'] && differences.length) {
    console.error(`[sim:quick] --expect-same 要求指标相同，本次发现 ${differences.length} 项差异`);
    process.exitCode = 1;
  }
  if (failed) process.exitCode = 1;
}

try {
  await main();
} catch (error) {
  console.error('[sim:quick]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}

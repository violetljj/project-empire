import { SIM_TPS } from '../../../packages/contracts/src/primitives.js';
import { resourceTypes, simulateEconomies, total, type EconomyRegistry } from './economy-simulation.js';
import { economySeed, makeReport, type EconomyReport, type Timing } from './economy-pool.js';

export { runEconomyExperiment } from './economy-pool.js';

export function formatEconomyReport(report: EconomyReport): string {
  const { ticks, difficulty, civilizations } = report;
  const lines = [
    '## 八文明经济实验',
    '',
    `种子 ${report.seed}，64×64 开阔平原，固定一号出生点。AI 难度 ${difficulty}，各文明保留本族开局单位和资源。每局 ${ticks} ticks（${ticks / SIM_TPS} 游戏秒）。`,
    '',
    '累计入账按食木金石等权统计每笔实际到账，包含被动收入。军力为存活的非采集战斗单位数。闲置率按每步开始时己方存活农工中 action=idle 的人次除以总农工人次。升代以实际到达的游戏秒计，— 表示本局未到达。',
    '',
    '| 文明 | 农民 | 期初库存 | 累计入账 | 入账分项（食/木/金/石） | 期末库存 | 时代 | 人口/上限 | 军力 | 游戏耗时 | 终态哈希 | 闲置农工占比 | 繁荣度档位 | 经济政策 | 到封建（秒） | 到城堡（秒） |',
    '|---|---:|---:|---:|---|---:|---|---:|---:|---:|---|---:|---:|---|---:|---:|',
  ];
  for (const r of civilizations) {
    const cells = [r.displayName, r.workers, total(r.openingResources), total(r.income), resourceTypes.map(k => r.income[k]).join('/'),
      total(r.closingResources), r.ageName, `${r.population}/${r.populationCap}`, r.army, `${ticks / SIM_TPS} s`, '`' + r.stateHash + '`',
      r.idleWorkerPct === null ? '—' : r.idleWorkerPct.toFixed(2) + '%', r.prosperityTier, r.economicPolicyId ?? '—',
      r.feudalSeconds ?? '—', r.castleSeconds ?? '—'];
    lines.push(`| ${cells.join(' | ')} |`);
  }
  const samples = civilizations[0]?.samples ?? [];
  lines.push('', '### 分段发育（累计入账 / 农民数）', '',
    `| 文明 | ${samples.map(s => s.tick + ' tick').join(' | ')} |`, `|---|${samples.map(() => '---:|').join('')}`);
  for (const r of civilizations) lines.push(`| ${r.displayName} | ${r.samples.map(s => s.income + ' / ' + s.workers).join(' | ')} |`);
  return lines.join('\n');
}

/** Synchronous API for existing callers with an already resolved registry. */
export function runEconomy(registry: EconomyRegistry, ticks: number, onTiming?: Timing): string {
  const rows = simulateEconomies(registry, [...registry.civilizations.keys()].sort(), ticks, 'standard', economySeed);
  return formatEconomyReport(makeReport(ticks, 'standard', rows, onTiming));
}

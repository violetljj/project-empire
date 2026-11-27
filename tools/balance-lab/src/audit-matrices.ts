import type { EntityDef } from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/src/index.js';
import { MATCHUP_TICK_LIMIT, simulateMatchups } from './matchups.js';

const FEUDAL = ['militia', 'spearman', 'archer', 'skirmisher', 'scout_cavalry', 'camel_rider', 'eagle_scout', 'nomad_horse_archer'];
const CASTLE = ['knight', 'heavy_crossbowman', 'templar_paladin', 'steppe_mangudai', 'repeater_crossbowman',
  'imperial_camel', 'frost_berserker', 'cataphract', 'jaguar_warrior', 'hand_cannoneer_guard'];

function counterTags(attacker: EntityDef, defender: EntityDef): string[] {
  return attacker.tags.filter(tag => {
    switch (tag) {
      case 'anti_cavalry':
        return defender.tags.includes('cavalry') || (defender.tags.includes('camel') &&
          !!attacker.combat?.weapons.some(w => (w.damageByClass.camel ?? 0) > 0));
      case 'anti_archer': return defender.tags.includes('archer');
      case 'anti_heavy': return defender.tags.some(t => t === 'armored' || t === 'heavy' || t.startsWith('heavy_'));
      default: return false;
    }
  });
}

export function auditAgeMatrix(age: 'feudal' | 'castle', budget: number): string {
  const ids = age === 'feudal' ? FEUDAL : CASTLE;
  const label = age === 'feudal' ? '封建主力' : '城堡主力与特色兵';
  const { forces, rounds } = simulateMatchups(new ContentRegistry([BASE_CONTENT_PACK]), ids, budget);
  const warnings: string[] = [];
  const lines = [
    `### ${label}（${forces.length} 种，${rounds.length} 局）`, '',
    '| 行方（人数／实支） | ' + forces.map(f => f.def.displayName).join(' | ') + ' | 总胜率（胜／平／负） |',
    '| --- | ' + forces.map(() => '---:').join(' | ') + ' | ---: |',
  ];
  for (const row of forces) {
    const played = rounds.filter(r => r.west === row || r.east === row);
    const wins = played.filter(r => r.winner === row).length;
    const losses = played.filter(r => r.winner && r.winner !== row).length;
    const rate = 100 * wins / played.length;
    const cells = forces.map(other => {
      if (row === other) return '—';
      const pair = played.filter(r => r.west === other || r.east === other);
      const w = pair.filter(r => r.winner === row).length;
      const l = pair.filter(r => r.winner === other).length;
      const tags = counterTags(row.def, other.def);
      if (tags.length && w < l) {
        warnings.push(`反制倒挂 · ${row.def.displayName} 对 ${other.def.displayName}（${tags.join('、')}）换边 ${w} 胜 ${pair.length - w - l} 平 ${l} 负。`);
      }
      return `${100 * w / pair.length}%`;
    });
    const record = `${wins}／${played.length - wins - losses}／${losses}`;
    lines.push(`| ${row.def.displayName}（${row.count}／${row.count * row.unitCost}） | ${cells.join(' | ')} | ${rate.toFixed(1)}%（${record}） |`);
    if (rate > 78 || rate < 18) warnings.push(`${rate > 78 ? '偏强' : '偏弱'} · ${row.def.displayName} ${rate.toFixed(1)}%（${record}）。`);
  }
  const timeouts = rounds.filter(r => r.timedOut).length;
  lines.push('', `限时余血判定 ${timeouts}/${rounds.length} 局。胜率高于 78% 或低于 18% 触发告警。`, '',
    ...(warnings.length ? warnings.map(w => '- ' + w) : ['本组未触发告警。']));
  return lines.join('\n');
}

export function matrixReport(budget: number, feudal: string, castle: string): string {
  return [
    '## 3. 分时代等预算对位矩阵', '',
    `双方各 ${budget} 资源，食木金石等权，购入整兵，沿用实验室 1–20 人边界。每对兵种在 32×32 平地上换边各打一局，无科技、文明加成和微操。表格为行方胜率，平局计入分母，自身不参赛。`,
    `每局最多 ${MATCHUP_TICK_LIMIT} tick，超时按剩余血量占各自初始血量的比例判定。anti_heavy 对应 heavy、heavy_* 或 armored 标签，反骑武器明确带 camel 特攻时也检查骆驼。`, '',
    feudal, '', castle,
  ].join('\n');
}

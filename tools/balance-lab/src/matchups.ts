import { MILLI_TILE, PassabilityDomain, SIM_TPS, type EntityDef, type MapDocument, type SimCommand } from '../../../packages/contracts/src/index.js';
import { ContentRegistry } from '../../../packages/data/src/index.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import type { SimEntity } from '../../../packages/sim/src/types.js';

const MAP_SIZE = 32;
export const MATCHUP_TICK_LIMIT = 800;
const SEED = 1313;
const BASELINE_CIV = 'balance_lab_neutral';
type Catalogue = Pick<ContentRegistry, 'entities' | 'civilizations'>;

interface Force {
  def: EntityDef;
  count: number;
  unitCost: number;
}

interface Round {
  west: Force;
  east: Force;
  westHpPct: number;
  eastHpPct: number;
  winner?: Force;
  timedOut: boolean;
  ticks: number;
}

function chooseForce(registry: Catalogue, id: string, budget: number): Force {
  const def = registry.entities.get(id);
  if (!def) throw new Error(`未知兵种 ${id}`);
  if (def.kind !== 'unit' || !def.combat?.weapons.length || !def.health || !def.locomotion?.speedMilliPerTick ||
      !(def.footprint.passabilityMask & (PassabilityDomain.LAND | PassabilityDomain.AIR))) {
    throw new Error(`${id} 无法参加陆地攻移对局，请选有武器且能在草地移动的单位`);
  }
  const unitCost = def.cost ? def.cost.food + def.cost.wood + def.cost.gold + def.cost.stone : 0;
  if (!Number.isSafeInteger(unitCost) || unitCost <= 0) throw new Error(`${id} 缺少有效的正数单价`);
  return { def, unitCost, count: Math.max(1, Math.min(20, Math.floor(budget / unitCost))) };
}

function baselineRegistry(registry: Catalogue, forces: Force[]): ContentRegistry {
  const civ = registry.civilizations.values().next().value;
  if (!civ) throw new Error('兵种实验需要一个已注册的文明定义');
  // Only the selected base units and an unmodified civilization enter this fixture.
  // The source registry still contains all asymmetric rules for the economy lab.
  return new ContentRegistry([{
    id: 'matchup_lab', displayName: '兵种对位实验', version: '1', dependencies: [],
    entities: forces.map(f => f.def), techs: [], ages: [], triggers: [], mapTemplates: [],
    abilities: [], edicts: [], economicPolicies: [], doctrines: [], prosperityTiers: [],
    civilizations: [{
      ...civ, id: BASELINE_CIV, modifiers: [], hooks: [], startingUnits: [],
      uniqueUnitId: forces[0]!.def.id, uniqueTechIds: [], disabledEntityIds: [], disabledTechIds: [], replacesEntities: {},
    }],
  }]);
}

function lineUp(map: MapDocument, force: Force, side: number): void {
  const frontage = 5;
  for (let i = 0; i < force.count; i++) {
    const rank = Math.floor(i / frontage);
    const inRank = Math.min(frontage, force.count - rank * frontage);
    const westX = 9 - 2 * rank;
    map.placements.push({
      defId: force.def.id, ownerId: side,
      tileX: side === 0 ? westX : MAP_SIZE - 1 - westX,
      tileY: 15 - (inRank - 1) + 2 * (i % frontage), facingMilliDeg: side === 0 ? 0 : 180000,
    });
  }
}

const health = (units: SimEntity[]) => units.reduce((sum, e) => sum + e.hp, 0);

function fight(registry: ContentRegistry, west: Force, east: Force): Round {
  const map: MapDocument = {
    formatVersion: 1, id: 'matchup_flat', name: '平地交战', templateId: 'matchup_flat', seed: SEED,
    width: MAP_SIZE, height: MAP_SIZE, elevation: Array(MAP_SIZE ** 2).fill(1),
    terrain: Array(MAP_SIZE ** 2).fill('grass'), playerStarts: [], placements: [], triggers: [],
  };
  lineUp(map, west, 0);
  lineUp(map, east, 1);
  const engine = new SimEngine(registry, {
    map, seed: SEED,
    players: [0, 1].map(playerId => ({
      playerId, team: playerId, colorIndex: playerId, civId: BASELINE_CIV, name: String(playerId), isAI: false,
    })),
  });
  const sides = [0, 1].map(id => [...engine.entities.values()].filter(e => e.ownerId === id));
  const westMax = health(sides[0]!);
  const eastMax = health(sides[1]!);
  const orders: SimCommand[] = sides.map((side, id) => ({
    type: 'attack_move', playerId: id, entityIds: side.map(e => e.id),
    target: { x: ((id === 0 ? 25 : 6) * MILLI_TILE) + MILLI_TILE / 2, y: 15 * MILLI_TILE + MILLI_TILE / 2 },
  }));
  let westHp = westMax, eastHp = eastMax;
  while (engine.tick < MATCHUP_TICK_LIMIT) {
    engine.step(engine.tick === 0 ? orders : []);
    westHp = health(sides[0]!);
    eastHp = health(sides[1]!);
    // Allow shots already in flight to land even when their source side has been eliminated.
    if ((westHp === 0 || eastHp === 0) && !engine.projectiles.length) break;
  }
  const margin = westHp * eastMax - eastHp * westMax;
  return {
    west, east, winner: margin > 0 ? west : margin < 0 ? east : undefined,
    westHpPct: 100 * westHp / westMax, eastHpPct: 100 * eastHp / eastMax,
    ticks: engine.tick, timedOut: westHp > 0 && eastHp > 0,
  };
}

const percent = (p: number) => `${Number(p.toFixed(1))}%`;
const heat = (wins: number, games: number) => `${wins === games ? '🟩' : wins === 0 ? '🟥' : '🟨'} ${percent(100 * wins / games)}`;
const targets = (a: Force, b: Force) => a.def.tags.some(tag => tag.startsWith('anti_') && b.def.tags.includes(tag.slice(5)));

export function simulateMatchups(registry: Catalogue, unitIds: readonly string[], budget: number) {
  if (!Number.isSafeInteger(budget) || budget <= 0) throw new Error('对位预算须为正整数');
  if (unitIds.length < 2 || new Set(unitIds).size !== unitIds.length) throw new Error('请选择至少两种互不重复的兵种');
  const forces = unitIds.map(id => chooseForce(registry, id, budget));
  const neutral = baselineRegistry(registry, forces);
  const rounds: Round[] = [];
  for (let i = 0; i < forces.length; i++) {
    for (const east of forces.slice(i + 1)) {
      const west = forces[i]!;
      rounds.push(fight(neutral, west, east), fight(neutral, east, west));
    }
  }
  return { forces, rounds };
}

export function runMatchups(registry: Catalogue, unitIds: readonly string[], budget: number): string {
  const { forces, rounds } = simulateMatchups(registry, unitIds, budget);
  const output = [
    '## 等预算兵种克制矩阵', '',
    `双方预算各 ${budget}，食木金石按 1∶1 折算。32×32 平坦草地，无文明加成、科技、建筑或 AI 微操。`,
    `每组以相同阵形交换东西席位及先后实体 ID，各攻移一局。胜率为胜局数除以局数，平局计入分母。限时 ${MATCHUP_TICK_LIMIT} tick，双方尚存时按各自剩余总血量占开局总血量的比例判定，相等记平。`,
    '', '| 行方 ＼ 对手 | ' + forces.map(f => f.def.displayName).join(' | ') + ' | 总胜率（胜／平／负） |',
    '| --- | ' + forces.map(() => '---:').join(' | ') + ' | ---: |',
  ];
  const warnings: string[] = [];
  for (const row of forces) {
    const played = rounds.filter(r => r.west === row || r.east === row);
    const wins = played.filter(r => r.winner === row).length;
    const draws = played.filter(r => !r.winner).length;
    const losses = played.length - wins - draws;
    const winRate = 100 * wins / played.length;
    const cells = forces.map(other => {
      if (row === other) return '—';
      const pair = played.filter(r => r.west === other || r.east === other);
      const rowWins = pair.filter(r => r.winner === row).length;
      const otherWins = pair.filter(r => r.winner === other).length;
      if (targets(row, other) && rowWins < otherWins) {
        warnings.push(`${row.def.displayName} 对 ${other.def.displayName} 的反制标签与实战相悖，换边战绩 ${rowWins} 胜、${otherWins} 负。`);
      }
      return heat(rowWins, pair.length);
    });
    output.push(`| ${row.def.displayName} | ${cells.join(' | ')} | ${percent(winRate)}（${wins}／${draws}／${losses}） |`);
    if (winRate > 85 || winRate < 15) warnings.push(`${row.def.displayName}在所选对位中胜率 ${percent(winRate)}（${played.length} 局，含 ${draws} 平），超出 15%–85% 区间。`);
  }
  output.push('', '### 双方配兵口径', '', '| 兵种 ID | 单价 | 每方上阵 | 实际支出 |', '| --- | ---: | ---: | ---: |');
  for (const { def, unitCost, count } of forces) {
    const limit = unitCost > budget ? '（保底 1 名，超预算）' : Math.floor(budget / unitCost) > 20 ? '（20 名封顶）' : '';
    output.push(`| ${def.displayName} (${def.id}) | ${unitCost} | ${count} | ${count * unitCost}${limit} |`);
  }
  output.push('', '### 换边战报', '', '| 西方 | 东方 | 胜方 | 西方余血 | 东方余血 | 判定 | 模拟耗时 |',
    '| --- | --- | --- | ---: | ---: | --- | ---: |');
  for (const r of rounds) output.push(`| ${r.west.def.displayName} | ${r.east.def.displayName} | ${r.winner?.def.displayName ?? '平局'} | ${percent(r.westHpPct)} | ${percent(r.eastHpPct)} | ${r.timedOut ? '限时血量' : '歼灭'} | ${r.ticks} tick（${r.ticks / SIM_TPS} 秒） |`);
  output.push('', '### 潜在失衡', '', ...warnings.map(s => '- ' + s));
  if (!warnings.length) output.push('所选对位均处于胜率区间内，未观察到反制标签反输。');
  return output.join('\n');
}

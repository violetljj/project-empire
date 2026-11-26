import { performance } from 'node:perf_hooks';
import { ResourceTypeSchema, SIM_TPS, type ResourceBundle } from '../../../packages/contracts/src/primitives.js';
import { generateStarterMap, SimEngine, StarterAIController } from '../../../packages/sim/src/index.js';

type ContentRegistry = ConstructorParameters<typeof SimEngine>[0];
const seed = 1000;
const resourceTypes = ResourceTypeSchema.options;

function total(bundle: ResourceBundle): number {
  return resourceTypes.reduce((sum, key) => sum + bundle[key], 0);
}

/** Observe actual credits, including a deposit and a purchase in the same tick.
 * Reads, writes, enumeration and cloning still see the ordinary numeric balances.
 */
function meterIncome(stockpile: ResourceBundle): ResourceBundle {
  const balances = { ...stockpile };
  const income = { food: 0, wood: 0, gold: 0, stone: 0 };
  for (const key of resourceTypes) {
    Object.defineProperty(stockpile, key, {
      enumerable: true,
      configurable: true,
      get: () => balances[key],
      set(value: number) {
        if (value > balances[key]) income[key] += value - balances[key];
        balances[key] = value;
      },
    });
  }
  return income;
}

function countUnits(engine: SimEngine): { workers: number; army: number } {
  let workers = 0;
  let army = 0;
  for (const entity of engine.entities.values()) {
    if (entity.ownerId !== 0 || entity.action === 'dead') continue;
    const def = engine.getDefForEntity(entity);
    if (def.kind !== 'unit') continue;
    if (def.gatherer) workers++;
    else if (def.combat) army++;
  }
  return { workers, army };
}

export function runEconomy(registry: ContentRegistry, ticks: number, onTiming?: (civId: string, ms: number) => void): string {
  if (!Number.isSafeInteger(ticks) || ticks < 1) throw new Error('ticks must be a positive safe integer');
  const checkpoints = [...new Set([0, 1, 2, 3, 4].map(i => Math.floor(ticks / 4 * i)))];
  const map = generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 });
  const lines = [
    '## 八文明经济实验',
    '',
    `种子 ${seed}，64×64 开阔平原，固定一号出生点。各文明单独使用标准 AI，保留本族开局单位和资源。每局 ${ticks} ticks（${ticks / SIM_TPS} 游戏秒）。`,
    '',
    '累计入账从 0 开始，按食物、木材、黄金、石料等权统计每笔实际到账，包含圣物等被动收入。库存为当时可花费的余额，军力为存活的非采集战斗单位数。',
    '',
    '| 文明 | 农民 | 期初库存 | 累计入账 | 入账分项（食/木/金/石） | 期末库存 | 时代 | 人口/上限 | 军力 | 游戏耗时 | 终态哈希 |',
    '|---|---:|---:|---:|---|---:|---|---:|---:|---:|---|',
  ];
  const curves = [
    '### 分段发育（累计入账 / 农民数）',
    '',
    `| 文明 | ${checkpoints.map(t => t + ' tick').join(' | ')} |`,
    `|---|${checkpoints.map(() => '---:|').join('')}`,
  ];
  for (const civId of [...registry.civilizations.keys()].sort()) {
    const civ = registry.getCivilization(civId);
    const started = performance.now();
    const engine = new SimEngine(registry, {
      seed, map,
      players: [{ playerId: 0, name: civ.displayName, civId, team: 0, colorIndex: 0, isAI: true, aiDifficulty: 'standard' }],
    });
    engine.setAIController(0, new StarterAIController('standard', registry));
    const player = engine.players.get(0)!;
    const opening = total(player.resources);
    const income = meterIncome(player.resources);
    const samples: string[] = [];
    let workers = 0;
    let army = 0;
    for (const checkpoint of checkpoints) {
      while (engine.tick < checkpoint) engine.step();
      ({ workers, army } = countUnits(engine));
      samples.push(`${total(income)} / ${workers}`);
    }
    onTiming?.(civId, performance.now() - started);
    const hash = engine.computeStateHash().toString(16).padStart(8, '0');
    const credits = resourceTypes.map(k => income[k]).join('/');
    const age = registry.getAge(player.age).displayName;
    lines.push(`| ${civ.displayName} | ${workers} | ${opening} | ${total(income)} | ${credits} | ${total(player.resources)} | ${age} | ${player.population}/${player.populationCap} | ${army} | ${engine.tick / SIM_TPS} s | \`0x${hash}\` |`);
    curves.push(`| ${civ.displayName} | ${samples.join(' | ')} |`);
  }
  return [...lines, '', ...curves].join('\n');
}

import {
  MILLI_TILE, ResourceTypeSchema, SIM_TPS,
  type AgeDef, type AgeId, type CivilizationDef, type EntityDef, type ResourceBundle,
} from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/src/index.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { stepEconomySystem, type EconomyContext } from '../../../packages/sim/src/systems/economy.js';

const keys = ResourceTypeSchema.options;
const names = { food: '食', wood: '木', gold: '金', stone: '石' };
const zero = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const noTechs = new Set<string>();
const benchmarks = { feudal: [4, 5], castle: [10, 12], imperial: [18, 22] } as const;

// Measure the sim's private food-source rule instead of maintaining a second table of multipliers.
function sampleFoodRates(reg: ContentRegistry, food: EntityDef[]): Map<string, number> {
  const engine = new SimEngine(reg, {
    seed: 1, players: [{ playerId: 0, team: 0, colorIndex: 0, name: '采集抽样', civId: [...reg.civilizations.keys()][0]!, isAI: false }],
    map: { formatVersion: 1, id: 'harvest', name: '贴身采集', templateId: 'harvest', seed: 1,
      width: 8, height: 8, terrain: Array(64).fill('grass'), elevation: Array(64).fill(1), playerStarts: [], placements: [], triggers: [] },
  });
  const worker = engine.spawnEntityAtTile('villager', 0, 3, 3, true);
  const ctx: EconomyContext = { tick: 0, entities: new Map(), players: engine.players, registry: reg, nav: engine.nav, events: [],
    getDef: entity => reg.getEntity(entity.defId), influenceBonusPct: () => 0, auraBonus: () => 0,
    carriedFarmIds: new Map(), onBuildingCompleted() {}, onResourceDepleted() {} };
  const measured = new Map<string, number>();
  const sampleTicks = 1000;
  for (const def of food) {
    const source = engine.spawnEntityAtTile(def.id, 0, 3, 3, true);
    worker.x = source.x;
    worker.y = source.y;
    worker.action = 'gathering';
    worker.gatherTargetId = source.id;
    worker.gatherAccumMilli = 0;
    ctx.entities = new Map([[worker.id, worker], [source.id, source]]);
    source.resourceRemaining = sampleTicks * MILLI_TILE;
    let picked = 0;
    for (ctx.tick = 0; ctx.tick < sampleTicks; ctx.tick++) {
      stepEconomySystem(ctx);
      picked += worker.carryAmount;
      worker.carryAmount = 0;
    }
    measured.set(def.id, (picked + worker.gatherAccumMilli / MILLI_TILE) * SIM_TPS / sampleTicks);
  }
  return measured;
}

function rates(worker: EntityDef): ResourceBundle {
  const result = zero();
  for (const k of keys) result[k] = (worker.gatherer!.gatherPerTickMilli[k] ?? 20) * SIM_TPS / MILLI_TILE;
  return result;
}

function buildSeconds(site: EntityDef, worker: EntityDef, count = 1): number {
  return Math.ceil(site.buildTicks / (worker.gatherer!.buildPowerPerTick * count)) / SIM_TPS;
}

function numberParam(value: unknown): number {
  return typeof value === 'number' ? value : 0;
}

function woodRefund(civ: CivilizationDef, site: EntityDef): number {
  return civ.hooks.filter(h => h.event === 'onBuildingComplete' &&
    (!h.params.tagFilter || site.tags.includes(String(h.params.tagFilter)))).reduce((sum, h) =>
    sum + numberParam(h.params.flatWoodRefund) + Math.floor(site.cost!.wood * numberParam(h.params.refundPercent) / 100), 0);
}

function bundle(stock: ResourceBundle): string {
  return keys.map(k => stock[k]).join('/');
}

function clock(seconds: number): string {
  const s = Math.ceil(seconds);
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}

interface Stage {
  age: AgeDef;
  worker: EntityDef;
  house: EntityDef;
  houseRefund: number;
  income: ResourceBundle;
  grant: ResourceBundle;
  freeWorkers: number;
  grantPop: number;
}

function stagesFor(reg: ContentRegistry, civ: CivilizationDef, huntBonus: number): Stage[] {
  const branches = new Set<string>();
  let current: AgeId = 'dark';
  const stages: Stage[] = [];
  for (const age of [...reg.ages.values()].sort((a, b) => a.order - b.order)) {
    if (age.id === 'dark') continue;
    const resolve = (id: string) => reg.resolveEntityDef(id, civ.id, current, noTechs, branches);
    const worker = resolve('villager');
    const house = resolve('house');
    const income = rates(worker);
    income.food *= huntBonus;
    const carry = worker.gatherer!.carryCapacity;
    for (const k of keys) income[k] = carry / (carry / income[k] + 1 / SIM_TPS);
    const branch = age.branches.find(b => b.focus === 'economy');
    const grant = { ...zero(), ...branch?.grantResources };
    for (const h of civ.hooks) if (h.event === 'onAgeUp') grant.gold += numberParam(h.params.ageUpGoldBonus);
    let freeWorkers = 0, grantPop = 0;
    for (const unit of branch?.grantUnits ?? []) {
      const def = resolve(unit.defId);
      if (def.gatherer) freeWorkers += unit.count;
      grantPop += def.populationCost * unit.count;
    }
    stages.push({ age, worker, house, houseRefund: woodRefund(civ, house), income, grant, freeWorkers, grantPop });
    if (branch) branches.add(branch.id);
    current = age.id;
  }
  return stages;
}

interface Opening {
  time: number;
  workers: number;
  pop: number;
  cap: number;
  stock: ResourceBundle;
}

// Perfectly divisible labour: the sum of resource deficits/rates is measured in worker-seconds.
function pay(s: Opening, cost: ResourceBundle, income: ResourceBundle): void {
  for (const k of keys) {
    const gap = Math.max(0, cost[k] - s.stock[k]);
    s.time += gap / (income[k] * s.workers);
    s.stock[k] = Math.max(0, s.stock[k] - cost[k]);
  }
}

function collect(s: Opening, work: number, income: ResourceBundle, target: ResourceBundle): void {
  for (const k of keys) {
    const gain = Math.min(Math.max(0, target[k] - s.stock[k]), work * income[k]);
    s.stock[k] += gain;
    work -= gain / income[k];
  }
  s.stock.food += Math.max(0, work) * income.food;
}

function train(s: Opening, stage: Stage): void {
  const { worker, house, income, age } = stage;
  // Pay a single builder and the material bill whenever the next hire requires housing.
  if (s.pop + worker.populationCost > s.cap && house.populationProvided > 0) {
    pay(s, house.cost!, income);
    const build = buildSeconds(house, worker);
    collect(s, build * (s.workers - 1), income, age.advanceCost);
    s.time += build;
    s.cap += house.populationProvided;
    s.stock.wood += stage.houseRefund;
  }
  pay(s, worker.cost!, income);
  const training = worker.trainTicks / SIM_TPS;
  collect(s, training * s.workers, income, age.advanceCost);
  s.time += training;
  s.workers++;
  s.pop += worker.populationCost;
}

function ageWindows(reg: ContentRegistry, civ: CivilizationDef, stages: Stage[]): number[] {
  const start: Opening = {
    time: 0, workers: 0, pop: 0,
    cap: reg.resolveEntityDef('town_center', civ.id, 'dark', noTechs).populationProvided,
    stock: { ...civ.startingResources },
  };
  for (const unit of civ.startingUnits) {
    const def = reg.getEntity(unit.defId);
    if (def.gatherer) start.workers += unit.count;
    start.pop += def.populationCost * unit.count;
  }
  const best = stages.map(() => Infinity);
  function search(opening: Opening, index: number): void {
    const stage = stages[index]!;
    const { age, grant, income } = stage;
    const duration = age.advanceTicks / SIM_TPS;
    const next = stages[index + 1];
    const reserve = { ...zero(), ...next?.age.advanceCost };
    for (const k of keys) reserve[k] = Math.max(0, reserve[k] - grant[k]);
    // Zero hires first gives a finite incumbent. Once even free advancement cannot
    // beat any future completion, further hires only increase this lower bound.
    for (;;) {
      let earliest = opening.time;
      let canImprove = false;
      for (let i = index; i < stages.length; i++) {
        earliest += stages[i]!.age.advanceTicks / SIM_TPS;
        if (earliest < best[i]!) { canImprove = true; break; }
      }
      if (!canImprove) return;
      const done: Opening = { ...opening, stock: { ...opening.stock } };
      pay(done, age.advanceCost, income);
      collect(done, duration * done.workers, income, reserve);
      done.time += duration;
      for (const k of keys) done.stock[k] += grant[k];
      done.workers += stage.freeWorkers;
      done.pop += stage.grantPop;
      best[index] = Math.min(best[index]!, done.time);
      if (next) search(done, index + 1);
      train(opening, stage);
    }
  }
  search(start, 0);
  return best;
}

function passiveNotes(civ: CivilizationDef): string {
  const notes: string[] = [];
  for (const mod of civ.modifiers) {
    const target = (mod.target.tags ?? mod.target.defIds ?? []).join('/');
    for (const k of keys) if (mod.stat === 'cost.' + k) notes.push(`${target} ${names[k]}耗 ×${mod.value}`);
    if (mod.stat === 'populationProvided') notes.push(`${target} 人口${mod.op === 'add' ? '+' : '='}${mod.value}`);
  }
  for (const { event, params: p } of civ.hooks) {
    if (p.bonusSheep) notes.push(`开局 +${p.bonusSheep} 羊`);
    if (p.ageUpGoldBonus) notes.push(`每次升代 +${p.ageUpGoldBonus} 金`);
    if (p.feudal && p.castle && p.imperial) notes.push(`封/城/帝科技花费 ×${p.feudal}/${p.castle}/${p.imperial}`);
    if (p.refundPercent) notes.push(`完工返还 ${p.refundPercent}% 造价`);
    if (p.flatWoodRefund) notes.push(`建成 ${p.tagFilter} 返 ${p.flatWoodRefund} 木`);
    if (p.woodRefund) notes.push(`${p.tagFilter} 出厂返 ${p.woodRefund} 木`);
    if (p.marketFeePercent) notes.push(`市场费 ${p.marketFeePercent}%`);
    if (p.tradeBonusGoldPct || p.tradeBonusFood) notes.push(`每趟贸易 +${p.tradeBonusGoldPct ?? 0}% 金 / +${p.tradeBonusFood ?? 0} 食`);
    if (event === 'onKill') {
      const reward = keys.filter(k => numberParam(p[k]) > 0).map(k => `${p[k]}${names[k]}`).join('+');
      notes.push(`每 ${p.everyNKills ?? 1} 次${p.victimKind === 'building' ? '毁楼' : p.victimKind === 'unit' ? '击杀单位' : '击杀'} +${reward}`);
    }
  }
  return notes.join('，') || '—';
}

export function auditEconomy(reg = new ContentRegistry([BASE_CONTENT_PACK])): string {
  const worker = reg.getEntity('villager');
  const gatherer = worker.gatherer!;
  const neutral = rates(worker);
  const food = [...reg.entities.values()].filter(n => n.resourceNode?.resourceType === 'food');
  const sampled = sampleFoodRates(reg, food);
  const bestHunt = Math.max(...sampled.values()) / neutral.food;
  const farm = reg.getEntity('farm');
  const lines = [
    '## 5. 经济与升代节奏',
    '',
    `单村民造价 ${worker.cost!.food} 食，训练 ${worker.trainTicks / SIM_TPS} 秒，背负上限 ${gatherer.carryCapacity}。回本从出村起算，按造价除以源头采速。满载耗时可用于估算交仓频率。`,
    '',
    '| 食源 | 单点总食量 | 每点工位 | 单村民食/秒 | 满载采集秒 | 回本秒 |',
    '|---|---:|---:|---:|---:|---:|',
  ];
  for (const node of food) {
    const rate = sampled.get(node.id)!;
    lines.push(`| ${node.displayName} | ${node.resourceNode!.initialAmount} | ${node.resourceNode!.maxGatherers} | ${rate.toFixed(3)} | ${(gatherer.carryCapacity / rate).toFixed(1)} | ${(worker.cost!.food / rate).toFixed(1)} |`);
  }
  lines.push('', `通用农田 ${farm.resourceNode!.initialAmount} 食 / ${farm.cost!.wood} 木 = **${(farm.resourceNode!.initialAmount / farm.cost!.wood).toFixed(2)} 食/木**。单村民贴地基施工耗时按 buildTicks / 每 tick 建造力换算，${['farm', 'house', 'mill', 'mining_camp'].map(id => { const b = reg.getEntity(id); return b.displayName + ' ' + buildSeconds(b, worker) + ' 秒'; }).join('，')}。`,
    '', '### 八文明经济底盘与条件收益', '',
    '裸采是无科技村民在通用资源上的源头采速，包含文明修正后的整数舍入。首播扣除完工返木，原地自动补种按全价木计算。条件收益按触发一次列出。',
    '', '| 文明 | 开局村 | 开局食/木/金/石 | 裸采 食/木/金/石 每秒 | 田食/木 首播 / 续种 | 条件收益与人口 |',
    '|---|---:|---|---|---:|---|');
  for (const civ of reg.civilizations.values()) {
    const w = reg.resolveEntityDef('villager', civ.id, 'dark', noTechs);
    const f = reg.resolveEntityDef('farm', civ.id, 'dark', noTechs);
    const count = civ.startingUnits.reduce((sum, u) => sum + (reg.getEntity(u.defId).gatherer ? u.count : 0), 0);
    const r = rates(w), wood = f.cost!.wood, yieldFood = f.resourceNode!.initialAmount;
    lines.push(`| ${civ.displayName} | ${count} | ${bundle(civ.startingResources)} | ${keys.map(k => r[k].toFixed(2)).join('/')} | ${(yieldFood / (wood - woodRefund(civ, f))).toFixed(2)} / ${(yieldFood / wood).toFixed(2)} | ${passiveNotes(civ)} |`);
  }
  lines.push('', '### 单城队列模型最快完成时间（自开局累计）', '',
    '每时代搜索先训练多少村民再点升代，分别最小化三个目标。村民与升代共享队列，付资源、建住房、占人口。研究期间继续采集，并按经济分支兑现赠村、资源与下一时代修正。',
    '模型设足量最快食源和普通矿木紧邻仓库，可连续分配工时，每满载计 1 tick 交仓。训练时先为当前升代备料，研究时为下次备料，余力采食。实战行走、地形、战损、多人抢资源及其他政策会改变窗口。',
    '', '| 文明 | 封建（4–5 分） | 城堡（10–12 分） | 帝王（18–22 分） |',
    '|---|---:|---:|---:|');
  for (const civ of reg.civilizations.values()) {
    const stages = stagesFor(reg, civ, bestHunt);
    const times = ageWindows(reg, civ, stages);
    const cells = stages.map(({ age }, i) => {
      const seconds = times[i]!;
      const target = benchmarks[age.id as keyof typeof benchmarks];
      const delta = seconds < target[0] * 60 ? '偏早' : seconds > target[1] * 60 ? '偏晚' : '达标';
      return `${clock(seconds)} ${delta}`;
    });
    lines.push(`| ${civ.displayName} | ${cells.join(' | ')} |`);
  }
  lines.push('', '| 目标时代 | 升代食/木/金/石 | 城镇中心队列秒 | 地标要求前代建筑数 | 经济地标单村 / 三村施工秒 |', '|---|---|---:|---:|---:|');
  for (const age of reg.ages.values()) {
    if (age.id === 'dark') continue;
    const id = age.branches.find(b => b.focus === 'economy')?.landmarkBuildingId;
    const landmark = id && reg.getEntity(id);
    const duration = landmark ? `${buildSeconds(landmark, worker)} / ${buildSeconds(landmark, worker, 3)}` : '—';
    lines.push(`| ${age.displayName} | ${bundle(age.advanceCost)} | ${age.advanceTicks / SIM_TPS} | ${age.requiredPreviousAgeBuildings} | ${duration} |`);
  }
  lines.push('', '地标路线另计选址、前置建筑与施工。表末施工秒数从材料齐备、村民到位起算。');
  return lines.join('\n');
}

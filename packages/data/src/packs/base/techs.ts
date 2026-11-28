import type { ResourceType, StatModifier, TechDef } from '@empire/contracts';

const upgradeStats = {
  hp: ['health.maxHp', '生命'],
  melee: ['combat.primaryAttack.melee', '近战攻击'],
  pierce: ['combat.primaryAttack.pierce', '穿刺攻击'],
  antiCavalry: ['combat.primaryAttack.cavalry', '对骑兵攻击'],
  meleeArmor: ['health.armorByClass.melee', '近战护甲'],
  pierceArmor: ['health.armorByClass.pierce', '远程护甲'],
  rangeMilli: ['combat.primaryMaxRangeMilli', '射程'],
} as const;

type UnitUpgrade = Pick<TechDef, 'id' | 'displayName' | 'age' | 'researchTicks'> & {
  food: number;
  gold: number;
  prerequisite?: string;
  gains: Partial<Record<keyof typeof upgradeStats, number>>;
};

function unitUpgrade(unit: string, building: string, spec: UnitUpgrade): TechDef {
  const { id, displayName, age, researchTicks, food, gold, prerequisite, gains } = spec;
  const modifiers: TechDef['modifiers'] = [];
  const effects: string[] = [];
  for (const key of Object.keys(upgradeStats) as (keyof typeof upgradeStats)[]) {
    const value = gains[key];
    if (value === undefined) continue;
    const [stat, label] = upgradeStats[key];
    modifiers.push({ id: `${id}_${key}`, target: { defIds: [unit] }, stat, op: 'add', value });
    effects.push(`${label} +${key === 'rangeMilli' ? `${value / 1000} 格` : value}`);
  }
  return {
    id, displayName, age, researchTicks,
    description: `晋升为${displayName}，${effects.join('，')}。`,
    cost: { food, wood: 0, gold, stone: 0 },
    requiresTechIds: prerequisite ? [prerequisite] : [],
    researchedAtIds: [building],
    displayNameOverrides: { [unit]: displayName },
    modifiers, hooks: [], unlocksEntityIds: [],
  };
}

type WorkerResearch = Pick<TechDef, 'id' | 'displayName' | 'description' | 'age' | 'researchTicks' | 'researchedAtIds'> & {
  cost: Partial<TechDef['cost']>;
  requiresTechIds?: string[];
};

type WorkerEffect = [id: string, stat: string, op: StatModifier['op'], value: number];

function workerTech({ cost, requiresTechIds = [], ...spec }: WorkerResearch, ...effects: WorkerEffect[]): TechDef {
  return {
    ...spec, cost: { food: 0, wood: 0, gold: 0, stone: 0, ...cost }, requiresTechIds,
    modifiers: effects.map(([id, stat, op, value]) => ({ id, target: { tags: ['villager'] }, stat, op, value })),
    hooks: [], unlocksEntityIds: [],
  };
}

const allResources: ResourceType[] = ['food', 'wood', 'gold', 'stone'];
function gatherRates(prefix: string, resources: ResourceType[], multiplier: number): WorkerEffect[] {
  return resources.map(resource => [prefix + resource[0], 'gatherer.gatherPerTickMilli.' + resource, 'mul', multiplier]);
}

/**
 * Full 4-Age Directed Acyclic Graph (DAG) Tech Tree:
 * - Economy chains (Town Center / Lumber / Mining / Mill)
 * - 4 Blacksmith combat upgrade lines (Melee Atk / Infantry Armor / Ranged / Cavalry Armor)
 * - 5 University strategic technologies (Masonry / Ballistics / Architecture / Chemistry / Siege Engineers)
 * - 16 Civilization Unique Technologies (2 per civilization across 8 asymmetric civilizations)
 */
export const BASE_TECHS: TechDef[] = [
  // ===================== TOWN CENTER =====================
  {
    id: 'loom',
    displayName: '织布机',
    description: '村民生命值 +15，近战护甲 +1，远程护甲 +2。',
    age: 'dark',
    cost: { food: 0, wood: 0, gold: 50, stone: 0 },
    researchTicks: 500,
    requiresTechIds: [],
    researchedAtIds: ['town_center'],
    modifiers: [
      { id: 'loom_hp', target: { tags: ['villager'] }, stat: 'health.maxHp', op: 'add', value: 15 },
      { id: 'loom_melee', target: { tags: ['villager'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'loom_pierce', target: { tags: ['villager'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  workerTech({
    id: 'wheelbarrow', displayName: '独轮手推车', age: 'feudal', researchedAtIds: ['town_center'],
    description: '村民移动速度与全资源采集速率 +10%，每趟多携带 5 单位资源。',
    cost: { food: 175, wood: 50 }, researchTicks: 900,
  }, ['wb_spd', 'locomotion.speedMilliPerTick', 'mul', 1.1], ['wb_load', 'gatherer.carryCapacity', 'add', 5],
  ...gatherRates('wb_', allResources, 1.1)),
  workerTech({
    id: 'hand_cart', displayName: '双轮重车', age: 'castle', researchedAtIds: ['town_center'],
    description: '村民移动速度再 +10%，全资源采集速率再 +15%，每趟再多携带 10 单位资源。',
    cost: { food: 300, wood: 200 }, researchTicks: 1100, requiresTechIds: ['wheelbarrow'],
  }, ['hc_spd', 'locomotion.speedMilliPerTick', 'mul', 1.1], ['hc_load', 'gatherer.carryCapacity', 'add', 10],
  ...gatherRates('hc_', allResources, 1.15)),

  // ===================== ECONOMY DROP-OFFS =====================
  workerTech({
    id: 'timber_sledges', displayName: '重木拖橇', age: 'castle', researchedAtIds: ['lumber_camp'],
    description: '村民伐木速率 +10%，每趟多携带 3 单位资源。',
    cost: { food: 150, wood: 100 }, researchTicks: 700,
  }, ['sledges_load', 'gatherer.carryCapacity', 'add', 3], ...gatherRates('sledges_', ['wood'], 1.1)),
  workerTech({
    id: 'mine_carts', displayName: '矿道推车', age: 'castle', researchedAtIds: ['mining_camp'],
    description: '村民采金和采石速率 +10%，每趟多携带 3 单位资源。',
    cost: { food: 150, wood: 100 }, researchTicks: 700,
  }, ['mine_carts_load', 'gatherer.carryCapacity', 'add', 3], ...gatherRates('mine_carts_', ['gold', 'stone'], 1.1)),
  workerTech({
    id: 'harvest_baskets', displayName: '宽口粮篓', age: 'feudal', researchedAtIds: ['mill'],
    description: '村民采食速率 +8%，每趟多携带 2 单位资源。',
    cost: { food: 75, wood: 50 }, researchTicks: 500,
  }, ['baskets_load', 'gatherer.carryCapacity', 'add', 2], ...gatherRates('baskets_', ['food'], 1.08)),
  workerTech({
    id: 'pulley_scaffolding', displayName: '轮滑脚手架', age: 'castle', researchedAtIds: ['university', 'guild_hall'],
    description: '村民建造速度 +25%。',
    cost: { wood: 175, gold: 100 }, researchTicks: 800,
  }, ['scaffolding_build', 'gatherer.buildPowerPerTick', 'mul', 1.25]),
  workerTech({
    id: 'double_bit_axe', displayName: '双刃斧', age: 'feudal', researchedAtIds: ['lumber_camp'],
    description: '村民伐木采集效率 +20%。',
    cost: { food: 100, wood: 50 }, researchTicks: 500,
  }, ['dba_wood', 'gatherer.gatherPerTickMilli.wood', 'mul', 1.2]),
  workerTech({
    id: 'bow_saw', displayName: '弓锯', age: 'castle', researchedAtIds: ['lumber_camp'],
    description: '村民伐木采集效率再 +20%。',
    cost: { food: 150, wood: 100 }, researchTicks: 750, requiresTechIds: ['double_bit_axe'],
  }, ['bs_wood', 'gatherer.gatherPerTickMilli.wood', 'mul', 1.2]),
  {
    id: 'two_man_saw',
    displayName: '双人长锯',
    description: '村民伐木效率终极强化 +15%。',
    age: 'imperial',
    cost: { food: 300, wood: 200, gold: 0, stone: 0 },
    researchTicks: 900,
    requiresTechIds: ['bow_saw'],
    researchedAtIds: ['lumber_camp'],
    modifiers: [
      { id: 'tms_wood', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.wood', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'gold_mining',
    displayName: '黄金开采术',
    description: '村民采金效率 +15%。',
    age: 'feudal',
    cost: { food: 100, wood: 75, gold: 0, stone: 0 },
    researchTicks: 600,
    requiresTechIds: [],
    researchedAtIds: ['mining_camp'],
    modifiers: [
      { id: 'gm_rate', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.gold', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'gold_shaft_mining',
    displayName: '深井采金术',
    description: '村民采金效率再 +15%。',
    age: 'castle',
    cost: { food: 200, wood: 150, gold: 0, stone: 0 },
    researchTicks: 900,
    requiresTechIds: ['gold_mining'],
    researchedAtIds: ['mining_camp'],
    modifiers: [
      { id: 'gsm_rate', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.gold', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'stone_mining',
    displayName: '采石工艺',
    description: '村民采石效率 +20%。',
    age: 'feudal',
    cost: { food: 100, wood: 75, gold: 0, stone: 0 },
    researchTicks: 600,
    requiresTechIds: [],
    researchedAtIds: ['mining_camp'],
    modifiers: [
      { id: 'sm_rate', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.stone', op: 'mul', value: 1.2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'horse_collar',
    displayName: '马轭耕作',
    description: '新建农田食物储量 +75。',
    age: 'feudal',
    cost: { food: 75, wood: 75, gold: 0, stone: 0 },
    researchTicks: 400,
    requiresTechIds: [],
    researchedAtIds: ['mill'],
    modifiers: [
      { id: 'hc_farm_food', target: { tags: ['farm'] }, stat: 'resourceNode.initialAmount', op: 'add', value: 75 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'heavy_plow',
    displayName: '重型铁犁',
    description: '新建农田食物储量再 +125，农耕效率 +10%。',
    age: 'castle',
    cost: { food: 125, wood: 125, gold: 0, stone: 0 },
    researchTicks: 700,
    requiresTechIds: ['horse_collar'],
    researchedAtIds: ['mill'],
    modifiers: [
      { id: 'hp_farm_food', target: { tags: ['farm'] }, stat: 'resourceNode.initialAmount', op: 'add', value: 125 },
      { id: 'hp_food_rate', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },

  // ===================== MILITARY UNIT UPGRADES =====================
  unitUpgrade('militia', 'barracks', {
    id: 'man_at_arms', displayName: '武装剑士', age: 'feudal', food: 100, gold: 40, researchTicks: 500,
    gains: { hp: 15, melee: 2 },
  }),
  unitUpgrade('militia', 'barracks', {
    id: 'long_swordsman', displayName: '长剑士', age: 'castle', food: 150, gold: 65, researchTicks: 700,
    prerequisite: 'man_at_arms', gains: { hp: 20, melee: 3, meleeArmor: 1 },
  }),
  unitUpgrade('militia', 'barracks', {
    id: 'champion', displayName: '冠军剑士', age: 'imperial', food: 500, gold: 250, researchTicks: 1000,
    prerequisite: 'long_swordsman', gains: { hp: 25, melee: 4, meleeArmor: 1, pierceArmor: 1 },
  }),
  unitUpgrade('spearman', 'barracks', {
    id: 'pikeman', displayName: '重装长枪兵', age: 'castle', food: 160, gold: 90, researchTicks: 650,
    gains: { hp: 15, antiCavalry: 4 },
  }),
  unitUpgrade('spearman', 'barracks', {
    id: 'halberdier', displayName: '帝国戟兵', age: 'imperial', food: 350, gold: 200, researchTicks: 900,
    prerequisite: 'pikeman', gains: { hp: 15, antiCavalry: 5, melee: 2 },
  }),
  unitUpgrade('archer', 'archery_range', {
    id: 'crossbowman', displayName: '弩手', age: 'castle', food: 175, gold: 125, researchTicks: 700,
    gains: { hp: 10, pierce: 2, rangeMilli: 500 },
  }),
  unitUpgrade('archer', 'archery_range', {
    id: 'arbalester', displayName: '劲弩手', age: 'imperial', food: 350, gold: 250, researchTicks: 900,
    prerequisite: 'crossbowman', gains: { hp: 10, pierce: 2 },
  }),
  unitUpgrade('scout_cavalry', 'stable', {
    id: 'light_cavalry', displayName: '轻骑兵', age: 'castle', food: 150, gold: 50, researchTicks: 650,
    gains: { hp: 20, melee: 2 },
  }),
  unitUpgrade('knight', 'stable', {
    id: 'cavalier', displayName: '帝国圣骑', age: 'imperial', food: 400, gold: 300, researchTicks: 1000,
    gains: { hp: 25, melee: 3, meleeArmor: 1, pierceArmor: 1 },
  }),

  // ===================== BLACKSMITH (4 CLASSIC LINES) =====================
  {
    id: 'forging',
    displayName: '锻造术',
    description: '所有步兵与骑兵近战攻击力 +1。',
    age: 'feudal',
    cost: { food: 150, wood: 0, gold: 0, stone: 0 },
    researchTicks: 800,
    requiresTechIds: [],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'forging_atk', target: { tags: ['melee'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'iron_casting',
    displayName: '铸铁工艺',
    description: '所有步兵与骑兵近战攻击力再 +1。',
    age: 'castle',
    cost: { food: 220, wood: 0, gold: 120, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: ['forging'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'ic_atk', target: { tags: ['melee'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'blast_furnace',
    displayName: '鼓风炉炼钢',
    description: '所有步兵与骑兵近战攻击力终极 +2。',
    age: 'imperial',
    cost: { food: 275, wood: 0, gold: 225, stone: 0 },
    researchTicks: 1300,
    requiresTechIds: ['iron_casting'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'bf_atk', target: { tags: ['melee'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'scale_mail_armor',
    displayName: '步兵鳞甲',
    description: '步兵近战与远程护甲 +1。',
    age: 'feudal',
    cost: { food: 100, wood: 0, gold: 0, stone: 0 },
    researchTicks: 700,
    requiresTechIds: [],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'sma_m', target: { tags: ['infantry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'sma_p', target: { tags: ['infantry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'chain_mail_armor',
    displayName: '步兵锁子甲',
    description: '步兵近战与远程护甲再 +1。',
    age: 'castle',
    cost: { food: 200, wood: 0, gold: 100, stone: 0 },
    researchTicks: 950,
    requiresTechIds: ['scale_mail_armor'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'cma_m', target: { tags: ['infantry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'cma_p', target: { tags: ['infantry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'plate_mail_armor',
    displayName: '步兵重板甲',
    description: '步兵近战 +1、远程护甲 +2。',
    age: 'imperial',
    cost: { food: 300, wood: 0, gold: 150, stone: 0 },
    researchTicks: 1200,
    requiresTechIds: ['chain_mail_armor'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'pma_m', target: { tags: ['infantry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'pma_p', target: { tags: ['infantry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'fletching',
    displayName: '羽箭工艺',
    description: '弓手与防御建筑射程 +1，远程攻击力 +1。',
    age: 'feudal',
    cost: { food: 100, wood: 0, gold: 50, stone: 0 },
    researchTicks: 600,
    requiresTechIds: [],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'fletch_r', target: { tags: ['archer'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'fletch_d', target: { tags: ['archer'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
      { id: 'fletch_def_r', target: { tags: ['defense'], notTags: ['archer'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'fletch_def_d', target: { tags: ['defense'], notTags: ['archer'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'bodkin_arrow',
    displayName: '破甲锥头箭',
    description: '弓手射程再 +1，远程攻击力再 +1。',
    age: 'castle',
    cost: { food: 200, wood: 0, gold: 100, stone: 0 },
    researchTicks: 800,
    requiresTechIds: ['fletching'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'ba_r', target: { tags: ['archer'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'ba_d', target: { tags: ['archer'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'bracer',
    displayName: '精钢射手护腕',
    description: '弓手射程与远程攻击力终极 +1。',
    age: 'imperial',
    cost: { food: 300, wood: 0, gold: 200, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: ['bodkin_arrow'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'br_r', target: { tags: ['archer'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'br_d', target: { tags: ['archer'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'scale_barding',
    displayName: '骑兵鳞甲',
    description: '骑兵与骆驼近战/远程护甲 +1。',
    age: 'feudal',
    cost: { food: 150, wood: 0, gold: 0, stone: 0 },
    researchTicks: 750,
    requiresTechIds: [],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'sb_m', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'sb_p', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
      { id: 'sb_camel_m', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'sb_camel_p', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'chain_barding',
    displayName: '骑兵锁甲',
    description: '骑兵与骆驼近战/远程护甲再 +1。',
    age: 'castle',
    cost: { food: 250, wood: 0, gold: 150, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: ['scale_barding'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'cb_m', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'cb_p', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
      { id: 'cb_camel_m', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'cb_camel_p', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'plate_barding',
    displayName: '骑兵全覆板甲',
    description: '骑兵与骆驼近战护甲 +1、远程护甲 +2。',
    age: 'imperial',
    cost: { food: 350, wood: 0, gold: 200, stone: 0 },
    researchTicks: 1300,
    requiresTechIds: ['chain_barding'],
    researchedAtIds: ['blacksmith'],
    modifiers: [
      { id: 'pb_m', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'pb_p', target: { tags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 2 },
      { id: 'pb_camel_m', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'pb_camel_p', target: { tags: ['camel'], notTags: ['cavalry'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },

  // ===================== UNIVERSITY =====================
  {
    id: 'masonry',
    displayName: '石工术',
    description: '全部建筑生命值 +10%，近战/远程护甲 +1。',
    age: 'castle',
    cost: { food: 150, wood: 175, gold: 0, stone: 0 },
    researchTicks: 900,
    requiresTechIds: [],
    researchedAtIds: ['university'],
    modifiers: [
      { id: 'mas_hp', target: { tags: ['building'] }, stat: 'health.maxHp', op: 'mul', value: 1.1 },
      { id: 'mas_m', target: { tags: ['building'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'mas_p', target: { tags: ['building'] }, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ballistics',
    displayName: '弹道学',
    description: '弓手、箭塔与城堡获得运动目标弹道提前量预判，命中率飞跃提升。',
    age: 'castle',
    cost: { food: 0, wood: 300, gold: 175, stone: 0 },
    researchTicks: 1100,
    requiresTechIds: [],
    researchedAtIds: ['university'],
    modifiers: [],
    hooks: [{ id: 'hook_ballistics', event: 'onUnitSpawn', params: { enableBallistics: true } }],
    unlocksEntityIds: [],
  },
  {
    id: 'architecture',
    displayName: '皇家建筑学',
    description: '全部建筑生命值再 +15%，双防再 +1。',
    age: 'imperial',
    cost: { food: 0, wood: 300, gold: 200, stone: 0 },
    researchTicks: 1200,
    requiresTechIds: ['masonry'],
    researchedAtIds: ['university'],
    modifiers: [
      { id: 'arch_hp', target: { tags: ['building'] }, stat: 'health.maxHp', op: 'mul', value: 1.15 },
      { id: 'arch_m', target: { tags: ['building'] }, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'chemistry',
    displayName: '火药与化学',
    description: '所有远程单位与箭塔远程伤害 +1，解锁火药武器潜能。',
    age: 'imperial',
    cost: { food: 300, wood: 0, gold: 200, stone: 0 },
    researchTicks: 1400,
    requiresTechIds: [],
    researchedAtIds: ['university'],
    modifiers: [
      { id: 'chem_d', target: { tags: ['ranged'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
      { id: 'chem_def_d', target: { tags: ['defense'], notTags: ['ranged'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'siege_engineers',
    displayName: '攻城工程师',
    description: '攻城器械射程 +1 格，生命值 +15%。',
    age: 'imperial',
    cost: { food: 500, wood: 600, gold: 0, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: [],
    researchedAtIds: ['university'],
    modifiers: [
      { id: 'se_r', target: { tags: ['siege'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'se_hp', target: { tags: ['siege'] }, stat: 'health.maxHp', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },

  // ===================== 16 CIV UNIQUE TECHS (8 CIVS × 2) =====================
  {
    id: 'ut_iron_crenellations',
    displayName: '铁壁垛口',
    description: '圣盾王国城堡科技：哨塔与城堡射程 +1，防线固若金汤。',
    age: 'castle',
    cost: { food: 400, wood: 0, gold: 0, stone: 300 },
    researchTicks: 900,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_ic_range', target: { tags: ['defense'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_heavy_barding',
    displayName: '重装马铠',
    description: '圣盾王国帝王科技：所有骑兵生命值 +20%。',
    age: 'imperial',
    cost: { food: 650, wood: 0, gold: 450, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_hb_hp', target: { tags: ['cavalry'] }, stat: 'health.maxHp', op: 'mul', value: 1.2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_nomadic_camp',
    displayName: '游牧行营',
    description: '苍穹汗国城堡科技：全骑兵训练速度 +25%。',
    age: 'castle',
    cost: { food: 350, wood: 250, gold: 0, stone: 0 },
    researchTicks: 800,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_nc_train', target: { tags: ['cavalry'] }, stat: 'trainTicks', op: 'mul', value: 0.75 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_wind_gallop',
    displayName: '风驰电掣',
    description: '苍穹汗国帝王科技：攻城武器与骑射手移动速度 +15%。',
    age: 'imperial',
    cost: { food: 500, wood: 0, gold: 450, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_wg_speed', target: { tags: ['siege'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.15 },
      { id: 'ut_wg_archer_speed', target: { tags: ['cavalry', 'archer'], notTags: ['siege'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_great_wall_masonry',
    displayName: '长城砖石',
    description: '玄曜皇朝城堡科技：防御建筑与城墙生命值 +30%。',
    age: 'castle',
    cost: { food: 0, wood: 400, gold: 0, stone: 200 },
    researchTicks: 800,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_gwm_hp', target: { tags: ['defense'] }, stat: 'health.maxHp', op: 'mul', value: 1.3 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_repeating_trigger',
    displayName: '连发机括',
    description: '玄曜皇朝帝王科技：玄甲连弩兵远程攻击力 +2。',
    age: 'imperial',
    cost: { food: 0, wood: 600, gold: 450, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_rt_dmg', target: { defIds: ['repeater_crossbowman'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_oasis_caravan',
    displayName: '绿洲商道',
    description: '新月商邦城堡科技：农田木材消耗 -25%。',
    age: 'castle',
    cost: { food: 350, wood: 0, gold: 300, stone: 0 },
    researchTicks: 800,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_oc_farm_cost', target: { defIds: ['farm'] }, stat: 'cost.wood', op: 'mul', value: 0.75 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_heavy_siegecraft',
    displayName: '重型攻城术',
    description: '新月商邦帝王科技：攻城单位生命值 +25%。',
    age: 'imperial',
    cost: { food: 500, wood: 400, gold: 350, stone: 0 },
    researchTicks: 1000,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_hs_hp', target: { tags: ['siege'] }, stat: 'health.maxHp', op: 'mul', value: 1.25 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  // Frostwolf Jarldom
  {
    id: 'ut_berserk_horn',
    displayName: '狂战号角',
    description: '霜狼公国城堡科技：所有步兵近战攻击力 +3。',
    age: 'castle',
    cost: { food: 400, wood: 0, gold: 250, stone: 0 },
    researchTicks: 850,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_bh_atk', target: { tags: ['infantry'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 3 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_northern_raid',
    displayName: '北海劫掠',
    description: '霜狼公国帝王科技：全部步兵食物成本 -20%，训练速度再 +20%。',
    age: 'imperial',
    cost: { food: 550, wood: 0, gold: 350, stone: 0 },
    researchTicks: 950,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_nr_cost', target: { tags: ['infantry'] }, stat: 'cost.food', op: 'mul', value: 0.8 },
      { id: 'ut_nr_spd', target: { tags: ['infantry'] }, stat: 'trainTicks', op: 'mul', value: 0.8 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  // Aurelian Empire
  {
    id: 'ut_imperial_themes',
    displayName: '帝国军区制',
    description: '紫宸拜占庭城堡科技：全部建筑生命值再 +20%。',
    age: 'castle',
    cost: { food: 350, wood: 300, gold: 0, stone: 200 },
    researchTicks: 900,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_it_hp', target: { tags: ['building'] }, stat: 'health.maxHp', op: 'mul', value: 1.2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_cataphract_trample',
    displayName: '铁骑践踏',
    description: '紫宸拜占庭帝王科技：皇家甲胄骑兵近战攻击 +4，近战护甲 +2。',
    age: 'imperial',
    cost: { food: 700, wood: 0, gold: 500, stone: 0 },
    researchTicks: 1050,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_ct_atk', target: { defIds: ['cataphract'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 4 },
      { id: 'ut_ct_arm', target: { defIds: ['cataphract'] }, stat: 'health.armorByClass.melee', op: 'add', value: 2 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  // Solaris Dominion
  {
    id: 'ut_obsidian_blades',
    displayName: '黑曜石利刃',
    description: '曦阳神国城堡科技：所有步兵近战攻击力 +3。',
    age: 'castle',
    cost: { food: 450, wood: 0, gold: 300, stone: 0 },
    researchTicks: 850,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_ob_atk', target: { tags: ['infantry'] }, stat: 'combat.primaryAttack.melee', op: 'add', value: 3 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_golden_altar',
    displayName: '黄金祭坛',
    description: '曦阳神国帝王科技：僧侣生命值 +25、移动速度 +15%。',
    age: 'imperial',
    cost: { food: 0, wood: 0, gold: 550, stone: 200 },
    researchTicks: 900,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_ga_hp', target: { tags: ['monk'] }, stat: 'health.maxHp', op: 'add', value: 25 },
      { id: 'ut_ga_spd', target: { tags: ['monk'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.15 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  // Ironforge Guild
  {
    id: 'ut_steel_gears',
    displayName: '精钢齿轮',
    description: '赤铁工坊邦城堡科技：攻城器械移动速度 +20%，训练速度 +20%。',
    age: 'castle',
    cost: { food: 0, wood: 350, gold: 300, stone: 0 },
    researchTicks: 900,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_sg_spd', target: { tags: ['siege'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.2 },
      { id: 'ut_sg_trn', target: { tags: ['siege'] }, stat: 'trainTicks', op: 'mul', value: 0.8 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
  {
    id: 'ut_siege_artillery',
    displayName: '攻城重炮',
    description: '赤铁工坊邦帝王科技：重装火铳卫兵射程 +1、远程攻击 +3。',
    age: 'imperial',
    cost: { food: 400, wood: 400, gold: 500, stone: 0 },
    researchTicks: 1100,
    requiresTechIds: [],
    researchedAtIds: ['castle'],
    modifiers: [
      { id: 'ut_sa_r', target: { defIds: ['hand_cannoneer_guard'] }, stat: 'combat.primaryMaxRangeMilli', op: 'add', value: 1000 },
      { id: 'ut_sa_d', target: { defIds: ['hand_cannoneer_guard'] }, stat: 'combat.primaryAttack.pierce', op: 'add', value: 3 },
    ],
    hooks: [],
    unlocksEntityIds: [],
  },
];

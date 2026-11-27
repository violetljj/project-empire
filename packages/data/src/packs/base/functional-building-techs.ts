import type { StatModifier, TechDef } from '@empire/contracts';

type Research = Omit<TechDef, 'cost' | 'requiresTechIds' | 'hooks' | 'unlocksEntityIds'> & {
  cost: Partial<TechDef['cost']>;
  requiresTechIds?: string[];
};

function tech({ cost, requiresTechIds = [], ...spec }: Research): TechDef {
  return {
    ...spec, cost: { food: 0, wood: 0, gold: 0, stone: 0, ...cost },
    requiresTechIds, hooks: [], unlocksEntityIds: [],
  };
}

const villagers: StatModifier['target'] = { tags: ['villager'] };
const farms: StatModifier['target'] = { tags: ['farm'] };
const carts: StatModifier['target'] = { defIds: ['trade_cart'] };
const monks: StatModifier['target'] = { defIds: ['monk'] };
const infantry: StatModifier['target'] = { tags: ['military', 'infantry'] };
const horses: StatModifier['target'] = { tags: ['military', 'cavalry'], notTags: ['camel'] };
const camels: StatModifier['target'] = { tags: ['military', 'camel'] };
const bowUnits: StatModifier['target'] = { defIds: ['archer', 'cavalry_archer', 'steppe_mangudai', 'nomad_horse_archer'] };
const siegeEngines: StatModifier['target'] = { tags: ['military', 'siege'], notTags: ['demolisher'] };
const buildings: StatModifier['target'] = { tags: ['building'], notTags: ['gaia', 'neutral_objective'] };
const religious: StatModifier['target'] = { tags: ['building', 'religious'] };
const foodBuildings = ['mill', 'granary', 'ovoo_pasture'];

export const FUNCTIONAL_BUILDING_TECHS: TechDef[] = [
  // Lumber camp
  tech({
    id: 'log_sleds', displayName: '原木滑橇', age: 'dark', researchedAtIds: ['lumber_camp'],
    description: '村民移动速度 +5%，伐木速率 +10%。适合林线远离营地的开局。',
    cost: { food: 60, wood: 35 }, researchTicks: 440,
    modifiers: [
      { id: 'sleds_walk', target: villagers, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.05 },
      { id: 'sleds_wood', target: villagers, stat: 'gatherer.gatherPerTickMilli.wood', op: 'mul', value: 1.10 },
    ],
  }),
  tech({
    id: 'timber_framing', displayName: '精木榫卯', age: 'castle', researchedAtIds: ['lumber_camp'],
    description: '己方建筑与攻城器械所需木材减少 10%，建筑生命 +8%。',
    cost: { food: 175, gold: 125 }, researchTicks: 900, requiresTechIds: ['log_sleds'],
    modifiers: [
      { id: 'framing_bld_wood', target: buildings, stat: 'cost.wood', op: 'mul', value: 0.90 },
      { id: 'framing_engine_wood', target: siegeEngines, stat: 'cost.wood', op: 'mul', value: 0.90 },
      { id: 'framing_bld_hp', target: buildings, stat: 'health.maxHp', op: 'mul', value: 1.08 },
    ],
  }),

  // Mill, granary and ovoo pasture
  tech({
    id: 'pastoral_herding', displayName: '畜牧驯养', age: 'dark', researchedAtIds: foodBuildings,
    description: '村民采食速率 +8%，生命 +5。食物加成适用于放牧、狩猎、采果和耕田。',
    cost: { food: 50, wood: 50 }, researchTicks: 460,
    modifiers: [
      { id: 'herding_food', target: villagers, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.08 },
      { id: 'herding_hp', target: villagers, stat: 'health.maxHp', op: 'add', value: 5 },
    ],
  }),
  tech({
    id: 'waterwheel_milling', displayName: '水力碾磨', age: 'castle', researchedAtIds: foodBuildings,
    description: '新建或续种的农田储量 +65 食物，村民采食速率 +10%。可与马轭耕作叠加。',
    cost: { wood: 150, gold: 100 }, researchTicks: 800, requiresTechIds: ['horse_collar'],
    modifiers: [
      { id: 'milling_farm_food', target: farms, stat: 'resourceNode.initialAmount', op: 'add', value: 65 },
      { id: 'milling_food_rate', target: villagers, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.10 },
    ],
  }),
  tech({
    id: 'imperial_harvest', displayName: '丰年仓廪', age: 'imperial', researchedAtIds: foodBuildings,
    description: '新建或续种的农田储量再加 100 食物，每次播种所需木材减少 20%。',
    cost: { wood: 250, gold: 250 }, researchTicks: 1200, requiresTechIds: ['waterwheel_milling'],
    modifiers: [
      { id: 'harvest_farm_food', target: farms, stat: 'resourceNode.initialAmount', op: 'add', value: 100 },
      { id: 'harvest_farm_wood', target: farms, stat: 'cost.wood', op: 'mul', value: 0.80 },
    ],
  }),

  // Mining camp
  tech({
    id: 'ore_prospecting', displayName: '矿脉勘探', age: 'feudal', researchedAtIds: ['mining_camp'],
    description: '采矿营地视野半径 +3 格，村民采金和采石速率各 +8%。',
    cost: { food: 75, wood: 75 }, researchTicks: 500,
    modifiers: [
      { id: 'prospecting_sight', target: { defIds: ['mining_camp'] }, stat: 'visionRadiusTiles', op: 'add', value: 3 },
      { id: 'prospecting_gold', target: villagers, stat: 'gatherer.gatherPerTickMilli.gold', op: 'mul', value: 1.08 },
      { id: 'prospecting_stone', target: villagers, stat: 'gatherer.gatherPerTickMilli.stone', op: 'mul', value: 1.08 },
    ],
  }),
  tech({
    id: 'stone_shaft_mining', displayName: '深井采石', age: 'castle', researchedAtIds: ['mining_camp'],
    description: '村民采石速率再提高 20%，可更快备齐城墙和城堡所需石料。',
    cost: { food: 175, wood: 125 }, researchTicks: 760, requiresTechIds: ['stone_mining'],
    modifiers: [
      { id: 'shaft_stone_rate', target: villagers, stat: 'gatherer.gatherPerTickMilli.stone', op: 'mul', value: 1.20 },
    ],
  }),
  tech({
    id: 'vein_refining', displayName: '富矿精炼', age: 'imperial', researchedAtIds: ['mining_camp'],
    description: '村民采金和采石速率各提高 15%，普通矿与富矿均生效。',
    cost: { food: 325, wood: 225 }, researchTicks: 1100, requiresTechIds: ['gold_shaft_mining', 'stone_shaft_mining'],
    modifiers: [
      { id: 'refining_gold', target: villagers, stat: 'gatherer.gatherPerTickMilli.gold', op: 'mul', value: 1.15 },
      { id: 'refining_stone', target: villagers, stat: 'gatherer.gatherPerTickMilli.stone', op: 'mul', value: 1.15 },
    ],
  }),

  // Market
  tech({
    id: 'caravan_ledgers', displayName: '商队账簿', age: 'feudal', researchedAtIds: ['market'],
    description: '贸易马车木材造价减少 20%，移动速度 +8%。适合尽早开辟商路。',
    cost: { food: 100, gold: 50 }, researchTicks: 540,
    modifiers: [
      { id: 'ledgers_cart_wood', target: carts, stat: 'cost.wood', op: 'mul', value: 0.80 },
      { id: 'ledgers_cart_speed', target: carts, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.08 },
    ],
  }),
  tech({
    id: 'coinage_charter', displayName: '王室铸币权', age: 'castle', researchedAtIds: ['market'],
    description: '贸易马车生命 +20，市场视野半径 +3 格，可提前发现商路端点附近的袭扰。',
    cost: { wood: 100, gold: 125 }, researchTicks: 680,
    modifiers: [
      { id: 'coinage_cart_hp', target: carts, stat: 'health.maxHp', op: 'add', value: 20 },
      { id: 'coinage_market_sight', target: { defIds: ['market'] }, stat: 'visionRadiusTiles', op: 'add', value: 3 },
    ],
  }),
  tech({
    id: 'grand_merchant_guild', displayName: '万邦商盟', age: 'imperial', researchedAtIds: ['market'],
    description: '贸易马车训练时间减少 25%，移动速度再提高 12%。',
    cost: { food: 300, gold: 225 }, researchTicks: 1050, requiresTechIds: ['caravan_ledgers', 'coinage_charter'],
    modifiers: [
      { id: 'merchant_guild_train', target: carts, stat: 'trainTicks', op: 'mul', value: 0.75 },
      { id: 'merchant_guild_speed', target: carts, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.12 },
    ],
  }),

  // Monastery
  tech({
    id: 'fervor', displayName: '虔诚行军', age: 'castle', researchedAtIds: ['monastery'],
    description: '僧侣移动速度 +18%，更快赶赴圣物所在地与前线。',
    cost: { gold: 120 }, researchTicks: 600,
    modifiers: [
      { id: 'fervor_walk', target: monks, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.18 },
    ],
  }),
  tech({
    id: 'sanctity', displayName: '圣洁护佑', age: 'castle', researchedAtIds: ['monastery'],
    description: '僧侣生命 +20，近战护甲和远程护甲各 +1。',
    cost: { gold: 160 }, researchTicks: 720,
    modifiers: [
      { id: 'sanctity_hp', target: monks, stat: 'health.maxHp', op: 'add', value: 20 },
      { id: 'sanctity_melee', target: monks, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'sanctity_pierce', target: monks, stat: 'health.armorByClass.pierce', op: 'add', value: 1 },
    ],
  }),
  tech({
    id: 'monastic_chronicles', displayName: '修院编年史', age: 'imperial', researchedAtIds: ['monastery'],
    description: '宗教建筑生命 +20%、视野半径 +2 格。建造修道院所需木材减少 25%。',
    cost: { food: 200, gold: 175 }, researchTicks: 900, requiresTechIds: ['sanctity'],
    modifiers: [
      { id: 'chronicles_bld_hp', target: religious, stat: 'health.maxHp', op: 'mul', value: 1.20 },
      { id: 'chronicles_bld_sight', target: religious, stat: 'visionRadiusTiles', op: 'add', value: 2 },
      { id: 'chronicles_monastery_wood', target: { defIds: ['monastery'] }, stat: 'cost.wood', op: 'mul', value: 0.75 },
    ],
  }),

  // Barracks, stable, archery range and siege workshop
  tech({
    id: 'squires', displayName: '侍从行军', age: 'castle', researchedAtIds: ['barracks'],
    description: '步兵移动速度 +10%，包含文明专属步兵。',
    cost: { food: 175 }, researchTicks: 660,
    modifiers: [
      { id: 'squires_walk', target: infantry, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.10 },
    ],
  }),
  tech({
    id: 'arson', displayName: '纵火破城', age: 'castle', researchedAtIds: ['barracks'],
    description: '步兵每击对建筑的特攻 +3，适合步兵主力转入破拆。',
    cost: { food: 150, gold: 75 }, researchTicks: 620,
    modifiers: [
      { id: 'arson_building_bonus', target: infantry, stat: 'combat.primaryAttack.building', op: 'add', value: 3 },
    ],
  }),
  tech({
    id: 'bloodlines', displayName: '良驹血统', age: 'feudal', researchedAtIds: ['stable'],
    description: '骑兵与骆驼兵生命 +15，骑射手同样受益。',
    cost: { food: 150, gold: 100 }, researchTicks: 760,
    modifiers: [
      { id: 'bloodlines_horse_hp', target: horses, stat: 'health.maxHp', op: 'add', value: 15 },
      { id: 'bloodlines_camel_hp', target: camels, stat: 'health.maxHp', op: 'add', value: 15 },
    ],
  }),
  tech({
    id: 'husbandry', displayName: '良马驯养', age: 'castle', researchedAtIds: ['stable'],
    description: '骑兵与骆驼兵移动速度 +10%，骑射手同样受益。',
    cost: { food: 175, wood: 50 }, researchTicks: 680,
    modifiers: [
      { id: 'husbandry_horse_speed', target: horses, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.10 },
      { id: 'husbandry_camel_speed', target: camels, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.10 },
    ],
  }),
  tech({
    id: 'thumb_ring', displayName: '扳指射术', age: 'castle', researchedAtIds: ['archery_range'],
    description: '弓箭手系、骑射手、苍狼弓骑与游牧轻弓骑的穿刺攻击 +1、生命 +5。',
    cost: { food: 175, wood: 150 }, researchTicks: 800,
    modifiers: [
      { id: 'thumb_ring_pierce', target: bowUnits, stat: 'combat.primaryAttack.pierce', op: 'add', value: 1 },
      { id: 'thumb_ring_hp', target: bowUnits, stat: 'health.maxHp', op: 'add', value: 5 },
    ],
  }),
  tech({
    id: 'iron_axles', displayName: '精铁轮轴', age: 'castle', researchedAtIds: ['siege_workshop'],
    description: '冲车、投石车、重型扭力弩炮、巨型投石机与重型加农炮移动速度 +15%、生命 +10%。',
    cost: { wood: 200, gold: 150 }, researchTicks: 880,
    modifiers: [
      { id: 'axles_speed', target: siegeEngines, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.15 },
      { id: 'axles_hp', target: siegeEngines, stat: 'health.maxHp', op: 'mul', value: 1.10 },
    ],
  }),
];

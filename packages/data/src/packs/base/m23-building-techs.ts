import type { StatModifier, TechDef } from '@empire/contracts';

type Research = Pick<TechDef, 'id' | 'displayName' | 'description' | 'age' | 'researchedAtIds' | 'researchTicks' | 'modifiers'> &
  Partial<Pick<TechDef, 'hooks' | 'requiresTechIds'>> & { cost: Partial<TechDef['cost']> };

export function tech({ cost, ...spec }: Research): TechDef {
  return {
    requiresTechIds: [], hooks: [], unlocksEntityIds: [], ...spec,
    cost: { food: 0, wood: 0, gold: 0, stone: 0, ...cost },
  };
}

export function mod(id: string, target: StatModifier['target'], stat: string, op: StatModifier['op'], value: number): StatModifier {
  return { id, target, stat, op, value };
}

const outposts = { tags: ['outpost'] };
const towns = { tags: ['town_center'] };
const villagers = { tags: ['villager'] };
const towers = { tags: ['tower'] };
const defenses = { tags: ['defense'] };
const houses = { tags: ['house'] };
const infantry = { tags: ['military', 'infantry'] };
const healers = { tags: ['healer'] };
const monks = { tags: ['monk'] };
const wonders = { tags: ['wonder'] };
const casemates = { defIds: ['keep_tower', 'stone_bastion', 'theodosian_bastion'] };
const bastion = { defIds: ['stone_bastion'] };
const harbor = { defIds: ['harbor_fort'] };
const camp = { defIds: ['war_camp'] };
const treasury = { defIds: ['treasury_vault'] };
const ram = { defIds: ['battering_ram'] };
const hp = 'health.maxHp', sight = 'visionRadiusTiles', speed = 'locomotion.speedMilliPerTick';
const meleeArmor = 'health.armorByClass.melee', pierceArmor = 'health.armorByClass.pierce';
const range = 'combat.primaryMaxRangeMilli', pierce = 'combat.primaryAttack.pierce';

export const M23_BUILDING_TECHS: TechDef[] = [
  tech({
    id: 'town_watch', displayName: '城镇警备', age: 'dark', researchedAtIds: ['outpost', 'town_center'],
    cost: { food: 65, wood: 25 }, researchTicks: 420,
    description: '侦察哨站视野增加 3 格，城镇中心增加 2 格，村民增加 1 格。',
    modifiers: [
      mod('town_watch_post', outposts, sight, 'add', 3),
      mod('town_watch_center', towns, sight, 'add', 2),
      mod('town_watch_villager', villagers, sight, 'add', 1),
    ],
  }),
  tech({
    id: 'frontier_signal_fires', displayName: '边塞烽烟', age: 'feudal', researchedAtIds: ['outpost', 'watch_tower'],
    cost: { food: 80, wood: 75 }, researchTicks: 500, requiresTechIds: ['town_watch'],
    description: '哨站生命增加 150，木材造价减少 20%。防御建筑视野增加 2 格。',
    modifiers: [
      mod('signal_fires_hp', outposts, hp, 'add', 150),
      mod('signal_fires_wood', outposts, 'cost.wood', 'mul', 0.80),
      mod('signal_fires_sight', defenses, sight, 'add', 2),
    ],
  }),
  tech({
    id: 'town_patrol', displayName: '全城巡哨', age: 'castle', researchedAtIds: ['outpost', 'keep_tower', 'stone_bastion'],
    cost: { food: 180, gold: 100 }, researchTicks: 680, requiresTechIds: ['frontier_signal_fires'],
    description: '村民移速提高 6%，生命增加 10。哨站视野增加 3 格，塔楼增加 2 格。',
    modifiers: [
      mod('town_patrol_pace', villagers, speed, 'mul', 1.06),
      mod('town_patrol_hp', villagers, hp, 'add', 10),
      mod('town_patrol_post', outposts, sight, 'add', 3),
      mod('town_patrol_tower', towers, sight, 'add', 2),
    ],
  }),
  tech({
    id: 'arrowslits', displayName: '箭垛射孔', age: 'feudal', researchedAtIds: ['watch_tower', 'keep_tower'],
    cost: { food: 120, wood: 100 }, researchTicks: 580,
    description: '塔楼穿刺攻击增加 3，射程延伸 1 格。',
    modifiers: [mod('arrowslits_pierce', towers, pierce, 'add', 3), mod('arrowslits_range', towers, range, 'add', 1000)],
  }),
  tech({
    id: 'murder_holes', displayName: '堞口滚石', age: 'castle', researchedAtIds: ['watch_tower', 'keep_tower', 'stone_bastion'],
    cost: { food: 150, stone: 100 }, researchTicks: 640,
    description: '塔楼生命提高 20%，近战护甲增加 2，对攻城器械的伤害增加 4。',
    modifiers: [
      mod('murder_holes_hp', towers, hp, 'mul', 1.20),
      mod('murder_holes_armor', towers, meleeArmor, 'add', 2),
      mod('murder_holes_siege', towers, 'combat.primaryAttack.siege', 'add', 4),
    ],
  }),
  tech({
    id: 'fortified_casemates', displayName: '重装箭室', age: 'castle', researchedAtIds: ['keep_tower', 'stone_bastion'],
    cost: { wood: 160, stone: 140 }, researchTicks: 720,
    description: '要塞箭堡、重型棱堡与狄奥多西重堡各增加 4 个驻军位、2 点远程护甲。塔楼石料造价减少 12%。',
    modifiers: [
      mod('casemates_berths', casemates, 'garrison.capacity', 'add', 4),
      mod('casemates_armor', casemates, pierceArmor, 'add', 2),
      mod('casemates_stone', towers, 'cost.stone', 'mul', 0.88),
    ],
  }),
  tech({
    id: 'bastion_artillery_ports', displayName: '棱堡火炮射口', age: 'imperial', researchedAtIds: ['stone_bastion'],
    cost: { wood: 250, gold: 220, stone: 150 }, researchTicks: 880,
    description: '重型棱堡穿刺攻击增加 5，对攻城器械伤害增加 10，射程延伸 1 格，生命增加 600。',
    modifiers: [
      mod('artillery_ports_pierce', bastion, pierce, 'add', 5),
      mod('artillery_ports_siege', bastion, 'combat.primaryAttack.siege', 'add', 10),
      mod('artillery_ports_range', bastion, range, 'add', 1000),
      mod('artillery_ports_hp', bastion, hp, 'add', 600),
    ],
  }),
  tech({
    id: 'heated_shot', displayName: '烧红炮弹', age: 'castle', researchedAtIds: ['harbor_fort', 'watch_tower'],
    cost: { food: 180, wood: 140, gold: 120 }, researchTicks: 720,
    description: '塔楼对船只伤害增加 16。海防炮台穿刺攻击增加 4，射程延伸 1 格。',
    modifiers: [
      mod('heated_shot_ship', towers, 'combat.primaryAttack.ship', 'add', 16),
      mod('heated_shot_harbor_pierce', harbor, pierce, 'add', 4),
      mod('heated_shot_harbor_range', harbor, range, 'add', 1000),
    ],
  }),
  tech({
    id: 'coastal_chain_boom', displayName: '锁江铁链防线', age: 'imperial', researchedAtIds: ['harbor_fort'],
    cost: { wood: 220, gold: 180, stone: 120 }, researchTicks: 840, requiresTechIds: ['heated_shot'],
    description: '海防炮台生命增加 800，远程护甲增加 2，驻军位增加 4，视野增加 3 格。海防建筑石耗减少 20%。',
    modifiers: [
      mod('chain_boom_hp', harbor, hp, 'add', 800),
      mod('chain_boom_armor', harbor, pierceArmor, 'add', 2),
      mod('chain_boom_berths', harbor, 'garrison.capacity', 'add', 4),
      mod('chain_boom_sight', harbor, sight, 'add', 3),
      mod('chain_boom_stone', { tags: ['naval', 'defense'] }, 'cost.stone', 'mul', 0.80),
    ],
  }),
  tech({
    id: 'hearth_kinship', displayName: '炉火繁衍', age: 'feudal', researchedAtIds: ['house'],
    cost: { food: 90, wood: 60 }, researchTicks: 520,
    description: '每座房屋多容纳 3 人，生命增加 150。',
    modifiers: [
      mod('hearth_kinship_pop', houses, 'populationProvided', 'add', 3),
      mod('hearth_kinship_hp', houses, hp, 'add', 150),
    ],
  }),
  tech({
    id: 'burgage_crafts', displayName: '坊市手工业', age: 'castle', researchedAtIds: ['house'],
    cost: { food: 160, wood: 140 }, researchTicks: 720, requiresTechIds: ['hearth_kinship'],
    description: '房屋视野增加 2 格，木材造价减少 20%。村民建造力提高 15%，负重增加 2。',
    modifiers: [
      mod('burgage_sight', houses, sight, 'add', 2),
      mod('burgage_wood', houses, 'cost.wood', 'mul', 0.80),
      mod('burgage_build', villagers, 'gatherer.buildPowerPerTick', 'mul', 1.15),
      mod('burgage_carry', villagers, 'gatherer.carryCapacity', 'add', 2),
    ],
  }),
  tech({
    id: 'village_militia_levy', displayName: '乡勇征召', age: 'feudal', researchedAtIds: ['town_center'],
    cost: { food: 120, gold: 60 }, researchTicks: 560,
    description: '城镇中心多容纳 5 名驻军，穿刺攻击增加 3。村民生命增加 10，近战攻击增加 2。',
    modifiers: [
      mod('militia_levy_berths', towns, 'garrison.capacity', 'add', 5),
      mod('militia_levy_arrows', towns, pierce, 'add', 3),
      mod('militia_levy_hp', villagers, hp, 'add', 10),
      mod('militia_levy_melee', villagers, 'combat.primaryAttack.melee', 'add', 2),
    ],
  }),
  tech({
    id: 'imperial_bureaucracy', displayName: '尚书省署', age: 'imperial', researchedAtIds: ['town_center'],
    cost: { food: 350, gold: 280 }, researchTicks: 960, requiresTechIds: ['hand_cart'],
    description: '村民训练时间缩短 20%。城镇中心生命提高 25%，石料造价减少 20%。',
    modifiers: [
      mod('bureaucracy_train', { defIds: ['villager'] }, 'trainTicks', 'mul', 0.80),
      mod('bureaucracy_center_hp', towns, hp, 'mul', 1.25),
      mod('bureaucracy_center_stone', towns, 'cost.stone', 'mul', 0.80),
    ],
  }),
  tech({
    id: 'field_rations', displayName: '行军干粮', age: 'feudal', researchedAtIds: ['war_camp'],
    cost: { food: 110, wood: 60 }, researchTicks: 540,
    description: '步兵生命增加 8，食物造价减少 8%。前线军帐生命增加 250，视野增加 2 格。',
    modifiers: [
      mod('field_rations_hp', infantry, hp, 'add', 8),
      mod('field_rations_food', infantry, 'cost.food', 'mul', 0.92),
      mod('field_rations_camp_hp', camp, hp, 'add', 250),
      mod('field_rations_camp_sight', camp, sight, 'add', 2),
    ],
  }),
  tech({
    id: 'forced_march_drums', displayName: '急行战鼓', age: 'castle', researchedAtIds: ['war_camp'],
    cost: { food: 180, gold: 120 }, researchTicks: 700, requiresTechIds: ['field_rations'],
    description: '前线军帐木耗减少 20%，生命增加 350。步兵训练时间缩短 12%。每累计 6 次击杀，若目标为敌方单位，周围 5 格己方步兵恢复 18 点生命。',
    modifiers: [
      mod('march_drums_wood', camp, 'cost.wood', 'mul', 0.80),
      mod('march_drums_hp', camp, hp, 'add', 350),
      mod('march_drums_muster', infantry, 'trainTicks', 'mul', 0.88),
    ],
    hooks: [{ id: 'march_drums_recovery', event: 'onKill', params: {
      victimKind: 'unit', everyNKills: 6, healAllyTag: 'infantry', healRadiusTiles: 5, healNearby: 18,
    } }],
  }),
  tech({
    id: 'bullion_standard', displayName: '官铸金衡', age: 'castle', researchedAtIds: ['treasury_vault'],
    cost: { food: 180, wood: 160 }, researchTicks: 720,
    description: '村民采金速率提高 12%，贸易黄金加成增加 12 个百分点。帝国国库生命增加 500，远程护甲增加 2。',
    modifiers: [
      mod('bullion_standard_mining', villagers, 'gatherer.gatherPerTickMilli.gold', 'mul', 1.12),
      mod('bullion_standard_hp', treasury, hp, 'add', 500),
      mod('bullion_standard_armor', treasury, pierceArmor, 'add', 2),
    ],
    hooks: [{ id: 'bullion_standard_trade', event: 'onMatchStart', params: { tradeBonusGoldPctAdd: 12 } }],
  }),
  tech({
    id: 'royal_exchequer', displayName: '帝国度支使', age: 'imperial', researchedAtIds: ['treasury_vault'],
    cost: { food: 280, wood: 220, stone: 100 }, researchTicks: 920, requiresTechIds: ['bullion_standard'],
    description: '经济建筑石料造价减少 15%，村民采金、采石速率各提高 10%。此后帝王时代的研究费用减少 10%。',
    modifiers: [
      mod('exchequer_stone_cost', { tags: ['economic'] }, 'cost.stone', 'mul', 0.85),
      mod('exchequer_gold_rate', villagers, 'gatherer.gatherPerTickMilli.gold', 'mul', 1.10),
      mod('exchequer_stone_rate', villagers, 'gatherer.gatherPerTickMilli.stone', 'mul', 1.10),
    ],
    hooks: [{ id: 'exchequer_research', event: 'onAgeUp', params: { imperial: 0.90 } }],
  }),
  tech({
    id: 'gillnets', displayName: '深海拖网', age: 'dark', researchedAtIds: ['dock'],
    cost: { food: 75, wood: 75 }, researchTicks: 480,
    description: '渔船捕捞速率提高 25%，每趟多载 5 食物。',
    modifiers: [
      mod('gillnets_fishing', { tags: ['fishing_boat'] }, 'gatherer.gatherPerTickMilli.food', 'mul', 1.25),
      mod('gillnets_hold', { tags: ['fishing_boat'] }, 'gatherer.carryCapacity', 'add', 5),
    ],
  }),
  tech({
    id: 'clinker_hulls', displayName: '叠板船壳', age: 'feudal', researchedAtIds: ['dock'],
    cost: { food: 120, wood: 140 }, researchTicks: 600,
    description: '船只生命提高 18%，远程护甲增加 1。码头视野增加 2 格。',
    modifiers: [
      mod('clinker_hulls_hp', { tags: ['ship'] }, hp, 'mul', 1.18),
      mod('clinker_hulls_armor', { tags: ['ship'] }, pierceArmor, 'add', 1),
      mod('clinker_hulls_dock', { tags: ['dock'] }, sight, 'add', 2),
    ],
  }),
  tech({
    id: 'naval_ram_prows', displayName: '撞角战艏', age: 'castle', researchedAtIds: ['dock'],
    cost: { wood: 220, gold: 160 }, researchTicks: 760, requiresTechIds: ['clinker_hulls'],
    description: '战船对船只伤害增加 5，对建筑伤害增加 8，移速提高 8%。',
    modifiers: [
      mod('ram_prows_ship', { tags: ['ship', 'military'] }, 'combat.primaryAttack.ship', 'add', 5),
      mod('ram_prows_building', { tags: ['ship', 'military'] }, 'combat.primaryAttack.building', 'add', 8),
      mod('ram_prows_speed', { tags: ['ship', 'military'] }, speed, 'mul', 1.08),
    ],
  }),
  tech({
    id: 'ironclad_rams', displayName: '包铁冲车甲', age: 'castle', researchedAtIds: ['siege_workshop'],
    cost: { food: 160, wood: 140, gold: 100 }, researchTicks: 680,
    description: '冲车生命增加 75，近战护甲增加 2，驻军位增加 2，对建筑伤害增加 40。',
    modifiers: [
      mod('ironclad_ram_hp', ram, hp, 'add', 75),
      mod('ironclad_ram_armor', ram, meleeArmor, 'add', 2),
      mod('ironclad_ram_berths', ram, 'garrison.capacity', 'add', 2),
      mod('ironclad_ram_damage', ram, 'combat.primaryAttack.building', 'add', 40),
    ],
  }),
  tech({
    id: 'greased_torsion_springs', displayName: '油润扭力绞盘', age: 'castle', researchedAtIds: ['siege_workshop'],
    cost: { wood: 220, gold: 180 }, researchTicks: 760,
    description: '投石车与重型扭力弩炮射程延伸 1 格，对攻城器械伤害增加 12。',
    modifiers: [
      mod('torsion_springs_range', { defIds: ['mangonel', 'springald'] }, range, 'add', 1000),
      mod('torsion_springs_siege', { defIds: ['mangonel', 'springald'] }, 'combat.primaryAttack.siege', 'add', 12),
    ],
  }),
  tech({
    id: 'shrapnel_canisters', displayName: '开花霰弹', age: 'imperial', researchedAtIds: ['siege_workshop'],
    cost: { food: 280, wood: 260, gold: 240 }, researchTicks: 920, requiresTechIds: ['iron_axles'],
    description: '投石车和重型加农炮的近战类伤害增加 10。风琴连发火炮穿刺攻击增加 2，对步兵伤害增加 4。',
    modifiers: [
      mod('shrapnel_canisters_impact', { defIds: ['mangonel', 'bombard_cannon'] }, 'combat.primaryAttack.melee', 'add', 10),
      mod('shrapnel_canisters_pierce', { defIds: ['organ_gun'] }, pierce, 'add', 2),
      mod('shrapnel_canisters_infantry', { defIds: ['organ_gun'] }, 'combat.primaryAttack.infantry', 'add', 4),
    ],
  }),
  tech({
    id: 'herbal_medicine', displayName: '草药急救', age: 'castle', researchedAtIds: ['monastery'],
    cost: { food: 120, gold: 140 }, researchTicks: 600,
    description: '医官生命增加 18，移速提高 12%。脱战的己方军队每 2 秒恢复 2 点生命。',
    modifiers: [mod('herbal_medicine_hp', healers, hp, 'add', 18), mod('herbal_medicine_pace', healers, speed, 'mul', 1.12)],
    hooks: [{ id: 'herbal_medicine_recovery', event: 'periodicAura', params: {
      intervalTicks: 40, targetKind: 'unit', tagFilter: 'military', healAmount: 2, outOfCombatOnly: true,
    } }],
  }),
  tech({
    id: 'illumination', displayName: '圣光启迪', age: 'imperial', researchedAtIds: ['monastery'],
    cost: { gold: 260 }, researchTicks: 800, requiresTechIds: ['fervor'],
    description: '僧侣黄金造价减少 20%，视野增加 3 格。僧侣和医官训练时间缩短 20%。',
    modifiers: [
      mod('illumination_gold', monks, 'cost.gold', 'mul', 0.80),
      mod('illumination_monk_muster', monks, 'trainTicks', 'mul', 0.80),
      mod('illumination_sight', monks, sight, 'add', 3),
      mod('illumination_healer_muster', healers, 'trainTicks', 'mul', 0.80),
    ],
  }),
  tech({
    id: 'theocracy_tithe', displayName: '教区什一奉献', age: 'imperial', researchedAtIds: ['monastery'],
    cost: { food: 220, gold: 240 }, researchTicks: 840, requiresTechIds: ['monastic_chronicles'],
    description: '宗教建筑提供的人口上限增加 8，生命增加 400。每建成一座宗教建筑返还 60 木材。',
    modifiers: [
      mod('theocracy_tithe_pop', { tags: ['religious'] }, 'populationProvided', 'add', 8),
      mod('theocracy_tithe_hp', { tags: ['religious'] }, hp, 'add', 400),
    ],
    hooks: [{ id: 'theocracy_tithe_refund', event: 'onBuildingComplete', params: { tagFilter: 'religious', flatWoodRefund: 60 } }],
  }),
  tech({
    id: 'monumental_patronage', displayName: '盛世营建诏', age: 'imperial', researchedAtIds: ['wonder'],
    cost: { food: 350, wood: 350, gold: 250 }, researchTicks: 900,
    description: '己方建筑生命提高 10%。奇观生命额外提高 25%，近战与远程护甲各增加 3，视野增加 6 格。',
    modifiers: [
      mod('patronage_wonder_hp', wonders, hp, 'mul', 1.25),
      mod('patronage_wonder_melee', wonders, meleeArmor, 'add', 3),
      mod('patronage_wonder_pierce', wonders, pierceArmor, 'add', 3),
      mod('patronage_wonder_sight', wonders, sight, 'add', 6),
      mod('patronage_building_hp', { tags: ['building'], notTags: ['gaia', 'neutral_objective'] }, hp, 'mul', 1.10),
    ],
  }),
  tech({
    id: 'sovereign_crusade', displayName: '天命征召', age: 'imperial', researchedAtIds: ['wonder'],
    cost: { food: 450, gold: 450 }, researchTicks: 950,
    description: '军队训练时间缩短 20%，生命提高 10%。每累计 5 次击杀，全军攻击提高 15%，持续 8 秒。',
    modifiers: [
      mod('sovereign_crusade_muster', { tags: ['military'] }, 'trainTicks', 'mul', 0.80),
      mod('sovereign_crusade_hp', { tags: ['military'] }, hp, 'mul', 1.10),
    ],
    hooks: [{ id: 'sovereign_crusade_rally', event: 'onKill', params: {
      everyNKills: 5, attackBuffPct: 15, buffTicks: 160, buffLabel: '奇观天命',
    } }],
  }),
];

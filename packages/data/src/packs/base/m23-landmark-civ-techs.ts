import type { TechDef } from '@empire/contracts';
import { mod, tech } from './m23-building-techs.js';

const villagers = { tags: ['villager'] };
const military = { tags: ['military'] };
const merchants = { tags: ['trade'] };
const infantry = { tags: ['infantry'] };
const antiCavalry = { tags: ['anti_cavalry'] };
const cavalry = { tags: ['cavalry'] };
const heavyCavalry = { tags: ['heavy_cavalry'] };
const monks = { tags: ['monk'] };
const gunpowder = { tags: ['gunpowder'] };
const siege = { tags: ['siege'] };
const defenses = { tags: ['defense'] };
const ships = { tags: ['ship'] };
const fireShips = { defIds: ['dromon_fire_ship', 'fire_ship'] };
const cistern = { defIds: ['aqueduct_cistern'] };
const obsidianWarriors = { defIds: ['jaguar_warrior', 'eagle_scout'] };
const pagoda = { defIds: ['pagoda_beacon'] };
const berserkers = { defIds: ['frost_berserker'] };
const pasture = { defIds: ['ovoo_pasture'] };
const steppeArchers = { defIds: ['nomad_horse_archer', 'steppe_mangudai'] };

const health = 'health.maxHp';
const speed = 'locomotion.speedMilliPerTick';
const sight = 'visionRadiusTiles';

export const M23_LANDMARK_CIV_TECHS: TechDef[] = [
  // Two technologies at each of the six age-up landmarks.
  tech({
    id: 'chartered_ledgers', displayName: '皇家商契', age: 'feudal', researchedAtIds: ['landmark_feudal_eco'],
    cost: { food: 100, wood: 80 }, researchTicks: 520,
    description: '村民负重 +3，采食和伐木速率各提高 8%。每建成一座经济建筑，返还实际造价的 12%。',
    modifiers: [
      mod('charter_carry', villagers, 'gatherer.carryCapacity', 'add', 3),
      mod('charter_food', villagers, 'gatherer.gatherPerTickMilli.food', 'mul', 1.08),
      mod('charter_timber', villagers, 'gatherer.gatherPerTickMilli.wood', 'mul', 1.08),
    ],
    hooks: [{ id: 'charter_rebate', event: 'onBuildingComplete', params: { tagFilter: 'economic', refundPercent: 12 } }],
  }),
  tech({
    id: 'merchant_exemptions', displayName: '御准免税路引', age: 'castle', researchedAtIds: ['landmark_feudal_eco'],
    requiresTechIds: ['chartered_ledgers'], cost: { food: 180, gold: 140 }, researchTicks: 680,
    description: '贸易马车木材造价降低 20%、移速提高 12%。交货时基础黄金收益额外增加 15%，另得 12 食物。',
    modifiers: [
      mod('exemptions_wood', merchants, 'cost.wood', 'mul', 0.80),
      mod('exemptions_pace', merchants, speed, 'mul', 1.12),
    ],
    hooks: [{ id: 'exemptions_toll', event: 'onMatchStart', params: { tradeBonusGoldPctAdd: 15, tradeBonusFoodAdd: 12 } }],
  }),
  tech({
    id: 'muster_roll_call', displayName: '演武点卯册', age: 'feudal', researchedAtIds: ['landmark_feudal_mil'],
    cost: { food: 110, gold: 70 }, researchTicks: 520,
    description: '军队训练时间缩短 10%，兵营木材造价降低 18%。铁砧演武要塞影响圈内每名新兵返还 8 食物。',
    modifiers: [
      mod('roll_call_training', military, 'trainTicks', 'mul', 0.90),
      mod('roll_call_barracks', { tags: ['barracks'] }, 'cost.wood', 'mul', 0.82),
    ],
    hooks: [{ id: 'roll_call_rations', event: 'onUnitSpawn', params: {
      tagFilter: 'military', withinAuraOf: 'landmark_feudal_mil', foodRefund: 8,
    } }],
  }),
  tech({
    id: 'tempered_spearheads', displayName: '百炼枪锋', age: 'castle', researchedAtIds: ['landmark_feudal_mil'],
    requiresTechIds: ['muster_roll_call'], cost: { food: 200, gold: 150 }, researchTicks: 720,
    description: '反骑部队对骑兵特攻 +5、生命 +10。步兵的近战攻击增加 1 点。',
    modifiers: [
      mod('spearheads_horse', antiCavalry, 'combat.primaryAttack.cavalry', 'add', 5),
      mod('spearheads_health', antiCavalry, health, 'add', 10),
      mod('spearheads_melee', infantry, 'combat.primaryAttack.melee', 'add', 1),
    ],
  }),
  tech({
    id: 'abbey_scriptorium', displayName: '修院抄经阁', age: 'castle', researchedAtIds: ['landmark_castle_eco'],
    cost: { food: 160, gold: 180 }, researchTicks: 700,
    description: '宗教建筑节省 22% 木材，僧侣生命 +15、移速提高 12%。城堡和帝王时代的后续研究费用降低 10%。',
    modifiers: [
      mod('scriptorium_wood', { tags: ['religious'] }, 'cost.wood', 'mul', 0.78),
      mod('scriptorium_health', monks, health, 'add', 15), mod('scriptorium_pace', monks, speed, 'mul', 1.12),
    ],
    hooks: [{ id: 'scriptorium_tuition', event: 'onAgeUp', params: { castle: 0.90, imperial: 0.90 } }],
  }),
  tech({
    id: 'sanctuary_alms', displayName: '圣辉济世施舍', age: 'imperial', researchedAtIds: ['landmark_castle_eco'],
    requiresTechIds: ['abbey_scriptorium'], cost: { food: 260, gold: 240 }, researchTicks: 860,
    description: '村民生命 +12，近战与远程护甲各 +1。脱战的本方步兵每 40 刻恢复 3 点生命。',
    modifiers: [
      mod('alms_health', villagers, health, 'add', 12),
      mod('alms_melee_armor', villagers, 'health.armorByClass.melee', 'add', 1),
      mod('alms_pierce_armor', villagers, 'health.armorByClass.pierce', 'add', 1),
    ],
    hooks: [{ id: 'alms_recovery', event: 'periodicAura', params: {
      intervalTicks: 40, targetKind: 'unit', tagFilter: 'infantry', healAmount: 3, outOfCombatOnly: true,
    } }],
  }),
  tech({
    id: 'royal_war_college', displayName: '皇家参谋院', age: 'castle', researchedAtIds: ['landmark_castle_mil'],
    cost: { food: 220, gold: 200 }, researchTicks: 760,
    description: '军事单位训练时间缩短 12%。军事单位与设施视野 +1 格、黄金造价降低 8%。军学院影响圈内每名新兵返还 6 黄金。',
    modifiers: [
      mod('war_college_training', military, 'trainTicks', 'mul', 0.88),
      mod('war_college_sight', military, sight, 'add', 1), mod('war_college_gold', military, 'cost.gold', 'mul', 0.92),
    ],
    hooks: [{ id: 'war_college_stipend', event: 'onUnitSpawn', params: {
      tagFilter: 'military', withinAuraOf: 'landmark_castle_mil', goldRefund: 6,
    } }],
  }),
  tech({
    id: 'lionheart_cavalry_drills', displayName: '狮心骑兵操典', age: 'imperial', researchedAtIds: ['landmark_castle_mil'],
    requiresTechIds: ['royal_war_college'], cost: { food: 340, gold: 280 }, researchTicks: 920,
    description: '骑兵生命提高 10%、移速提高 8%，近战步兵移速提高 6%。能冲锋的部队额外获得相当于基础伤害 20% 的冲锋加成。',
    modifiers: [
      mod('lionheart_health', cavalry, health, 'mul', 1.10), mod('lionheart_pace', cavalry, speed, 'mul', 1.08),
      mod('lionheart_infantry_pace', { tags: ['infantry', 'melee'] }, speed, 'mul', 1.06),
    ],
    hooks: [{ id: 'lionheart_charge', event: 'onMatchStart', params: { chargeBonusPctAdd: 20 } }],
  }),
  tech({
    id: 'world_clearinghouse', displayName: '万国清算行', age: 'imperial', researchedAtIds: ['landmark_imperial_eco'],
    cost: { food: 300, wood: 250 }, researchTicks: 880,
    description: '贸易马车生命 +40、移速提高 18%。交货时基础黄金收益额外增加 25%，另得 20 食物。',
    modifiers: [mod('clearinghouse_pace', merchants, speed, 'mul', 1.18), mod('clearinghouse_health', merchants, health, 'add', 40)],
    hooks: [{ id: 'clearinghouse_dividend', event: 'onMatchStart', params: { tradeBonusGoldPctAdd: 25, tradeBonusFoodAdd: 20 } }],
  }),
  tech({
    id: 'imperial_guild_charter', displayName: '万国百工特许令', age: 'imperial', researchedAtIds: ['landmark_imperial_eco'],
    cost: { food: 320, gold: 260 }, researchTicks: 900,
    description: '村民采集食物、木材、黄金、石料的速率各提高 10%，建造力提高 20%。',
    modifiers: [
      mod('guild_food', villagers, 'gatherer.gatherPerTickMilli.food', 'mul', 1.10),
      mod('guild_timber', villagers, 'gatherer.gatherPerTickMilli.wood', 'mul', 1.10),
      mod('guild_gold', villagers, 'gatherer.gatherPerTickMilli.gold', 'mul', 1.10),
      mod('guild_stone', villagers, 'gatherer.gatherPerTickMilli.stone', 'mul', 1.10),
      mod('guild_construction', villagers, 'gatherer.buildPowerPerTick', 'mul', 1.20),
    ],
  }),
  tech({
    id: 'ordnance_standardized_bore', displayName: '火炮制式膛径', age: 'imperial', researchedAtIds: ['landmark_imperial_mil'],
    cost: { wood: 320, gold: 340 }, researchTicks: 920,
    description: '火药部队穿刺攻击 +3、训练时间缩短 15%，攻城器械节省 12% 黄金。在火药统帅部影响圈内出阵的火药部队每支返还 15 黄金。',
    modifiers: [
      mod('ordnance_pierce', gunpowder, 'combat.primaryAttack.pierce', 'add', 3),
      mod('ordnance_training', gunpowder, 'trainTicks', 'mul', 0.85),
      mod('ordnance_gold', siege, 'cost.gold', 'mul', 0.88),
    ],
    hooks: [{ id: 'ordnance_inspection', event: 'onUnitSpawn', params: {
      tagFilter: 'gunpowder', withinAuraOf: 'landmark_imperial_mil', goldRefund: 15,
    } }],
  }),
  tech({
    id: 'imperial_field_fortifications', displayName: '御前野战筑垒', age: 'imperial', researchedAtIds: ['landmark_imperial_mil'],
    cost: { wood: 300, gold: 250, stone: 150 }, researchTicks: 900,
    description: '防御设施生命提高 18%，有武器的设施穿刺攻击 +3。受损的防御建筑每 40 刻恢复 6 点生命。',
    modifiers: [
      mod('field_forts_health', defenses, health, 'mul', 1.18),
      mod('field_forts_pierce', defenses, 'combat.primaryAttack.pierce', 'add', 3),
    ],
    hooks: [{ id: 'field_forts_repairs', event: 'periodicAura', params: {
      intervalTicks: 40, targetKind: 'building', tagFilter: 'defense', healAmount: 6,
    } }],
  }),

  // Research is exclusive to the civilization that can build the host.
  tech({
    id: 'hydraulic_watermills', displayName: '高架水渠磨坊', age: 'feudal', researchedAtIds: ['aqueduct_cistern'],
    cost: { food: 100, wood: 90 }, researchTicks: 540,
    description: '新建与续种的农田增加 85 食物储量，村民采食提高 8%、采石提高 10%。',
    modifiers: [
      mod('watermills_farm', { tags: ['farm'] }, 'resourceNode.initialAmount', 'add', 85),
      mod('watermills_food', villagers, 'gatherer.gatherPerTickMilli.food', 'mul', 1.08),
      mod('watermills_stone', villagers, 'gatherer.gatherPerTickMilli.stone', 'mul', 1.10),
    ],
  }),
  tech({
    id: 'byzantine_greek_fire_siphons', displayName: '蓄水虹吸火油', age: 'castle', researchedAtIds: ['aqueduct_cistern'],
    cost: { wood: 180, gold: 160 }, researchTicks: 720,
    description: '喷火战船与德罗蒙的火焰攻击 +3、射程 +0.6 格。蓄水池生命 +450、视野 +3 格。',
    modifiers: [
      mod('siphons_fire', fireShips, 'combat.primaryAttack.fire', 'add', 3),
      mod('siphons_range', fireShips, 'combat.primaryMaxRangeMilli', 'add', 600),
      mod('siphons_health', cistern, health, 'add', 450), mod('siphons_sight', cistern, sight, 'add', 3),
    ],
  }),
  tech({
    id: 'steam_rail_haulage', displayName: '蒸汽矿轨重载', age: 'castle', researchedAtIds: ['iron_rail_depot'],
    cost: { food: 160, wood: 180 }, researchTicks: 700,
    description: '村民负重 +5，采金和采石速率各提高 10%。蒸汽铁道矿站生命 +500。',
    modifiers: [
      mod('haulage_carry', villagers, 'gatherer.carryCapacity', 'add', 5),
      mod('haulage_gold', villagers, 'gatherer.gatherPerTickMilli.gold', 'mul', 1.10),
      mod('haulage_stone', villagers, 'gatherer.gatherPerTickMilli.stone', 'mul', 1.10),
      mod('haulage_health', { defIds: ['iron_rail_depot'] }, health, 'add', 500),
    ],
  }),
  tech({
    id: 'armored_supply_bogies', displayName: '铁道炮架轮车', age: 'imperial', researchedAtIds: ['iron_rail_depot'],
    requiresTechIds: ['steam_rail_haulage'], cost: { wood: 260, gold: 240 }, researchTicks: 860,
    description: '攻城器械移速提高 12%、木材造价降低 12%。矿站影响圈内出阵的火药部队每支返还 12 木材、12 黄金。',
    modifiers: [mod('bogies_pace', siege, speed, 'mul', 1.12), mod('bogies_wood', siege, 'cost.wood', 'mul', 0.88)],
    hooks: [{ id: 'bogies_supply', event: 'onUnitSpawn', params: {
      tagFilter: 'gunpowder', withinAuraOf: 'iron_rail_depot', woodRefund: 12, goldRefund: 12,
    } }],
  }),
  tech({
    id: 'chivalric_tournaments', displayName: '王室比武大会', age: 'castle', researchedAtIds: ['jousting_arena'],
    cost: { food: 200, gold: 180 }, researchTicks: 740,
    description: '重骑训练时间缩短 15%、近战攻击 +2。皇家比武场视野 +3 格，影响圈内每名新晋重骑返还 15 食物。',
    modifiers: [
      mod('tournaments_training', heavyCavalry, 'trainTicks', 'mul', 0.85),
      mod('tournaments_melee', heavyCavalry, 'combat.primaryAttack.melee', 'add', 2),
      mod('tournaments_sight', { defIds: ['jousting_arena'] }, sight, 'add', 3),
    ],
    hooks: [{ id: 'tournaments_prize', event: 'onUnitSpawn', params: {
      tagFilter: 'heavy_cavalry', withinAuraOf: 'jousting_arena', foodRefund: 15,
    } }],
  }),
  tech({
    id: 'house_of_wisdom_astronomy', displayName: '天文星盘与译经', age: 'castle', researchedAtIds: ['madrasa_dome'],
    cost: { food: 150, gold: 175 }, researchTicks: 700,
    description: '船只视野 +3 格、移速提高 10%，僧侣黄金造价降低 18%。后续科技在城堡时代节省 12% 研究费用，帝王时代节省 15%。',
    modifiers: [
      mod('astronomy_sight', ships, sight, 'add', 3), mod('astronomy_pace', ships, speed, 'mul', 1.10),
      mod('astronomy_gold', monks, 'cost.gold', 'mul', 0.82),
    ],
    hooks: [{ id: 'astronomy_tuition', event: 'onAgeUp', params: { castle: 0.88, imperial: 0.85 } }],
  }),
  tech({
    id: 'volcanic_glass_tempering', displayName: '火山黑曜石淬刃', age: 'castle', researchedAtIds: ['obsidian_forge'],
    cost: { food: 180, gold: 160 }, researchTicks: 720,
    description: '烈阳豹武士与鹰羽斥候近战攻击 +2、生命 +10。每第三次击灭敌军时，若目标为单位则获赏 18 黄金。',
    modifiers: [
      mod('obsidian_melee', obsidianWarriors, 'combat.primaryAttack.melee', 'add', 2),
      mod('obsidian_health', obsidianWarriors, health, 'add', 10),
    ],
    hooks: [{ id: 'obsidian_spoils', event: 'onKill', params: { victimKind: 'unit', everyNKills: 3, gold: 18 } }],
  }),
  tech({
    id: 'signal_lantern_network', displayName: '千里烽燧灯阵', age: 'castle', researchedAtIds: ['pagoda_beacon'],
    cost: { wood: 180, stone: 120 }, researchTicks: 700,
    description: '射手与防御设施视野 +2 格。烽火宝塔额外增加 4 格视野、2 格射程与 3 点穿刺攻击。建成防御设施返还 15 木材。',
    modifiers: [
      mod('lantern_range', pagoda, 'combat.primaryMaxRangeMilli', 'add', 2000),
      mod('lantern_pierce', pagoda, 'combat.primaryAttack.pierce', 'add', 3), mod('lantern_sight', pagoda, sight, 'add', 4),
      mod('lantern_archers', { tags: ['archer'] }, sight, 'add', 2), mod('lantern_defenses', defenses, sight, 'add', 2),
    ],
    hooks: [{ id: 'lantern_rebate', event: 'onBuildingComplete', params: { tagFilter: 'defense', flatWoodRefund: 15 } }],
  }),
  tech({
    id: 'skaldic_war_chants', displayName: '吟游战诗刻石', age: 'castle', researchedAtIds: ['runestone_circle'],
    cost: { food: 190, gold: 150 }, researchTicks: 720,
    description: '霜狼狂战士近战攻击 +2、移速提高 10%，步兵生命 +10。每第三次击灭敌军时，若目标为单位，其周围 5 格内的本方步兵各恢复 22 点生命。',
    modifiers: [
      mod('skaldic_melee', berserkers, 'combat.primaryAttack.melee', 'add', 2),
      mod('skaldic_pace', berserkers, speed, 'mul', 1.10), mod('skaldic_health', infantry, health, 'add', 10),
    ],
    hooks: [{ id: 'skaldic_recovery', event: 'onKill', params: {
      victimKind: 'unit', everyNKills: 3, healAllyTag: 'infantry', healRadiusTiles: 5, healNearby: 22,
    } }],
  }),
  tech({
    id: 'steppe_nomadic_herds', displayName: '长生天转场牧法', age: 'feudal', researchedAtIds: ['ovoo_pasture'],
    cost: { food: 90, wood: 80 }, researchTicks: 520,
    description: '牧栏敖包提供的人口上限 +4、生命 +300。游牧轻弓骑和苍狼弓骑训练时间缩短 15%、木材造价降低 10%。',
    modifiers: [
      mod('nomadic_housing', pasture, 'populationProvided', 'add', 4), mod('nomadic_health', pasture, health, 'add', 300),
      mod('nomadic_training', steppeArchers, 'trainTicks', 'mul', 0.85), mod('nomadic_wood', steppeArchers, 'cost.wood', 'mul', 0.90),
    ],
  }),
];

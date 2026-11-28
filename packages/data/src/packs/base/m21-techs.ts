import type { StatModifier, TechDef } from '@empire/contracts';

type Research = Pick<TechDef, 'id' | 'displayName' | 'description' | 'age' | 'researchedAtIds' | 'researchTicks'> &
  Partial<Pick<TechDef, 'exclusiveGroup' | 'modifiers' | 'hooks'>> & { cost: Partial<TechDef['cost']> };

function tech({ cost, ...spec }: Research): TechDef {
  return { modifiers: [], hooks: [], ...spec, cost: { food: 0, wood: 0, gold: 0, stone: 0, ...cost },
    requiresTechIds: [], unlocksEntityIds: [] };
}

const cavalry = { tags: ['military', 'cavalry'] };
const bow = { tags: ['military', 'archer', 'ranged'], notTags: ['gunpowder'] };
const train = 'trainTicks', speed = 'locomotion.speedMilliPerTick', sight = 'visionRadiusTiles';
function mod(id: string, target: StatModifier['target'], stat: string, op: StatModifier['op'], value: number): StatModifier {
  return { id, target, stat, op, value };
}

export const M21_TECHS: TechDef[] = [
  tech({
    id: 'm21_shock_saddles', displayName: '贯阵重鞍', age: 'castle', exclusiveGroup: 'm21_cavalry_tack',
    researchedAtIds: ['stable'], cost: { food: 220, gold: 180 }, researchTicks: 740,
    description: '重骑生命提高 12%。能冲锋的骑兵，冲锋额外伤害再提高基础伤害的 25%。与「驿路换马」互斥。',
    modifiers: [mod('shock_heavy_hp', { tags: ['heavy_cavalry'] }, 'health.maxHp', 'mul', 1.12)],
    hooks: [{ id: 'shock_charge', event: 'onMatchStart', params: { chargeBonusPctAdd: 25 } }],
  }),
  tech({
    id: 'm21_remount_posts', displayName: '驿路换马', age: 'castle', exclusiveGroup: 'm21_cavalry_tack',
    researchedAtIds: ['stable'], cost: { food: 220, gold: 180 }, researchTicks: 740,
    description: '马骑兵移动速度提高 14%、视野增加 2 格，生命减少 8%。与「贯阵重鞍」互斥。',
    modifiers: [mod('remount_pace', cavalry, speed, 'mul', 1.14), mod('remount_sight', cavalry, sight, 'add', 2),
      mod('remount_hp', cavalry, 'health.maxHp', 'mul', 0.92)],
  }),
  tech({
    id: 'm21_siege_arrows', displayName: '攻垒火矢', age: 'castle', exclusiveGroup: 'm21_archer_payload',
    researchedAtIds: ['archery_range'], cost: { wood: 180, gold: 160 }, researchTicks: 700,
    description: '非火药射手每击对建筑增加 6 点特攻，射程缩短半格。与「拒骑重镞」互斥。',
    modifiers: [mod('siege_arrows_building', bow, 'combat.primaryAttack.building', 'add', 6),
      mod('siege_arrows_range', bow, 'combat.primaryMaxRangeMilli', 'add', -500)],
  }),
  tech({
    id: 'm21_rider_barbs', displayName: '拒骑重镞', age: 'castle', exclusiveGroup: 'm21_archer_payload',
    researchedAtIds: ['archery_range'], cost: { wood: 180, gold: 160 }, researchTicks: 700,
    description: '非火药射手每击对马骑兵增加 5 点特攻，对骆驼增加 4 点特攻。与「攻垒火矢」互斥。',
    modifiers: [mod('barbs_horse', bow, 'combat.primaryAttack.cavalry', 'add', 5),
      mod('barbs_camel', bow, 'combat.primaryAttack.camel', 'add', 4)],
  }),
  tech({
    id: 'm21_march_column', displayName: '随军辎队', age: 'castle', exclusiveGroup: 'm21_frontier_service',
    researchedAtIds: ['barracks', 'arsenal'], cost: { food: 150, wood: 150, gold: 100 }, researchTicks: 800,
    description: '工兵与掌旗医官移速提高 20%、训练时间减少 20%。野战拒马节省 30% 木材。与「守望戍区」互斥。',
    modifiers: [mod('column_pace', { defIds: ['field_pioneer', 'hospitaller_standard'] }, speed, 'mul', 1.20),
      mod('column_muster', { defIds: ['field_pioneer', 'hospitaller_standard'] }, train, 'mul', 0.80),
      mod('column_stakes', { tags: ['stakes'] }, 'cost.wood', 'mul', 0.70)],
  }),
  tech({
    id: 'm21_watch_districts', displayName: '守望戍区', age: 'castle', exclusiveGroup: 'm21_frontier_service',
    researchedAtIds: ['barracks', 'arsenal'], cost: { food: 150, wood: 150, gold: 100 }, researchTicks: 800,
    description: '可驻军的塔楼增加 3 个驻军位，哨站与塔楼视野增加 2 格，塔楼武器射程增加 1 格。与「随军辎队」互斥。',
    modifiers: [mod('district_berths', { tags: ['tower'] }, 'garrison.capacity', 'add', 3),
      mod('district_watch', { tags: ['tower'] }, sight, 'add', 2), mod('district_post', { tags: ['outpost'] }, sight, 'add', 2),
      mod('district_reach', { tags: ['tower'] }, 'combat.primaryMaxRangeMilli', 'add', 1000)],
  }),
  tech({
    id: 'm21_trail_survey', displayName: '山川图志', age: 'castle',
    researchedAtIds: ['university'], cost: { wood: 140, gold: 120 }, researchTicks: 620,
    description: '斥候骑兵与鹰羽斥候的视野增加 4 格；侦察哨站的木材造价减半，便于沿边境铺设视野。',
    modifiers: [mod('survey_scouts', { defIds: ['scout_cavalry', 'eagle_scout'] }, sight, 'add', 4),
      mod('survey_posts', { tags: ['outpost'] }, 'cost.wood', 'mul', 0.50)],
  }),
  tech({
    id: 'm21_hospital_stations', displayName: '行营施药所', age: 'castle',
    researchedAtIds: ['monastery'], cost: { food: 180, gold: 130 }, researchTicks: 680,
    description: '掌旗医官训练所需黄金减少 25%。每建成一座宗教建筑，为周围 6 格内的本方步兵立即恢复 36 点生命。',
    modifiers: [mod('station_physicians', { defIds: ['hospitaller_standard'] }, 'cost.gold', 'mul', 0.75)],
    hooks: [{ id: 'station_relief', event: 'onBuildingComplete', params: {
      tagFilter: 'religious', healAllyTag: 'infantry', healRadiusTiles: 6, healNearby: 36 } }],
  }),
  tech({
    id: 'ut_estate_lances', displayName: '庄园授带礼', age: 'imperial',
    researchedAtIds: ['chapter_house', 'castle'], cost: { food: 300, gold: 240 }, researchTicks: 900,
    description: '在骑士修会堂影响圈内出阵的每名重骑返还 16 黄金；重骑训练时间减少 15%。',
    modifiers: [mod('estate_muster', { tags: ['heavy_cavalry'] }, train, 'mul', 0.85)],
    hooks: [{ id: 'estate_investiture', event: 'onUnitSpawn', params: {
      tagFilter: 'heavy_cavalry', withinAuraOf: 'chapter_house', goldRefund: 16 } }],
  }),
  tech({
    id: 'ut_kurultai_spoils', displayName: '分牧犒骑', age: 'castle',
    researchedAtIds: ['khan_ger_fort', 'castle'], cost: { food: 230, gold: 160 }, researchTicks: 760,
    description: '摧毁敌方建筑时，围在废墟 5 格内的本方马骑兵各恢复 24 点生命；牧栏敖包额外提供 5 人口。',
    modifiers: [mod('kurultai_pastures', { defIds: ['ovoo_pasture'] }, 'populationProvided', 'add', 5)],
    hooks: [{ id: 'kurultai_share', event: 'onKill', params: {
      victimKind: 'building', healAllyTag: 'cavalry', healRadiusTiles: 5, healNearby: 24 } }],
  }),
  tech({
    id: 'ut_arsenal_rotations', displayName: '军器轮班籍', age: 'castle',
    researchedAtIds: ['imperial_academy', 'castle'], cost: { wood: 180, gold: 160 }, researchTicks: 760,
    description: '连弩手与火绳枪兵训练时间减少 20%；若在晋升帝王前研究完成，升代时另发木材 180。',
    modifiers: [mod('rotations_muster', { defIds: ['repeater_crossbowman', 'hand_cannoneer'] }, train, 'mul', 0.80)],
    hooks: [{ id: 'rotations_timber', event: 'onAgeUp', params: { ageUpWoodBonus: 180 } }],
  }),
  tech({
    id: 'ut_caravan_bonds', displayName: '驼铃互保券', age: 'imperial',
    researchedAtIds: ['caravanserai_palace', 'castle'], cost: { wood: 240, gold: 220 }, researchTicks: 880,
    description: '市场与进贡的基础费率从 5% 降至 1%。商车每次返程再带 15 食物，骆驼兵移速提高 10%。',
    modifiers: [mod('bonds_escort', { tags: ['camel'] }, speed, 'mul', 1.10)],
    hooks: [{ id: 'bonds_freight', event: 'onMatchStart', params: { marketFeePercent: 1, tradeBonusFoodAdd: 15 } }],
  }),
  tech({
    id: 'ut_hearth_muster', displayName: '前营分炉法', age: 'castle',
    researchedAtIds: ['mead_hall', 'castle'], cost: { food: 180, gold: 180 }, researchTicks: 780,
    description: '建成兵营或英灵长厅时返还实际造价的 20%，并为周围 6 格的本方步兵各恢复 30 点生命。',
    hooks: [{ id: 'hearth_rearm', event: 'onBuildingComplete', params: {
      tagFilter: 'barracks', refundPercent: 20, healAllyTag: 'infantry', healRadiusTiles: 6, healNearby: 30 } }],
  }),
  tech({
    id: 'ut_cistern_rolls', displayName: '水道军屯册', age: 'castle',
    researchedAtIds: ['theodosian_bastion', 'castle'], cost: { food: 220, stone: 80, gold: 100 }, researchTicks: 800,
    description: '蓄水池石料造价减少 30%。在其影响圈内出阵的反骑兵种每名返还 12 食物，反射手兵种每名返还 12 木材。',
    modifiers: [mod('rolls_cistern', { defIds: ['aqueduct_cistern'] }, 'cost.stone', 'mul', 0.70)],
    hooks: [
      { id: 'rolls_pikes', event: 'onUnitSpawn', params: { withinAuraOf: 'aqueduct_cistern', tagFilter: 'anti_cavalry', foodRefund: 12 } },
      { id: 'rolls_shields', event: 'onUnitSpawn', params: { withinAuraOf: 'aqueduct_cistern', tagFilter: 'anti_archer', woodRefund: 12 } },
    ],
  }),
  tech({
    id: 'ut_dawn_procession', displayName: '日轮巡礼', age: 'imperial',
    researchedAtIds: ['sun_pyramid', 'castle'], cost: { food: 260, gold: 190 }, researchTicks: 840,
    description: '每第四次击灭敌方单位或建筑时，为战场死者周围 6 格内的本方步兵恢复 20 点生命。僧侣训练时间减少 25%。',
    modifiers: [mod('procession_monks', { defIds: ['monk'] }, train, 'mul', 0.75)],
    hooks: [{ id: 'procession_recovery', event: 'onKill', params: {
      everyNKills: 4, healAllyTag: 'infantry', healRadiusTiles: 6, healNearby: 20 } }],
  }),
  tech({
    id: 'ut_furnace_gauges', displayName: '高炉验炮场', age: 'imperial',
    researchedAtIds: ['steam_foundry', 'castle'], cost: { wood: 280, gold: 240 }, researchTicks: 920,
    description: '在蒸汽高炉影响圈内出厂的器械每台额外返还 24 黄金。风琴炮与加农炮对敌方器械增加 8 点特攻。',
    modifiers: [mod('gauges_counterbattery', { defIds: ['organ_gun', 'bombard_cannon'] }, 'combat.primaryAttack.siege', 'add', 8)],
    hooks: [{ id: 'gauges_acceptance', event: 'onUnitSpawn', params: { withinAuraOf: 'steam_foundry', tagFilter: 'siege', goldRefund: 24 } }],
  }),
];

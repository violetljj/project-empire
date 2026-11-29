import type { EconomicPolicyDef, ImperialDoctrineDef } from '@empire/contracts';

export const MARITIME_CHARTER: EconomicPolicyDef = {
  id: 'maritime_charter',
  displayName: '航海特许',
  subtitle: '造船兴渔 · 通商富港',
  description: '码头与船只木材造价降低 18%，渔船采食加快 25%，贸易单位移速提高 10%。贸易收益提高 20%，繁荣税收提高 10%；村民采石减慢 25%。',
  cooldownTicks: 600,
  modifiers: [
    { id: 'pol_maritime_dock', target: { tags: ['dock'] }, stat: 'cost.wood', op: 'mul', value: 0.82 },
    { id: 'pol_maritime_hulls', target: { tags: ['ship'] }, stat: 'cost.wood', op: 'mul', value: 0.82 },
    { id: 'pol_maritime_catch', target: { tags: ['fishing_boat'] }, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.25 },
    { id: 'pol_maritime_trade', target: { tags: ['trade'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.1 },
    { id: 'pol_maritime_quarry', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.stone', op: 'mul', value: 0.75 },
  ],
  tradeYieldPct: 20,
  prosperityTaxBonusPct: 10,
  marketFeeDiscountPct: 0,
};

export const SACRED_RELIC_ORDER: ImperialDoctrineDef = {
  id: 'sacred_relic_order',
  displayName: '圣辉护教团',
  subtitle: '迎护圣物 · 守望圣堂',
  description: '僧侣生命 +25、移速提高 12%、训练用时缩短 20%。宗教建筑与步兵生命提高 8%，城防建筑每 40 刻自修 4 点生命；攻城器械木材造价提高 25%、训练用时增加 20%。永久生效。',
  minAge: 'castle',
  prestigeCost: 60,
  modifiers: [
    { id: 'doc_relic_monk_hp', target: { tags: ['monk'] }, stat: 'health.maxHp', op: 'add', value: 25 },
    { id: 'doc_relic_monk_speed', target: { tags: ['monk'] }, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.12 },
    { id: 'doc_relic_monk_training', target: { tags: ['monk'] }, stat: 'trainTicks', op: 'mul', value: 0.80 },
    { id: 'doc_relic_sanctuary', target: { tags: ['building', 'religious'] }, stat: 'health.maxHp', op: 'mul', value: 1.08 },
    { id: 'doc_relic_infantry', target: { tags: ['infantry'] }, stat: 'health.maxHp', op: 'mul', value: 1.08 },
    { id: 'doc_relic_siege_wood', target: { tags: ['siege'] }, stat: 'cost.wood', op: 'mul', value: 1.25 },
    { id: 'doc_relic_siege_training', target: { tags: ['siege'] }, stat: 'trainTicks', op: 'mul', value: 1.2 },
  ],
  fortRepairPer40Ticks: 4,
  tradeYieldPct: 0,
  marketNoPricePenalty: false,
};

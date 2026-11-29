import { DiplomaticPersonalitySchema, type AgeId, type DiplomaticPersonality } from '@empire/contracts';
import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK } from '../src/packs/base/index.js';
import { ContentRegistry } from '../src/registry.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const noTech = new Set<string>();
const raw = (id: string) => registry.getEntity(id);
const civ = (id: string, civId: string, age: AgeId = 'castle') => registry.resolveEntityDef(id, civId, age, noTech);
const comparePolicy = (id: string, policy: string) => registry.resolveEntityDef(id, 'aegis_kingdom', 'castle', noTech, undefined, policy);
const compareDoctrine = (id: string, doctrine: string) => registry.resolveEntityDef(id, 'aegis_kingdom', 'castle', noTech, undefined, undefined, doctrine);
const base = (id: string) => civ(id, 'aegis_kingdom');

it('charges prestige and trades away a live production or gathering stat for every edict', () => {
  const expected = {
    edict_levy_arms: { armorAdd: 2, attackCooldownPct: 20, gatherRatePct: -25 },
    edict_war_conscription: { trainSpeedPct: 45, unitSpeedPct: 12, gatherRatePct: -22, buildSpeedPct: -20 },
    edict_golden_charter: { goldIncomeMultiplierPct: 100, buildSpeedPct: 35, trainSpeedPct: -30 },
  };
  expect([...registry.edicts.keys()].sort()).toEqual(Object.keys(expected).sort());
  for (const [id, effects] of Object.entries(expected)) {
    const edict = registry.edicts.get(id)!;
    expect(edict.effects, id).toMatchObject(effects);
    expect(edict.prestigeCost, id).toBeGreaterThan(0);
    expect(edict.grantResources, id).toBeUndefined();
  }
});

it('resolves an advantage and a penalty for all four economic policies', () => {
  expect([...registry.economicPolicies.keys()].sort()).toEqual(['agrarian', 'maritime_charter', 'mercantile', 'war_economy']);
  const worker = base('villager').gatherer!.gatherPerTickMilli;
  const farm = base('farm').resourceNode!.initialAmount;
  const archer = base('archer');
  const agrarian = comparePolicy('villager', 'agrarian').gatherer!.gatherPerTickMilli;
  expect(agrarian.food).toBeGreaterThan(worker.food!);
  expect(agrarian.wood).toBeLessThan(worker.wood!);
  expect(comparePolicy('farm', 'agrarian').resourceNode!.initialAmount).toBeGreaterThan(farm);

  expect(registry.economicPolicies.get('mercantile')).toMatchObject({ tradeYieldPct: 30, marketFeeDiscountPct: 50 });
  expect(comparePolicy('archer', 'mercantile').trainTicks).toBe(Math.round(archer.trainTicks * 1.25));
  expect(comparePolicy('villager', 'mercantile').trainTicks).toBe(base('villager').trainTicks);

  expect(comparePolicy('archer', 'war_economy').trainTicks).toBe(Math.round(archer.trainTicks * .78));
  expect(comparePolicy('villager', 'war_economy').gatherer!.gatherPerTickMilli.food).toBeLessThan(worker.food!);
  expect(registry.economicPolicies.get('war_economy')).toMatchObject({ tradeYieldPct: -10, prosperityTaxBonusPct: -40 });

  expect(comparePolicy('war_galley', 'maritime_charter').cost!.wood).toBeLessThan(base('war_galley').cost!.wood);
  expect(comparePolicy('villager', 'maritime_charter').gatherer!.gatherPerTickMilli.stone).toBeLessThan(worker.stone!);
});

it('resolves all four doctrines against the same roster without a doctrine', () => {
  expect([...registry.doctrines.keys()].sort()).toEqual(['chivalry_charter', 'fortress_engineers', 'grand_guild_league', 'sacred_relic_order']);
  const knight = base('knight'), tower = base('watch_tower'), ram = base('battering_ram'), monk = base('monk');
  const cavalry = compareDoctrine(knight.id, 'chivalry_charter');
  expect(cavalry.health!.maxHp).toBeGreaterThan(knight.health!.maxHp);
  expect(cavalry.cost!.food).toBe(Math.round(knight.cost!.food * 1.25));

  expect(compareDoctrine(tower.id, 'fortress_engineers').health!.maxHp).toBeGreaterThan(tower.health!.maxHp);
  expect(compareDoctrine(ram.id, 'fortress_engineers').locomotion!.speedMilliPerTick).toBe(Math.round(ram.locomotion!.speedMilliPerTick * .78));

  expect(registry.doctrines.get('grand_guild_league')).toMatchObject({ tradeYieldPct: 35, marketNoPricePenalty: true });
  expect(compareDoctrine(tower.id, 'grand_guild_league').health!.maxHp).toBe(Math.round(tower.health!.maxHp * .82));

  expect(compareDoctrine(monk.id, 'sacred_relic_order').trainTicks).toBeLessThan(monk.trainTicks);
  const sacredRam = compareDoctrine(ram.id, 'sacred_relic_order');
  expect(sacredRam.cost!.wood).toBe(Math.round(ram.cost!.wood * 1.25));
  expect(sacredRam.trainTicks).toBe(Math.round(ram.trainTicks * 1.2));
});

it('registers declared diplomacy for each of the eight civilizations and covers all six personalities', () => {
  const expected: Record<string, DiplomaticPersonality> = {
    aegis_kingdom: 'guardian', steppe_khanate: 'opportunist', xuanyao_dynasty: 'balancer',
    crescent_sultanate: 'mercantile', frostwolf_jarldom: 'vengeful', aurelian_empire: 'guardian',
    solaris_dominion: 'ambitious', ironforge_guild: 'balancer',
  };
  const actual = Object.fromEntries([...registry.civilizations].map(([id, entry]) => [id, entry.aiProfile?.diplomacyPersonality]));
  expect(actual).toEqual(expected);
  expect(new Set(Object.values(actual))).toEqual(new Set(DiplomaticPersonalitySchema.options));
});

it('separates steppe raids, crescent caravans and the Aurelian cistern network in the content pack', () => {
  const speed = (id: string, player: string) => civ(id, player).locomotion!.speedMilliPerTick;
  const stockSpeed = (id: string) => raw(id).locomotion!.speedMilliPerTick;
  expect(speed('nomad_horse_archer', 'steppe_khanate')).toBe(Math.round(Math.round(stockSpeed('nomad_horse_archer') * 1.1) * 1.06));
  expect(speed('knight', 'steppe_khanate')).toBe(Math.round(stockSpeed('knight') * 1.1));
  expect(registry.getCivilization('steppe_khanate').hooks).toContainEqual(expect.objectContaining({
    event: 'onKill', params: expect.objectContaining({ victimKind: 'building', healNearby: 12, healRadiusTiles: 5, healAllyTag: 'cavalry' }),
  }));

  expect(speed('camel_rider', 'crescent_sultanate')).toBe(Math.round(stockSpeed('camel_rider') * 1.08));
  expect(registry.getCivilization('crescent_sultanate').hooks).toContainEqual(expect.objectContaining({
    event: 'onMatchStart', params: { marketFeePercent: 5, tradeBonusGoldPct: 40, tradeBonusFood: 28 },
  }));

  const cistern = (age: AgeId) => civ('aqueduct_cistern', 'aurelian_empire', age);
  expect(cistern('feudal').cost).toEqual(raw('aqueduct_cistern').cost);
  expect(cistern('castle')).toMatchObject({ cost: { wood: 60, stone: 52 }, buildingAura: { networkScalePerCopyPct: 25 } });
  expect(civ('spearman', 'aurelian_empire').cost!.food).toBeLessThan(raw('spearman').cost!.food);
  const hooks = registry.getCivilization('aurelian_empire').hooks;
  expect(hooks).toEqual(expect.arrayContaining([
    expect.objectContaining({ event: 'periodicAura', params: expect.objectContaining({ tagFilter: 'defense', healAmount: 4, outOfCombatOnly: true }) }),
    expect.objectContaining({ event: 'onUnitSpawn', params: { withinAuraOf: 'aqueduct_cistern', tagFilter: 'anti_cavalry', foodRefund: 8 } }),
    expect.objectContaining({ event: 'onUnitSpawn', params: { withinAuraOf: 'aqueduct_cistern', tagFilter: 'anti_archer', woodRefund: 8 } }),
  ]));
});

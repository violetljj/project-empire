import { expect, it } from 'vitest';
import { ContentRegistry } from '../src/registry.js';
import { BASE_CONTENT_PACK } from '../src/packs/base/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function resolved(id: string, techs: string[] = [], civ = 'aegis_kingdom') {
  return registry.resolveEntityDef(id, civ, 'imperial', new Set(techs));
}

it('applies the entire melee line and the sovereign court attack to the Templar', () => {
  const templar = resolved('templar_paladin'), base = templar.combat!.weapons[0]!.damageByClass.melee!;
  expect(templar.tags).toContain('melee');
  const smith = ['forging', 'iron_casting', 'blast_furnace'];
  expect(resolved(templar.id, smith).combat!.weapons[0]!.damageByClass.melee).toBe(base + 4);
  const veteran = registry.resolveEntityDef(templar.id, 'aegis_kingdom', 'imperial',
    new Set([...smith, 'crucible_steel', 'spec_swift_raiders']), new Set(['imperial_sovereign_court']));
  expect(veteran.combat!.weapons[0]!.damageByClass.melee).toBe(base + 9);
});

it.each(['camel_rider', 'imperial_camel'])('gives %s each barding tier without horse vulnerability', id => {
  const camel = resolved(id, [], 'crescent_sultanate'), armor = camel.health!.armorByClass;
  expect(camel.tags).not.toContain('cavalry');
  const tiers = ['scale_barding', 'chain_barding', 'plate_barding'];
  for (let i = 1; i <= tiers.length; i++) {
    const actual = resolved(id, tiers.slice(0, i), 'crescent_sultanate').health!.armorByClass;
    expect(actual).toEqual({ ...armor, melee: armor.melee! + i, pierce: armor.pierce! + i + Number(i === 3) });
    expect(actual).not.toHaveProperty('cavalry');
  }
});

it('applies fletching and chemistry once to each armed defense and extends acquisition to its range', () => {
  for (const id of ['watch_tower', 'keep_tower', 'castle', 'stone_bastion', 'theodosian_bastion', 'harbor_fort', 'pagoda_beacon']) {
    const base = resolved(id).combat!, upgraded = resolved(id, ['fletching', 'chemistry']).combat!;
    const weapon = base.weapons[0]!, improved = upgraded.weapons[0]!;
    expect(improved.maxRangeMilli, id).toBe(weapon.maxRangeMilli + 1000);
    expect(improved.damageByClass.pierce, id).toBe((weapon.damageByClass.pierce ?? 0) + 2);
    expect(upgraded.aggroRangeMilli, id).toBe(Math.max(base.aggroRangeMilli, improved.maxRangeMilli));
  }
  expect(resolved('stone_wall', ['fletching', 'chemistry']).combat).toBeUndefined();
  for (const [unit, techs] of [
    ['archer', ['fletching', 'bodkin_arrow', 'bracer']], ['mangonel', ['siege_engineers']],
  ] as const) {
    const combat = resolved(unit, [...techs]).combat!;
    expect(combat.aggroRangeMilli).toBeGreaterThanOrEqual(combat.weapons[0]!.maxRangeMilli);
  }
});

it('extends Wind Gallop to cavalry archers while keeping melee horsemen at their ordinary pace', () => {
  for (const id of ['cavalry_archer', 'nomad_horse_archer', 'steppe_mangudai', 'mangonel', 'knight']) {
    const before = resolved(id, [], 'steppe_khanate').locomotion!.speedMilliPerTick;
    const after = resolved(id, ['ut_wind_gallop'], 'steppe_khanate').locomotion!.speedMilliPerTick;
    expect(after, id).toBe(id === 'knight' ? before : Math.round(before * 1.15));
  }
});

it('excludes cheap barriers from plunder and retains the reward for settlements', () => {
  const plunder = registry.getCivilization('steppe_khanate').hooks.find(h => h.id === 'steppe_plunder')!;
  expect(plunder).toMatchObject({ event: 'onKill', params: { victimKind: 'building', food: 30, gold: 20 } });
  const excluded = plunder.params.excludeTags;
  expect(excluded).toEqual(['wall', 'stakes']);
  for (const id of ['palisade_wall', 'stone_wall', 'field_stakes', 'lumber_camp', 'castle']) {
    const matches = registry.getEntity(id).tags.some(tag => Array.isArray(excluded) && excluded.includes(tag));
    expect(matches, id).toBe(['palisade_wall', 'stone_wall', 'field_stakes'].includes(id));
  }
});

it('grants an available Castle-age reinforcement and a useful landmark drill for civilizations without knights', () => {
  const branch = registry.ageBranches.get('castle_citadel_order')!;
  const fallback = registry.getEntity(branch.fallbackUnitDefId!);
  expect(branch.grantUnits).toEqual([{ defId: 'knight', count: 2 }]);
  expect(fallback).toMatchObject({ age: 'castle', kind: 'unit' });
  expect(registry.getEntity('barracks').production!.trainableIds).toContain(fallback.id);
  for (const civ of registry.civilizations.values()) expect(civ.disabledEntityIds, civ.id).not.toContain(fallback.id);
  const before = resolved('jaguar_warrior', [], 'solaris_dominion');
  const after = resolved(before.id, ['lionheart_cavalry_drills'], 'solaris_dominion');
  expect(after.locomotion!.speedMilliPerTick).toBe(Math.round(before.locomotion!.speedMilliPerTick * 1.06));
  expect(after.health!.armorByClass).toEqual(before.health!.armorByClass);
});

it('trades stone output for cheaper ships, a maritime food supply and faster merchants', () => {
  const policy = registry.economicPolicies.get('maritime_charter')!;
  expect(policy).toMatchObject({ tradeYieldPct: 15, prosperityTaxBonusPct: 10 });
  const charter = (id: string) => registry.resolveEntityDef(id, 'aegis_kingdom', 'imperial', new Set(), undefined, policy.id);
  for (const id of ['dock', 'war_galley', 'fishing_boat']) {
    expect(charter(id).cost!.wood).toBe(Math.round(resolved(id).cost!.wood * 0.88));
  }
  expect(charter('fishing_boat').gatherer!.gatherPerTickMilli.food).toBe(
    Math.round(resolved('fishing_boat').gatherer!.gatherPerTickMilli.food! * 1.15));
  expect(charter('villager').gatherer!.gatherPerTickMilli.stone).toBe(
    Math.round(resolved('villager').gatherer!.gatherPerTickMilli.stone! * 0.92));
  expect(charter('trade_cart').locomotion!.speedMilliPerTick).toBe(Math.round(resolved('trade_cart').locomotion!.speedMilliPerTick * 1.08));
  expect(charter('barracks').cost).toEqual(resolved('barracks').cost);
});

it('supports relic carriers, monasteries and infantry through the registered sacred doctrine', () => {
  const doctrine = registry.doctrines.get('sacred_relic_order')!;
  expect(doctrine).toMatchObject({ minAge: 'castle', prestigeCost: 60, fortRepairPer40Ticks: 4 });
  const order = (id: string) => registry.resolveEntityDef(id, 'aegis_kingdom', 'castle', new Set(), undefined, undefined, doctrine.id);
  const monk = resolved('monk');
  expect(order(monk.id).health!.maxHp).toBe(monk.health!.maxHp + 25);
  expect(order(monk.id).locomotion!.speedMilliPerTick).toBe(Math.round(monk.locomotion!.speedMilliPerTick * 1.12));
  expect(order(monk.id).trainTicks).toBe(Math.round(monk.trainTicks * 0.8));
  for (const id of ['monastery', 'shield_swordsman']) {
    expect(order(id).health!.maxHp).toBe(Math.round(resolved(id).health!.maxHp * 1.08));
    expect(order(id).health!.armorByClass).toEqual(resolved(id).health!.armorByClass);
  }
});

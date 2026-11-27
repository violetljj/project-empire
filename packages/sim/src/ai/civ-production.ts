import { AGE_ORDER, type EntityDef, type VisibleEntityView } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';
import type { Posture } from './strategic-posture.js';

export function trainedUnits(building: EntityDef, frame: AIFrame): EntityDef[] {
  if (frame.disabled.has(building.id)) return [];
  const result: EntityDef[] = [];
  const ids = new Set(building.production?.trainableIds);
  if (frame.uniqueUnit && building.tags.includes('castle')) ids.add(frame.uniqueUnit);
  const age = AGE_ORDER.indexOf(frame.view.age);
  for (const id of ids) {
    if (frame.disabled.has(id)) continue;
    const unit = frame.defs.get(id);
    const early = building.tags.includes('unique_building') && age >= AGE_ORDER.indexOf('castle') &&
      building.production?.trainableIds.includes(id);
    if (unit?.kind === 'unit' && unit.cost && (early || AGE_ORDER.indexOf(unit.age) <= age)) result.push(unit);
  }
  return result;
}

/** Put resolved civilization and technology bonuses on the same scale as opening preferences. */
function efficiencyBonus(unit: EntityDef, base: EntityDef): number {
  const change = (actual: number, original: number) =>
    Math.max(-30, Math.min(40, Math.trunc(100 * (actual - original) / Math.max(1, original))));
  const basePrice = resourceKeys.reduce((n, key) => n + (base.cost?.[key] ?? 0), 0);
  const price = resourceKeys.reduce((n, key) => n + (unit.cost?.[key] ?? 0), 0);
  const weapon = unit.combat?.weapons[0], ordinary = base.combat?.weapons[0];
  const damage = (w: typeof weapon) => (w?.damageByClass.melee ?? 0) + (w?.damageByClass.pierce ?? 0);
  return Math.trunc((change(unit.health?.maxHp ?? 0, base.health?.maxHp ?? 0) +
    change(damage(weapon), damage(ordinary)) +
    change(weapon?.maxRangeMilli ?? 0, ordinary?.maxRangeMilli ?? 0) -
    change(unit.trainTicks, base.trainTicks) - change(price, basePrice)) / 2);
}

export function rankMilitary(frame: AIFrame, memory: ScoutMemory, fallbackTags: readonly string[],
  posture: Posture, siegeGoal: number, fort: VisibleEntityView | undefined, enemySiege: boolean) {
  const { rules, view, army } = frame;
  const rank = AGE_ORDER.indexOf(view.age);
  const counts = new Map<string, number>();
  for (const unit of army) counts.set(unit.defId, (counts.get(unit.defId) ?? 0) + 1);
  // Key presence is meaningful: zero cavalry armor still identifies a cavalry target.
  const enemies = memory.contacts.map(e => frame.enemyDefs.get(e.defId)).filter(
    (d): d is EntityDef => !!d && !!d.health && (d.tags.includes('military') || d.tags.includes('wall') || d.tags.includes('landmark')),
  );
  const enemyArmy = enemies.filter(d => d.kind === 'unit');
  const profile = frame.profile;
  const mainTags = profile?.preferredUnitTags ?? fallbackTags;
  const spike = profile && rank >= AGE_ORDER.indexOf(profile.powerSpikeAge);
  const hardCounter = (enemy: EntityDef, tags: readonly string[]) =>
    enemy.tags.some(tag => tag.startsWith('anti_') && tags.includes(tag.slice(5)));
  const badMatchup = !!profile && enemyArmy.length >= 2 &&
    enemyArmy.filter(e => hardCounter(e, mainTags)).length * 2 >= enemyArmy.length;
  const counterUnits = new Set<string>();
  const vulnerableUnits = new Set<string>();
  const unitScores = new Map<string, number>();
  const producers: Array<{ def: EntityDef; value: number }> = [];
  for (const def of frame.buildings) {
    let best = -Infinity;
    for (const unit of trainedUnits(def, frame)) {
      if (!unit.combat || unit.gatherer) continue;
      const preference = mainTags.reduce((v, tag, index) =>
        v + (unit.tags.includes(tag) ? Math.max(5, 24 - index * 5) : 0), 0);
      const weapon = unit.combat.weapons[0];
      if (!weapon) continue;
      if (weapon.selfDestructOnHit && !fort) continue;
      // Early access is a field response: save expensive advanced troops
      // for an observed enemy army; siege handles an isolated fortification.
      if (AGE_ORDER.indexOf(unit.age) > rank && !enemyArmy.length) continue;
      let counter = 0;
      const counterTags = unit.tags.filter(t => t.startsWith('anti_')).map(t => t.slice(5));
      const matchups = enemyArmy.filter(enemy => counterTags.some(tag => enemy.tags.includes(tag))).length;
      const majority = matchups >= 2 && matchups * 2 >= enemyArmy.length;
      const vulnerable = !!profile && enemyArmy.length >= 2 &&
        enemyArmy.filter(e => hardCounter(e, unit.tags)).length * 2 >= enemyArmy.length;
      if (vulnerable) vulnerableUnits.add(unit.id);
      // Against a screen that counters our signature line, train a unit that can fight
      // outside its reach. A mounted archer still counts as cavalry against a spear.
      const outrangesScreen = badMatchup && !vulnerable && enemyArmy.filter(e => hardCounter(e, mainTags) &&
        weapon.maxRangeMilli >= (e.combat?.weapons[0]?.maxRangeMilli ?? 0) + 2000).length * 2 >= enemyArmy.length;
      if (majority || outrangesScreen) counterUnits.add(unit.id);
      for (const enemy of enemies) {
        const armor = enemy.health!.armorByClass;
        for (const key of Object.keys(armor) as Array<keyof typeof armor>) {
          if (key === 'melee' || key === 'pierce') continue;
          const bonus = weapon.damageByClass[key];
          if (bonus) counter += Math.min(25, Math.max(0, bonus - (armor[key] ?? 0)));
        }
        if (weapon.splashRadiusMilli && enemy.tags.includes('archer')) counter += 8;
      }
      const elite = frame.uniqueUnits.has(unit.id) ? 24 : 0;
      const siege = siegeGoal && unit.tags.includes('siege') ? (fort && !weapon.splashRadiusMilli ? 24 : 14) : 0;
      const countersSiege = enemySiege && unit.tags.includes('anti_siege');
      const breaksForts = fort && view.age === 'imperial' && unit.tags.includes('gunpowder') && unit.tags.includes('siege');
      const specialist = countersSiege || breaksForts ? 12 + 5 * rules.counterWeight : 0;
      const campaignBonus = posture === 'raid' && unit.tags.includes('cavalry') ? 18 :
        posture === 'defend' && majority ? 20 : posture === 'siege' && weapon.selfDestructOnHit && fort ? 16 : 0;
      const bias = (vulnerable || (profile && posture === 'defend')) ? Math.trunc(preference / 4) : preference;
      const counterPriority = majority && profile?.counterPriorityTags.some(tag => unit.tags.includes(tag)) ? 25 : 0;
      const avoid = profile?.avoidUnitTags.some(tag => unit.tags.includes(tag)) && !majority ? 32 : 0;
      const value = 30 + bias + (vulnerable ? -65 : elite) + siege + specialist + campaignBonus + counterPriority - avoid +
        (outrangesScreen ? 65 : 0) + (spike && preference && !vulnerable ? 8 : 0) +
        efficiencyBonus(unit, frame.enemyDefs.get(unit.id) ?? unit) +
        8 * AGE_ORDER.indexOf(unit.age) +
        Math.trunc(24 * rules.counterWeight * matchups / Math.max(1, enemyArmy.length)) +
        Math.trunc(counter * rules.counterWeight / Math.max(1, enemies.length)) -
        Math.trunc(36 * (counts.get(unit.id) ?? 0) / Math.max(1, army.length));
      unitScores.set(unit.id, value);
      best = Math.max(best, value);
    }
    if (best > -Infinity) producers.push({ def, value: best });
  }
  producers.sort((a, b) => b.value - a.value || (a.def.id < b.def.id ? -1 : a.def.id > b.def.id ? 1 : 0));
  return { producers, unitScores, counterUnits, vulnerableUnits };
}

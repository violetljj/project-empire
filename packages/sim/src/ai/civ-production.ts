import { AGE_ORDER, type EntityDef, type VisibleEntityView } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import { boomingWorkerGoal } from './macro-expansion.js';
import type { ScoutMemory } from './scout-memory.js';
import type { Posture } from './strategic-posture.js';
import { breaksBuildings, effectiveBurst } from './siege-support.js';
import { alliedArms, allyCoverBonus } from './ally-reports.js';

const rosters = new WeakMap<AIFrame, Map<EntityDef, EntityDef[]>>();
const emptyRoster: readonly EntityDef[] = [];
export function trainedUnits(building: EntityDef, frame: AIFrame): readonly EntityDef[] {
  if ((!building.production?.trainableIds.length && !building.tags.includes('castle')) || frame.disabled.has(building.id)) return emptyRoster;
  let cache = rosters.get(frame);
  if (!cache) { cache = new Map(); rosters.set(frame, cache); }
  const cached = cache.get(building);
  if (cached) return cached;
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
  cache.set(building, result);
  return result;
}

/** Put resolved civilization and technology bonuses on the same scale as opening preferences. */
function efficiencyBonus(unit: EntityDef, base: EntityDef): number {
  if (unit === base) return 0;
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

/** Support the main line with troops suited to the observed engagement and current war chest. */
function fieldRoles(frame: AIFrame, opponents: readonly EntityDef[], fortified: boolean, siegeGoal: number) {
  const bows = new Map<EntityDef, number>();
  for (const enemy of opponents) if (enemy.tags.includes('archer') && enemy.combat?.weapons.length)
    bows.set(enemy, (bows.get(enemy) ?? 0) + 1);
  const archers = [...bows.values()].reduce((n, count) => n + count, 0);
  const bowLine = archers >= 3 && archers * 2 >= opponents.length;
  const infantry = opponents.filter(e => e.tags.includes('infantry')).length;
  const infantryLine = infantry >= 3 && infantry * 2 >= opponents.length;
  const heavyHorse = opponents.some(e => e.tags.includes('heavy_cavalry'));
  const mobileTargets = opponents.filter(e => e.tags.includes('cavalry') || e.tags.includes('siege'));
  const backLine = opponents.some(e => e.tags.includes('monk') || e.tags.includes('siege'));
  const battery = fortified || opponents.some(e => e.tags.includes('siege'));
  const breachingGun = (d: EntityDef) => d.tags.includes('siege') && d.combat?.weapons.some(w =>
    w.maxRangeMilli >= 8000 && (w.damageByClass.building ?? 0) >= 100);
  const needBreach = siegeGoal > 0 && !frame.army.some(e => breachingGun(frame.defs.get(e.defId)!));
  const funds = frame.budget.funds;
  return (unit: EntityDef, fielded: number) => {
    const tags = unit.tags, weapons = unit.combat!.weapons, price = unit.cost;
    const pike = tags.includes('anti_cavalry'), rider = tags.includes('light_cavalry');
    const levy = price?.gold === 0 && (pike || rider);
    const shield = tags.includes('infantry') && (unit.health?.armorByClass.pierce ?? 0) >= 4;
    // Extra armor stops buying survival once ordinary arrows reach minimum damage.
    // Compare damage over the screen's life, paid resources and occupied training time.
    let shieldValue = 0;
    if (shield && bowLine && unit.health && price && frame.rules.microDepth >= 2) {
      const own = weapons[0]!;
      const bill = resourceKeys.reduce((sum, key) => sum + price[key], 0);
      for (const [bowman, count] of bows) {
        const bow = bowman.combat!.weapons[0]!;
        const incoming = effectiveBurst(bowman, unit);
        const outgoing = effectiveBurst(unit, bowman);
        const volleys = Math.ceil(unit.health.maxHp / incoming);
        shieldValue += count * Math.trunc(volleys * bow.reloadTicks * outgoing / own.reloadTicks);
      }
      shieldValue = Math.min(60, Math.trunc(1000 * shieldValue / Math.max(1, archers * bill * unit.trainTicks)));
    }
    const bow = !tags.includes('siege') && weapons.some(w => w.maxRangeMilli >= 8000);
    const volley = tags.includes('siege') && tags.includes('gunpowder') &&
      weapons.some(w => w.burstCount > 1 && w.maxRangeMilli > 2000);
    // A mounted ranged counter can follow retreating horsemen or reach an artillery train.
    // Require a working bonus against the sighted targets before assigning it an escort slot.
    const mobileHunter = weapons[0]!.maxRangeMilli >= 3000 && tags.includes('cavalry') &&
      mobileTargets.length * 2 >= opponents.length && mobileTargets.some(target => {
        const cls = target.tags.includes('siege') ? 'siege' : 'cavalry';
        const armor = target.health?.armorByClass[cls];
        return armor !== undefined && (weapons[0]!.damageByClass[cls] ?? 0) > armor &&
          (unit.locomotion?.speedMilliPerTick ?? 0) >= (target.locomotion?.speedMilliPerTick ?? 0);
      });
    const counter = (levy && ((pike && heavyHorse) || (rider && backLine))) || (shield && bowLine) || mobileHunter;
    const fireSupport = (bow && battery) || (volley && (bowLine || infantryLine || (battery && opponents.length > 0)));
    // If another gold-funded unit would consume most of the treasury, sustain the
    // front from the food and wood already in stock. Keep the opening age-up budget intact.
    const goldTight = levy && (frame.view.age === 'castle' || frame.view.age === 'imperial') &&
      frame.budget.canAfford(price) && funds.gold < price.food + price.wood &&
      3 * funds.gold < funds.food + funds.wood;
    const raw = shieldValue + (needBreach && breachingGun(unit) ? 35 : 0) +
      (counter ? 28 + 5 * frame.rules.counterWeight : 0) + (goldTight ? 42 : 0) +
      (fireSupport ? 28 + 3 * frame.rules.counterWeight : 0);
    // Light cavalry, shield screens and batteries support a mixed field army. Their
    // marginal value falls as this line fills up, even if the opponent stays put.
    const slots = Math.max(2, Math.ceil((frame.army.length + 1) / (fireSupport ? 4 : 2)));
    return { counter, bonus: Math.trunc(raw * Math.max(0, slots - fielded) / slots) };
  };
}

export function rankMilitary(frame: AIFrame, memory: ScoutMemory, fallbackTags: readonly string[],
  posture: Posture, siegeGoal: number, fort: VisibleEntityView | undefined, enemySiege: boolean) {
  const { rules, view, army } = frame;
  const rank = AGE_ORDER.indexOf(view.age);
  const allies = rules.microDepth >= 2 ? alliedArms(view) : undefined;
  // Reserve living space for the next farming generation before the last
  // few houses fill with infantry. A local attack still takes precedence.
  const farmerSlots = boomingWorkerGoal(frame, 0);
  const reserveSupply = posture !== 'defend' && view.populationCap >= 100 && frame.workers.length >= 20 &&
    frame.workers.length < farmerSlots && army.length >= view.populationCap - farmerSlots;
  const siegeCount = reserveSupply ? army.filter(u => breaksBuildings(frame.defs.get(u.defId))).length : 0;
  const counts = new Map<string, number>();
  for (const unit of army) counts.set(unit.defId, (counts.get(unit.defId) ?? 0) + 1);
  // Key presence is meaningful: zero cavalry armor still identifies a cavalry target.
  const enemies = memory.contacts.map(e => frame.enemyDefs.get(e.defId)).filter(
    (d): d is EntityDef => !!d?.health && !d.tags.includes('ship') &&
      (d.tags.includes('military') || d.tags.includes('monk') || d.tags.includes('wall') || d.tags.includes('landmark')),
  );
  const enemyArmy = enemies.filter(d => d.kind === 'unit');
  // Compare each observed troop type once per candidate, retaining the weight of every sighting.
  const enemyTypes = new Map<EntityDef, number>();
  for (const def of enemies) enemyTypes.set(def, (enemyTypes.get(def) ?? 0) + 1);
  const theirSiege = enemyArmy.filter(d => d.tags.includes('siege')).length;
  const counterBattery = (d: EntityDef) => d.tags.includes('siege') && d.tags.includes('anti_siege') && !breaksBuildings(d);
  const ownCounters = army.filter(u => counterBattery(frame.defs.get(u.defId)!)).length;
  const fieldRole = fieldRoles(frame, enemyArmy, !!fort, siegeGoal);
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
      const known = unitScores.get(unit.id);
      if (known !== undefined) { best = Math.max(best, known); continue; }
      if (!unit.combat || unit.gatherer) continue;
      if (reserveSupply && !(breaksBuildings(unit) && siegeCount < siegeGoal)) continue;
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
      let matchups = 0, dangerous = 0, outranged = 0;
      for (const [enemy, count] of enemyTypes) {
        const armor = enemy.health!.armorByClass;
        for (const key in armor) {
          if (key === 'melee' || key === 'pierce') continue;
          const cls = key as keyof typeof armor;
          const bonus = weapon.damageByClass[cls];
          if (bonus) counter += count * Math.min(25, Math.max(0, bonus - (armor[cls] ?? 0)));
        }
        if (weapon.splashRadiusMilli && enemy.tags.includes('archer')) counter += count * 8;
        if (enemy.kind !== 'unit') continue;
        if (counterTags.some(tag => enemy.tags.includes(tag))) matchups += count;
        if (profile && hardCounter(enemy, unit.tags)) dangerous += count;
        if (badMatchup && hardCounter(enemy, mainTags) &&
            weapon.maxRangeMilli >= (enemy.combat?.weapons[0]?.maxRangeMilli ?? 0) + 2000) outranged += count;
      }
      const majority = matchups >= 2 && matchups * 2 >= enemyArmy.length;
      const vulnerable = !!profile && enemyArmy.length >= 2 && dangerous * 2 >= enemyArmy.length;
      if (vulnerable) vulnerableUnits.add(unit.id);
      // Against a screen that counters our signature line, train a unit that can fight
      // outside its reach. A mounted archer still counts as cavalry against a spear.
      const outrangesScreen = badMatchup && !vulnerable && outranged * 2 >= enemyArmy.length;
      const role = fieldRole(unit, counts.get(unit.id) ?? 0);
      if (majority || outrangesScreen || (role.counter && !vulnerable)) counterUnits.add(unit.id);
      const elite = frame.uniqueUnits.has(unit.id) ? 24 : 0;
      const breaker = breaksBuildings(unit);
      const siege = siegeGoal && unit.tags.includes('siege') ? (fort && breaker ? 28 : 14) : 0;
      const countersSiege = enemySiege && unit.tags.includes('anti_siege');
      const breaksForts = fort && view.age === 'imperial' && unit.tags.includes('gunpowder') && breaker;
      const specialist = countersSiege || breaksForts ? 12 + 5 * rules.counterWeight : 0;
      const campaignBonus = posture === 'raid' && unit.tags.includes('cavalry') ? 18 :
        posture === 'defend' && majority ? 20 : posture === 'siege' && weapon.selfDestructOnHit && fort ? 16 : 0;
      const bias = (vulnerable || (profile && posture === 'defend')) ? Math.trunc(preference / 4) : preference;
      const counterPriority = majority && profile?.counterPriorityTags.some(tag => unit.tags.includes(tag)) ? 25 : 0;
      const avoid = profile?.avoidUnitTags.some(tag => unit.tags.includes(tag)) && !majority ? 32 : 0;
      const redundant = ownCounters >= 2 && ownCounters > theirSiege && counterBattery(unit) ? 140 : 0;
      // Buy from the overflowing stock first if two suitable lines can fight
      // the same matchup. A gold surplus alone cannot pay for a wood-starved engine.
      const price = unit.cost!;
      const stocked = rank >= 2 && frame.budget.canAfford(price) ? resourceKeys.reduce((sum, k) =>
        sum + Math.min(price[k], Math.max(0, frame.budget.funds[k] - 800)), 0) : 0;
      const spendBias = Math.min(18, Math.floor(stocked / 6));
      const value = 30 + bias + (vulnerable ? -65 : elite) + siege + specialist + campaignBonus + counterPriority + role.bonus + spendBias - avoid - redundant +
        allyCoverBonus(allies, unit) +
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
  // A ranked recruit is useful only if a yard can actually field it. In a
  // developing town reserve the first missing line before optional workshops
  // consume its timber. Count foundations too, so one line gets one yard.
  let preferredYard: EntityDef | undefined;
  const primary = mainTags[0];
  if (profile && primary && rank > 0 && frame.workers.length >= 8 && !frame.crisis && posture !== 'defend') {
    const existing = new Set(frame.own.map(e => e.defId));
    const availableScore = producers.find(p => existing.has(p.def.id))?.value ?? -Infinity;
    const logging = frame.workers.some(w => frame.harvestJob?.(w.id) === 'wood');
    const workingLine = producers.some(p => existing.has(p.def.id) && trainedUnits(p.def, frame).some(u =>
      unitScores.has(u.id) && !vulnerableUnits.has(u.id) && mainTags.some(tag => u.tags.includes(tag))));
    if (!workingLine) {
      preferredYard = producers.find(p => p.value > availableScore && p.def.tags.includes('military') &&
        !p.def.tags.includes('castle') && !p.def.tags.includes('age_landmark') &&
        !p.def.production?.canAdvanceAge && !frame.uniqueBuildings.has(p.def.id) && p.def.cost &&
        (logging || frame.budget.canAfford(p.def.cost)) &&
        trainedUnits(p.def, frame).some(u => unitScores.get(u.id) === p.value &&
          !vulnerableUnits.has(u.id) && u.tags.includes(primary)))?.def;
    }
  }
  return { producers, unitScores, counterUnits, vulnerableUnits, preferredYard };
}

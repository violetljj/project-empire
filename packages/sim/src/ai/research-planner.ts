import {
  AGE_ORDER, SIM_TPS, type AgeDef, type AgeId, type CivilizationDef, type EffectHook, type EntityDef, type ResourceBundle, type ResourceType,
  type StatModifier, type TechDef,
} from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';

import { beneficiaries, emptyBundle, observeResearch, type Beneficiary } from './research-evidence.js';
import { hookBenefit } from './research-hooks.js';

/** Match the price paid by the command handler, including successive age-hook discounts. */
export function pricedResearch(techs: readonly TechDef[], civ: CivilizationDef | undefined, age: AgeId, researchedHooks: readonly EffectHook[] = []): TechDef[] {
  let milli = 1000;
  for (const hook of [...(civ?.hooks ?? []), ...researchedHooks]) {
    const factor = hook.params[age];
    if (hook.event === 'onAgeUp' && typeof factor === 'number') {
      milli = Math.trunc(milli * Math.round(factor * 1000) / 1000);
    }
  }
  return techs.map(tech => {
    if (milli === 1000) return tech;
    const cost = { ...tech.cost };
    for (const k of resourceKeys) cost[k] = Math.floor(cost[k] * milli / 1000);
    return { ...tech, cost };
  });
}

const resource = (key: string | undefined): ResourceType | undefined => resourceKeys.find(r => r === key);

function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

export function matchesModifier(def: EntityDef, mod: StatModifier): boolean {
  const { defIds, tags, notTags } = mod.target;
  return (!defIds?.length || defIds.includes(def.id)) &&
    (!tags || tags.every(tag => def.tags.includes(tag))) &&
    (!notTags || !notTags.some(tag => def.tags.includes(tag)));
}

/** Get a comparable percentage improvement from the exact statistic the pack changes. */
function changedStat(before: number, mod: StatModifier, precision = 1): number {
  // Content packs express multipliers as decimal numbers, convert once at this boundary.
  const scale = 10_000;
  const amount = Math.round(mod.value * scale);
  const fixed = mod.op === 'mul' ? before * amount : mod.op === 'add' ? before * scale + amount : amount;
  return Math.round(fixed * precision / scale) / precision;
}

export function modifierBenefit(def: EntityDef, mod: StatModifier, opponents?: ReadonlyMap<EntityDef, number>): number {
  const [group, field, key] = mod.stat.split('.');
  const weapon = def.combat?.weapons[0];
  let before: number | undefined;
  let baselineFloor = 1;
  if (group === 'combat' && field === 'primaryAttack' && weapon && key) {
    before = weapon.damageByClass[key as keyof typeof weapon.damageByClass] ?? 0;
    baselineFloor = 4;
  } else if (group === 'combat' && field === 'primaryMaxRangeMilli') before = weapon?.maxRangeMilli;
  else if (group === 'health' && field === 'armorByClass' && key && def.health) {
    before = def.health.armorByClass[key as keyof typeof def.health.armorByClass] ?? 0;
    baselineFloor = 6;
  } else if (group === 'health' && field === 'maxHp') before = def.health?.maxHp;
  else if (group === 'locomotion' && field === 'speedMilliPerTick') before = def.locomotion?.speedMilliPerTick;
  else if (group === 'gatherer' && field === 'gatherPerTickMilli' && key && def.gatherer) {
    before = def.gatherer.gatherPerTickMilli[key as keyof typeof def.gatherer.gatherPerTickMilli];
  } else if (group === 'gatherer' && field === 'carryCapacity' && def.gatherer) {
    // More capacity saves delivery trips, not harvesting time. Apply the same three-quarter
    // productive duty cycle as the income forecast to the new load size.
    const capacity = def.gatherer.carryCapacity, larger = changedStat(capacity, mod);
    return larger > 0 ? Math.trunc(100 * (larger - capacity) / (3 * larger + capacity)) : 0;
  } else if (group === 'gatherer' && field === 'buildPowerPerTick' && def.gatherer) {
    // The registry preserves fractional build power; 10 -> 12.5 saves 20% of crew time.
    const power = def.gatherer.buildPowerPerTick, improved = changedStat(power, mod, 1000);
    return Math.trunc(100 * (improved - power) / Math.max(1, improved));
  } else if (group === 'resourceNode' && field === 'initialAmount') before = def.resourceNode?.initialAmount;
  else if (group === 'garrison' && field === 'capacity') before = def.garrison?.capacity;
  else if (group === 'trainTicks') before = def.trainTicks;
  else if (group === 'cost' && field && def.cost) before = def.cost[field as keyof typeof def.cost];
  else if (group === 'populationProvided') before = def.populationProvided;
  else if (group === 'visionRadiusTiles') before = def.visionRadiusTiles;
  if (before === undefined) return 0;
  const after = changedStat(before, mod);
  const gain = group === 'cost' || group === 'trainTicks' ? before - after : after - before;
  const baseline = Math.round(100 * gain / Math.max(baselineFloor, before));
  if (gain <= 0 || !opponents?.size || !key || (field !== 'primaryAttack' && field !== 'armorByClass')) return baseline;
  // Measure how many points of this upgrade actually cross each opponent's armor / attack value.
  let useful = 0, count = 0;
  for (const [enemy, number] of opponents) {
    count += number;
    if (field === 'armorByClass') {
      const attack = enemy.combat!.weapons[0]!.damageByClass;
      useful += number * Math.min(gain, Math.max(0, (attack[key as keyof typeof attack] ?? 0) - before));
    } else {
      const armor = enemy.health?.armorByClass ?? {};
      const protection = armor[key as keyof typeof armor] ?? 0;
      if (key !== 'melee' && key !== 'pierce' && !(key in armor) && !enemy.tags.includes(key)) continue;
      useful += number * Math.min(gain, Math.max(0, after - protection));
    }
  }
  return Math.trunc(baseline * (25 + Math.trunc(125 * useful / (count * gain))) / 100);
}

/** Estimate when the age can be paid, including income earned while the proposed research is running. */
function keepsAgeTiming(frame: AIFrame, age: AgeDef, building: EntityDef, tech: TechDef,
  income: ResourceBundle, extraIncome: ResourceBundle): boolean {
  let current = 0;
  let after = building.production?.canAdvanceAge ? tech.researchTicks : 0;
  for (const key of resourceKeys) {
    if (!age.advanceCost[key]) continue;
    const short = Math.max(0, age.advanceCost[key] - frame.budget.funds[key]) * 1000;
    const paidShort = Math.max(0, age.advanceCost[key] + tech.cost[key] - frame.budget.funds[key]) * 1000;
    if (!income[key]) {
      // No observed income to replace a payment. Do not assume someone will mine that gold later.
      if (paidShort > short) return false;
      continue;
    }
    current = Math.max(current, Math.ceil(short / income[key]));
    const earnedDuringResearch = tech.researchTicks * income[key];
    const arrival = paidShort <= earnedDuringResearch ? Math.ceil(paidShort / income[key]) :
      tech.researchTicks + Math.ceil((paidShort - earnedDuringResearch) / (income[key] + extraIncome[key]));
    after = Math.max(after, arrival);
  }
  return after <= current;
}

export interface ResearchChoice { tech: TechDef; score: number }
export const byResearchValue = (a: ResearchChoice, b: ResearchChoice): number =>
  b.score - a.score || a.tech.researchTicks - b.tech.researchTicks || compareId(a.tech.id, b.tech.id);

function eligibleTechs(frame: AIFrame) {
  const rank = AGE_ORDER.indexOf(frame.view.age);
  const groups = new Set(frame.techs.filter(t => t.exclusiveGroup && frame.researched.has(t.id)).map(t => t.exclusiveGroup));
  const byHost = new Map<string, TechDef[]>(), byId = new Map<string, TechDef>();
  for (const tech of frame.techs) {
    if (frame.researched.has(tech.id) || (tech.exclusiveGroup && groups.has(tech.exclusiveGroup)) ||
        AGE_ORDER.indexOf(tech.age) > rank || !tech.requiresTechIds.every(id => frame.researched.has(id))) continue;
    byId.set(tech.id, tech);
    for (const id of tech.researchedAtIds) {
      const list = byHost.get(id);
      if (list) list.push(tech); else byHost.set(id, [tech]);
    }
  }
  for (const def of frame.defs.values()) {
    if (def.kind !== 'building' || frame.disabled.has(def.id)) continue;
    const extra = (def.production?.researchableIds ?? []).flatMap(id => byId.get(id) ?? []);
    if (def.tags.includes('castle')) for (const id of frame.uniqueTechs) {
      const tech = byId.get(id);
      if (tech?.researchedAtIds.every(host => frame.disabled.has(host))) extra.push(tech);
    }
    if (extra.length) byHost.set(def.id, [...new Set([...(byHost.get(def.id) ?? []), ...extra])]);
  }
  return byHost;
}
// Resolved definitions and the legal tech/pricing list keep their identity until rules change.
const catalog = new WeakMap<AIFrame['researched'], { techs: AIFrame['techs']; defs: AIFrame['defs']; age: AgeId;
  disabled: AIFrame['disabled']; unique: AIFrame['uniqueTechs']; hosts: ReturnType<typeof eligibleTechs> }>();
export function hostTechs(frame: AIFrame, host: EntityDef): readonly TechDef[] {
  if (frame.disabled.has(host.id)) return [];
  let cached = catalog.get(frame.researched);
  if (!cached || cached.techs !== frame.techs || cached.defs !== frame.defs || cached.age !== frame.view.age ||
      cached.disabled !== frame.disabled || cached.unique !== frame.uniqueTechs) {
    cached = { hosts: eligibleTechs(frame), techs: frame.techs, defs: frame.defs, age: frame.view.age, disabled: frame.disabled, unique: frame.uniqueTechs };
    catalog.set(frame.researched, cached);
  }
  return cached.hosts.get(host.id) ?? [];
}

function estimate(frame: AIFrame, tech: TechDef, weights: ReadonlyMap<EntityDef, Beneficiary>, militaryOnly: boolean) {
  const rank = AGE_ORDER.indexOf(frame.view.age);
  const { crews, builders, opponents, townUnderFire, ferries } = observeResearch(frame);
  let value = 0;
  const extraIncome = emptyBundle();
  const allResources = new Set(tech.modifiers.filter(m => m.stat.startsWith('gatherer.gatherPerTickMilli.'))
    .map(m => m.stat.split('.')[2])).size === resourceKeys.length;
  for (const mod of tech.modifiers) {
    const cond = mod.condition;
    if ((cond?.minAge && AGE_ORDER.indexOf(cond.minAge) > rank) ||
        (cond?.maxAge && AGE_ORDER.indexOf(cond.maxAge) < rank) ||
        (cond?.requiresTech && cond.requiresTech !== tech.id && !frame.researched.has(cond.requiresTech))) continue;
    if (militaryOnly && !(mod.stat.startsWith('combat.') || mod.stat.startsWith('health.') ||
        mod.stat === 'trainTicks' || mod.stat.startsWith('cost.') || mod.stat.startsWith('locomotion.'))) continue;
    const gathering = mod.stat.startsWith('gatherer.gatherPerTickMilli.') ? resource(mod.stat.split('.')[2]) : undefined;
    const targets = frame.modifierTargets?.(mod) ?? [...weights.keys()].filter(d => matchesModifier(d, mod)).map(d => d.id);
    for (const id of targets) {
      const def = frame.defs.get(id);
      if (!def || (militaryOnly && (!def.combat || def.kind !== 'unit' || def.gatherer))) continue;
      const units = weights.get(def);
      if (!units) continue;
      const { fielded, planned, futureBuilds } = units;
      // A permanent specialization favors the army in the field. Give its projected reinforcements one unit of weight.
      let weight = fielded + (tech.exclusiveGroup ? Math.trunc(planned / 3) : planned);
      const space = frame.view.populationCap - frame.view.population;
      if (mod.stat === 'populationProvided') weight = Math.trunc((weight || futureBuilds) /
        (space >= 15 || frame.view.populationCap >= 200 ? 10 : space >= 8 ? 3 : 1));
      // A peaceful work crew spends its day harvesting. Counting every villager
      // as a front-line combatant makes militia levies outrank their actual tools.
      if (!townUnderFire && def.gatherer && (mod.stat.startsWith('combat.') || mod.stat.startsWith('health.') ||
          mod.stat === 'visionRadiusTiles')) weight = Math.trunc(weight / (opponents.size ? 6 : 16));
      if (def.kind === 'building' && !townUnderFire) {
        if (mod.stat === 'visionRadiusTiles') weight = Math.trunc(weight / 6);
        if (mod.stat === 'garrison.capacity') weight = Math.trunc(weight / 8);
      }
      if (def.tags.includes('ship') && mod.stat === 'garrison.capacity') {
        weight = Math.trunc(weight * Math.min(4, ferries + Math.ceil(frame.army.length / 6)) / 3);
      }
      if (def.kind === 'building' && mod.stat.startsWith('cost.')) weight = futureBuilds;
      if (gathering && def.gatherer) {
        const observed = crews.get(def);
        const crew = observed?.[gathering] ?? 0;
        const idle = allResources ? Math.max(0, fielded - (observed ? resourceKeys.reduce((n, k) => n + observed[k] * 100, 0) : 0)) : 0;
        const rate = def.gatherer.gatherPerTickMilli[gathering] ?? 0;
        extraIncome[gathering] += Math.trunc(crew * Math.max(0, changedStat(rate, mod) - rate) * 3 / 4);
        value += modifierBenefit(def, mod, opponents) * (crew * 100 + Math.trunc(idle / 4) +
          (!crew && def.tags.includes('ship') ? Math.trunc(weight / 3) : 0));
      } else if (mod.stat === 'gatherer.carryCapacity' && def.gatherer) {
        const gain = modifierBenefit(def, mod);
        const crew = crews.get(def);
        if (crew) {
          for (const k of resourceKeys) extraIncome[k] += Math.trunc(
            crew[k] * (def.gatherer.gatherPerTickMilli[k] ?? 0) * 3 * gain / 400);
        }
        value += gain * weight;
      } else if (mod.stat === 'gatherer.buildPowerPerTick') {
        // Count working builders plus a small reserve for future foundations.
        // A boom town can upskill its next crew before the next TC goes down.
        value += modifierBenefit(def, mod) * Math.max((builders.get(def) ?? 0) * 100, Math.trunc(weight / 4));
      } else if (def.kind === 'building' && mod.stat.startsWith('health.') && !townUnderFire) {
        // In peacetime only a fraction of the town is likely to use its extra armor.
        // Counting every inland house at full value crowds out training the construction crew.
        const exposedWeight = Math.trunc(weight / (def.combat ? 4 : 10));
        value += modifierBenefit(def, mod, opponents) * exposedWeight;
      } else value += modifierBenefit(def, mod, opponents) * weight;
    }
  }
  for (const hook of tech.hooks) value += hookBenefit(frame, tech, hook, weights);
  if (!militaryOnly && tech.unlocksEntityIds.some(id => !frame.disabled.has(id))) value += 100;
  if (frame.uniqueTechs.has(tech.id)) value = Math.trunc(value * 5 / 4);
  return { value, extraIncome };
}

const valuations = new WeakMap<ReadonlyMap<EntityDef, Beneficiary>, Map<TechDef, ReturnType<typeof estimate>>[]>();
export function rankedResearch(frame: AIFrame, building: EntityDef, scores: ReadonlyMap<string, number>,
  age?: AgeDef, pending?: ReadonlySet<string>, militaryOnly = false, signatureOnly = false, affordable?: (t: TechDef) => boolean): ResearchChoice[] {
  const legal = hostTechs(frame, building);
  if (!legal.length) return [];
  const weights = beneficiaries(frame, scores);
  let cache = valuations.get(weights);
  if (!cache) { cache = [new Map(), new Map()]; valuations.set(weights, cache); }
  const values = cache[Number(militaryOnly)]!;
  const { income, opponents } = observeResearch(frame);
  const options: ResearchChoice[] = [];
  const reservedGroups = new Set<string>();
  if (pending?.size) for (const t of frame.techs) {
    if (t.exclusiveGroup && pending.has(t.id)) reservedGroups.add(t.exclusiveGroup);
  }
  for (const tech of legal) {
    if ((signatureOnly && !frame.uniqueTechs.has(tech.id)) || (affordable && !affordable(tech)) || pending?.has(tech.id) ||
        (tech.exclusiveGroup && reservedGroups.has(tech.exclusiveGroup))) continue;
    let benefit = values.get(tech);
    if (!benefit) { benefit = estimate(frame, tech, weights, militaryOnly); values.set(tech, benefit); }
    const { extraIncome } = benefit;
    // The director has a separate¡ªand deliberately narrow¡ªcivilization commissioning window.
    // A signature with no more spendable age-ups still has zero economic ROI in the normal pool.
    const value = signatureOnly ? Math.max(100, benefit.value) : benefit.value;
    if (value <= 0 || (age && !keepsAgeTiming(frame, age, building, tech, income, extraIncome))) continue;
    const price = tech.cost.food + tech.cost.wood + tech.cost.gold + tech.cost.stone;
    // A long upgrade at a unit producer also blocks several reinforcements during contact.
    const busyProducer = opponents.size && building.production?.trainableIds.length;
    const horizon = SIM_TPS * (busyProducer ? 60 : 180);
    const score = Math.round(value * 100 * horizon / ((100 + price) * (horizon + tech.researchTicks)));
    options.push({ tech, score });
  }
  options.sort(byResearchValue);
  // A second choice from the same group can never add value to this lab or follow the first choice in its queue.
  return options.filter(({ tech }) => {
    if (!tech.exclusiveGroup) return true;
    if (reservedGroups.has(tech.exclusiveGroup)) return false;
    reservedGroups.add(tech.exclusiveGroup);
    return true;
  });
}

export function researchOptions(frame: AIFrame, building: EntityDef, unitScores: ReadonlyMap<string, number>,
  ageReserve?: AgeDef, pending?: ReadonlySet<string>): TechDef[] {
  if (frame.disabled.has(building.id)) return [];
  return rankedResearch(frame, building, unitScores, ageReserve, pending).map(o => o.tech);
}

export function upgradeBuilding(frame: AIFrame, unitScores: ReadonlyMap<string, number>): EntityDef | undefined {
  if (frame.view.age === 'dark') return;
  const owned = new Set(frame.own.map(e => e.defId));
  let best: EntityDef | undefined;
  let bestScore = 0;
  for (const building of frame.buildings) {
    if (owned.has(building.id)) continue;
    const [first, second] = rankedResearch(frame, building, unitScores, undefined, undefined, true);
    if (!first) continue;
    // Two relevant upgrade lines give a smith longer-term value than a single niche tech.
    const score = first.score * 2 + (second?.score ?? 0);
    if (score > bestScore || (score === bestScore && best && compareId(building.id, best.id) < 0)) {
      best = building;
      bestScore = score;
    }
  }
  return best;
}

import {
  AGE_ORDER, SIM_TPS, type AgeDef, type AgeId, type CivilizationDef, type EntityDef, type ResourceBundle, type ResourceType,
  type StatModifier, type TechDef, type VisibleEntityView,
} from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';

/** Match the price paid by the command handler, including successive age-hook discounts. */
export function pricedResearch(techs: readonly TechDef[], civ: CivilizationDef | undefined, age: AgeId): TechDef[] {
  let milli = 1000;
  for (const hook of civ?.hooks ?? []) {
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

const emptyBundle = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const resource = (key: string | undefined): ResourceType | undefined => resourceKeys.find(r => r === key);

interface ResearchEvidence {
  crews: Map<EntityDef, ResourceBundle>;
  income: ResourceBundle;
  opponents: Map<EntityDef, number>;
  townUnderFire: boolean;
}

// Each decision has a fresh frame. Every producer sees the same workers and visible opponents.
const observations = new WeakMap<AIFrame, ResearchEvidence>();
function observe(frame: AIFrame): ResearchEvidence {
  const cached = observations.get(frame);
  if (cached) return cached;
  const crews = new Map<EntityDef, ResourceBundle>();
  const income = emptyBundle();
  // Most workers already have a job recorded. Build this local lookup only for
  // an untracked gather order, then share it between all such workers.
  let sources: Map<number, VisibleEntityView[]> | undefined;
  const cell = 2000;
  const stride = Math.ceil(frame.view.mapWidth * 1000 / cell) + 2;
  for (const worker of frame.workers) {
    if (worker.action !== 'gathering' && worker.action !== 'returning') continue;
    const def = frame.defs.get(worker.defId);
    if (!def?.gatherer) continue;
    let job = frame.harvestJob?.(worker.id);
    // Scenario-start workers and automatic farm assignments can predate the AI's own orders.
    if (!job && worker.action === 'gathering') {
      let best = 1800 ** 2 + 1;
      let id = Infinity;
      if (!sources) {
        sources = new Map();
        for (const group of [frame.view.visibleResources, frame.own]) for (const node of group) {
          if ((node.resourceRemaining ?? 0) <= 0) continue;
          const key = Math.floor(node.y / cell) * stride + Math.floor(node.x / cell);
          const bucket = sources.get(key);
          if (bucket) bucket.push(node);
          else sources.set(key, [node]);
        }
      }
      const key = Math.floor(worker.y / cell) * stride + Math.floor(worker.x / cell);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const neighbors = sources.get(key + dy * stride + dx);
        if (!neighbors) continue;
        for (const node of neighbors) {
          const d = (worker.x - node.x) ** 2 + (worker.y - node.y) ** 2;
          if (d > best || (d === best && node.id >= id)) continue;
          const type = frame.defs.get(node.defId)?.resourceNode?.resourceType;
          if (type) { best = d; id = node.id; job = type; }
        }
      }
    }
    if (!job) continue;
    const count = crews.get(def) ?? emptyBundle();
    count[job]++;
    crews.set(def, count);
    income[job] += def.gatherer.gatherPerTickMilli[job] ?? 0;
  }
  // Leave one quarter of the work cycle for trips to a drop-off.
  for (const k of resourceKeys) income[k] = Math.trunc(income[k] * 3 / 4);
  const opponents = new Map<EntityDef, number>();
  let townUnderFire = false;
  for (const e of frame.view.visibleEnemies) {
    const def = frame.enemyDefs.get(e.defId);
    if (!def?.combat?.weapons.length || def.gatherer) continue;
    opponents.set(def, (opponents.get(def) ?? 0) + 1);
    if (frame.home && (e.x - frame.home.x) ** 2 + (e.y - frame.home.y) ** 2 <=
      (def.combat.weapons[0]!.maxRangeMilli + 9000) ** 2) townUnderFire = true;
  }
  const evidence = { crews, income, opponents, townUnderFire };
  observations.set(frame, evidence);
  return evidence;
}

function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

interface Beneficiary { fielded: number; planned: number }

/** A planned wave counts like three fielded units. Share that weight between
 * near-equal training choices, so a long roster does not outweigh the actual army. */
function beneficiaries(frame: AIFrame, unitScores: ReadonlyMap<string, number>): Map<EntityDef, Beneficiary> {
  const weights = new Map<EntityDef, Beneficiary>();
  for (const e of frame.own) {
    const def = frame.defs.get(e.defId);
    if (!def) continue;
    const weight = weights.get(def);
    if (weight) weight.fielded += 100;
    else weights.set(def, { fielded: 100, planned: 0 });
  }
  const scores = [...unitScores].filter(([id]) => !frame.disabled.has(id) && frame.defs.has(id));
  const peak = scores.reduce((v, [, score]) => Math.max(v, score), -Infinity);
  const wave = scores.filter(([, score]) => score > peak - 12);
  const total = wave.reduce((n, [, score]) => n + score - peak + 12, 0);
  for (const [id, score] of wave) {
    const def = frame.defs.get(id)!;
    weights.set(def, { fielded: weights.get(def)?.fielded ?? 0, planned: Math.round(300 * (score - peak + 12) / total) });
  }
  // An improvement to newly planted fields has value before the first farm exists.
  if (frame.workers.length >= 4) {
    for (const def of frame.buildings) {
      if (def.resourceNode?.isFarm && !weights.has(def)) weights.set(def, { fielded: 0, planned: 100 });
    }
  }
  return weights;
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

function ranked(frame: AIFrame, building: EntityDef, weights: ReadonlyMap<EntityDef, Beneficiary>, militaryOnly: boolean,
  age?: AgeDef, pending?: ReadonlySet<string>) {
  const options: Array<{ tech: TechDef; score: number }> = [];
  const rank = AGE_ORDER.indexOf(frame.view.age);
  const { crews, income, opponents, townUnderFire } = observe(frame);
  const reservedGroups = new Set<string>();
  for (const tech of frame.techs) {
    if (tech.exclusiveGroup && (frame.researched.has(tech.id) || pending?.has(tech.id))) reservedGroups.add(tech.exclusiveGroup);
  }
  for (const tech of frame.techs) {
    const unique = frame.uniqueTechs.has(tech.id);
    const validHost = tech.researchedAtIds.includes(building.id) || (unique && building.tags.includes('castle') &&
      tech.researchedAtIds.every(id => frame.disabled.has(id)));
    if (!validHost || frame.researched.has(tech.id) || pending?.has(tech.id) ||
        (tech.exclusiveGroup && reservedGroups.has(tech.exclusiveGroup)) ||
        AGE_ORDER.indexOf(tech.age) > rank || !tech.requiresTechIds.every(id => frame.researched.has(id))) continue;
    let value = 0;
    const extraIncome = emptyBundle();
    for (const mod of tech.modifiers) {
      const cond = mod.condition;
      if ((cond?.minAge && AGE_ORDER.indexOf(cond.minAge) > rank) ||
          (cond?.maxAge && AGE_ORDER.indexOf(cond.maxAge) < rank) ||
          (cond?.requiresTech && cond.requiresTech !== tech.id && !frame.researched.has(cond.requiresTech))) continue;
      if (militaryOnly && !mod.stat.startsWith('combat.') && !mod.stat.startsWith('health.')) continue;
      const gathering = mod.stat.startsWith('gatherer.gatherPerTickMilli.') ? resource(mod.stat.split('.')[2]) : undefined;
      for (const [def, { fielded, planned }] of weights) {
        if (militaryOnly && (!def.combat || def.kind !== 'unit' || def.gatherer)) continue;
        if (!matchesModifier(def, mod)) continue;
        // A permanent specialization favors the army in the field. Give its projected reinforcements one unit of weight.
        const weight = fielded + (tech.exclusiveGroup ? Math.trunc(planned / 3) : planned);
        if (gathering && def.gatherer) {
          const crew = crews.get(def)?.[gathering] ?? 0;
          const rate = def.gatherer.gatherPerTickMilli[gathering] ?? 0;
          extraIncome[gathering] += Math.trunc(crew * Math.max(0, changedStat(rate, mod) - rate) * 3 / 4);
          value += modifierBenefit(def, mod, opponents) * crew * 100;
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
          const builders = frame.workers.filter(w => w.defId === def.id && w.action === 'building').length;
          value += modifierBenefit(def, mod) * Math.max(builders * 100, Math.trunc(weight / 4));
        } else if (def.kind === 'building' && mod.stat.startsWith('health.') && !townUnderFire) {
          // In peacetime only a fraction of the town is likely to use its extra armor.
          // Counting every inland house at full value crowds out training the construction crew.
          const exposedWeight = Math.trunc(weight / (def.combat ? 4 : 10));
          value += modifierBenefit(def, mod, opponents) * exposedWeight;
        } else value += modifierBenefit(def, mod, opponents) * weight;
      }
    }
    if (!militaryOnly) {
      if (tech.hooks.length || tech.unlocksEntityIds.some(id => !frame.disabled.has(id))) value += 100;
      // A future unique army or building can still benefit after this research completes.
      if (unique) value = Math.max(100, Math.trunc(value * 5 / 4));
    }
    if (value <= 0 || (age && !keepsAgeTiming(frame, age, building, tech, income, extraIncome))) continue;
    const price = tech.cost.food + tech.cost.wood + tech.cost.gold + tech.cost.stone;
    // A long upgrade at a unit producer also blocks several reinforcements during contact.
    const busyProducer = opponents.size && building.production?.trainableIds.length;
    const horizon = SIM_TPS * (busyProducer ? 60 : 180);
    const score = Math.round(value * 100 * horizon / ((100 + price) * (horizon + tech.researchTicks)));
    options.push({ tech, score });
  }
  options.sort((a, b) => b.score - a.score || a.tech.researchTicks - b.tech.researchTicks || compareId(a.tech.id, b.tech.id));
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
  return ranked(frame, building, beneficiaries(frame, unitScores), false, ageReserve, pending).map(o => o.tech);
}

export function upgradeBuilding(frame: AIFrame, unitScores: ReadonlyMap<string, number>): EntityDef | undefined {
  if (frame.view.age === 'dark') return;
  const owned = new Set(frame.own.map(e => e.defId));
  const weights = beneficiaries(frame, unitScores);
  let best: EntityDef | undefined;
  let bestScore = 0;
  for (const building of frame.buildings) {
    if (!building.tags.includes('tech') || owned.has(building.id) || frame.disabled.has(building.id)) continue;
    const [first, second] = ranked(frame, building, weights, true);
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

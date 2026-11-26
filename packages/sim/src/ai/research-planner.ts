import { AGE_ORDER, type EntityDef, type StatModifier, type TechDef } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

/** A planned wave counts like three fielded units. Share that weight between
 * near-equal training choices, so a long roster does not outweigh the actual army. */
function beneficiaries(frame: AIFrame, unitScores: ReadonlyMap<string, number>): Map<EntityDef, number> {
  const weights = new Map<EntityDef, number>();
  for (const e of frame.own) {
    const def = frame.defs.get(e.defId);
    if (def) weights.set(def, (weights.get(def) ?? 0) + 100);
  }
  const scores = [...unitScores].filter(([id]) => !frame.disabled.has(id) && frame.defs.has(id));
  const peak = scores.reduce((v, [, score]) => Math.max(v, score), -Infinity);
  const wave = scores.filter(([, score]) => score > peak - 12);
  const total = wave.reduce((n, [, score]) => n + score - peak + 12, 0);
  for (const [id, score] of wave) {
    const def = frame.defs.get(id)!;
    weights.set(def, (weights.get(def) ?? 0) + Math.round(300 * (score - peak + 12) / total));
  }
  // An improvement to newly planted fields has value before the first farm exists.
  if (frame.workers.length >= 4) {
    for (const def of frame.buildings) {
      if (def.resourceNode?.isFarm && !weights.has(def)) weights.set(def, 100);
    }
  }
  return weights;
}

function matches(def: EntityDef, mod: StatModifier): boolean {
  const { defIds, tags, notTags } = mod.target;
  return (!defIds?.length || defIds.includes(def.id)) &&
    (!tags || tags.every(tag => def.tags.includes(tag))) &&
    (!notTags || !notTags.some(tag => def.tags.includes(tag)));
}

/** Get a comparable percentage improvement from the exact statistic the pack changes. */
function benefit(def: EntityDef, mod: StatModifier): number {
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
  } else if (group === 'resourceNode' && field === 'initialAmount') before = def.resourceNode?.initialAmount;
  else if (group === 'trainTicks') before = def.trainTicks;
  else if (group === 'cost' && field && def.cost) before = def.cost[field as keyof typeof def.cost];
  else if (group === 'populationProvided') before = def.populationProvided;
  else if (group === 'visionRadiusTiles') before = def.visionRadiusTiles;
  if (before === undefined) return 0;
  const after = Math.round(mod.op === 'mul' ? before * mod.value : mod.op === 'add' ? before + mod.value : mod.value);
  const gain = group === 'cost' || group === 'trainTicks' ? before - after : after - before;
  return Math.max(0, Math.round(100 * gain / Math.max(baselineFloor, before)));
}

function ranked(frame: AIFrame, building: EntityDef, weights: ReadonlyMap<EntityDef, number>, militaryOnly: boolean) {
  const options: Array<{ tech: TechDef; score: number }> = [];
  const rank = AGE_ORDER.indexOf(frame.view.age);
  for (const tech of frame.techs) {
    const unique = frame.uniqueTechs.has(tech.id);
    const validHost = tech.researchedAtIds.includes(building.id) || (unique && building.tags.includes('castle'));
    if (!validHost || frame.researched.has(tech.id) ||
        AGE_ORDER.indexOf(tech.age) > rank || !tech.requiresTechIds.every(id => frame.researched.has(id))) continue;
    let value = 0;
    for (const mod of tech.modifiers) {
      const cond = mod.condition;
      if ((cond?.minAge && AGE_ORDER.indexOf(cond.minAge) > rank) ||
          (cond?.maxAge && AGE_ORDER.indexOf(cond.maxAge) < rank) ||
          (cond?.requiresTech && cond.requiresTech !== tech.id && !frame.researched.has(cond.requiresTech))) continue;
      if (militaryOnly && !mod.stat.startsWith('combat.') && !mod.stat.startsWith('health.')) continue;
      for (const [def, weight] of weights) {
        if (militaryOnly && (!def.combat || def.kind !== 'unit' || def.gatherer)) continue;
        if (matches(def, mod)) value += benefit(def, mod) * weight;
      }
    }
    if (!militaryOnly) {
      if (tech.hooks.length || tech.unlocksEntityIds.some(id => !frame.disabled.has(id))) value += 100;
      // A future unique army or building can still benefit after this research completes.
      if (unique) value = Math.max(100, Math.trunc(value * 5 / 4));
    }
    if (!value) continue;
    const price = tech.cost.food + tech.cost.wood + tech.cost.gold + tech.cost.stone;
    options.push({ tech, score: Math.round(value * 100 / (100 + price)) });
  }
  return options.sort((a, b) => b.score - a.score || a.tech.researchTicks - b.tech.researchTicks || compareId(a.tech.id, b.tech.id));
}

export function researchOptions(frame: AIFrame, building: EntityDef, unitScores: ReadonlyMap<string, number>): TechDef[] {
  if (frame.disabled.has(building.id)) return [];
  return ranked(frame, building, beneficiaries(frame, unitScores), false).map(o => o.tech);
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

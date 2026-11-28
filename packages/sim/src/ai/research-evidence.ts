import { AGE_ORDER, type EntityDef, type ResourceBundle } from '@empire/contracts';
import { isNavalBuilding, resourceKeys, type AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';

export const emptyBundle = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
export interface Beneficiary { fielded: number; planned: number; sites: number; futureBuilds: number }

function collect(frame: AIFrame) {
  const crews = new Map<EntityDef, ResourceBundle>(), builders = new Map<EntityDef, number>();
  const weights = new Map<EntityDef, Beneficiary>(), opponents = new Map<EntityDef, number>();
  const income = emptyBundle();
  let townUnderFire = false, sea = false, ferries = 0;
  for (const e of frame.view.visibleEnemies) {
    const def = frame.enemyDefs.get(e.defId);
    if (!def) continue;
    if (def.tags.includes('ship') || isNavalBuilding(def)) sea = true;
    if (!def.combat?.weapons.length || def.gatherer) continue;
    opponents.set(def, (opponents.get(def) ?? 0) + 1);
    if (frame.home && (e.x - frame.home.x) ** 2 + (e.y - frame.home.y) ** 2 <=
        (def.combat.weapons[0]!.maxRangeMilli + 9000) ** 2) townUnderFire = true;
  }
  for (const e of frame.own) {
    const def = frame.defs.get(e.defId);
    if (!def) continue;
    const weight = weights.get(def) ?? { fielded: 0, planned: 0, sites: 0, futureBuilds: 0 };
    if ((e.constructionProgress ?? 1) < 1) weight.sites++;
    else weight.fielded += 100;
    weights.set(def, weight);
    if (isNavalBuilding(def) || def.tags.includes('ship')) sea = true;
    if (def.tags.includes('ship') && def.garrison?.capacity) ferries++;
    if (e.action === 'building') builders.set(def, (builders.get(def) ?? 0) + 1);
    if (!def.gatherer || (e.action !== 'gathering' && e.action !== 'returning')) continue;
    let job = frame.harvestJob?.(e.id);
    if (!job && def.tags.includes('ship')) job = 'food';
    if (!job && e.action === 'gathering') {
      let best = Infinity, bestId = Infinity;
      const accept = (node: typeof e) => {
        const d = (e.x - node.x) ** 2 + (e.y - node.y) ** 2;
        if ((node.resourceRemaining ?? 0) > 0 && (d < best || (d === best && node.id < bestId))) {
          const type = frame.defs.get(node.defId)?.resourceNode?.resourceType;
          if (type) { best = d; bestId = node.id; job = type; }
        }
        return false;
      };
      const index = spatialFor(frame);
      index.any('resources', e, 1800, accept);
      index.any('own', e, 1800, accept);
    }
    if (!job) continue;
    const count = crews.get(def) ?? emptyBundle();
    count[job]++;
    crews.set(def, count);
    income[job] += def.gatherer.gatherPerTickMilli[job] ?? 0;
  }
  for (const k of resourceKeys) income[k] = Math.trunc(income[k] * 3 / 4);
  const rank = AGE_ORDER.indexOf(frame.view.age);
  const space = frame.view.populationCap - frame.view.population;
  for (const def of frame.defs.values()) {
    if (frame.disabled.has(def.id) || AGE_ORDER.indexOf(def.age) > rank || !def.cost) continue;
    const w = weights.get(def) ?? { fielded: 0, planned: 0, sites: 0, futureBuilds: 0 };
    if (def.kind === 'unit' && def.tags.includes('ship') && sea) {
      w.planned = def.gatherer || def.combat ? 70 : ferries ? 50 : 15;
    } else if (def.kind === 'building' && (!isNavalBuilding(def) || sea)) {
      // Forecast the next construction cycle, separately from foundations already paid for.
      if (def.tags.includes('age_landmark') || def.tags.includes('wonder')) w.futureBuilds = w.fielded || w.sites ? 0 : 25;
      else if (def.resourceNode?.isFarm) w.futureBuilds = Math.min(300, frame.workers.length * 12);
      else if (def.tags.includes('house')) w.futureBuilds = frame.view.populationCap >= 200 ? 0 : space < 15 ? 175 : 50;
      else if (def.tags.includes('defense')) w.futureBuilds = townUnderFire ? 125 : 35;
      else if (def.tags.includes('landmark') || def.tags.includes('unique_building')) w.futureBuilds = w.fielded || w.sites ? 0 : 35;
      else w.futureBuilds = w.fielded ? 25 : 50;
      if (def.resourceNode?.isFarm && !w.fielded && frame.workers.length >= 4) w.planned = 100;
    }
    if (w.fielded || w.sites || w.planned || w.futureBuilds) weights.set(def, w);
  }
  return { weights, crews, income, builders, opponents, townUnderFire, ferries, sea };
}

const observations = new WeakMap<AIFrame, ReturnType<typeof collect>>();
export function observeResearch(frame: AIFrame) {
  let evidence = observations.get(frame);
  if (!evidence) { evidence = collect(frame); observations.set(frame, evidence); }
  return evidence;
}

const waves = new WeakMap<AIFrame, WeakMap<ReadonlyMap<string, number>, Map<EntityDef, Beneficiary>>>();
export function beneficiaries(frame: AIFrame, scores: ReadonlyMap<string, number>): Map<EntityDef, Beneficiary> {
  let cache = waves.get(frame);
  if (!cache) { cache = new WeakMap(); waves.set(frame, cache); }
  const old = cache.get(scores);
  if (old) return old;
  const weights = new Map(observeResearch(frame).weights);
  const options = [...scores].filter(([id]) => !frame.disabled.has(id) && frame.defs.has(id));
  const peak = options.reduce((v, [, score]) => Math.max(v, score), -Infinity);
  const wave = options.filter(([, score]) => score > peak - 12);
  const total = wave.reduce((n, [, score]) => n + score - peak + 12, 0);
  for (const [id, score] of wave) {
    const def = frame.defs.get(id)!;
    const w = weights.get(def) ?? { fielded: 0, planned: 0, sites: 0, futureBuilds: 0 };
    weights.set(def, { ...w, planned: Math.round(300 * (score - peak + 12) / total) });
  }
  cache.set(scores, weights);
  return weights;
}

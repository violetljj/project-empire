import { MILLI_TILE, type EntityDef, type Vec2i } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { StrategyPlan } from './strategic-director.js';

/** Foundations already represent paid investments. Include them in the forecast so
 * two planners never buy the same tier while its first district is under construction. */
function urbanDistrict(frame: AIFrame) {
  const centers = frame.own.filter(e => (e.constructionProgress ?? 1) >= 1 &&
    frame.defs.get(e.defId)?.tags.includes('town_center'));
  const contains = (at: Vec2i) => centers.some(tc =>
    (at.x - tc.x) ** 2 + (at.y - tc.y) ** 2 <= (9 * MILLI_TILE) ** 2);
  const counts = new Map<string, number>();
  for (const site of frame.own) {
    if (frame.defs.get(site.defId)?.prosperityPoints && contains(site)) {
      counts.set(site.defId, (counts.get(site.defId) ?? 0) + 1);
    }
  }
  return { centers, contains, counts };
}

function localPoints(def: EntityDef, copies: number): number {
  const points = def.prosperityPoints ?? 0;
  return def.tags.includes('house') ? Math.min(8, Math.min(4, copies) * points) : Math.min(2, copies) * points;
}

/** Ordinary districts still want their functional auras. A new local type has
 * more reason to stay in town than a third copy which earns no prosperity. */
export function civicSiting(frame: AIFrame, def: EntityDef) {
  if (!def.prosperityPoints || !frame.rules.microDepth) return;
  const district = urbanDistrict(frame);
  const copies = district.counts.get(def.id) ?? 0;
  const gain = localPoints(def, copies + 1) - localPoints(def, copies);
  return { ...district, weight: gain ? 4 * gain + (copies === 0 ? 12 : 0) : 0 };
}

export function prosperityProject(frame: AIFrame, plan: StrategyPlan) {
  if (!frame.rules.microDepth || !frame.prosperityTiers?.length || plan.threat ||
      frame.view.age === 'dark' || frame.workers.length < 6) return;
  const district = urbanDistrict(frame);
  if (!district.centers.length) return;
  let score = 0;
  for (const [id, copies] of district.counts) score += localPoints(frame.defs.get(id)!, copies);
  const next = frame.prosperityTiers.find(t => score < t.minScore || district.counts.size < 2 * t.tier - 1);
  if (!next) return;
  const missingKinds = Math.max(0, 2 * next.tier - 1 - district.counts.size);
  const scoreGap = Math.max(0, next.minScore - score);
  const ageCost = plan.ageReady && frame.workers.length >= plan.ageWorkers ? plan.advance?.advanceCost : undefined;
  let best: { def: EntityDef; reachesTier: boolean } | undefined, bestRate = 0;
  for (const def of frame.buildings) {
    const cost = def.cost;
    if (!cost || !def.prosperityPoints || def.tags.includes('house') || !frame.budget.canAfford(cost)) continue;
    if (resourceKeys.some(k => cost[k] > 0 && frame.budget.funds[k] - cost[k] < (ageCost?.[k] ?? 0))) continue;
    const copies = district.counts.get(def.id) ?? 0;
    const additional = Math.min(scoreGap, localPoints(def, copies + 1) - localPoints(def, copies));
    const diversity = copies === 0 && missingKinds > 0 ? next.minScore : 0;
    const prerequisites = !plan.ageReady && def.age === frame.view.age && (additional || diversity) ? 4 : 0;
    const reachesTier = additional >= scoreGap && missingKinds <= (copies === 0 ? 1 : 0);
    const price = resourceKeys.reduce((sum, k) => sum + cost[k], 0) + Math.ceil(def.buildTicks / 20);
    const rate = Math.trunc(1000 * (additional + diversity + prerequisites + (reachesTier ? next.minScore : 0)) / Math.max(1, price));
    if (rate > bestRate || (rate === bestRate && best && def.id < best.def.id)) { best = { def, reachesTier }; bestRate = rate; }
  }
  return best;
}

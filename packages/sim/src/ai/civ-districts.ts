import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { StrategyPlan } from './strategic-director.js';

interface Project { def: EntityDef; anchor?: VisibleEntityView; activatesHub?: boolean }
const distance2 = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const finished = (e: VisibleEntityView) => (e.constructionProgress ?? 1) >= 1;

function nearest(home: VisibleEntityView, candidates: VisibleEntityView[]): VisibleEntityView | undefined {
  return candidates.sort((a, b) => distance2(home, a) - distance2(home, b) || a.id - b.id)[0];
}

function mineralAnchor(frame: AIFrame, home: VisibleEntityView, reach: number): VisibleEntityView | undefined {
  return nearest(home, frame.view.visibleResources.filter(e => {
    const kind = frame.defs.get(e.defId)?.resourceNode?.resourceType;
    return (kind === 'gold' || kind === 'stone') && (e.resourceRemaining ?? 0) > 0 &&
      distance2(e, home) <= reach ** 2 && frame.safeLeg(home, e);
  }));
}

export function signatureAnchor(frame: AIFrame, def: EntityDef): VisibleEntityView | undefined {
  const home = frame.home;
  if (!home) return;
  const aura = def.buildingAura;
  if (aura?.miningGatherPct) {
    const mine = mineralAnchor(frame, home, 16_000);
    if (mine) return mine;
  }
  if (def.tags.includes('defense')) {
    // The base planner uses this bearing from home and separately rejects enemy weapon zones.
    const enemy = nearest(home, frame.view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat));
    if (enemy) return enemy;
    const objective = nearest(home, (frame.view.visibleObjectives ?? []).filter(e => {
      const d = frame.defs.get(e.defId);
      return d?.isTradeWaystation || d?.tags.includes('sacred_site');
    }));
    if (objective) return objective;
  }
  if (def.tags.includes('defense') || aura?.militaryTrainPct || aura?.infantryHealPerInterval || aura?.unitAttackPct) {
    const yard = nearest(home, frame.own.filter(e => {
      const building = frame.defs.get(e.defId);
      return building?.tags.includes('military') && building.production?.trainableIds.some(id => {
        const u = frame.defs.get(id);
        return u?.combat && !u.tags.includes('ship') && (!aura?.infantryHealPerInterval || u.tags.includes('infantry'));
      }) && finished(e) && distance2(e, home) <= 16_000 ** 2 && frame.safeLeg(home, e);
    }));
    if (yard) return yard;
  }
  return home;
}

/** The first signature remains part of the Feudal opening. Once the town can fund
 * a new foundation and its next villager, add one missing Castle-age institution. */
export function additionalSignatureProject(frame: AIFrame, posture: StrategyPlan['posture']): Project | undefined {
  const { home, workers, budget, view } = frame;
  if (!home || workers.length < 3 || frame.crisis || posture === 'defend' ||
      (view.age !== 'castle' && view.age !== 'imperial')) return;
  const workerCost = frame.defs.get(workers[0]!.defId)?.cost;
  for (const id of frame.uniqueBuildings) {
    if (id === frame.uniqueBuilding || frame.own.some(e => e.defId === id)) continue;
    // frame.buildings already applies the owner's restrictions and the current age.
    const def = frame.buildings.find(d => d.id === id);
    const cost = def?.cost;
    if (def && cost && resourceKeys.every(k => budget.funds[k] >= cost[k] + (workerCost?.[k] ?? 0))) {
      return { def, anchor: signatureAnchor(frame, def) };
    }
  }
}

/** Buy a different useful building inside a gold-generating district. Count paid
 * foundations so the builders do not duplicate the same investment on the next turn. */
function diversify(frame: AIFrame, hub: VisibleEntityView, radius2: number): EntityDef | undefined {
  const kinds = new Set(frame.own.filter(e => distance2(hub, e) <= radius2 && e.id !== hub.id &&
    frame.defs.get(e.defId)?.kind === 'building').map(e => e.defId));
  const target = Math.min(10, Math.floor(frame.workers.length / 2) + 2);
  if (kinds.size >= target) return;
  let best: EntityDef | undefined, bestScore = 0;
  for (const def of frame.buildings) {
    if (!def.cost || frame.uniqueBuildings.has(def.id) || kinds.has(def.id) || !frame.budget.canAfford(def.cost)) continue;
    // We already have a real beneficiary for the new research, training or drop-off facilities.
    const utility = (def.prosperityPoints ?? 0) + (def.production?.researchableIds.length ? 6 : 0) +
      (def.production?.trainableIds.length ? 4 : 0) + (def.dropOffResources?.length ? 3 : 0);
    if (!utility) continue;
    const price = resourceKeys.reduce((n, k) => n + def.cost![k], 0);
    const score = Math.trunc(1000 * utility / Math.max(1, price));
    if (score > bestScore || (score === bestScore && best && def.id < best.id)) { best = def; bestScore = score; }
  }
  return best;
}

/** A signature district expands as its workforce and useful beneficiaries grow.
 * Read the actual aura: custom buildings get the same layout and investment rules. */
export function civDistrict(frame: AIFrame, plan: StrategyPlan): Project | undefined {
  const { home, profile, uniqueBuilding, workers } = frame;
  if (!home || !profile || !uniqueBuilding || plan.threat || plan.posture === 'defend' || workers.length < 3) return;
  const def = frame.buildings.find(d => d.id === uniqueBuilding);
  const aura = def?.buildingAura;
  if (!def?.cost || !aura) return;
  const copies = frame.own.filter(e => e.defId === def.id);
  // An ongoing foundation already consumes its workers. Let the economy operate
  // until the district is active before ordering the next part of the investment.
  if (copies.some(e => !finished(e))) return;
  const hub = copies[0];
  if (!hub) {
    if (!frame.budget.canAfford(def.cost)) return;
    if (aura.miningGatherPct && def.dropOffResources) {
      const mine = mineralAnchor(frame, home, 12_000);
      if (mine) return { def, anchor: mine };
    }
    return { def };
  }
  const radius2 = (aura.radiusTiles * 1000) ** 2;
  let project: Project | undefined;
  if (aura.isDomesticTradeHub && profile.tradeBias >= 60 && !frame.own.some(e => e.id !== hub.id &&
    frame.defs.get(e.defId)?.tags.includes('market'))) {
    const market = frame.buildings.find(d => d.id !== def.id && d.tags.includes('market'));
    if (market) project = { def: market, anchor: hub, activatesHub: true };
  } else if (aura.farmGoldPerDeposit) {
    const farms = frame.own.filter(e => frame.defs.get(e.defId)?.resourceNode?.isFarm && distance2(e, hub) <= radius2);
    const wanted = Math.min(6, Math.floor(workers.length / 4));
    if (farms.length < wanted && farms.every(finished)) {
      const farm = frame.buildings.find(d => d.resourceNode?.isFarm);
      if (farm) project = { def: farm, anchor: hub, activatesHub: farms.length === 0 };
    }
  } else if (aura.goldPerNearbyDistinctBuilding) {
    const add = diversify(frame, hub, radius2);
    if (add) project = { def: add, anchor: hub };
  } else if (copies.length < profile.uniqueBuildingTargetCount) {
    if (aura.networkScalePerCopyPct && workers.length >= 3 * (copies.length + 1)) {
      const districts = [...frame.own, ...frame.view.visibleResources].filter(e => {
        const d = frame.defs.get(e.defId);
        return d && (d.resourceNode?.isFarm || (d.resourceNode && (e.resourceRemaining ?? 0) > 0 &&
          ['stone', 'gold'].includes(d.resourceNode.resourceType)) ||
          (d.tags.includes('military') && d.production?.trainableIds.length));
      });
      if (districts.length >= copies.length) project = { def };
    } else if (aura.spawnEntityDefId && frame.defs.get(aura.spawnEntityDefId)?.tags.includes('herdable') &&
        workers.length >= 4 * copies.length) project = { def };
  }
  if (!project?.def.cost || !frame.budget.canAfford(project.def.cost)) return;
  const cost = project.def.cost;
  // Protect only resources this project spends once the next age is in reach.
  const advance = plan.advance?.advanceCost;
  if (advance && plan.ageReady && workers.length >= plan.ageWorkers &&
      resourceKeys.every(k => frame.budget.funds[k] * 4 >= advance[k] * 3) &&
      resourceKeys.some(k => cost[k] > 0 && frame.budget.funds[k] - cost[k] < advance[k])) return;
  return project;
}

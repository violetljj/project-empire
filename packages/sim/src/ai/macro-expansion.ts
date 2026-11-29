import { AGE_ORDER, SIM_TPS, type EntityDef, type ResourceBundle, type ResourceType } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import { canHarvestOnLand, safeGatherLeg } from './harvest-sites.js';

/** Use the capacity the player actually has; leave the majority of it to combat and support. */
export function boomingWorkerGoal(frame: AIFrame, openingGoal: number): number {
  if (!frame.rules.microDepth || (frame.view.age !== 'castle' && frame.view.age !== 'imperial')) return openingGoal;
  const share = 34 + 2 * frame.rules.microDepth;
  return Math.max(openingGoal, Math.floor(frame.view.populationCap * share / 100));
}

/** Publish the next TC's bill to the gather planner even before the final stone delivery. */
export function expansionGoal(frame: AIFrame, nextAgeCost?: ResourceBundle): EntityDef | undefined {
  const { view, workers, home } = frame;
  if (!home || workers.length === 0 || !frame.rules.microDepth || view.age === 'dark') return;
  const center = frame.buildings.find(d => d.production?.canAdvanceAge);
  if (!center?.cost) return;
  const centers = frame.own.filter(e => frame.defs.get(e.defId)?.production?.canAdvanceAge);
  if (!centers.length) return;
  if (view.visibleEnemies.some(e => frame.enemyDefs.get(e.defId)?.combat &&
      (e.x - home.x) ** 2 + (e.y - home.y) ** 2 <= 10_000 ** 2)) return;
  const cost = center.cost;
  const cash = frame.budget.funds, food = frame.defs.get(workers[0]!.defId)?.cost?.food ?? 0;
  const liquid = cash.food >= food * 8 && cash.wood >= cost.wood * 2;
  const sites = centers.filter(e => (e.constructionProgress ?? 1) < 1).length;
  if (sites && (sites >= 2 || view.age === 'feudal' || frame.rules.microDepth < 2 || !liquid ||
      !frame.budget.canAfford(cost) || workers.filter(w => w.action !== 'building').length < 12)) return;
  let capacity = 2;
  if (view.age !== 'feudal') {
    if (workers.length >= (liquid ? 17 : 34)) capacity = 4;
    else if (workers.length >= (liquid ? 11 : 21)) capacity = 3;
  }
  if (centers.length >= capacity) return;
  if (view.age === 'feudal') {
    const treaty = (view.treatyRemainingTicks ?? 0) > 30 * SIM_TPS;
    if (treaty && workers.length >= 8 && resourceKeys.every(k => cash[k] >=
        cost[k] + (nextAgeCost?.[k] ?? 0) + (k === 'food' ? 2 * food : 0))) return center;
    const farmers = workers.filter(w => frame.harvestJob?.(w.id) === 'food').length;
    const houseWood = frame.buildings.find(d => d.tags.includes('house'))?.cost?.wood ?? 0;
    if (workers.length < 12 || farmers < 6 || cash.wood < cost.wood + 2 * houseWood || cash.food < 4 * food) return;
    if (nextAgeCost && cash.food * 4 >= nextAgeCost.food * 3 &&
        resourceKeys.some(k => cash[k] - cost[k] < nextAgeCost[k])) return;
  }
  return center;
}

export function expansionCenter(frame: AIFrame, nextAgeCost?: ResourceBundle): EntityDef | undefined {
  const goal = expansionGoal(frame, nextAgeCost);
  return goal?.cost && frame.budget.canAfford(goal.cost) ? goal : undefined;
}

/** Do not freeze reinforcement money for a bill the observed economy cannot finish. */
export function hasIncome(frame: AIFrame, type: ResourceType): boolean {
  if (type === 'gold' && ((frame.view.prosperityTier ?? 0) > 0 ||
      frame.view.visibleObjectives?.some(e => e.sacredOwnerId === frame.view.playerId))) return true;
  if (frame.own.some(e => e.action === 'trading' && (e.tradeCargoResource ?? 'gold') === type ||
      e.action === 'returning' && e.carryType === type && (e.carryAmount ?? 0) > 0)) return true;
  const home = frame.home;
  if (!home) return false;
  const workable = (node: (typeof frame.own)[number]) => {
    if (!(node.resourceRemaining && node.resourceRemaining > 0)) return false;
    const def = frame.defs.get(node.defId);
    return def?.resourceNode?.resourceType === type && canHarvestOnLand(def, node, frame.view.playerId) &&
      safeGatherLeg(frame, home, node);
  };
  return frame.view.visibleResources.some(workable) || (type === 'food' && frame.own.some(workable));
}

/** A screened Castle town can accumulate its TC timber while food/gold troops keep training. */
export function expansionFund(frame: AIFrame, center?: EntityDef): ResourceBundle | undefined {
  if (!center?.cost || frame.rules.microDepth < 2 || frame.view.age === 'feudal' ||
      frame.workers.length < 16 || frame.army.length < 6) return;
  const centers = frame.own.filter(e => frame.defs.get(e.defId)?.production?.canAdvanceAge).length;
  if (centers >= 3 || frame.budget.funds.stone * 2 < center.cost.stone) return;
  const logging = frame.workers.some(w => frame.harvestJob?.(w.id) === 'wood');
  if (!logging && frame.budget.funds.wood < center.cost.wood) return;
  return center.cost;
}

/** PlayerView omits queues. Only count this seat's own paid military orders. */
export class MilitaryOrders {
  private readonly pending = new Map<number, { unit: EntityDef; until: number }>();

  observe(frame: AIFrame): void {
    for (const [id, job] of this.pending) if (frame.view.tick >= job.until) this.pending.delete(id);
    for (const order of frame.budget.commands) {
      if (order.type !== 'train') continue;
      const unit = frame.defs.get(order.unitDefId);
      if (unit?.combat && !unit.gatherer) this.pending.set(order.buildingId,
        { unit, until: frame.view.tick + unit.trainTicks * order.count });
    }
  }

  expansion(frame: AIFrame): EntityDef | undefined {
    const { view, budget, workers } = frame;
    if (!frame.rules.microDepth || (view.age !== 'castle' && view.age !== 'imperial') || workers.length < 16 ||
        view.population + 2 >= view.populationCap || !resourceKeys.some(k => budget.funds[k] >= 900)) return;
    const yards = frame.own.filter(e => {
      const def = frame.defs.get(e.defId);
      return def?.production?.trainableIds.some(id => frame.defs.get(id)?.tags.includes('military'));
    });
    if (yards.length >= Math.min(16, 3 + Math.floor(workers.length / 4)) ||
        yards.some(yard => (yard.constructionProgress ?? 1) < 1)) return;
    for (const yard of yards) {
      const job = this.pending.get(yard.id), def = frame.defs.get(yard.defId)!;
      if (!job || !def.cost || !job.unit.cost || frame.disabled.has(def.id) || frame.uniqueBuildings.has(def.id) ||
          def.tags.includes('castle') || def.production?.canAdvanceAge) continue;
      const siblings = yards.filter(e => e.defId === def.id);
      if (siblings.length >= 4 || siblings.some(e => !this.pending.has(e.id))) continue;
      if (resourceKeys.every(k => budget.funds[k] >= def.cost![k] + 2 * job.unit.cost![k])) return def;
    }
  }
}

/** Keep the castle and its first unique technology payable after a wonder starts. */
export function wonderStoneReserve(frame: AIFrame): number {
  if (!frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('castle') && (e.constructionProgress ?? 1) >= 1)) {
    return frame.buildings.find(d => d.tags.includes('castle'))?.cost?.stone ?? 0;
  }
  return !frame.uniqueTechs.size || [...frame.uniqueTechs].some(id => frame.researched.has(id)) ? 0 : 400;
}

export function fieldingFirstWave(frame: AIFrame): boolean {
  if (!frame.rules.microDepth || frame.view.age === 'dark' || frame.workers.length < 10) return false;
  const lines = frame.own.filter(e => frame.defs.get(e.defId)?.production?.trainableIds.some(id => {
    const unit = frame.defs.get(id);
    return unit?.combat && !unit.gatherer;
  }));
  return lines.length < 2;
}

/** Size the next production line from the workforce that can actually feed it.
 * Include unfinished yards so workers do not lay several foundations for one slot. */
export function extraMilitaryProducer(frame: AIFrame, ranked: readonly { def: EntityDef; value: number }[]): EntityDef | undefined {
  const rank = AGE_ORDER.indexOf(frame.view.age);
  if (!frame.rules.microDepth || rank < 1 || frame.workers.length < 12) return;
  const lines = ranked.filter(({ def }) => def.cost && !def.production?.canAdvanceAge &&
    !def.tags.some(t => t === 'castle' || t === 'age_landmark' || t === 'siege_production' || t === 'religious'));
  const ids = new Set(lines.map(p => p.def.id));
  const existing = frame.own.filter(e => ids.has(e.defId));
  const stock = frame.budget.funds;
  const broadEconomy = rank >= AGE_ORDER.indexOf('castle') &&
    (stock.food + stock.wood + stock.gold >= 1800 || frame.workers.length >= 32);
  const target = broadEconomy ? Math.min(14, Math.max(6, Math.ceil(frame.workers.length / 6))) :
    Math.min(4, Math.max(fieldingFirstWave(frame) ? 2 : rank, Math.floor(frame.workers.length / 8)));
  if (!existing.length || existing.some(e => (e.constructionProgress ?? 1) < 1)) return;
  if (existing.length >= 2 && stock.food < 150 && stock.gold < 600) return;
  // A second siege line can maintain a battery while the main yards replace its escort.
  if (broadEconomy && frame.army.length >= 30 && stock.wood >= 450 && stock.gold >= 400) {
    const workshop = ranked.find(p => p.def.tags.includes('siege_production') && !frame.uniqueBuildings.has(p.def.id) &&
      p.def.cost && frame.budget.canAfford(p.def.cost));
    if (workshop && frame.own.filter(e => e.defId === workshop.def.id).length < 2) return workshop.def;
  }
  if (existing.length >= target) return;
  const viable = lines.filter(p => p.def.cost && !frame.uniqueBuildings.has(p.def.id) &&
    frame.budget.canAfford(p.def.cost));
  // Add a complementary line when two yards have similar matchups. A major counter still wins
  // the slot, and an already-proven producer can be duplicated once its queues are saturated.
  const duplicates = (def: EntityDef) => existing.filter(e => e.defId === def.id).length;
  return viable.sort((a, b) => (b.value - 12 * duplicates(b.def)) - (a.value - 12 * duplicates(a.def)))[0]?.def;
}

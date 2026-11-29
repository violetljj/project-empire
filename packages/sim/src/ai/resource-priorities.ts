import type { AgeDef, EntityDef, ResourceBundle } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';

export interface SpendingGoal { cost?: ResourceBundle; copies?: number; priority: number; investment?: boolean }
export interface GatherDemand extends ResourceBundle { oreShortfall?: Pick<ResourceBundle, 'stone' | 'gold'> }

/** Each decision has a fresh OrderBudget. Keep its stock visible to placement and
 * price forecasts, but do not promise the same deposit to two paid commands. */
export function protectInvestment(frame: AIFrame, building?: EntityDef, age?: AgeDef): void {
  if (!building?.cost && !age) return;
  const budget = frame.budget, issue = budget.issue.bind(budget);
  budget.issue = (order, cost) => {
    if (!cost) return issue(order);
    const buysBuilding = order.type === 'build' && order.buildingDefId === building?.id;
    const advances = order.type === 'advance_age' && order.targetAge === age?.id;
    const blocks = (bill?: ResourceBundle) => bill &&
      resourceKeys.some(k => bill[k] > 0 && cost[k] > 0 && budget.funds[k] - cost[k] < bill[k]);
    // A castle and an advance can progress side by side. Housing, resource
    // camps and farms keep their workforce productive while deposits accumulate.
    const def = order.type === 'build' && frame.defs.get(order.buildingDefId);
    const livelihood = def && !cost.stone && !cost.gold &&
      (def.tags.includes('house') || def.resourceNode?.isFarm || def.tags.includes('drop_off'));
    if (!buysBuilding && !advances && !livelihood && (blocks(building?.cost) || blocks(age?.advanceCost))) return false;
    if (!issue(order, cost)) return false;
    if (buysBuilding) building = undefined;
    if (advances) age = undefined;
    return true;
  };
}

/** Allocate the current stockpile to upcoming bills in priority order. Two purchases that
 * need the same wood must compete for it. Only the unpaid part creates new gathering work. */
export function resourcePriorities(frame: AIFrame, opening: ResourceBundle, goals: SpendingGoal[]): GatherDemand {
  const stock = { ...frame.budget.funds };
  const demand: GatherDemand = { ...opening };
  const weights = frame.profile?.ecoPriorityWeights;
  const total = weights && resourceKeys.reduce((n, key) => n + weights[key], 0);
  // Keep the first small crew on food and timber. Once the town is established,
  // the profile allocates spare gathering capacity after the bills below.
  const share = frame.view.age === 'dark' || frame.workers.length < 6 ? 1 : 3;
  for (const key of resourceKeys) {
    // Before Feudal, mines serve actual outstanding bills. Food sustains the
    // TC and pays the advance; timber houses the crew and supplies its camps.
    if (frame.view.age === 'dark' && (key === 'gold' || key === 'stone')) {
      demand[key] = 0;
      continue;
    }
    const target = weights && total ? Math.round((opening[key] * (4 - share) +
      Math.round(100 * weights[key] / total) * share) / 4) : opening[key];
    demand[key] = Math.ceil(target / (stock[key] >= 240 ? 5 : 2));
  }
  for (const goal of goals.sort((a, b) => b.priority - a.priority)) {
    if (!goal.cost) continue;
    for (const key of resourceKeys) {
      const bill = goal.cost[key] * (goal.copies ?? 1);
      if (!bill) continue;
      const paid = Math.min(stock[key], bill);
      stock[key] -= paid;
      // A large distant investment cannot monopolize all workers. Near-term small bills
      // still get enough resource weight to finish a queue or open a missing producer.
      const missing = bill - paid;
      demand[key] += Math.ceil(goal.priority * Math.min(missing, 400) / 400);
      if (goal.investment && missing && (key === 'gold' || key === 'stone')) {
        (demand.oreShortfall ??= { gold: 0, stone: 0 })[key] += missing;
      }
    }
  }
  return demand;
}

import type { ResourceBundle } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';

export interface SpendingGoal { cost?: ResourceBundle; copies?: number; priority: number }

/** Allocate the current stockpile to upcoming bills in priority order. Two purchases that
 * need the same wood must compete for it. Only the unpaid part creates new gathering work. */
export function resourcePriorities(frame: AIFrame, opening: ResourceBundle, goals: SpendingGoal[]): ResourceBundle {
  const stock = { ...frame.budget.funds };
  const demand = { ...opening };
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
    }
  }
  return demand;
}

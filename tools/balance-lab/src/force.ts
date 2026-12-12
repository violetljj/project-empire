import { PassabilityDomain, type EntityDef } from '../../../packages/contracts/src/index.js';
import type { ContentRegistry } from '../../../packages/data/src/index.js';

export interface Force {
  def: EntityDef;
  count: number;
  unitCost: number;
}

const squadCap = 20;

/** Inclusive upper budget that still buys this force. */
export function lastBudget(force: Force): number {
  return force.count === squadCap ? Infinity : (force.count + 1) * force.unitCost - 1;
}

export function chooseForce(registry: Pick<ContentRegistry, 'entities'>, id: string, budget: number): Force {
  const def = registry.entities.get(id);
  if (!def) throw new Error(`未知兵种 ${id}`);
  if (def.kind !== 'unit' || !def.combat?.weapons.length || !def.health || !def.locomotion?.speedMilliPerTick ||
      !(def.footprint.passabilityMask & (PassabilityDomain.LAND | PassabilityDomain.AIR))) {
    throw new Error(`${id} 无法参加陆地攻移对局，请选有武器且能在草地移动的单位`);
  }
  const unitCost = def.cost ? def.cost.food + def.cost.wood + def.cost.gold + def.cost.stone : 0;
  if (!Number.isSafeInteger(unitCost) || unitCost <= 0) throw new Error(`${id} 缺少有效的正数单价`);
  return { def, unitCost, count: Math.max(1, Math.min(squadCap, Math.floor(budget / unitCost))) };
}

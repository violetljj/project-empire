import {
  type AgeId,
  type EntityDef,
  type EntityId,
  type PlayerId,
  type SimEvent,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';

export interface ProductionContext {
  tick: number;
  entities: Map<EntityId, SimEntity>;
  players: Map<PlayerId, SimPlayerState>;
  registry: ContentRegistry;
  events: SimEvent[];
  getDef: (entity: SimEntity) => EntityDef;
  spawnTrainedUnit: (building: SimEntity, unitDefId: string) => void;
  onAgeAdvanced: (player: SimPlayerState, newAge: AgeId) => void;
  onTechCompleted: (player: SimPlayerState, techId: string) => void;
}

export function stepProductionSystem(ctx: ProductionContext): void {
  const orderedIds = Array.from(ctx.entities.keys()).sort((a, b) => a - b);

  for (const id of orderedIds) {
    const building = ctx.entities.get(id);
    if (!building || building.action === 'dead' || !building.isComplete) continue;
    if (building.productionQueue.length === 0) continue;

    const owner = ctx.players.get(building.ownerId);
    if (!owner) continue;

    const head = building.productionQueue[0]!;

    // If training a unit and at pop cap, pause at completion until population opens
    if (head.kind === 'unit') {
      const uDef = owner.resolvedDefs.get(head.id) ?? ctx.registry.getEntity(head.id);
      if (
        head.progressTicks >= head.totalTicks &&
        owner.population + uDef.populationCost > owner.populationCap
      ) {
        continue;
      }
    }

    head.progressTicks = Math.min(head.totalTicks, head.progressTicks + 1);
    if (head.progressTicks < head.totalTicks) continue;

    if (head.kind === 'unit') {
      const uDef = owner.resolvedDefs.get(head.id) ?? ctx.registry.getEntity(head.id);
      if (owner.population + uDef.populationCost > owner.populationCap) continue;
      building.productionQueue.shift();
      ctx.spawnTrainedUnit(building, head.id);
    } else if (head.kind === 'tech') {
      building.productionQueue.shift();
      ctx.onTechCompleted(owner, head.id);
    } else if (head.kind === 'age') {
      building.productionQueue.shift();
      ctx.onAgeAdvanced(owner, head.id as AgeId);
    }
  }
}

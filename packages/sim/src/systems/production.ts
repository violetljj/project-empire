import {
  type AgeId,
  type EntityDef,
  type PlayerId,
  type ProductionQueueItemView,
  type ResourceBundle,
  type SimEvent,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { StateHasher } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { researchCost } from './civ-hooks.js';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
const payments = new WeakMap<ProductionQueueItemView, { payer: PlayerId; cost: ResourceBundle }>();

export function enqueueProduction(building: SimEntity, player: SimPlayerState, item: ProductionQueueItemView, cost: ResourceBundle): void {
  for (const key of resources) player.resources[key] -= cost[key];
  payments.set(item, { payer: player.playerId, cost: { ...cost } });
  building.productionQueue.push(item);
}

export function cancelProduction(engine: SimEngine, building: SimEntity, index: number): void {
  if (!Number.isSafeInteger(index) || index < 0 || index >= building.productionQueue.length) return;
  const payment = payments.get(building.productionQueue[index]!);
  if (!payment) return;
  const payer = engine.players.get(payment.payer)!;
  for (const key of resources) payer.resources[key] += payment.cost[key];
  building.productionQueue.splice(index, 1);
}

/** Keep existing replay hashes when the refund follows from the visible order and current rules.
 * A changed owner or changed price makes the original payment independent authoritative state. */
export function hashProductionPayment(engine: SimEngine, building: SimEntity, item: ProductionQueueItemView, hash: StateHasher): void {
  const payment = payments.get(item);
  if (!payment) return;
  const owner = engine.players.get(building.ownerId);
  if (owner && payment.payer === owner.playerId) {
    const current = item.kind === 'unit' ? owner.resolvedDefs.get(item.id)?.cost
      : item.kind === 'tech' ? researchCost(engine, owner, engine.registry.getTech(item.id).cost)
      : engine.registry.getAge(item.id as AgeId).advanceCost;
    if (current && resources.every(key => current[key] === payment.cost[key])) return;
  }
  hash.writeString('productionPayment');
  hash.writeInt(payment.payer);
  for (const key of resources) hash.writeInt(payment.cost[key]);
}

export interface ProductionContext {
  tick: number;
  producing: readonly SimEntity[];
  players: Map<PlayerId, SimPlayerState>;
  registry: ContentRegistry;
  events: SimEvent[];
  getDef: (entity: SimEntity) => EntityDef;
  spawnTrainedUnit: (building: SimEntity, unitDefId: string) => void;
  onAgeAdvanced: (player: SimPlayerState, newAge: AgeId) => void;
  onTechCompleted: (player: SimPlayerState, techId: string) => void;
}

export function stepProductionSystem(ctx: ProductionContext): void {
  for (const building of ctx.producing) {
    if (building.action === 'dead' || !building.isComplete) continue;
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

import type { EntityDef, EntityRenderState, PlayerHudState, ResourceBundle } from '@empire/contracts';
import { game, registry, sendCommand, showToast, sound } from './game-state.js';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
const queueLimit = 15;

// Several clicks can reach the worker before the next simulation tick, especially while paused.
let pendingTick = -1;
const pendingSlots = new Map<number, number>();
let reserved: ResourceBundle;

export function resetTrainingOrders(): void {
  pendingTick = -1;
  pendingSlots.clear();
}

export function trainUnits(producers: readonly EntityRenderState[], player: PlayerHudState,
  unit: EntityDef, requested: number): void {
  const tick = game.latestSnapshot?.tick;
  if (tick === undefined || !unit.cost || !game.worker || game.matchEnded) return;
  if (pendingTick !== tick) {
    pendingSlots.clear();
    reserved = { food: 0, wood: 0, gold: 0, stone: 0 };
    pendingTick = tick;
  }

  let affordable = requested;
  for (const res of resources) {
    const cost = unit.cost[res];
    if (cost > 0) affordable = Math.min(affordable, Math.floor((player.resources[res] - reserved[res]) / cost));
  }

  const yards = producers.map(p => ({
    id: p.id, length: (p.productionQueue?.length ?? 0) + (pendingSlots.get(p.id) ?? 0), assigned: 0,
  }));
  let assigned = 0;
  for (; assigned < affordable; assigned++) {
    let shortest = yards[0]!;
    for (const yard of yards) {
      if (yard.length < shortest.length || (yard.length === shortest.length && yard.id < shortest.id)) shortest = yard;
    }
    if (shortest.length >= queueLimit) break;
    shortest.length++;
    shortest.assigned++;
  }

  if (!assigned) {
    showToast(affordable <= 0 ? '训练资源不足' : '生产队列已满', 'warn');
    sound.playError();
    return;
  }
  for (const res of resources) reserved[res] += unit.cost[res] * assigned;
  for (const yard of yards) {
    if (!yard.assigned) continue;
    pendingSlots.set(yard.id, (pendingSlots.get(yard.id) ?? 0) + yard.assigned);
    // A single producer receives the batch in one order. The sim authoritatively fills available slots.
    sendCommand({ type: 'train', playerId: player.playerId, buildingId: yard.id, unitDefId: unit.id,
      count: yards.length === 1 ? requested : yard.assigned });
  }
  const producer = registry.getEntity(producers[0]!.defId);
  sound.playSelectBuilding(producer.id, producer.tags);
}

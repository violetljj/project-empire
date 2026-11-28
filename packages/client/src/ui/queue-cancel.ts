import type { ProductionQueueItemView } from '@empire/contracts';
import { game, sendCommand, sound } from '../app/game-state.js';

/** Prefer the deepest matching entry, leaving active work intact when a later copy exists. */
export function cancelLastProduction(kind: ProductionQueueItemView['kind'], id: string, hosts?: ReadonlySet<number>): void {
  const snapshot = game.latestSnapshot;
  if (!snapshot || game.readOnly || game.matchEnded || snapshot.viewerPlayerId !== game.localPlayerId) return;
  let queueIndex = -1, buildingId: number | undefined;
  for (const building of snapshot.entities) {
    if (building.kind !== 'building' || building.ownerId !== game.localPlayerId || building.action === 'dead' ||
      (hosts && !hosts.has(building.id))) continue;
    const index = building.productionQueue?.findLastIndex(order => order.kind === kind && order.id === id) ?? -1;
    if (index > queueIndex) { queueIndex = index; buildingId = building.id; }
  }
  if (buildingId === undefined) return;
  sendCommand({ type: 'cancel_train', playerId: game.localPlayerId, buildingId, queueIndex });
  sound.playDepositResource();
}

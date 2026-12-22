import type { EntityId, PlayerView, StrategicIntent, VisibleEntityView } from '@empire/contracts';

/** Seat-local data with no callback identity or access to the world.
 * null means an observed empty garrison; older hosts may omit this property. */
export const passengers = Symbol('own living passengers');

/** Simulation projections for fields absent from the shared AI interface. */
export interface SimPlayerView extends PlayerView {
  readonly [passengers]?: ReadonlySet<EntityId> | null;
  seasonProgress?: number;
  /** Includes garrisoned troops and ships when measuring directive casualties. */
  campaignArmyCount?: number;
  militaryDelegated?: boolean;
  ownEntities: readonly SimVisibleEntityView[];
  visibleEnemies: readonly SimVisibleEntityView[];
}

/** Decision metadata travels back to the originating seat without exposing its world. */
const intentPublishers = new WeakMap<PlayerView, (intent: StrategicIntent) => void>();

export function bindStrategicIntent(view: PlayerView, publish: (intent: StrategicIntent) => void): void {
  intentPublishers.set(view, publish);
}

export function publishStrategicIntent(view: PlayerView, intent: StrategicIntent): void {
  const publish = intentPublishers.get(view);
  if (publish) {
    intentPublishers.delete(view);
    publish(intent);
  }
}

interface SimVisibleEntityView extends VisibleEntityView {
  turretUpgradeProgress?: number;
}

/** Lower bound in a seat's sorted entity roster. */
export function indexById(list: readonly { id: EntityId }[], id: EntityId): number {
  let low = 0, high = list.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (list[mid]!.id < id) low = mid + 1;
    else high = mid;
  }
  return low;
}

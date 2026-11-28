import type { EntityId, RenderSnapshot } from '@empire/contracts';
import type { SnapshotPacket } from './sim.worker.js';

type Entity = RenderSnapshot['entities'][number];
type Player = RenderSnapshot['players'][number];
export interface SnapshotEntityChanges {
  readonly upserts: readonly Entity[];
  readonly removed: readonly EntityId[];
}

/** Dense wire baseline. Keep a ready/full packet intact until the first native delta. */
export class SnapshotEntitySlots {
  entities: Entity[] = [];
  private readonly slots = new Map<EntityId, number>();
  private owned = false;

  reset(entities: Entity[]): void {
    this.entities = entities;
    this.slots.clear();
    this.owned = false;
  }

  prepare(): void {
    if (this.owned) return;
    this.entities = this.entities.slice();
    for (let i = 0; i < this.entities.length; i++) this.slots.set(this.entities[i]!.id, i);
    this.owned = true;
  }

  apply(changes: SnapshotEntityChanges, touched: Set<number>): void {
    this.prepare();
    const { entities, slots } = this;
    for (const id of changes.removed) {
      const slot = slots.get(id);
      if (slot === undefined) continue;
      const last = entities.pop()!;
      slots.delete(id);
      if (slot < entities.length) {
        entities[slot] = last;
        slots.set(last.id, slot);
        touched.add(slot);
      }
    }
    for (const entity of changes.upserts) {
      let slot = slots.get(entity.id);
      if (slot === undefined) {
        slot = entities.length;
        slots.set(entity.id, slot);
      }
      entities[slot] = entity;
      touched.add(slot);
    }
  }
}

const TECHS = 1, IDLE_VILLAGERS = 2;
const WAYPOINTS = 1, QUEUED_WAYPOINTS = 2, PRODUCTION = 4;
const omitted: never[] = [];

// Render records contain scalars, plain objects and ordered lists. In particular
// a newly allocated route or queue need not mean that its contents changed.
function equalValue(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object') return false;
  if (Array.isArray(a)) {
    if (!Array.isArray(b) || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!equalValue(a[i], b[i])) return false;
    return true;
  }
  if (Array.isArray(b)) return false;
  return equalFields(a as Record<string, unknown>, b as Record<string, unknown>);
}

function equalFields(a: Record<string, unknown>, b: Record<string, unknown>): boolean {
  let count = 0;
  for (const key in a) {
    if (a[key] !== b[key]) {
      if (!equalValue(a[key], b[key])) return false;
    } else if (a[key] === undefined && !(key in b)) return false;
    count++;
  }
  for (const _key in b) count--;
  return count === 0;
}

function equalEntity(a: Entity, b: Entity): boolean {
  return a.x === b.x && a.y === b.y && a.hp === b.hp && a.action === b.action && equalFields(a, b);
}

function playerAt(previous: Player[], index: number, id: number): Player | undefined {
  return previous[index]?.playerId === id ? previous[index] : previous.find(p => p.playerId === id);
}

function sharedList(list: unknown[] | undefined, previous: unknown[] | undefined): boolean {
  return !!list?.length && equalValue(list, previous);
}

/** Only published frames become baselines. Superseded pending frames never enter the chain. */
export class SnapshotDeltaEncoder {
  private entities: Entity[] = [];
  private readonly indices = new Map<number, number>();
  private indexed = false;
  private players: Player[] = [];
  private viewer?: number;

  reset(entities: Entity[] = []): void {
    this.entities = entities;
    this.indices.clear();
    this.indexed = false;
    this.players = [];
    this.viewer = undefined;
  }

  // Most ticks have the same roster in sim order. Index it only on a real join,
  // removal or reorder instead of rebuilding the 800-entry Map every 50 ms.
  private priorIndex(id: number, index: number): number | undefined {
    if (this.entities[index]?.id === id) return index;
    if (!this.indexed) {
      this.indices.clear();
      for (let i = 0; i < this.entities.length; i++) this.indices.set(this.entities[i]!.id, i);
      this.indexed = true;
    }
    return this.indices.get(id);
  }

  encode(packet: SnapshotPacket, transfer: Transferable[] = []): void {
    const full = packet.snapshot;
    if (packet.discontinuity || packet.resetView ||
        (this.viewer !== undefined && this.viewer !== full.viewerPlayerId)) this.reset();
    this.viewer = full.viewerPlayerId;
    const entities = full.entities, players = full.players;
    let wireEntities = entities, wirePlayers = players;
    if (this.entities.length) {
      const slots = new Int32Array(entities.length), changed: Entity[] = [], refs: number[] = [];
      for (let i = 0; i < entities.length; i++) {
        const entity = entities[i]!;
        const oldIndex = this.priorIndex(entity.id, i);
        const old = oldIndex === undefined ? undefined : this.entities[oldIndex];
        if (old && equalEntity(entity, old)) {
          slots[i] = oldIndex! + 1;
          continue;
        }
        let mask = 0;
        if (old && sharedList(entity.waypoints, old.waypoints)) mask |= WAYPOINTS;
        if (old && sharedList(entity.queuedWaypoints, old.queuedWaypoints)) mask |= QUEUED_WAYPOINTS;
        if (old && sharedList(entity.productionQueue, old.productionQueue)) mask |= PRODUCTION;
        if (mask) {
          const wire = { ...entity };
          if (mask & WAYPOINTS) delete wire.waypoints;
          if (mask & QUEUED_WAYPOINTS) delete wire.queuedWaypoints;
          if (mask & PRODUCTION) delete wire.productionQueue;
          refs.push(changed.length, oldIndex!, mask);
          changed.push(wire);
        } else changed.push(entity);
      }
      if (changed.length < entities.length) {
        packet.entitySlots = slots;
        transfer.push(slots.buffer);
      }
      if (refs.length) {
        packet.entityListRefs = Uint32Array.from(refs);
        transfer.push(packet.entityListRefs.buffer);
      }
      if (packet.entitySlots || packet.entityListRefs) wireEntities = changed;
    }
    if (this.players.length && players.length) {
      const masks = new Uint8Array(players.length);
      for (let i = 0; i < players.length; i++) {
        const player = players[i]!, old = playerAt(this.players, i, player.playerId);
        if (!old) continue;
        let mask = 0;
        if (sharedList(player.researchedTechIds, old.researchedTechIds)) mask |= TECHS;
        if (sharedList(player.idleVillagerIds, old.idleVillagerIds)) mask |= IDLE_VILLAGERS;
        if (!mask) continue;
        if (wirePlayers === players) wirePlayers = players.slice();
        wirePlayers[i] = { ...player,
          researchedTechIds: mask & TECHS ? omitted : player.researchedTechIds,
          idleVillagerIds: mask & IDLE_VILLAGERS ? omitted : player.idleVillagerIds };
        masks[i] = mask;
      }
      if (wirePlayers !== players) {
        packet.playerListMask = masks;
        transfer.push(masks.buffer);
      }
    }
    if (wireEntities !== entities || wirePlayers !== players)
      packet.snapshot = { ...full, entities: wireEntities, players: wirePlayers };
    this.entities = entities;
    this.indexed = false;
    this.players = players;
  }
}

/** Restore the same snapshot object that other Worker message listeners observe. */
export function restoreSnapshotDelta(packet: SnapshotPacket, entities: Entity[], players: Player[]): SnapshotEntityChanges | undefined {
  const snapshot = packet.snapshot, refs = packet.entityListRefs;
  if (refs) for (let i = 0; i < refs.length; i += 3) {
    const entity = snapshot.entities[refs[i]!]!, old = entities[refs[i + 1]!]!, mask = refs[i + 2]!;
    if (mask & WAYPOINTS) entity.waypoints = old.waypoints;
    if (mask & QUEUED_WAYPOINTS) entity.queuedWaypoints = old.queuedWaypoints;
    if (mask & PRODUCTION) entity.productionQueue = old.productionQueue;
  }
  let changes: SnapshotEntityChanges | undefined;
  if (packet.entitySlots) {
    const slots = packet.entitySlots, expanded = new Array<Entity>(slots.length);
    const upserts = snapshot.entities;
    let changed = 0;
    let sameRoster = slots.length === entities.length;
    for (let i = 0; i < slots.length; i++) {
      const slot = slots[i]!;
      const entity = expanded[i] = slot ? entities[slot - 1]! : upserts[changed++]!;
      if (sameRoster && (slot ? slot !== i + 1 : entity.id !== entities[i]!.id)) sameRoster = false;
    }
    const removed: EntityId[] = [];
    if (!sameRoster) {
      const currentIds = new Set(expanded.map(entity => entity.id));
      for (const entity of entities) if (!currentIds.has(entity.id)) removed.push(entity.id);
    }
    changes = { upserts, removed };
    snapshot.entities = expanded;
  }
  const masks = packet.playerListMask;
  if (masks) for (let i = 0; i < masks.length; i++) {
    const mask = masks[i]!;
    if (!mask) continue;
    const player = snapshot.players[i]!, old = playerAt(players, i, player.playerId)!;
    if (mask & TECHS) player.researchedTechIds = old.researchedTechIds;
    if (mask & IDLE_VILLAGERS) player.idleVillagerIds = old.idleVillagerIds;
  }
  return changes;
}

import { MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SnapshotEntityChanges } from '../worker/snapshot-delta.js';

const tileOf = (entity: EntityRenderState, width: number) =>
  Math.floor(entity.y / MILLI_TILE) * width + Math.floor(entity.x / MILLI_TILE);

type Player = RenderSnapshot['players'][number];

function samePlayerVisuals(prior: Player, next: Player): boolean {
  if (prior.colorIndex !== next.colorIndex || prior.age !== next.age) return false;
  const a = prior.researchedTechIds, b = next.researchedTechIds;
  if (a === b) return true;
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

const isWildlifeTag = (tag: string) =>
  tag === 'herdable' || tag === 'huntable' || tag === 'predator' || tag === 'wildlife';

/** Snapshot lookups shared by rendering events, without rebuilding short-lived collections for each cart or hit. */
export class SnapshotVisualIndex {
  readonly players = new Map<number, Player>();
  readonly exits = new Map<EntityId, 'entity_died' | 'resource_depleted'>();
  readonly impacts: number[] = [];
  readonly entities = new Map<EntityId, EntityRenderState>();
  readonly actors = new Set<EntityId>();
  private readonly staticTiles = new Map<number, Set<EntityId>>();
  private readonly markets = new Map<EntityId, EntityRenderState>();
  private readonly playerOrder: number[] = [];
  generation = 0;

  update(snapshot: RenderSnapshot, registry: ContentRegistry, changes?: SnapshotEntityChanges): boolean {
    this.generation++;
    const playerVisualsChanged = this.updatePlayers(snapshot.players);
    if (this.exits.size) this.exits.clear();
    this.impacts.length = 0;
    if (changes) {
      for (const id of changes.removed) this.remove(id, snapshot.mapWidth);
    } else {
      this.entities.clear();
      this.actors.clear();
      this.staticTiles.clear();
      this.markets.clear();
    }
    for (const e of changes?.upserts ?? snapshot.entities) this.upsert(e, registry, snapshot.mapWidth);
    for (const event of snapshot.events) {
      if (event.type === 'entity_died' || event.type === 'resource_depleted') this.exits.set(event.entityId, event.type);
    }
    return playerVisualsChanged;
  }

  private updatePlayers(players: Player[]): boolean {
    let visualsChanged = players.length !== this.players.size;
    let reordered = visualsChanged;
    for (let i = 0; i < players.length; i++) {
      const player = players[i]!;
      if (!visualsChanged) {
        const prior = this.players.get(player.playerId);
        visualsChanged = !prior || (prior !== player && !samePlayerVisuals(prior, player));
      }
      reordered ||= this.playerOrder[i] !== player.playerId;
    }
    if (reordered) {
      this.players.clear();
      this.playerOrder.length = players.length;
      for (let i = 0; i < players.length; i++) this.playerOrder[i] = players[i]!.playerId;
    }
    for (const player of players) this.players.set(player.playerId, player);
    return visualsChanged;
  }

  private remove(id: EntityId, width: number): void {
    const prior = this.entities.get(id);
    if (!prior) return;
    this.entities.delete(id);
    this.markets.delete(id);
    if (this.actors.delete(id)) return;
    const tile = tileOf(prior, width), occupants = this.staticTiles.get(tile);
    occupants?.delete(id);
    if (!occupants?.size) this.staticTiles.delete(tile);
  }

  private upsert(entity: EntityRenderState, registry: ContentRegistry, width: number): void {
    const { id, kind, defId } = entity;
    const prior = this.entities.get(id);
    const sameType = prior && prior.kind === kind && prior.defId === defId;
    if (sameType) {
      // Moving units dominate native 4x deltas. Their position lives in the snapshot itself.
      if (kind === 'unit' || this.actors.has(id)) {
        if (prior !== entity) this.entities.set(id, entity);
        return;
      }
      if ((prior.x === entity.x && prior.y === entity.y) || tileOf(prior, width) === tileOf(entity, width)) {
        if (prior !== entity) this.entities.set(id, entity);
        if (kind === 'building') this.updateMarket(entity, registry);
        return;
      }
    }
    if (prior) this.remove(id, width);
    if (kind === 'unit' || registry.entities.get(defId)?.tags.some(isWildlifeTag)) {
      this.actors.add(id);
    } else {
      const tile = tileOf(entity, width);
      let occupants = this.staticTiles.get(tile);
      if (!occupants) this.staticTiles.set(tile, occupants = new Set());
      occupants.add(id);
    }
    this.entities.set(id, entity);
    if (kind === 'building') this.updateMarket(entity, registry);
  }

  private updateMarket(entity: EntityRenderState, registry: ContentRegistry): void {
    if (entity.constructionProgress === 1 &&
        (entity.defId === 'neutral_market' || registry.entities.get(entity.defId)?.tags.includes('market'))) {
      this.markets.set(entity.id, entity);
    } else this.markets.delete(entity.id);
  }

  addFogChanges(ids: Set<EntityId>, previous: Uint8Array, current: Uint8Array, width: number): void {
    for (const tile of this.staticTiles.keys()) {
      if (previous[tile] !== current[tile]) for (const id of this.staticTiles.get(tile)!) ids.add(id);
    }
    for (const id of this.actors) {
      const tile = tileOf(this.entities.get(id)!, width);
      if (previous[tile] !== current[tile]) ids.add(id);
    }
  }

  hasImpact(x: number, z: number, radius: number): boolean {
    for (let i = 0; i < this.impacts.length; i += 2) {
      const dx = this.impacts[i]! - x, dz = this.impacts[i + 1]! - z;
      if (dx * dx + dz * dz <= radius * radius) return true;
    }
    return false;
  }

  /** Return true once when the cart reaches home after a valid trade visit. */
  tradeStop(node: { tradeHome?: EntityId; tradeOnReturn?: boolean }, cart: EntityRenderState, registry: ContentRegistry): boolean {
    if (node.tradeHome === undefined) {
      let best = Infinity;
      for (const market of this.markets.values()) {
        if (market.ownerId !== cart.ownerId) continue;
        const d = (market.x - cart.x) ** 2 + (market.y - cart.y) ** 2;
        if (d < best || (d === best && market.id < node.tradeHome!)) { best = d; node.tradeHome = market.id; }
      }
    }
    for (const m of this.markets.values()) {
      const reach = MILLI_TILE * (1.25 + Math.max(m.footprintTilesX ?? 1, m.footprintTilesY ?? 1) / 2);
      if ((m.x - cart.x) ** 2 + (m.y - cart.y) ** 2 > reach * reach) continue;
      if (node.tradeOnReturn) {
        if (m.id !== node.tradeHome) continue;
        node.tradeOnReturn = false;
        return true;
      }
      const ally = this.players.get(cart.ownerId)?.diplomacy?.[m.ownerId] === 'ally' &&
        this.players.get(m.ownerId)?.diplomacy?.[cart.ownerId] === 'ally';
      if (m.id !== node.tradeHome && (m.defId === 'neutral_market' || (m.ownerId === cart.ownerId ?
        registry.getEntity(m.defId).buildingAura?.isDomesticTradeHub : ally))) {
        node.tradeOnReturn = true;
        return false;
      }
    }
    return false;
  }
}

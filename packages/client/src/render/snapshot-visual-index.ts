import { MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SnapshotEntityChanges } from '../worker/snapshot-delta.js';

const tileOf = (entity: EntityRenderState, width: number) =>
  Math.floor(entity.y / MILLI_TILE) * width + Math.floor(entity.x / MILLI_TILE);

/** Snapshot lookups shared by rendering events, without rebuilding short-lived collections for each cart or hit. */
export class SnapshotVisualIndex {
  readonly players = new Map<number, RenderSnapshot['players'][number]>();
  readonly exits = new Map<EntityId, 'entity_died' | 'resource_depleted'>();
  readonly impacts: number[] = [];
  readonly entities = new Map<EntityId, EntityRenderState>();
  readonly actors = new Set<EntityId>();
  private readonly staticTiles = new Map<number, Set<EntityId>>();
  private readonly markets = new Map<EntityId, EntityRenderState>();
  generation = 0;

  update(snapshot: RenderSnapshot, registry: ContentRegistry, changes?: SnapshotEntityChanges): boolean {
    this.generation++;
    const playerVisualsChanged = snapshot.players.length !== this.players.size || snapshot.players.some(p => {
      const prior = this.players.get(p.playerId);
      return !prior || prior.colorIndex !== p.colorIndex || prior.age !== p.age ||
        (prior.researchedTechIds !== p.researchedTechIds &&
          (prior.researchedTechIds.length !== p.researchedTechIds.length ||
           prior.researchedTechIds.some((id, i) => id !== p.researchedTechIds[i])));
    });
    this.players.clear();
    this.exits.clear();
    this.impacts.length = 0;
    for (const p of snapshot.players) this.players.set(p.playerId, p);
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
    const actor = this.actors.has(id);
    if (prior && actor && prior.kind === kind && prior.defId === defId) {
      this.entities.set(id, entity);
      return;
    }
    const tile = tileOf(entity, width);
    if (!prior || prior.defId !== defId || prior.kind !== kind || tileOf(prior, width) !== tile) {
      this.remove(id, width);
      const tags = registry.entities.get(defId)?.tags;
      if (kind === 'unit' || tags?.some(tag => tag === 'herdable' || tag === 'huntable' || tag === 'predator' || tag === 'wildlife')) {
        this.actors.add(id);
      } else {
        let occupants = this.staticTiles.get(tile);
        if (!occupants) this.staticTiles.set(tile, occupants = new Set());
        occupants.add(id);
      }
    }
    this.entities.set(id, entity);
    if (kind === 'building' && entity.constructionProgress === 1 &&
        (defId === 'neutral_market' || registry.entities.get(defId)?.tags.includes('market'))) this.markets.set(id, entity);
    else this.markets.delete(id);
  }

  addFogChanges(ids: Set<EntityId>, previous: Uint8Array, current: Uint8Array, width: number): void {
    for (const [tile, occupants] of this.staticTiles) {
      if (previous[tile] !== current[tile]) for (const id of occupants) ids.add(id);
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

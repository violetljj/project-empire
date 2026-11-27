import { MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

/** Snapshot lookups shared by rendering events, without rebuilding short-lived collections for each cart or hit. */
export class SnapshotVisualIndex {
  readonly players = new Map<number, RenderSnapshot['players'][number]>();
  readonly exits = new Map<EntityId, 'entity_died' | 'resource_depleted'>();
  readonly impacts: number[] = [];
  private readonly markets: EntityRenderState[] = [];
  generation = 0;

  update(snapshot: RenderSnapshot, registry: ContentRegistry): void {
    this.generation++;
    this.players.clear();
    this.exits.clear();
    this.impacts.length = this.markets.length = 0;
    for (const p of snapshot.players) this.players.set(p.playerId, p);
    for (const e of snapshot.entities) {
      if (e.kind === 'building' && e.constructionProgress === 1 &&
          (e.defId === 'neutral_market' || registry.entities.get(e.defId)?.tags.includes('market'))) this.markets.push(e);
    }
    for (const event of snapshot.events) {
      if (event.type === 'entity_died' || event.type === 'resource_depleted') this.exits.set(event.entityId, event.type);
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
      for (const market of this.markets) {
        if (market.ownerId !== cart.ownerId) continue;
        const d = (market.x - cart.x) ** 2 + (market.y - cart.y) ** 2;
        if (d < best || (d === best && market.id < node.tradeHome!)) { best = d; node.tradeHome = market.id; }
      }
    }
    for (const m of this.markets) {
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

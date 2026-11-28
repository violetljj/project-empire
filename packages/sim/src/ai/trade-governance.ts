import { GAIA_PLAYER_ID, MILLI_TILE, type ResourceBundle, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { wildlifeLaneOpen } from './wildlife-ai.js';

type Unit = VisibleEntityView;
const squared = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const ready = (e: Unit): boolean => (e.constructionProgress ?? 1) >= 1 && e.action !== 'dead';
export const MIN_TRADE_ROUTE_MILLI = 8 * MILLI_TILE;

/** A convoy must survive both ends of the road and the ground between them. */
export function clearRoad(f: AIFrame, from: Vec2i, to: Vec2i): boolean {
  if (!f.safeLeg(from, to)) return false;
  const dx = to.x - from.x, dy = to.y - from.y;
  const length2 = Math.max(1, dx * dx + dy * dy);
  return !f.view.visibleEnemies.some(enemy => {
    const def = f.enemyDefs.get(enemy.defId);
    if (def?.kind !== 'unit' || def.gatherer || !def.combat?.weapons.length) return false;
    const reach = Math.max(5000, ...def.combat.weapons.map(w => w.maxRangeMilli + 1500));
    const t = Math.max(0, Math.min(1000, Math.trunc(1000 * ((enemy.x - from.x) * dx + (enemy.y - from.y) * dy) / length2)));
    return (enemy.x - from.x - Math.trunc(t * dx / 1000)) ** 2 +
      (enemy.y - from.y - Math.trunc(t * dy / 1000)) ** 2 <= reach ** 2;
  });
}

/** The trade command chooses the cart's nearest eligible home market itself. */
export function tradeDestination(f: AIFrame, from: Unit, preferDomestic?: boolean): Unit | undefined {
  const markets = f.own.filter(e => ready(e) && f.defs.get(e.defId)?.tags.includes('market'));
  if (!markets.length) return;
  const destinations = [...f.own.filter(e => ready(e) && f.defs.get(e.defId)?.buildingAura?.isDomesticTradeHub),
    ...(f.view.visibleObjectives ?? f.view.visibleResources).filter(e => {
      const def = f.enemyDefs.get(e.defId);
      return ready(e) && e.ownerId === GAIA_PLAYER_ID && (def?.isTradeWaystation || def?.tags.includes('neutral_market'));
    })];
  let best: Unit | undefined, bestDistance = -1, bestPriority = 0;
  for (const remote of destinations) {
    let home: Unit | undefined;
    let homeDistance = Infinity;
    for (const market of markets) {
      if (market.id === remote.id || squared(market, remote) < MIN_TRADE_ROUTE_MILLI ** 2) continue;
      const distance = squared(from, market);
      if (!home || distance < homeDistance || (distance === homeDistance && market.id < home.id)) {
        home = market;
        homeDistance = distance;
      }
    }
    if (!home || !clearRoad(f, from, remote) || !clearRoad(f, home, remote)) continue;
    const distance = squared(home, remote);
    const priority = Number(preferDomestic !== undefined && (remote.ownerId === f.view.playerId) === preferDomestic);
    if (priority > bestPriority || (priority === bestPriority &&
        (distance > bestDistance || (distance === bestDistance && best && remote.id < best.id)))) {
      best = remote;
      bestDistance = distance;
      bestPriority = priority;
    }
  }
  return best;
}

/** Gold finances purchases and ages. Divert at most half the fleet to an actual
 * shortage and keep delivering until a second, higher stock threshold is reached. */
function reliefCargo(f: AIFrame, demand: ResourceBundle, carts: Unit[]): ResourceType {
  const stock = f.view.resources;
  let cargo: ResourceType = 'gold', best = 0;
  for (const resource of ['food', 'wood', 'stone'] as const) {
    const supplying = carts.some(c => c.tradeCargoResource === resource);
    if (stock.gold < (supplying ? 220 : 350)) continue;
    const threshold = supplying ? 180 : 100;
    // A low stone balance only matters when the plan actually calls for masonry.
    if (!demand[resource] || (resource === 'stone' && demand.stone < 8) || stock[resource] >= threshold) continue;
    const score = demand[resource] * (180 - stock[resource]);
    if (score > best) { cargo = resource; best = score; }
  }
  return cargo;
}

interface Patrol {
  unit: number;
  station: number;
  lastOrder: number;
  lastProgress: number;
  distance: number;
  arrived?: number;
  target?: Vec2i;
}

/** Ownership needs a guard inside the circle, not on the station tile. A safe
 * approach on the far side avoids sending the scout back into the same predator. */
function stationApproach(f: AIFrame, guard: Unit, station: Unit): Vec2i | undefined {
  const toward = normalizeMilli(guard.x - station.x, guard.y - station.y);
  const near = { x: station.x + 3 * toward.x, y: station.y + 3 * toward.y };
  const safe = (p: Vec2i) => wildlifeLaneOpen(f, guard, p, 1600) && clearRoad(f, guard, p);
  if (safe(near)) return near;
  let best: Vec2i | undefined, distance = Infinity;
  for (const [dx, dy] of stationOffsets) {
    const p = { x: station.x + dx, y: station.y + dy };
    const d = squared(guard, p);
    if (d < distance && p.x >= 0 && p.y >= 0 && p.x < f.view.mapWidth * MILLI_TILE &&
        p.y < f.view.mapHeight * MILLI_TILE && safe(p)) { best = p; distance = d; }
  }
  return best;
}

const stationOffsets = [[4000, 0], [2800, 2800], [0, 4000], [-2800, 2800],
  [-4000, 0], [-2800, -2800], [0, -4000], [2800, -2800]] as const;

export class TradeGovernance {
  private patrol?: Patrol;
  private readonly domesticRoutes = new Map<number, boolean>();
  private readonly retryAt = new Map<number, number>();

  manage(f: AIFrame, demand: ResourceBundle): void {
    if (!f.rules.microDepth) return;
    this.claimStation(f);
    const carts = f.own.filter(e => ready(e) && f.defs.get(e.defId)?.tags.includes('trade'));
    const active = new Set(carts.filter(c => c.action === 'trading').map(c => c.id));
    for (const id of this.domesticRoutes.keys()) if (!active.has(id)) this.domesticRoutes.delete(id);
    if (!carts.length) return;
    const cargo = reliefCargo(f, demand, carts);
    // Preserve assignments across casualties and newly trained carts.
    const count = cargo === 'gold' ? 0 : Math.ceil(carts.length / 2);
    const relief = new Set([...carts].sort((a, b) => Number(b.tradeCargoResource === cargo) -
      Number(a.tradeCargoResource === cargo) || a.id - b.id).slice(0, count).map(c => c.id));
    for (const kind of new Set<ResourceType>([cargo, 'gold'])) {
      const ids = carts.filter(c => (relief.has(c.id) ? cargo : 'gold') === kind &&
        (c.tradeCargoResource ?? 'gold') !== kind && f.budget.available(c.id)).map(c => c.id);
      if (ids.length) f.budget.issue({ type: 'set_trade_cargo', playerId: f.view.playerId, entityIds: ids, resource: kind });
    }
    for (const cart of carts) {
      if (cart.action !== 'idle' || !f.budget.available(cart.id)) continue;
      const routes = [...this.domesticRoutes.values()];
      const preferDomestic = (f.profile?.tradeBias ?? 0) >= 65 && routes.length ?
        routes.filter(domestic => domestic).length * 2 < routes.length : undefined;
      const remote = tradeDestination(f, cart, preferDomestic);
      if (remote && f.budget.issue({ type: 'trade', playerId: f.view.playerId, entityIds: [cart.id], targetMarketId: remote.id })) {
        this.domesticRoutes.set(cart.id, remote.ownerId === f.view.playerId);
        break;
      }
    }
  }

  private claimStation(f: AIFrame): void {
    const { playerId, tick } = f.view;
    const stations = f.view.visibleObjectives?.filter(site => ready(site) && site.waystationOwnerId !== playerId &&
      f.enemyDefs.get(site.defId)?.isTradeWaystation && tick >= (this.retryAt.get(site.id) ?? 0));
    if (!stations?.length || (f.home && !clearRoad(f, f.home, f.home))) { this.patrol = undefined; return; }
    const guards = f.army.filter(u => {
      const def = f.defs.get(u.defId);
      return (u.action === 'idle' || u.action === 'moving') && u.hp * 3 >= u.maxHp * 2 && f.budget.available(u.id) &&
        def?.tags.includes('military') && !def.tags.some(tag => tag === 'siege' || tag === 'king' || tag === 'ship');
    });
    let station = stations.find(s => s.id === this.patrol?.station);
    let guard = guards.find(u => u.id === this.patrol?.unit);
    if (!guard || !station || !clearRoad(f, guard, station)) {
      this.patrol = undefined;
      guard = station = undefined;
      let best = Infinity;
      for (const s of stations) for (const u of guards) {
        const score = squared(u, s);
        if (score > best || (score === best && station && (s.id > station.id ||
            (s.id === station.id && guard && u.id >= guard.id))) || !clearRoad(f, u, s)) continue;
        best = score;
        station = s;
        guard = u;
      }
    }
    if (!station || !guard) return;
    const distance = squared(guard, station);
    const last = this.patrol;
    const patrol = last ?? { unit: guard.id, station: station.id, lastOrder: tick, lastProgress: tick, distance };
    if (distance + 400 ** 2 < patrol.distance) { patrol.lastProgress = tick; patrol.distance = distance; }
    if (tick - patrol.lastProgress > 180 || (patrol.arrived !== undefined && tick - patrol.arrived > 90)) {
      this.retryAt.set(station.id, tick + 400);
      this.patrol = undefined;
      return;
    }
    if (distance <= 4400 ** 2 && wildlifeLaneOpen(f, guard, guard, 1600)) {
      if (guard.action === 'moving' && !f.budget.issue({ type: 'stop', playerId, entityIds: [guard.id] })) return;
      patrol.arrived ??= tick;
      f.budget.hold([guard.id]);
    } else if (last?.target && wildlifeLaneOpen(f, guard, last.target, 1600) &&
        (guard.action === 'moving' || tick - last.lastOrder < 60)) {
      f.budget.hold([guard.id]);
    } else {
      const target = stationApproach(f, guard, station);
      if (!target) {
        this.retryAt.set(station.id, tick + 400);
        this.patrol = undefined;
        return;
      }
      if (!f.budget.issue({ type: 'move', playerId, entityIds: [guard.id], target })) return;
      patrol.lastOrder = tick;
      patrol.target = target;
    }
    this.patrol = patrol;
  }
}

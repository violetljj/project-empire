import { MILLI_TILE, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep, exitPoint, standingPoint, type TravelProfile } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import { isMutualAlly } from '../systems/diplomacy.js';
import { canInteract, interactionPath } from '../systems/relic-monk.js';
import { assignBattlements, hasBattlements } from '../systems/wall-battlements.js';
import type { SimEntity } from '../types.js';
import { getElevationAtTile, type EngineState } from './engine-state.js';

export function marchingUnits(engine: SimEngine, ids: readonly EntityId[], playerId: PlayerId): SimEntity[] {
  const result: SimEntity[] = [];
  for (const id of [...new Set(ids)].sort((a, b) => a - b)) {
    const unit = engine.entities.get(id);
    if (!unit || unit.ownerId !== playerId || unit.action === 'dead' || unit.garrisonedInId !== undefined) continue;
    if ((engine.getDefForEntity(unit).locomotion?.speedMilliPerTick ?? 0) > 0) result.push(unit);
  }
  return result;
}

export function cancelMarch(state: EngineState, unit: SimEntity): void {
  if (unit.guardTargetId !== undefined) unit.guardTargetId = undefined;
  state.march.orders.delete(unit.id);
  state.garrisonOrders.delete(unit.id);
  unit.transportLanding = undefined;
  unit.attackMoveTarget = undefined;
}

const distanceSq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const shoreNeighbors = [[0, 0], [0, -1], [-1, 0], [1, 0], [0, 1]] as const;

function profile(engine: SimEngine, e: SimEntity): TravelProfile {
  const fp = engine.getDefForEntity(e).footprint;
  return { radius: fp.radiusMilli ?? 300, mask: fp.passabilityMask, team: engine.players.get(e.ownerId)?.team };
}

function followGuardTarget(engine: SimEngine, guard: SimEntity, target: SimEntity, immediate: boolean): void {
  if (distanceSq(guard, target) <= 2500 ** 2) {
    guard.waypoints.length = 0;
    guard.action = 'idle';
    return;
  }
  const goal = guard.waypoints.at(-1);
  if (!immediate && ((engine.tick + guard.id) % 10 !== 0 || (goal && distanceSq(goal, target) < 1000 ** 2))) return;
  guard.waypoints = planRoute(engine.nav, guard, { x: target.x, y: target.y }, profile(engine, guard));
  guard.action = guard.waypoints.length ? 'moving' : 'idle';
}

export function assignGuard(engine: SimEngine, state: EngineState, unit: SimEntity, target: SimEntity): boolean {
  const def = engine.getDefForEntity(unit);
  const owner = engine.players.get(unit.ownerId), ally = engine.players.get(target.ownerId);
  if (!owner || !ally || !isMutualAlly(owner, ally) || target.id === unit.id || target.hp <= 0 ||
      target.action === 'dead' || target.garrisonedInId !== undefined || engine.getDefForEntity(target).kind !== 'unit' ||
      !unit.isComplete || !def.locomotion || !def.combat?.weapons.length || !def.tags.includes('military')) return false;
  cancelMarch(state, unit);
  unit.targetEntityId = unit.explicitAttackTargetId = unit.gatherTargetId = unit.dropOffTargetId = undefined;
  unit.attackGroundTarget = undefined;
  unit.guardTargetId = target.id;
  followGuardTarget(engine, unit, target, true);
  return true;
}

function stepGuardOrder(engine: SimEngine, unit: SimEntity, targetId: EntityId): void {
  const target = engine.entities.get(targetId);
  const owner = engine.players.get(unit.ownerId), ally = target && engine.players.get(target.ownerId);
  if (!target || target.hp <= 0 || target.action === 'dead' || target.garrisonedInId !== undefined ||
      !owner || !ally || !isMutualAlly(owner, ally)) {
    unit.guardTargetId = unit.targetEntityId = undefined;
    unit.waypoints.length = 0;
    unit.action = 'idle';
    return;
  }
  if (unit.targetEntityId === undefined) followGuardTarget(engine, unit, target, false);
}

// The gangplank may cross the terrain boundary, but never a building or gate.
function canTransfer(engine: SimEngine, host: SimEntity, land: Vec2i, passenger: TravelProfile, range: number): boolean {
  return distanceSq(host, land) <= range ** 2 && clearSweep(engine.nav, land, land, passenger) && clearSweep(engine.nav, land, host,
    { ...passenger, mask: passenger.mask | engine.getDefForEntity(host).footprint.passabilityMask });
}

/** Pair a land berth with a navigable berth in the same or an adjacent tile.
 * Checking both connected components prevents summoning a boat across an isthmus. */
function findBeach(engine: SimEngine, state: EngineState, ship: SimEntity, passenger: SimEntity, target: Vec2i, boarding: boolean) {
  const land = profile(engine, passenger), water = profile(engine, ship);
  const nav = engine.nav;
  const beaches: { point: Vec2i; berth: Vec2i }[] = [];
  for (let y = 0; y < nav.height; y++) {
    for (let x = 0; x < nav.width; x++) {
      if (!nav.isWalkable(x, y, land.mask, land.team)) continue;
      for (const [dx, dy] of shoreNeighbors) {
        if (!nav.isWalkable(x + dx, y + dy, water.mask, water.team)) continue;
        const point = { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
        const berth = { x: tileToMilliCenter(x + dx), y: tileToMilliCenter(y + dy) };
        beaches.push({ point, berth });
      }
    }
  }
  beaches.sort((a, b) => distanceSq(a.point, target) - distanceSq(b.point, target) ||
    distanceSq(a.berth, ship) - distanceSq(b.berth, ship) || a.point.y - b.point.y || a.point.x - b.point.x);
  const homeSea = state.march.fields.get(ship, water.mask, water.team);
  const homeLand = boarding ? state.march.fields.get(passenger, land.mask, land.team) : null;
  for (const site of beaches) {
    if ((homeSea && homeSea.distance(site.berth) < 0) || (homeLand && homeLand.distance(site.point) < 0)) continue;
    const point = standingPoint(nav, site.point, land);
    const berth = standingPoint(nav, site.berth, water);
    if (!point || !berth || !clearSweep(nav, point, berth, { ...land, mask: land.mask | water.mask })) continue;
    const walk = boarding ? planRoute(nav, passenger, point, land) : [];
    if (boarding && !walk.length) continue;
    const sail = planRoute(nav, ship, berth, water);
    if (sail.length) return { point, walk, sail };
  }
}

function routeBoarding(engine: SimEngine, state: EngineState, host: SimEntity, unit: SimEntity): void {
  // Respect a ship already under way. Everyone gathers on the passenger side
  // of its destination, and the first waiting passenger can summon an idle ship.
  const goal = host.waypoints.at(-1) ?? host;
  const site = findBeach(engine, state, host, unit, goal, true);
  if (!site) return;
  unit.waypoints = site.walk;
  unit.action = 'moving';
  if (host.action === 'idle' && !host.transportLanding && !canTransfer(engine, host, site.point, profile(engine, unit), 2200)) {
    cancelMarch(state, host);
    host.waypoints = site.sail;
    host.action = 'moving';
  }
}

function widestPassengersFirst(engine: SimEngine, ship: SimEntity): SimEntity[] {
  return ship.garrisonedIds.map(id => engine.entities.get(id)).filter((p): p is SimEntity =>
    p !== undefined && p.action !== 'dead' && p.garrisonedInId === ship.id)
    .sort((a, b) => profile(engine, b).radius - profile(engine, a).radius || a.id - b.id);
}

function sailToLanding(engine: SimEngine, state: EngineState, ship: SimEntity, target: Vec2i): void {
  for (const passenger of widestPassengersFirst(engine, ship)) {
    const site = findBeach(engine, state, ship, passenger, target, false);
    if (!site) continue;
    ship.transportLanding = site.point;
    ship.waypoints = site.sail;
    ship.action = 'moving';
    return;
  }
}

export function orderUngarrison(engine: SimEngine, state: EngineState, host: SimEntity, target?: Vec2i): void {
  if (!engine.getDefForEntity(host).tags.includes('transport')) { releaseGarrison(engine, host); return; }
  if (!host.garrisonedIds.length) return;
  cancelMarch(state, host);
  host.waypoints = [];
  host.action = 'idle';
  if (target) sailToLanding(engine, state, host, target);
  else releaseGarrison(engine, host);
}

export function stepGarrisonOrders(engine: SimEngine, state: EngineState): void {
  for (const host of engine.entities.roster.mobile) {
    if (host.guardTargetId !== undefined) stepGuardOrder(engine, host, host.guardTargetId);
    const point = host.transportLanding;
    if (!point) continue;
    if (!host.garrisonedIds.length) { host.transportLanding = undefined; continue; }
    if (host.garrisonedIds.some(id => {
      const passenger = engine.entities.get(id);
      return passenger && canTransfer(engine, host, point, profile(engine, passenger), 1500);
    })) {
      if (!host.waypoints.length && (engine.tick + host.id) % 10 !== 0) continue;
      host.waypoints = [];
      host.action = 'idle';
      releaseGarrison(engine, host);
      if (!host.garrisonedIds.length) host.transportLanding = undefined;
    } else if (!host.waypoints.length && (engine.tick + host.id) % 20 === 0) {
      sailToLanding(engine, state, host, point);
    }
  }
  for (const id of Array.from(state.garrisonOrders.keys()).sort((a, b) => a - b)) {
    const order = state.garrisonOrders.get(id)!;
    const unit = engine.entities.get(id);
    if (!unit || unit.action === 'dead' || unit.garrisonedInId !== undefined) {
      state.garrisonOrders.delete(id);
      continue;
    }
    let host = engine.entities.get(order.buildingId);
    if (host && (host.ownerId !== unit.ownerId || host.action === 'dead' || host.garrisonedInId !== undefined)) host = undefined;
    if (host && host.garrisonedIds.length >= (engine.getDefForEntity(host).garrison?.capacity ?? 0)) {
      host = hasBattlements(engine.getDefForEntity(host)) ? assignBattlements(engine, state, host, [unit]).get(id) : undefined;
      if (host) {
        order.buildingId = host.id;
        order.revision = -1;
        unit.waypoints = [];
      }
    }
    if (!host) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      continue;
    }
    const hostDef = engine.getDefForEntity(host);
    const mobile = !!hostDef.locomotion;
    const transport = hostDef.tags.includes('transport');
    if (transport ? canTransfer(engine, host, unit, profile(engine, unit), 2400) : canInteract(engine, unit, host)) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      unit.garrisonedInId = host.id;
      const wall = hasBattlements(hostDef);
      if (wall) unit.mountedOnWallId = host.id;
      if (mobile || wall) {
        unit.x = host.x;
        unit.y = host.y;
        unit.z = host.z + (wall ? 1400 : 0);
      }
      host.garrisonedIds.push(id);
      host.garrisonedIds.sort((a, b) => a - b);
      continue;
    }
    if (transport) {
      if (order.revision !== engine.nav.revision || (!unit.waypoints.length && (engine.tick + id) % 20 === 0)) {
        routeBoarding(engine, state, host, unit);
        order.revision = engine.nav.revision;
      }
      continue;
    }
    const goal = unit.waypoints.at(-1);
    if (!goal || order.revision !== engine.nav.revision ||
        (mobile && (goal.x - host.x) ** 2 + (goal.y - host.y) ** 2 >= 500 ** 2)) {
      unit.waypoints = interactionPath(engine, unit, host);
      order.revision = engine.nav.revision;
      unit.action = unit.waypoints.length ? 'moving' : 'idle';
      if (!unit.waypoints.length) state.garrisonOrders.delete(id);
    }
  }
}

function nearbyPoints(centre: Vec2i, reach: number): Vec2i[] {
  const points: Vec2i[] = [];
  const step = MILLI_TILE / 2;
  for (let y = Math.ceil((centre.y - reach) / step) * step; y <= centre.y + reach; y += step) {
    for (let x = Math.ceil((centre.x - reach) / step) * step; x <= centre.x + reach; x += step) {
      const point = { x, y };
      if (distanceSq(point, centre) <= reach ** 2) points.push(point);
    }
  }
  return points.sort((a, b) => distanceSq(a, centre) - distanceSq(b, centre) || a.y - b.y || a.x - b.x);
}

function releasePassengers(engine: SimEngine, host: SimEntity): void {
  const occupied = engine.entities.roster.mobile.filter(u => u.action !== 'dead' && u.garrisonedInId === undefined)
    .map(u => ({ x: u.x, y: u.y, radius: profile(engine, u).radius }));
  const nearby = nearbyPoints(host, 2500);
  let anchor = host.transportLanding;
  if (!anchor && host.action === 'dead') {
    // A wreck can only evacuate onto a beach within reach. Survivors can spread
    // inland from that beach so a full ship does not lose passengers to crowding.
    for (const passenger of widestPassengersFirst(engine, host)) {
      const land = profile(engine, passenger);
      anchor = nearby.find(p => canTransfer(engine, host, p, land, 2500));
      if (anchor) break;
    }
  }
  const points = anchor ? nearbyPoints(anchor, 4500) : nearby;
  const retained: EntityId[] = [];
  for (const id of host.garrisonedIds) {
    const unit = engine.entities.get(id);
    if (!unit || unit.action === 'dead' || unit.garrisonedInId !== host.id) continue;
    const land = profile(engine, unit);
    const exit = (!anchor || canTransfer(engine, host, anchor, land, 2500)) && points.find(p => clearSweep(engine.nav, p, p, land) &&
      (anchor ? clearSweep(engine.nav, anchor, p, land) : canTransfer(engine, host, p, land, 2500)) &&
      occupied.every(other => distanceSq(p, other) >= (land.radius + other.radius) ** 2));
    if (!exit) { retained.push(id); continue; }
    unit.garrisonedInId = undefined;
    unit.x = exit.x;
    unit.y = exit.y;
    unit.z = getElevationAtTile(engine.map, milliToTile(exit.x), milliToTile(exit.y)) * 750;
    occupied.push({ ...exit, radius: land.radius });
  }
  host.garrisonedIds = retained;
}

export function releaseGarrison(engine: SimEngine, host: SimEntity): void {
  if (!host.garrisonedIds.length) return;
  if (engine.getDefForEntity(host).tags.includes('transport')) { releasePassengers(engine, host); return; }
  const nearbyUnits = [...engine.entities.values()].filter(e =>
    e.garrisonedInId === undefined && e.action !== 'dead' && engine.getDefForEntity(e).locomotion);
  const hostFootprint = engine.getDefForEntity(host).footprint;
  const mobile = hostFootprint.shape === 'circle';
  const left = host.tileX ?? milliToTile(host.x);
  const top = host.tileY ?? milliToTile(host.y);
  const right = left + (hostFootprint.tilesX ?? 1);
  const bottom = top + (hostFootprint.tilesY ?? 1);
  const retained: EntityId[] = [];
  for (const id of host.garrisonedIds) {
    const unit = engine.entities.get(id);
    if (!unit || unit.action === 'dead' || unit.garrisonedInId !== host.id) continue;
    const fp = engine.getDefForEntity(unit).footprint;
    const profile = { mask: fp.passabilityMask, radius: fp.radiusMilli ?? 300, team: engine.players.get(unit.ownerId)?.team };
    // A new foundation can overlap the edge of the vehicle's disc. Start the
    // exit sweep from a clear point in the same tile, on this side of the wall.
    const hatch = mobile ? standingPoint(engine.nav, host, profile) : null;
    const unoccupied = (p: Vec2i) => nearbyUnits.every(e => (e.x - p.x) ** 2 + (e.y - p.y) ** 2 >=
      (profile.radius + (engine.getDefForEntity(e).footprint.radiusMilli ?? 300)) ** 2);
    const freeExit = (x: number, y: number) => {
      const p = standingPoint(engine.nav, { x, y }, profile);
      return p && (!mobile || (hatch && clearSweep(engine.nav, hatch, p, profile))) && unoccupied(p) ? p : null;
    };
    // Buildings keep the entry position. A vehicle unloads at its current position;
    // try a second ring when the immediate perimeter is occupied.
    let exit = mobile ? null : freeExit(unit.x, unit.y);
    if (host.action === 'dead' && unit.mountedOnWallId !== undefined && host.garrisonedIds.length > 1) {
      // Two archers drop to opposite sides of the same tile when their hulls fit.
      const r = profile.radius;
      for (const [dx, dy] of [[-r, 0], [r, 0], [0, -r], [0, r]] as const) {
        const x = host.x + dx, y = host.y + dy;
        const landing = freeExit(x, y);
        if (landing?.x === x && landing.y === y) { exit = landing; break; }
      }
    }
    for (let r = 1; !exit && r <= (mobile ? 2 : 1); r++) {
      for (let y = top - r; y < bottom + r && !exit; y++) {
        for (let x = left - r; x < right + r && !exit; x++) {
          if (x === left - r || x === right + r - 1 || y === top - r || y === bottom + r - 1)
            exit = freeExit(tileToMilliCenter(x), tileToMilliCenter(y));
        }
      }
    }
    if (!exit && host.action === 'dead') {
      exit = exitPoint(engine.nav, host, profile, unit.mountedOnWallId !== undefined ? unoccupied : undefined) ?? null;
    }
    if (!exit) { retained.push(id); continue; }
    unit.garrisonedInId = undefined;
    unit.mountedOnWallId = undefined;
    unit.x = exit.x;
    unit.y = exit.y;
    unit.z = getElevationAtTile(engine.map, milliToTile(exit.x), milliToTile(exit.y)) * 750;
    nearbyUnits.push(unit);
  }
  host.garrisonedIds = retained;
}

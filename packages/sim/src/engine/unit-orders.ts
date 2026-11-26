import type { EntityId, PlayerId } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep, exitPoint, standingPoint } from '../nav/clearance.js';
import { canInteract, interactionPath } from '../systems/relic-monk.js';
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
  state.march.orders.delete(unit.id);
  state.garrisonOrders.delete(unit.id);
  unit.attackMoveTarget = undefined;
}

export function stepGarrisonOrders(engine: SimEngine, state: EngineState): void {
  for (const id of Array.from(state.garrisonOrders.keys()).sort((a, b) => a - b)) {
    const order = state.garrisonOrders.get(id)!;
    const unit = engine.entities.get(id);
    if (!unit || unit.action === 'dead' || unit.garrisonedInId !== undefined) {
      state.garrisonOrders.delete(id);
      continue;
    }
    const host = engine.entities.get(order.buildingId);
    if (!host || host.ownerId !== unit.ownerId || host.action === 'dead' || host.garrisonedInId !== undefined ||
        host.garrisonedIds.length >= (engine.getDefForEntity(host).garrison?.capacity ?? 0)) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      continue;
    }
    const mobile = !!engine.getDefForEntity(host).locomotion;
    if (canInteract(engine, unit, host)) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      unit.garrisonedInId = host.id;
      if (mobile) {
        unit.x = host.x;
        unit.y = host.y;
        unit.z = host.z;
      }
      host.garrisonedIds.push(id);
      host.garrisonedIds.sort((a, b) => a - b);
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

export function releaseGarrison(engine: SimEngine, host: SimEntity): void {
  if (!host.garrisonedIds.length) return;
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
    const freeExit = (x: number, y: number) => {
      const p = standingPoint(engine.nav, { x, y }, profile);
      return p && (!mobile || (hatch && clearSweep(engine.nav, hatch, p, profile))) &&
        nearbyUnits.every(e => (e.x - p.x) ** 2 + (e.y - p.y) ** 2 >=
        (profile.radius + (engine.getDefForEntity(e).footprint.radiusMilli ?? 300)) ** 2) ? p : null;
    };
    // Buildings keep the entry position. A vehicle unloads at its current position;
    // try a second ring when the immediate perimeter is occupied.
    let exit = mobile ? null : freeExit(unit.x, unit.y);
    for (let r = 1; !exit && r <= (mobile ? 2 : 1); r++) {
      for (let y = top - r; y < bottom + r && !exit; y++) {
        for (let x = left - r; x < right + r && !exit; x++) {
          if (x === left - r || x === right + r - 1 || y === top - r || y === bottom + r - 1)
            exit = freeExit(tileToMilliCenter(x), tileToMilliCenter(y));
        }
      }
    }
    if (!exit && host.action === 'dead') exit = exitPoint(engine.nav, host, profile) ?? null;
    if (!exit) { retained.push(id); continue; }
    unit.garrisonedInId = undefined;
    unit.x = exit.x;
    unit.y = exit.y;
    unit.z = getElevationAtTile(engine.map, milliToTile(exit.x), milliToTile(exit.y)) * 750;
    nearbyUnits.push(unit);
  }
  host.garrisonedIds = retained;
}

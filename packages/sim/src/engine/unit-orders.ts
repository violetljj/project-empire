import type { EntityId, PlayerId } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { exitPoint, standingPoint } from '../nav/clearance.js';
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
    const unit = engine.entities.get(id)!;
    const host = engine.entities.get(order.buildingId);
    if (!host || host.action === 'dead' || host.garrisonedIds.length >= (engine.getDefForEntity(host).garrison?.capacity ?? 0)) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      continue;
    }
    if (canInteract(engine, unit, host)) {
      state.garrisonOrders.delete(id);
      unit.waypoints = [];
      unit.action = 'idle';
      unit.garrisonedInId = host.id;
      host.garrisonedIds.push(id);
      host.garrisonedIds.sort((a, b) => a - b);
    } else if (!unit.waypoints.length || order.revision !== engine.nav.revision) {
      unit.waypoints = interactionPath(engine, unit, host);
      order.revision = engine.nav.revision;
      if (!unit.waypoints.length) {
        state.garrisonOrders.delete(id);
        unit.action = 'idle';
      }
    }
  }
}

export function releaseGarrison(engine: SimEngine, host: SimEntity): void {
  if (!host.garrisonedIds.length) return;
  const nearbyUnits = [...engine.entities.values()].filter(e =>
    e.garrisonedInId === undefined && e.action !== 'dead' && engine.getDefForEntity(e).locomotion);
  const hostFootprint = engine.getDefForEntity(host).footprint;
  const left = host.tileX!;
  const top = host.tileY!;
  const right = left + (hostFootprint.tilesX ?? 1);
  const bottom = top + (hostFootprint.tilesY ?? 1);
  const retained: EntityId[] = [];
  for (const id of host.garrisonedIds) {
    const unit = engine.entities.get(id);
    if (!unit || unit.action === 'dead' || unit.garrisonedInId !== host.id) continue;
    const fp = engine.getDefForEntity(unit).footprint;
    const profile = { mask: fp.passabilityMask, radius: fp.radiusMilli ?? 300, team: engine.players.get(unit.ownerId)?.team };
    const freeExit = (x: number, y: number) => {
      const p = standingPoint(engine.nav, { x, y }, profile);
      return p && nearbyUnits.every(e => (e.x - p.x) ** 2 + (e.y - p.y) ** 2 >=
        (profile.radius + (engine.getDefForEntity(e).footprint.radiusMilli ?? 300)) ** 2) ? p : null;
    };
    // Occupants retain their entry positions. If newly obstructed, use a free
    // tile on the building perimeter without hopping across a second wall.
    let exit = freeExit(unit.x, unit.y);
    if (!exit) {
      for (let y = top - 1; y <= bottom && !exit; y++) {
        for (let x = left - 1; x <= right && !exit; x++) {
          if (x === left - 1 || x === right || y === top - 1 || y === bottom)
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

import type { EntityDef, EntityId } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { entityFootprint, type SimEntity } from '../types.js';

/** Walls and gates with a garrison expose their occupants on the rampart. */
export function hasBattlements(def: EntityDef): boolean {
  return !!def.garrison && (def.tags.includes('wall') || !!def.footprint.isGate);
}

export function isInsideGarrison(unit: SimEntity): boolean {
  return unit.garrisonedInId !== undefined && unit.mountedOnWallId === undefined;
}

function adjacentBattlements(engine: SimEngine, origin: SimEntity): SimEntity[] {
  const walls = [origin];
  const visited = new Set([origin.id]);
  const start = entityFootprint(origin, engine.getDefForEntity(origin));
  const left = origin.tileX!, top = origin.tileY!;
  const right = left + start.tilesX - 1, bottom = top + start.tilesY - 1;
  const distance = (x: number, y: number, w = 1, h = 1) =>
    Math.max(0, left - (x + w - 1), x - right) + Math.max(0, top - (y + h - 1), y - bottom);
  const visit = (x: number, y: number) => {
    if (distance(x, y) > 10) return;
    for (const next of engine.entities.roster.buildingTiles.at(x, y)) {
      if (visited.has(next.id) || next.ownerId !== origin.ownerId || !next.isComplete || next.action === 'dead' ||
          !hasBattlements(engine.getDefForEntity(next))) continue;
      walls.push(next);
      visited.add(next.id);
    }
  };
  for (let i = 0; i < walls.length; i++) {
    const wall = walls[i]!;
    const { tilesX, tilesY } = entityFootprint(wall, engine.getDefForEntity(wall));
    const x = wall.tileX!, y = wall.tileY!;
    // Touching an edge connects the wall walk. Diagonal corner contacts do not.
    for (let dx = 0; dx < tilesX; dx++) {
      visit(x + dx, y - 1);
      visit(x + dx, y + tilesY);
    }
    for (let dy = 0; dy < tilesY; dy++) {
      visit(x - 1, y + dy);
      visit(x + tilesX, y + dy);
    }
  }
  const range = (e: SimEntity) => {
    const { tilesX, tilesY } = entityFootprint(e, engine.getDefForEntity(e));
    return distance(e.tileX!, e.tileY!, tilesX, tilesY);
  };
  return walls.slice(1).sort((a, b) => range(a) - range(b) ||
    a.tileY! - b.tileY! || a.tileX! - b.tileX! || a.id - b.id);
}

/** Each approaching archer reserves a place, including across consecutive player orders. */
export function assignBattlements(
  engine: SimEngine, state: EngineState, origin: SimEntity, units: readonly SimEntity[],
): Map<EntityId, SimEntity> {
  const reserved = new Map<EntityId, number>();
  for (const order of state.garrisonOrders.values()) {
    reserved.set(order.buildingId, (reserved.get(order.buildingId) ?? 0) + 1);
  }
  let alternatives: SimEntity[] | undefined;
  const assigned = new Map<EntityId, SimEntity>();
  const allowedTags = engine.getDefForEntity(origin).garrison!.allowedTags;
  for (const unit of units) {
    const tags = engine.getDefForEntity(unit).tags;
    if (!allowedTags.some(tag => tags.includes(tag)) || unit.garrisonedIds.length ||
        tags.includes('cavalry') || tags.includes('camel') || tags.includes('mounted') || tags.includes('siege')) continue;
    const previous = state.garrisonOrders.get(unit.id)?.buildingId;
    const hasRoom = (wall: SimEntity) => {
      const garrison = engine.getDefForEntity(wall).garrison!;
      const others = (reserved.get(wall.id) ?? 0) - Number(previous === wall.id);
      return wall.garrisonedIds.length + others < garrison.capacity && garrison.allowedTags.some(tag => tags.includes(tag));
    };
    const wall = hasRoom(origin) ? origin : (alternatives ??= adjacentBattlements(engine, origin)).find(hasRoom);
    if (!wall) continue;
    if (previous !== undefined) reserved.set(previous, reserved.get(previous)! - 1);
    reserved.set(wall.id, (reserved.get(wall.id) ?? 0) + 1);
    assigned.set(unit.id, wall);
  }
  return assigned;
}

import type { EntityDef, EntityId } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import type { SimEntity } from '../types.js';

/** Only garrisonable walls expose their occupants on the rampart. */
export function hasBattlements(def: EntityDef): boolean {
  return !!def.garrison && def.tags.includes('wall');
}

export function isInsideGarrison(unit: SimEntity): boolean {
  return unit.garrisonedInId !== undefined && unit.mountedOnWallId === undefined;
}

const edges = [[0, -1], [-1, 0], [1, 0], [0, 1]] as const;

function adjacentBattlements(engine: SimEngine, origin: SimEntity): SimEntity[] {
  const walls = [origin];
  const visited = new Set([origin.id]);
  const distance = (x: number, y: number) => Math.abs(x - origin.tileX!) + Math.abs(y - origin.tileY!);
  for (let i = 0; i < walls.length; i++) {
    const wall = walls[i]!;
    for (const [dx, dy] of edges) {
      const x = wall.tileX! + dx, y = wall.tileY! + dy;
      if (distance(x, y) > 10) continue;
      for (const next of engine.entities.roster.buildingTiles.at(x, y)) {
        if (visited.has(next.id) || next.ownerId !== origin.ownerId || !next.isComplete || next.action === 'dead' ||
            !hasBattlements(engine.getDefForEntity(next))) continue;
        walls.push(next);
        visited.add(next.id);
      }
    }
  }
  return walls.slice(1).sort((a, b) => distance(a.tileX!, a.tileY!) - distance(b.tileX!, b.tileY!) ||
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

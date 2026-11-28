import { MILLI_TILE, type EntityDef, type PlayerId } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { killEntity } from '../engine/entity-lifecycle.js';
import { releaseGarrison } from '../engine/unit-orders.js';
import type { SimEntity, SimPlayerState } from '../types.js';

export function isWallDef(def: EntityDef): boolean {
  return def.kind === 'building' && def.tags.includes('wall') && !def.footprint.isGate;
}

export function isGateDef(def: EntityDef): boolean {
  return def.kind === 'building' && !!def.footprint.isGate;
}

function isWallConnectorDef(def: EntityDef): boolean {
  return isWallDef(def) || isGateDef(def) || (def.kind === 'building' && (def.tags.includes('tower') || def.tags.includes('castle')));
}

function occupiesTile(e: SimEntity, def: EntityDef, tx: number, ty: number): boolean {
  if (e.tileX === undefined || e.tileY === undefined) return false;
  const w = def.footprint.tilesX ?? 1;
  const h = def.footprint.tilesY ?? 1;
  return tx >= e.tileX && tx < e.tileX + w && ty >= e.tileY && ty < e.tileY + h;
}

function hasConnectorAt(engine: SimEngine, ownerId: PlayerId, tx: number, ty: number, excludeId: number): boolean {
  for (const e of engine.entities.roster.buildings) {
    if (e.id === excludeId || e.action === 'dead' || e.ownerId !== ownerId) continue;
    const def = engine.getDefForEntity(e);
    if (!isWallConnectorDef(def)) continue;
    if (occupiesTile(e, def, tx, ty)) return true;
  }
  return false;
}

/**
 * Recompute authoritative facingMilliDeg (0 = East-West, 90_000 = North-South)
 * for a wall/gate and every friendly wall/gate touching its perimeter.
 */
export function syncWallAndGateOrientations(
  engine: SimEngine,
  tileX: number,
  tileY: number,
  w: number,
  h: number,
  ownerId: PlayerId,
): void {
  const candidates: SimEntity[] = [];
  for (const e of engine.entities.roster.buildings) {
    if (e.action === 'dead' || e.ownerId !== ownerId || e.tileX === undefined || e.tileY === undefined) continue;
    const def = engine.getDefForEntity(e);
    if (!isWallDef(def) && !isGateDef(def)) continue;
    const ew = def.footprint.tilesX ?? 1;
    const eh = def.footprint.tilesY ?? 1;
    const overlapsNeighborhood =
      e.tileX <= tileX + w && e.tileX + ew >= tileX &&
      e.tileY <= tileY + h && e.tileY + eh >= tileY;
    if (overlapsNeighborhood) candidates.push(e);
  }
  candidates.sort((a, b) => a.id - b.id);
  for (const b of candidates) {
    const def = engine.getDefForEntity(b);
    const bw = def.footprint.tilesX ?? 1;
    const bh = def.footprint.tilesY ?? 1;
    const bx = b.tileX!;
    const by = b.tileY!;
    let ewScore = 0;
    let nsScore = 0;
    for (let dy = 0; dy < bh; dy++) {
      if (hasConnectorAt(engine, ownerId, bx - 1, by + dy, b.id)) ewScore++;
      if (hasConnectorAt(engine, ownerId, bx + bw, by + dy, b.id)) ewScore++;
    }
    for (let dx = 0; dx < bw; dx++) {
      if (hasConnectorAt(engine, ownerId, bx + dx, by - 1, b.id)) nsScore++;
      if (hasConnectorAt(engine, ownerId, bx + dx, by + bh, b.id)) nsScore++;
    }
    if (nsScore > ewScore) b.facingMilliDeg = 90_000;
    else if (ewScore > nsScore) b.facingMilliDeg = 0;
  }
}

export function canReplaceExistingBuilding(incoming: EntityDef, existing: EntityDef): boolean {
  // Gates can be built directly on top of friendly walls (AoE classic workflow).
  if (isGateDef(incoming) && isWallDef(existing)) return true;
  // Stone walls can directly upgrade friendly palisade walls in place.
  if (incoming.id === 'stone_wall' && existing.id === 'palisade_wall') return true;
  // Walls can also be built directly on top of a friendly gate when replacing/sealing it.
  if (isWallDef(incoming) && isGateDef(existing)) return true;
  return false;
}

/**
 * Find friendly wall/gate segments that can be seamlessly replaced by placing
 * `bDef` at `(tileX, tileY)`. Returns the list of replaceable entities ONLY if
 * removing them leaves a 100% valid buildable footprint (no cliffs/water/bridges/other obstacles).
 */
export function findReplaceableWallOverlap(
  engine: SimEngine,
  ownerId: PlayerId,
  bDef: EntityDef,
  tileX: number,
  tileY: number,
): SimEntity[] | null {
  if (!isGateDef(bDef) && !isWallDef(bDef)) return null;
  const w = bDef.footprint.tilesX ?? 1;
  const h = bDef.footprint.tilesY ?? 1;
  const overlapping: SimEntity[] = [];
  for (const e of engine.entities.roster.buildings) {
    if (e.action === 'dead' || e.tileX === undefined || e.tileY === undefined) continue;
    const def = engine.getDefForEntity(e);
    if (!def.footprint.blocksMovement) continue;
    const ew = def.footprint.tilesX ?? 1;
    const eh = def.footprint.tilesY ?? 1;
    if (e.tileX < tileX + w && e.tileX + ew > tileX && e.tileY < tileY + h && e.tileY + eh > tileY) {
      if (e.ownerId !== ownerId || !canReplaceExistingBuilding(bDef, def)) return null;
      overlapping.push(e);
    }
  }
  if (!overlapping.length) return null;

  // Temporarily unstamp the replaceable friendly walls/gates to run the exact authoritative canPlaceBuilding check.
  const ownerTeam = engine.players.get(ownerId)?.team;
  const unstamped: Array<{ x: number; y: number; w: number; h: number; team?: number }> = [];
  for (const e of overlapping) {
    const def = engine.getDefForEntity(e);
    const entry = {
      x: e.tileX!,
      y: e.tileY!,
      w: def.footprint.tilesX ?? 1,
      h: def.footprint.tilesY ?? 1,
      team: def.footprint.isGate ? ownerTeam : undefined,
    };
    engine.nav.stampObstacle(entry.x, entry.y, entry.w, entry.h, -1, entry.team);
    unstamped.push(entry);
  }
  const ok = engine.nav.canPlaceBuilding(tileX, tileY, w, h, bDef.footprint.placementRule);
  for (const entry of unstamped) {
    engine.nav.stampObstacle(entry.x, entry.y, entry.w, entry.h, 1, entry.team);
  }
  return ok ? overlapping.sort((a, b) => a.id - b.id) : null;
}

/**
 * Safely clear replaceable friendly walls/gates before placing a gate or upgraded wall:
 * dismount any garrisoned wall-top archers, refund remaining-HP resource share, and remove old entities.
 */
export function replaceOverlappingWalls(
  engine: SimEngine,
  state: EngineState,
  player: SimPlayerState,
  overlapping: readonly SimEntity[],
): void {
  for (const old of overlapping) {
    if (old.action === 'dead') continue;
    const def = engine.getDefForEntity(old);
    if (old.garrisonedIds.length) releaseGarrison(engine, old);
    if (def.cost && old.maxHp > 0) {
      const ratio = old.isComplete ? old.hp / old.maxHp : 1;
      for (const r of ['food', 'wood', 'gold', 'stone'] as const) {
        const amt = Math.floor(def.cost[r] * ratio);
        if (amt > 0) player.resources[r] += amt;
      }
    }
    killEntity(engine, state, old);
  }
}

export function isWallTilePoint(e: SimEntity): boolean {
  return e.tileX !== undefined && e.tileY !== undefined && Math.abs(e.x - (e.tileX + 0.5) * MILLI_TILE) <= MILLI_TILE * 2;
}

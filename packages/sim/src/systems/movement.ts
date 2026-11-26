import { MILLI_TILE, type EntityDef, type EntityId, type PlayerId } from '@empire/contracts';
import {
  SpatialHashGrid,
  atan2MilliDeg,
  clampInt,
  distMilli,
  milliToTile,
} from '@empire/math';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState } from '../types.js';

export interface MovementContext {
  entities: Map<EntityId, SimEntity>;
  players: Map<PlayerId, SimPlayerState>;
  spatial: SpatialHashGrid;
  nav: NavGrid;
  elevation: readonly number[];
  mapWidth: number;
  mapHeight: number;
  getDef: (entity: SimEntity) => EntityDef;
}

/**
 * Deterministic fixed-point movement + soft separation solver.
 * Cleanly isolated so Codex TASK-001 can plug in ORCA / FlowFields / Formations.
 */
export function stepMovementSystem(ctx: MovementContext): void {
  const maxX = ctx.mapWidth * MILLI_TILE - 250;
  const maxY = ctx.mapHeight * MILLI_TILE - 250;

  // Rebuild spatial index for deterministic separation
  ctx.spatial.clear();
  for (const e of ctx.entities.values()) {
    if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    ctx.spatial.insertOrUpdate(e.id, e.x, e.y);
  }

  const orderedIds = Array.from(ctx.entities.keys()).sort((a, b) => a - b);

  for (const id of orderedIds) {
    const e = ctx.entities.get(id);
    if (!e || e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    const def = ctx.getDef(e);
    if (!def.locomotion || def.locomotion.speedMilliPerTick <= 0) continue;

    const speed = def.locomotion.speedMilliPerTick;
    let moveDx = 0;
    let moveDy = 0;

    if (e.waypoints.length > 0) {
      const wp = e.waypoints[0]!;
      const dx = wp.x - e.x;
      const dy = wp.y - e.y;
      const dist = distMilli(0, 0, dx, dy);

      if (dist <= Math.max(speed, 160)) {
        e.x = clampInt(wp.x, 250, maxX);
        e.y = clampInt(wp.y, 250, maxY);
        e.waypoints.shift();
        if (e.waypoints.length === 0 && e.action === 'moving') {
          e.action = 'idle';
        }
      } else {
        moveDx = Math.trunc((dx * speed) / dist);
        moveDy = Math.trunc((dy * speed) / dist);
        e.facingMilliDeg = atan2MilliDeg(dy, dx);
      }
    }

    // Soft deterministic unit-to-unit separation
    const myRadius = def.footprint.radiusMilli ?? 300;
    const neighbors = ctx.spatial.queryRadius(e.x, e.y, myRadius * 3);
    let sepX = 0;
    let sepY = 0;

    for (const nId of neighbors) {
      if (nId === e.id) continue;
      const other = ctx.entities.get(nId);
      if (!other || other.action === 'dead' || other.garrisonedInId !== undefined) continue;
      const oDef = ctx.getDef(other);
      if (oDef.kind !== 'unit') continue;
      const minSep = myRadius + (oDef.footprint.radiusMilli ?? 300);
      const dx = e.x - other.x;
      const dy = e.y - other.y;
      const d = distMilli(0, 0, dx, dy);
      if (d > 0 && d < minSep) {
        const push = Math.trunc(((minSep - d) * 35) / 100);
        sepX += Math.trunc((dx * push) / d);
        sepY += Math.trunc((dy * push) / d);
      } else if (d === 0) {
        sepX += e.id < other.id ? -25 : 25;
      }
    }

    const totalDx = moveDx + clampInt(sepX, -speed, speed);
    const totalDy = moveDy + clampInt(sepY, -speed, speed);

    if (totalDx !== 0 || totalDy !== 0) {
      const nextX = clampInt(e.x + totalDx, 250, maxX);
      const nextY = clampInt(e.y + totalDy, 250, maxY);
      const nextTx = milliToTile(nextX);
      const nextTy = milliToTile(nextY);
      if (ctx.nav.isWalkable(nextTx, nextTy, def.footprint.passabilityMask)) {
        e.x = nextX;
        e.y = nextY;
      } else if (ctx.nav.isWalkable(milliToTile(nextX), milliToTile(e.y), def.footprint.passabilityMask)) {
        e.x = nextX;
      } else if (ctx.nav.isWalkable(milliToTile(e.x), milliToTile(nextY), def.footprint.passabilityMask)) {
        e.y = nextY;
      }

      const curTx = milliToTile(e.x);
      const curTy = milliToTile(e.y);
      const elev = ctx.elevation[curTy * ctx.mapWidth + curTx] ?? 1;
      e.z = elev * 750;
    }
  }
}

import * as THREE from 'three';
import {
  MILLI_TILE,
  type EntityId,
  type MapDocument,
  type RenderSnapshot,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { WorldRenderer } from './world-renderer.js';

export interface DebugOverlayOptions {
  showWaypoints: boolean;
  showRanges: boolean;
  showGrid: boolean;
  showCursor: boolean;
}

const tmpVec = new THREE.Vector3();

function drawGroundRing(
  ctx: CanvasRenderingContext2D,
  world: WorldRenderer,
  viewportRect: DOMRect,
  cx: number,
  cz: number,
  radiusTiles: number,
  strokeStyle: string,
  dashed = false,
): void {
  const segments = 36;
  ctx.save();
  ctx.strokeStyle = strokeStyle;
  ctx.lineWidth = 1.6;
  if (dashed) ctx.setLineDash([6, 4]);
  ctx.beginPath();
  for (let i = 0; i <= segments; i++) {
    const a = (i / segments) * Math.PI * 2;
    const wx = cx + Math.cos(a) * radiusTiles;
    const wz = cz + Math.sin(a) * radiusTiles;
    const wy = world.terrain.getHeightAtWorld(wx, wz) + 0.08;
    tmpVec.set(wx, wy, wz);
    const sp = world.cameraRig.projectWorldToScreen(tmpVec, viewportRect);
    const sx = sp.x - viewportRect.left;
    const sy = sp.y - viewportRect.top;
    if (i === 0) ctx.moveTo(sx, sy);
    else ctx.lineTo(sx, sy);
  }
  ctx.stroke();
  ctx.restore();
}

/**
 * Lightweight 2D screen-space diagnostic overlay for F9 Dev Drawer.
 * Zero work when all flags are false.
 */
export function renderDebugOverlay(
  ctx: CanvasRenderingContext2D,
  viewportRect: DOMRect,
  world: WorldRenderer,
  map: MapDocument,
  snapshot: RenderSnapshot,
  registry: ContentRegistry,
  selectedIds: ReadonlySet<EntityId>,
  cursorWorld: THREE.Vector3 | null,
  opts: DebugOverlayOptions,
): void {
  if (!opts.showWaypoints && !opts.showRanges && !opts.showGrid && !opts.showCursor) return;

  const dpr = ctx.canvas.width / Math.max(1, viewportRect.width);
  ctx.save();
  ctx.scale(dpr, dpr);

  // 1. Local Terrain Grid & Elevation Inspector around cursor (11x11 window)
  if (opts.showGrid && cursorWorld) {
    const baseTx = Math.floor(cursorWorld.x);
    const baseTy = Math.floor(cursorWorld.z);
    const occupied = new Set<number>();
    for (const e of snapshot.entities) {
      if (e.kind === 'unit') continue;
      const ex = Math.floor(e.x / MILLI_TILE);
      const ey = Math.floor(e.y / MILLI_TILE);
      const halfX = Math.max(1, Math.ceil((e.footprintTilesX ?? 1) / 2));
      const halfY = Math.max(1, Math.ceil((e.footprintTilesY ?? 1) / 2));
      for (let dy = -halfY; dy <= halfY; dy++) {
        for (let dx = -halfX; dx <= halfX; dx++) {
          const tx = ex + dx;
          const ty = ey + dy;
          if (tx >= 0 && ty >= 0 && tx < map.width && ty < map.height) {
            occupied.add(ty * map.width + tx);
          }
        }
      }
    }

    ctx.font = '600 9.5px Consolas, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (let ty = Math.max(0, baseTy - 5); ty <= Math.min(map.height - 1, baseTy + 5); ty++) {
      for (let tx = Math.max(0, baseTx - 5); tx <= Math.min(map.width - 1, baseTx + 5); tx++) {
        const idx = ty * map.width + tx;
        const terr = map.terrain[idx];
        const elev = map.elevation[idx] ?? 0;
        const isBlocked = terr === 'deep_water' || occupied.has(idx);
        const isShallow = terr === 'shallow_water';

        const corners: Array<[number, number]> = [
          [tx, ty],
          [tx + 1, ty],
          [tx + 1, ty + 1],
          [tx, ty + 1],
        ];
        ctx.beginPath();
        for (let i = 0; i < corners.length; i++) {
          const [cx, cz] = corners[i]!;
          tmpVec.set(cx, world.terrain.getHeightAtWorld(cx, cz) + 0.06, cz);
          const sp = world.cameraRig.projectWorldToScreen(tmpVec, viewportRect);
          if (i === 0) ctx.moveTo(sp.x - viewportRect.left, sp.y - viewportRect.top);
          else ctx.lineTo(sp.x - viewportRect.left, sp.y - viewportRect.top);
        }
        ctx.closePath();
        ctx.strokeStyle = isBlocked
          ? 'rgba(239, 68, 68, 0.72)'
          : isShallow
            ? 'rgba(56, 189, 248, 0.75)'
            : 'rgba(230, 207, 153, 0.34)';
        ctx.lineWidth = tx === baseTx && ty === baseTy ? 2 : 0.9;
        ctx.stroke();
        if (isBlocked) {
          ctx.fillStyle = 'rgba(239, 68, 68, 0.16)';
          ctx.fill();
        } else if (isShallow) {
          ctx.fillStyle = 'rgba(56, 189, 248, 0.16)';
          ctx.fill();
        }

        tmpVec.set(tx + 0.5, world.terrain.getHeightAtWorld(tx + 0.5, ty + 0.5) + 0.08, ty + 0.5);
        const centerSp = world.cameraRig.projectWorldToScreen(tmpVec, viewportRect);
        ctx.fillStyle = 'rgba(255, 250, 232, 0.72)';
        ctx.fillText(`E${elev}`, centerSp.x - viewportRect.left, centerSp.y - viewportRect.top);
      }
    }
  }

  // 2. Entity Waypoints Polylines
  if (opts.showWaypoints) {
    ctx.save();
    ctx.lineWidth = 1.6;
    ctx.setLineDash([5, 4]);
    for (const e of snapshot.entities) {
      if (!e.waypoints || e.waypoints.length === 0) continue;
      const isSel = selectedIds.has(e.id);
      const pos = world.getEntityWorldPosition(e.id);
      if (!pos) continue;
      ctx.strokeStyle = isSel ? '#38bdf8' : 'rgba(125, 211, 252, 0.45)';
      ctx.beginPath();
      const sp0 = world.cameraRig.projectWorldToScreen(
        tmpVec.set(pos.x, pos.y + 0.12, pos.z),
        viewportRect,
      );
      ctx.moveTo(sp0.x - viewportRect.left, sp0.y - viewportRect.top);
      for (const wp of e.waypoints) {
        const wx = wp.x / MILLI_TILE;
        const wz = wp.y / MILLI_TILE;
        const wy = world.terrain.getHeightAtWorld(wx, wz) + 0.12;
        const sp = world.cameraRig.projectWorldToScreen(tmpVec.set(wx, wy, wz), viewportRect);
        ctx.lineTo(sp.x - viewportRect.left, sp.y - viewportRect.top);
      }
      ctx.stroke();

      const last = e.waypoints[e.waypoints.length - 1]!;
      const lx = last.x / MILLI_TILE;
      const lz = last.y / MILLI_TILE;
      const lsp = world.cameraRig.projectWorldToScreen(
        tmpVec.set(lx, world.terrain.getHeightAtWorld(lx, lz) + 0.12, lz),
        viewportRect,
      );
      ctx.fillStyle = isSel ? '#fde047' : '#38bdf8';
      ctx.beginPath();
      ctx.arc(lsp.x - viewportRect.left, lsp.y - viewportRect.top, isSel ? 3.5 : 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  // 3. Weapon MaxRange & MinRange Rings for Selected Entities
  if (opts.showRanges) {
    for (const e of snapshot.entities) {
      if (!selectedIds.has(e.id)) continue;
      const def = registry.entities.get(e.defId);
      const weapon = def?.combat?.weapons[0];
      if (!weapon) continue;
      const pos = world.getEntityWorldPosition(e.id);
      if (!pos) continue;
      const maxR = weapon.maxRangeMilli / MILLI_TILE;
      if (maxR > 0.4) {
        drawGroundRing(ctx, world, viewportRect, pos.x, pos.z, maxR, 'rgba(250, 204, 21, 0.82)', false);
      }
      if (weapon.minRangeMilli > 0) {
        drawGroundRing(
          ctx,
          world,
          viewportRect,
          pos.x,
          pos.z,
          weapon.minRangeMilli / MILLI_TILE,
          'rgba(248, 113, 113, 0.9)',
          true,
        );
      }
    }
  }

  // 4. Cursor 3D Raycast Crosshair
  if (opts.showCursor && cursorWorld) {
    const sp = world.cameraRig.projectWorldToScreen(
      tmpVec.set(cursorWorld.x, cursorWorld.y + 0.05, cursorWorld.z),
      viewportRect,
    );
    const x = sp.x - viewportRect.left;
    const y = sp.y - viewportRect.top;
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(x - 7, y);
    ctx.lineTo(x + 7, y);
    ctx.moveTo(x, y - 7);
    ctx.lineTo(x, y + 7);
    ctx.stroke();
  }

  ctx.restore();
}

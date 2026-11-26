import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';

export interface TravelProfile {
  mask: number;
  team?: number;
  radius: number;
  excludedTiles?: ReadonlySet<number>;
}

function pointBoxSq(p: Vec2i, left: number, top: number): number {
  const dx = Math.max(left - p.x, 0, p.x - left - MILLI_TILE);
  const dy = Math.max(top - p.y, 0, p.y - top - MILLI_TILE);
  return dx * dx + dy * dy;
}

// With the centreline outside the tile, the closest pair is either an endpoint
// against a face or a tile corner against the interior of the segment.
function clearsTile(a: Vec2i, b: Vec2i, left: number, top: number, radius: number): boolean {
  const r2 = radius * radius;
  if (pointBoxSq(a, left, top) < r2 || pointBoxSq(b, left, top) < r2) return false;
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSq = dx * dx + dy * dy;
  for (let y = top; y <= top + MILLI_TILE; y += MILLI_TILE) {
    for (let x = left; x <= left + MILLI_TILE; x += MILLI_TILE) {
      const px = x - a.x;
      const py = y - a.y;
      const along = px * dx + py * dy;
      if (along <= 0 || along >= lengthSq) continue;
      const cross = px * dy - py * dx;
      if (cross * cross < r2 * lengthSq) return false;
    }
  }
  return true;
}

export function clearSweep(nav: NavGrid, a: Vec2i, b: Vec2i, profile: TravelProfile): boolean {
  const { mask, team, radius, excludedTiles } = profile;
  if (!nav.canTravel(a, b, mask, team, excludedTiles)) return false;
  // Small slabs keep both the obstacle scan and the squared products bounded.
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / (2 * MILLI_TILE)));
  let prev = a;
  for (let k = 1; k <= n; k++) {
    const end = k === n ? b : { x: a.x + Math.trunc(dx * k / n), y: a.y + Math.trunc(dy * k / n) };
    const x0 = milliToTile(Math.min(prev.x, end.x) - radius);
    const x1 = milliToTile(Math.max(prev.x, end.x) + radius);
    const y0 = milliToTile(Math.min(prev.y, end.y) - radius);
    const y1 = milliToTile(Math.max(prev.y, end.y) + radius);
    for (let ty = y0; ty <= y1; ty++) {
      for (let tx = x0; tx <= x1; tx++) {
        if (!nav.isWalkable(tx, ty, mask, team, excludedTiles) &&
            !clearsTile(prev, end, tx * MILLI_TILE, ty * MILLI_TILE, radius)) return false;
      }
    }
    prev = end;
  }
  return true;
}

/** A wide cart may need to hug the open half of a portal tile. */
export function standingPoint(nav: NavGrid, p: Vec2i, profile: TravelProfile): Vec2i | null {
  if (clearSweep(nav, p, p, profile)) return p;
  const cx = tileToMilliCenter(milliToTile(p.x));
  const cy = tileToMilliCenter(milliToTile(p.y));
  const inset = Math.min(499, Math.max(0, profile.radius - MILLI_TILE / 2 + 1));
  const offsets = inset ? [0, -inset, inset, -400, 400] : [0];
  for (const dy of offsets) {
    for (const dx of offsets) {
      const point = { x: cx + dx, y: cy + dy };
      if (clearSweep(nav, point, point, profile)) return point;
    }
  }
  return null;
}


/** A new building can cover an existing unit. Find the nearest standing tile for evacuation. */
export function exitPoint(nav: NavGrid, from: Vec2i, profile: TravelProfile): Vec2i | undefined {
  const tx = milliToTile(from.x);
  const ty = milliToTile(from.y);
  let best: Vec2i | undefined;
  let bestSq = Number.MAX_SAFE_INTEGER;
  const limit = Math.max(nav.width, nav.height);
  for (let r = 0; r < limit && ((r - 1) * MILLI_TILE) ** 2 < bestSq; r++) {
    for (let y = Math.max(0, ty - r); y <= Math.min(nav.height - 1, ty + r); y++) {
      for (let x = Math.max(0, tx - r); x <= Math.min(nav.width - 1, tx + r); x++) {
        if (Math.max(Math.abs(x - tx), Math.abs(y - ty)) !== r) continue;
        const candidate = standingPoint(nav, { x: tileToMilliCenter(x), y: tileToMilliCenter(y) }, profile);
        if (!candidate) continue;
        const sq = (candidate.x - from.x) ** 2 + (candidate.y - from.y) ** 2;
        if (sq < bestSq) { bestSq = sq; best = candidate; }
      }
    }
  }
  return best;
}

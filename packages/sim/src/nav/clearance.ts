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
      const lhs = cross * cross, rhs = r2 * lengthSq;
      if (lhs < rhs) return false;
      // Only long, almost exactly tangent rays can exhaust 53-bit integer
      // precision. An equality after rounding then needs the exact tie break.
      if (lhs === rhs && !Number.isSafeInteger(rhs) &&
          BigInt(cross) ** 2n < BigInt(r2) * BigInt(lengthSq)) return false;
    }
  }
  return true;
}

export function clearSweep(nav: NavGrid, a: Vec2i, b: Vec2i, profile: TravelProfile): boolean {
  const { mask, team, radius, excludedTiles } = profile;
  const x0 = milliToTile(Math.min(a.x, b.x) - radius), x1 = milliToTile(Math.max(a.x, b.x) + radius);
  const y0 = milliToTile(Math.min(a.y, b.y) - radius), y1 = milliToTile(Math.max(a.y, b.y) + radius);
  // An ordinary movement step fits in at most four tiles. If those are open,
  // so is the centreline, including both incident tiles at a diagonal corner.
  if (x1 - x0 <= 1 && y1 - y0 <= 1) {
    let blocked = nav.blockedQuad(x0, y0, x1, y1, mask, team, excludedTiles);
    if (!blocked) return true;
    while (blocked) {
      const bit = 31 - Math.clz32(blocked);
      const tx = x0 + ((bit >> 2) & 1), ty = y0 + (bit >> 3);
      if (!clearsTile(a, b, tx * MILLI_TILE, ty * MILLI_TILE, radius)) return false;
      blocked ^= 1 << bit;
    }
    // A positive-radius capsule entirely in one centre tile already checked
    // its endpoints against every blocked tile. Only tile crossings need DDA.
    return (radius > 0 && milliToTile(a.x) === milliToTile(b.x) && milliToTile(a.y) === milliToTile(b.y)) ||
      nav.canTravel(a, b, mask, team, excludedTiles);
  }
  if (!excludedTiles) {
    if (nav.inBounds(x0, y0) && nav.inBounds(x1, y1)) {
      let clear = true;
      for (let cy = y0 >> 4; clear && cy <= (y1 >> 4); cy++) {
        for (let cx = x0 >> 4; cx <= (x1 >> 4); cx++) {
          if (!nav.openChunk(cx, cy, mask)) { clear = false; break; }
        }
      }
      if (clear) return true;
    }
  }
  if (!nav.canTravel(a, b, mask, team, excludedTiles)) return false;
  // Slabs bound the broad phase. Against each obstacle test the original ray:
  // rounding a slab endpoint into milli-tiles must never change its clearance.
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / (2 * MILLI_TILE)));
  const pad = n === 1 ? radius : radius + 1;
  let prev = a;
  for (let k = 1; k <= n; k++) {
    const end = k === n ? b : { x: a.x + Math.trunc(dx * k / n), y: a.y + Math.trunc(dy * k / n) };
    const x0 = milliToTile(Math.min(prev.x, end.x) - pad);
    const x1 = milliToTile(Math.max(prev.x, end.x) + pad);
    const y0 = milliToTile(Math.min(prev.y, end.y) - pad);
    const y1 = milliToTile(Math.max(prev.y, end.y) + pad);
    for (let ty = y0; ty <= y1; ty++) {
      for (let tx = x0; tx <= x1; tx++) {
        if (!nav.isWalkable(tx, ty, mask, team, excludedTiles) &&
            !clearsTile(a, b, tx * MILLI_TILE, ty * MILLI_TILE, radius)) return false;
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

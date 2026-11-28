import { MILLI_TILE, PassabilityDomain, type EntityDef, type Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';

export interface TravelProfile {
  mask: number;
  team?: number;
  radius: number;
  excludedTiles?: ReadonlySet<number>;
}

/** A proposed shortcut must not erase the pathfinder's choice of a dry crossing. */
export function clearShortcut(nav: NavGrid, from: Vec2i, to: Vec2i, profile: TravelProfile): boolean {
  const mask = nav.shortcutMask(profile.mask);
  return clearSweep(nav, from, to, mask === profile.mask ? profile : { ...profile, mask });
}

/** Keep terrain clearance <= 480 so wide hulls dock and pass 1-tile straits;
 * water-only vessels use an expanded hull-to-hull separation disc on open water. */
export function hullSeparationRadius(def: EntityDef): number {
  const base = def.footprint.radiusMilli ?? 300;
  const waterOnly = (def.footprint.passabilityMask & PassabilityDomain.WATER) !== 0 &&
    (def.footprint.passabilityMask & PassabilityDomain.LAND) === 0;
  return waterOnly ? Math.trunc(base * 165 / 100) : base;
}

// A tile (or degenerate railing segment) and a finite segment are convex. If their bounding
// boxes overlap, the segment normal is the only remaining separating axis. Outside the box,
// a closest pair is an endpoint and a face, or the supporting corner and segment.
function clearsBox(ax: number, ay: number, dx: number, dy: number, lengthSq: number,
                   left: number, top: number, right: number, bottom: number, r2: number): boolean {
  const lx = left - ax, ly = top - ay, hx = right - ax, hy = bottom - ay;
  const gapX = Math.max(lx - Math.max(dx, 0), Math.min(dx, 0) - hx, 0);
  const gapY = Math.max(ly - Math.max(dy, 0), Math.min(dy, 0) - hy, 0);
  if (gapX * gapX + gapY * gapY >= r2) return true;
  if (dx === 0 || dy === 0) return false; // A point or axial segment is its bounding box.

  const ex = Math.max(lx, -hx, 0), ey = Math.max(ly, -hy, 0);
  if (ex * ex + ey * ey < r2) return false;
  const fx = Math.max(lx - dx, dx - hx, 0), fy = Math.max(ly - dy, dy - hy, 0);
  if (fx * fx + fy * fy < r2) return false;

  let px = dy > 0 ? lx : hx, py = dx > 0 ? hy : ly;
  let cross = px * dy - py * dx;
  if (cross <= 0) {
    px = dy > 0 ? hx : lx;
    py = dx > 0 ? ly : hy;
    cross = px * dy - py * dx;
    if (cross >= 0) return gapX !== 0 || gapY !== 0;
  }
  const along = px * dx + py * dy;
  if (along <= 0 || along >= lengthSq) return true;
  const lhs = cross * cross, rhs = r2 * lengthSq;
  // Resolve only rounded integer ties on long, almost tangent rays exactly.
  return lhs > rhs || lhs === rhs && (Number.isSafeInteger(rhs) ||
    BigInt(cross) ** 2n >= BigInt(r2) * BigInt(lengthSq));
}

function clearsTile(ax: number, ay: number, dx: number, dy: number, lengthSq: number,
                    left: number, top: number, r2: number): boolean {
  return clearsBox(ax, ay, dx, dy, lengthSq, left, top, left + MILLI_TILE, top + MILLI_TILE, r2);
}

function clearsBridgeRailings(nav: NavGrid, a: Vec2i, b: Vec2i, radius: number, mask: number, team?: number, excludedTiles?: ReadonlySet<number>): boolean {
  if (!nav.canTravel(a, b, mask, team, excludedTiles)) return false;
  // Sweep against exact axis-aligned railing segments so units never clip bridge railing corners
  // on approach or slide over lateral railings into adjacent water/shore.
  const railRadius = Math.min(radius, 480);
  const r2 = railRadius * railRadius;
  const dx = b.x - a.x, dy = b.y - a.y, lengthSq = dx * dx + dy * dy;
  for (const seg of nav.railingSegments) {
    if (!clearsBox(a.x, a.y, dx, dy, lengthSq, seg.left, seg.top, seg.right, seg.bottom, r2)) {
      return false;
    }
  }
  return true;
}

export function clearSweep(nav: NavGrid, a: Vec2i, b: Vec2i, profile: TravelProfile): boolean {
  const { mask, team, radius, excludedTiles } = profile;
  if (radius === 0) return nav.canTravel(a, b, mask, team, excludedTiles);
  if (nav.hasBridgeRailings && (mask & PassabilityDomain.AIR) === 0 &&
      nav.segmentTouchesBridgeRailing(a, b) && !clearsBridgeRailings(nav, a, b, radius, mask, team, excludedTiles)) {
    return false;
  }
  const x0 = milliToTile(Math.min(a.x, b.x) - radius), x1 = milliToTile(Math.max(a.x, b.x) + radius);
  const y0 = milliToTile(Math.min(a.y, b.y) - radius), y1 = milliToTile(Math.max(a.y, b.y) + radius);
  if (x1 - x0 <= 1 && y1 - y0 <= 1) {
    let blocked = nav.blockedQuad(x0, y0, x1, y1, mask, team, excludedTiles);
    if (!blocked) return true;
    const dx = b.x - a.x, dy = b.y - a.y, lengthSq = dx * dx + dy * dy, r2 = radius * radius;
    while (blocked) {
      const bit = 31 - Math.clz32(blocked);
      const tx = x0 + ((bit >> 2) & 1), ty = y0 + (bit >> 3);
      if (!clearsTile(a.x, a.y, dx, dy, lengthSq, tx * MILLI_TILE, ty * MILLI_TILE, r2)) return false;
      blocked ^= 1 << bit;
    }
    return true;
  }
  return longSweep(nav, a, b, profile, x0, x1, y0, y1);
}

function longSweep(nav: NavGrid, a: Vec2i, b: Vec2i, profile: TravelProfile,
                   x0: number, x1: number, y0: number, y1: number): boolean {
  const { mask, team, radius, excludedTiles } = profile;
  // The map boundary is convex. Checking its four faces once also handles an
  // exactly tangent upper bound, whose tile index is one past the map.
  if (Math.min(a.x, b.x) < radius || Math.max(a.x, b.x) > nav.width * MILLI_TILE - radius ||
      Math.min(a.y, b.y) < radius || Math.max(a.y, b.y) > nav.height * MILLI_TILE - radius) return false;
  x1 = Math.min(x1, nav.width - 1);
  y1 = Math.min(y1, nav.height - 1);
  if (!excludedTiles) {
    let open = true;
    for (let cy = y0 >> 4; open && cy <= (y1 >> 4); cy++) {
      for (let cx = x0 >> 4; cx <= (x1 >> 4); cx++) {
        if (!nav.openChunk(cx, cy, mask)) { open = false; break; }
      }
    }
    if (open) return true;
  }
  const dx = b.x - a.x, dy = b.y - a.y, lengthSq = dx * dx + dy * dy, r2 = radius * radius;
  // A row can only meet the capsule while the centre is within one radius
  // of that row. Pad the interpolated X by one milli; clearsTile is exact.
  const topX = dy < 0 ? b.x : a.x, topY = Math.min(a.y, b.y);
  const rise = Math.abs(dy), run = dy < 0 ? -dx : dx;
  for (let y = y0; y <= y1; y++) {
    const top = y * MILLI_TILE;
    let first = x0, last = x1;
    if (rise && run && x1 - x0 > 3) {
      const enter = Math.max(0, top - radius - topY);
      const exit = Math.min(rise, top + MILLI_TILE + radius - topY);
      const left = topX + Math.trunc(run * (run > 0 ? enter : exit) / rise);
      const right = topX + Math.trunc(run * (run > 0 ? exit : enter) / rise);
      first = Math.max(x0, milliToTile(left - radius - 1));
      last = Math.min(x1, milliToTile(right + radius + 1));
    }
    const firstWord = first >>> 5, lastWord = last >>> 5;
    for (let word = firstWord; word <= lastWord; word++) {
      const lo = word === firstWord ? first & 31 : 0;
      const hi = word === lastWord ? last & 31 : 31;
      const requested = (-1 << lo) & (0xffffffff >>> (31 - hi));
      let bits = nav.blockedRow(word, y, requested, mask, team, excludedTiles);
      while (bits) {
        const bit = bits & -bits;
        const tx = word * 32 + 31 - Math.clz32(bit);
        if (!clearsTile(a.x, a.y, dx, dy, lengthSq, tx * MILLI_TILE, top, r2)) return false;
        bits ^= bit;
      }
    }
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
export function exitPoint(
  nav: NavGrid, from: Vec2i, profile: TravelProfile, accept?: (point: Vec2i) => boolean,
): Vec2i | undefined {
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
        if (sq < bestSq && (!accept || accept(candidate))) { bestSq = sq; best = candidate; }
      }
    }
  }
  return best;
}

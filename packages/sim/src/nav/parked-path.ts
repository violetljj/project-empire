import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { isqrt, milliToTile, type SpatialHashGrid } from '@empire/math';
import { clearSweep, type TravelProfile } from './clearance.js';
import type { NavGrid } from './nav-grid.js';
import type { OrcaAgent } from './orca.js';

interface Disc extends Vec2i {
  id: number;
  radius: number;
  radiusSq: number;
  visit: number;
}

function passesDisc(a: Vec2i, b: Vec2i, disc: Disc): boolean {
  const px = disc.x - a.x;
  const py = disc.y - a.y;
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const along = px * dx + py * dy;
  // An already overlapping unit may move monotonically away from its neighbour.
  if (along <= 0) return dx !== 0 || dy !== 0 || px * px + py * py >= disc.radiusSq;
  const lengthSq = dx * dx + dy * dy;
  if (along >= lengthSq) return (disc.x - b.x) ** 2 + (disc.y - b.y) ** 2 >= disc.radiusSq;
  const cross = px * dy - py * dx;
  const threshold = disc.radiusSq * lengthSq;
  if (Number.isSafeInteger(threshold)) return cross * cross >= threshold;
  return BigInt(cross) ** 2n >= BigInt(disc.radiusSq) * BigInt(lengthSq);
}

const neighbors = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]] as const;

/** Local detour around parked bodies; the dynamic agents still use normal ORCA. */
export function aroundParked(
  nav: NavGrid, start: OrcaAgent, goal: Vec2i, profile: TravelProfile,
  spatial: SpatialHashGrid, agents: ReadonlyMap<number, OrcaAgent>,
): Vec2i[] {
  const padding = 12 * MILLI_TILE;
  const left = Math.max(0, Math.min(start.x, goal.x) - padding);
  const right = Math.min(nav.width * MILLI_TILE - 1, Math.max(start.x, goal.x) + padding);
  const top = Math.max(0, Math.min(start.y, goal.y) - padding);
  const bottom = Math.min(nav.height * MILLI_TILE - 1, Math.max(start.y, goal.y) + padding);
  let largest = 0;
  for (const a of agents.values()) {
    if (!a.moving && a.layer === start.layer) largest = Math.max(largest, a.radius);
  }
  if (!largest) return [];
  const query = Math.ceil(Math.max(right - left, bottom - top) / 2) + largest + start.radius + 128;
  const cells = new Map<number, Disc[]>();
  const parked: Disc[] = [];
  const ids = spatial.queryRadius(Math.floor((left + right) / 2), Math.floor((top + bottom) / 2), query);
  for (const id of ids) {
    const a = agents.get(id);
    if (!a || a.id === start.id || a.moving || a.layer !== start.layer) continue;
    const minimum = start.radius + a.radius;
    const startDist = isqrt((start.x - a.x) ** 2 + (start.y - a.y) ** 2);
    const endDist = isqrt((goal.x - a.x) ** 2 + (goal.y - a.y) ** 2);
    if (endDist < minimum) return [];
    // Leave room for steering en route, tapering the margin at exact docking slots.
    const radius = Math.max(minimum, Math.min(minimum + 16, startDist, endDist));
    const disc = { id, x: a.x, y: a.y, radius, radiusSq: radius * radius, visit: 0 };
    parked.push(disc);
    const x0 = Math.max(0, milliToTile(a.x - radius));
    const x1 = Math.min(nav.width - 1, milliToTile(a.x + radius));
    const y0 = Math.max(0, milliToTile(a.y - radius));
    const y1 = Math.min(nav.height - 1, milliToTile(a.y + radius));
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const key = y * nav.width + x;
        const bucket = cells.get(key);
        if (bucket) bucket.push(disc);
        else cells.set(key, [disc]);
      }
    }
  }
  let visit = 0;
  function clearPeople(a: Vec2i, b: Vec2i): boolean {
    visit++;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / MILLI_TILE));
    let tx = milliToTile(a.x);
    let ty = milliToTile(a.y);
    for (let i = 1; i <= steps; i++) {
      const nx = milliToTile(a.x + Math.trunc(dx * i / steps));
      const ny = milliToTile(a.y + Math.trunc(dy * i / steps));
      for (let y = Math.min(ty, ny); y <= Math.max(ty, ny); y++) {
        for (let x = Math.min(tx, nx); x <= Math.max(tx, nx); x++) {
          const bucket = cells.get(y * nav.width + x);
          if (!bucket) continue;
          for (const disc of bucket) {
            if (disc.visit === visit) continue;
            disc.visit = visit;
            if (!passesDisc(a, b, disc)) return false;
          }
        }
      }
      tx = nx;
      ty = ny;
    }
    return true;
  }
  // An empty result lets the caller run its moving-crowd recovery instead.
  if (clearPeople(start, goal) || !clearSweep(nav, goal, goal, profile)) return [];
  function canPass(a: Vec2i, b: Vec2i): boolean {
    return clearPeople(a, b) && clearSweep(nav, a, b, profile);
  }

  // In a rotated rank the tight passages run along the perpendicular bisectors
  // of adjacent occupied slots. Try the actual mid-clearance line before
  // discretizing the search. Unequal footprints shift the portal accordingly.
  const portals: Vec2i[] = [];
  for (const a of parked) {
    const reach = a.radius + 350;
    visit++;
    for (let y = milliToTile(a.y - reach); y <= milliToTile(a.y + reach); y++) {
      for (let x = milliToTile(a.x - reach); x <= milliToTile(a.x + reach); x++) {
        const bucket = cells.get(y * nav.width + x);
        if (!bucket) continue;
        for (const b of bucket) {
          if (b.id <= a.id || b.visit === visit) continue;
          b.visit = visit;
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const separation = isqrt(dx * dx + dy * dy);
          const gap = separation - a.radius - b.radius;
          if (gap < 0 || gap > 350) continue;
          const offset = a.radius + Math.trunc(gap / 2);
          portals.push({ x: a.x + Math.trunc(dx * offset / separation), y: a.y + Math.trunc(dy * offset / separation) });
        }
      }
    }
  }
  function nearestPortals(origin: Vec2i): Vec2i[] {
    const distance = (p: Vec2i) => (p.x - origin.x) ** 2 + (p.y - origin.y) ** 2;
    portals.sort((a, b) => distance(a) - distance(b) || a.y - b.y || a.x - b.x);
    const out: Vec2i[] = [];
    for (const p of portals) {
      if (canPass(origin, p)) out.push(p);
      if (out.length === 8) break;
    }
    return out;
  }
  const entrances = nearestPortals(start);
  if (entrances.length) {
    const exits = nearestPortals(goal);
    for (const entry of entrances) {
      if (canPass(entry, goal)) return [entry, goal];
      for (const exit of exits) {
        if (canPass(entry, exit)) return [entry, exit, goal];
      }
    }
  }

  // Coarse lanes suffice for open flanks. Inside a rotated formation, two
  // radius-300 blockers 1320 apart leave just 88 milli-tiles after margins.
  const coarse = search(160);
  return coarse.length ? coarse : search(40);

  function search(step: number): Vec2i[] {
    // Search backwards from the exact slot. A vacant slot sealed by occupied
    // ranks then exhausts its small interior instead of exploring the entire map.
    const x0 = goal.x - step * Math.floor((goal.x - left) / step);
    const y0 = goal.y - step * Math.floor((goal.y - top) / step);
    const width = 1 + Math.floor((right - x0) / step);
    const height = 1 + Math.floor((bottom - y0) / step);
    if (width <= 0 || height <= 0) return [];
    const targetX = Math.round((start.x - x0) / step);
    const targetY = Math.round((start.y - y0) / step);
    const home = ((goal.y - y0) / step) * width + (goal.x - x0) / step;
    // A long diagonal order needs only the visited subset of the fine lattice.
    const dense = width * height <= 1_000_000 ? new Int32Array(width * height) : undefined;
    const sparse = dense ? undefined : new Map<number, number>();
    function parent(node: number): number {
      return dense ? dense[node]! - 1 : sparse!.get(node) ?? -1;
    }
    function link(node: number, next: number): void {
      if (dense) dense[node] = next + 1;
      else sparse!.set(node, next);
    }
    link(home, home);
    const buckets: number[][] = [[home]];
    let entries = 1;
    let priority = 0;
    // This planner runs inside a tick against a transient occupancy snapshot.
    // A sealed source cannot justify flooding a full 256x256 map at 40-milli resolution.
    const budget = step === 160 ? 8192 : 16384;
    function point(id: number): Vec2i {
      return { x: x0 + (id % width) * step, y: y0 + Math.floor(id / width) * step };
    }
    // All eight lattice edges are at most one step from their origin on each axis.
    // Cache only unconditional clearance. A tile with a nearby obstacle or disc
    // still gets the original directed segment test, including overlap escape rules.
    const clearance = new Uint8Array(nav.width * nav.height);
    function openEdges(p: Vec2i): number {
      const tx = milliToTile(p.x), ty = milliToTile(p.y);
      const key = ty * nav.width + tx;
      if (clearance[key]) return clearance[key]!;
      let flags = 1; // evaluated
      let empty = true;
      for (let y = Math.max(0, ty - 1); empty && y <= Math.min(nav.height - 1, ty + 1); y++) {
        for (let x = Math.max(0, tx - 1); x <= Math.min(nav.width - 1, tx + 1); x++) {
          if (cells.has(y * nav.width + x)) { empty = false; break; }
        }
      }
      if (empty) flags |= 2;
      const pad = Math.ceil((step + profile.radius) / MILLI_TILE);
      let walkable = true;
      for (let y = ty - pad; walkable && y <= ty + pad; y++) {
        for (let x = tx - pad; x <= tx + pad; x++) {
          if (!nav.isWalkable(x, y, profile.mask, profile.team, profile.excludedTiles)) { walkable = false; break; }
        }
      }
      if (walkable) flags |= 4;
      clearance[key] = flags;
      return flags;
    }
    const candidate = { x: 0, y: 0 };
    for (let expanded = 0; entries > 0 && expanded < budget; expanded++) {
      while (!buckets[priority]?.length) priority++;
      const id = buckets[priority]!.pop()!;
      entries--;
      const x = id % width;
      const y = Math.floor(id / width);
      const p = { x: x0 + x * step, y: y0 + y * step };
      if (Math.abs(x - targetX) <= 2 && Math.abs(y - targetY) <= 2 && canPass(start, p)) {
        const path: Vec2i[] = [];
        let anchor: Vec2i = start;
        let prev = p;
        for (let node = id; node !== home; node = parent(node)) {
          const q = point(parent(node));
          if (!canPass(anchor, q)) { path.push(prev); anchor = prev; }
          prev = q;
        }
        path.push(goal);
        // The search can skirt individual scallops of a long occupied rank. A
        // farther corner can be visible even when an intermediate scallop is not.
        const corners: Vec2i[] = [];
        anchor = start;
        for (let first = 0; first < path.length;) {
          let last = path.length - 1;
          while (last > first && !canPass(anchor, path[last]!)) last--;
          anchor = path[last]!;
          corners.push(anchor);
          first = last + 1;
        }
        return corners;
      }
      const clear = openEdges(p);
      for (let n = 0; n < neighbors.length; n++) {
        const dx = neighbors[n]![0], dy = neighbors[n]![1];
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
        const child = ny * width + nx;
        if (dense ? dense[child] !== 0 : sparse!.has(child)) continue;
        candidate.x = p.x + dx * step;
        candidate.y = p.y + dy * step;
        if (!(clear & 2) && !clearPeople(candidate, p)) continue;
        if (!(clear & 4) && !clearSweep(nav, candidate, p, profile)) continue;
        link(child, id);
        const rank = Math.abs(nx - targetX) + Math.abs(ny - targetY);
        (buckets[rank] ??= []).push(child);
        priority = Math.min(priority, rank);
        entries++;
      }
    }
    return [];
  }
}

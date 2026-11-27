import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { isqrt, milliToTile, type SpatialHashGrid } from '@empire/math';
import { clearSweep, type TravelProfile } from './clearance.js';
import type { NavGrid } from './nav-grid.js';
import type { OrcaAgent } from './orca.js';
import { PARKED_COARSE_BUDGET, PARKED_FINE_BUDGET, ParkedWorkspace } from './parked-workspace.js';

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
const workspaces = new WeakMap<NavGrid, ParkedWorkspace>();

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
    // These are the only lattice nodes that can terminate a search. A unit
    // boxed into an obstacle may have no legal first segment to any of them.
    let canEnter = false;
    for (let y = Math.max(0, targetY - 2); !canEnter && y <= Math.min(height - 1, targetY + 2); y++) {
      for (let x = Math.max(0, targetX - 2); x <= Math.min(width - 1, targetX + 2); x++) {
        if (canPass(start, { x: x0 + x * step, y: y0 + y * step })) { canEnter = true; break; }
      }
    }
    if (!canEnter) return [];
    const shift = 32 - Math.clz32(width - 1), stride = 2 ** shift, xMask = stride - 1;
    const home = ((goal.y - y0) / step) * stride + (goal.x - x0) / step;
    const offsets = [1, -1, stride, -stride, stride + 1, 1 - stride, stride - 1, -1 - stride];
    let workspace = workspaces.get(nav);
    if (!workspace) { workspace = new ParkedWorkspace(); workspaces.set(nav, workspace); }
    const { parents: dense, heads } = workspace.begin(stride * height, width, height, targetX, targetY);
    const sparse = dense ? undefined : new Map<number, number>();
    function parent(node: number): number {
      return node - offsets[(dense ? dense[node]! : sparse!.get(node)!) - 1]!;
    }
    if (dense) dense[home] = 9;
    else sparse!.set(home, 9);
    workspace.push(home, 0);
    let entries = 1;
    let priority = 0;
    // This planner runs inside a tick against a transient occupancy snapshot.
    // A sealed source cannot justify flooding a full 256x256 map at 40-milli resolution.
    const budget = step === 160 ? PARKED_COARSE_BUDGET : PARKED_FINE_BUDGET;
    function point(id: number): Vec2i {
      return { x: x0 + (id & xMask) * step, y: y0 + (id >>> shift) * step };
    }
    // All eight lattice edges are at most one step from their origin on each axis.
    // Cache only unconditional clearance. A tile with a nearby obstacle or disc
    // still gets the original directed segment test, including overlap escape rules.
    const clearance = new Uint8Array(nav.width * nav.height);
    const nearTiles: Array<Disc[] | undefined> = [];
    function openEdges(tx: number, ty: number, key: number): number {
      if (clearance[key]) return clearance[key]!;
      let flags = 1; // evaluated
      // A short edge stays in this 3x3 tile neighborhood. Collect the disc
      // list once per tile; the exact sweep below stays directed child -> parent.
      const nearby: Disc[] = [];
      const minX = tx * MILLI_TILE - step, maxX = (tx + 1) * MILLI_TILE - 1 + step;
      const minY = ty * MILLI_TILE - step, maxY = (ty + 1) * MILLI_TILE - 1 + step;
      visit++;
      for (let y = Math.max(0, ty - 1); y <= Math.min(nav.height - 1, ty + 1); y++) {
        for (let x = Math.max(0, tx - 1); x <= Math.min(nav.width - 1, tx + 1); x++) {
          const bucket = cells.get(y * nav.width + x);
          if (!bucket) continue;
          for (const disc of bucket) {
            if (disc.visit === visit) continue;
            disc.visit = visit;
            const dx = Math.max(minX - disc.x, 0, disc.x - maxX);
            const dy = Math.max(minY - disc.y, 0, disc.y - maxY);
            if (dx * dx + dy * dy < disc.radiusSq) nearby.push(disc);
          }
        }
      }
      if (nearby.length) nearTiles[key] = nearby;
      else flags |= 2;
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
    const p = { x: 0, y: 0 };
    const risks: Disc[] = [];
    for (let expanded = 0; entries > 0 && expanded < budget; expanded++) {
      while (!heads[priority]) priority++;
      const slot = heads[priority]!;
      const id = workspace.nodes[slot]!;
      heads[priority] = workspace.next[slot]!;
      entries--;
      const x = id & xMask, y = id >>> shift;
      p.x = x0 + x * step;
      p.y = y0 + y * step;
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
      const tx = milliToTile(p.x), ty = milliToTile(p.y), tile = ty * nav.width + tx;
      const clear = openEdges(tx, ty, tile);
      let riskCount = 0;
      if (!(clear & 2)) for (const disc of nearTiles[tile]!) {
        // Distance to the bounding square of all eight edges rejects only
        // discs that every segment clears (tangency is allowed).
        const dx = Math.max(0, Math.abs(disc.x - p.x) - step);
        const dy = Math.max(0, Math.abs(disc.y - p.y) - step);
        if (dx * dx + dy * dy < disc.radiusSq) risks[riskCount++] = disc;
      }
      const edge = x === 0 || x === width - 1 || y === 0 || y === height - 1;
      neighbor: for (let n = 0; n < neighbors.length; n++) {
        const dx = neighbors[n]![0], dy = neighbors[n]![1];
        const nx = x + dx;
        const ny = y + dy;
        if (edge && (nx < 0 || ny < 0 || nx >= width || ny >= height)) continue;
        const child = id + offsets[n]!;
        if (dense ? dense[child] !== 0 : sparse!.has(child)) continue;
        if (riskCount || !(clear & 4)) {
          candidate.x = p.x + dx * step;
          candidate.y = p.y + dy * step;
          for (let i = 0; i < riskCount; i++) {
            if (!passesDisc(candidate, p, risks[i]!)) continue neighbor;
          }
          if (!(clear & 4) && !clearSweep(nav, candidate, p, profile)) continue;
        }
        if (dense) dense[child] = n + 1;
        else sparse!.set(child, n + 1);
        const rank = Math.abs(nx - targetX) + Math.abs(ny - targetY);
        workspace.push(child, rank);
        priority = Math.min(priority, rank);
        entries++;
      }
    }
    return [];
  }
}

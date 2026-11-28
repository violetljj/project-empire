import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { clearShortcut, clearSweep, standingPoint, type TravelProfile } from './clearance.js';
import { CHUNK_SIZE } from './hpa-pathfinder.js';
import type { NavGrid } from './nav-grid.js';

const HALF_TILE = MILLI_TILE / 2;
const MOVES = [
  [1, 0, 10], [-1, 0, 10], [0, 1, 10], [0, -1, 10],
  [1, 1, 14], [1, -1, 14], [-1, 1, 14], [-1, -1, 14],
] as const;

/**
 * Clearance-aware A* for a failed portal/flow route. The extra half-tile lanes
 * matter: neither row of tile centres fits a radius-520 disc in a two-tile
 * tunnel, while the line between those rows leaves 1000 milli-tiles per side.
 * Every graph edge and every returned shortcut passes the movement sweep.
 */
function latticePath(nav: NavGrid, start: Vec2i, end: Vec2i, profile: TravelProfile, local = false): Vec2i[] {
  // A tile-centre path can clip the inside of a single corner. Repair that
  // edge in its own small window before falling back to a whole-map search.
  const ax = Math.floor(start.x / HALF_TILE), ay = Math.floor(start.y / HALF_TILE);
  const bx = Math.floor(end.x / HALF_TILE), by = Math.floor(end.y / HALF_TILE);
  const left = local ? Math.max(0, Math.min(ax, bx) - 4) : 0;
  const top = local ? Math.max(0, Math.min(ay, by) - 4) : 0;
  const right = local ? Math.min(2 * nav.width, Math.max(ax, bx) + 5) : 2 * nav.width;
  const bottom = local ? Math.min(2 * nav.height, Math.max(ay, by) + 5) : 2 * nav.height;
  const width = right - left + 1;
  const height = bottom - top + 1;
  const wades = nav.shortcutMask(profile.mask) !== profile.mask;
  const distances = new Int32Array(width * height).fill(0x3fffffff);
  const previous = new Int32Array(width * height);
  const closed = new Uint8Array(width * height);
  const buckets: number[][] = [];
  const goalX = Math.round(end.x / HALF_TILE);
  const goalY = Math.round(end.y / HALF_TILE);
  let nextScore = Number.MAX_SAFE_INTEGER;
  let entries = 0;

  function enqueue(x: number, y: number, cost: number, parent: number): void {
    const id = (y - top) * width + x - left;
    const dx = Math.abs(x - goalX);
    const dy = Math.abs(y - goalY);
    const score = cost + 10 * Math.max(dx, dy) + 4 * Math.min(dx, dy);
    const bucket = buckets[score] ?? (buckets[score] = []);
    bucket.push(id);
    distances[id] = cost;
    previous[id] = parent;
    nextScore = Math.min(nextScore, score);
    entries++;
  }

  function position(id: number): Vec2i {
    return { x: (left + id % width) * HALF_TILE, y: (top + Math.floor(id / width)) * HALF_TILE };
  }

  // Connect the exact sub-tile origin to the surrounding lattice vertices.
  for (let y = Math.floor(start.y / HALF_TILE); y <= Math.ceil(start.y / HALF_TILE); y++) {
    for (let x = Math.floor(start.x / HALF_TILE); x <= Math.ceil(start.x / HALF_TILE); x++) {
      const p = { x: x * HALF_TILE, y: y * HALF_TILE };
      if (clearSweep(nav, start, p, profile)) enqueue(x, y, 0, -1);
    }
  }
  while (entries > 0) {
    while (!buckets[nextScore]?.length) nextScore++;
    const id = buckets[nextScore]!.pop()!;
    entries--;
    if (closed[id]) continue;
    closed[id] = 1;
    const p = position(id);
    if (Math.abs(p.x - end.x) <= HALF_TILE && Math.abs(p.y - end.y) <= HALF_TILE &&
        clearSweep(nav, p, end, profile)) {
      const path = [end];
      for (let node = id; node >= 0; node = previous[node]!) path.push(position(node));
      path.reverse();
      return pull(nav, start, path, profile);
    }

    const x = left + id % width;
    const y = top + Math.floor(id / width);
    for (const [dx, dy, weight] of MOVES) {
      const nx = x + dx;
      const ny = y + dy;
      if (nx < left || nx > right || ny < top || ny > bottom) continue;
      const next = (ny - top) * width + nx - left;
      const wet = wades && nav.isUnfrozenShallows(nav.index(Math.floor(nx / 2), Math.floor(ny / 2)));
      const cost = distances[id]! + (wet ? 2 * weight : weight);
      if (closed[next] || cost >= distances[next]!) continue;
      const q = { x: nx * HALF_TILE, y: ny * HALF_TILE };
      if (clearSweep(nav, p, q, profile)) enqueue(nx, ny, cost, id);
    }
  }
  return [];
}

// Check every returned shortcut, but avoid sweeping a 200-tile ray once per
// tile in a long straight run. A nonmonotone bend may give a shorter shortcut
// than optimal; the visibility check on the chosen endpoint is authoritative.
function pull(nav: NavGrid, from: Vec2i, points: Vec2i[], profile: TravelProfile): Vec2i[] {
  const result: Vec2i[] = [];
  let anchor = from;
  for (let first = 0; first < points.length;) {
    if (!clearSweep(nav, anchor, points[first]!, profile)) return [];
    let last = first;
    if (points.length - first < 48) {
      while (last + 1 < points.length && clearShortcut(nav, anchor, points[last + 1]!, profile)) last++;
    } else {
      let blocked = points.length;
      for (let stride = 1; last + 1 < points.length; stride *= 2) {
        const candidate = Math.min(points.length - 1, first + stride);
        if (!clearShortcut(nav, anchor, points[candidate]!, profile)) { blocked = candidate; break; }
        last = candidate;
      }
      while (last + 1 < blocked) {
        const middle = (last + blocked) >> 1;
        if (clearShortcut(nav, anchor, points[middle]!, profile)) last = middle;
        else blocked = middle;
      }
    }
    anchor = points[last]!;
    result.push(anchor);
    first = last + 1;
  }
  return result;
}

// Groups crossing the same narrow opening repeatedly repair identical HPA edges.
// Each moving unit owns its waypoints, including the repaired ones.
const localRepairs = new WeakMap<NavGrid, { revision: number; paths: Map<string, Vec2i[]> }>();

function repairEdge(nav: NavGrid, start: Vec2i, end: Vec2i, profile: TravelProfile): Vec2i[] {
  if (profile.excludedTiles) return latticePath(nav, start, end, profile, true);
  let cache = localRepairs.get(nav);
  if (!cache || cache.revision !== nav.revision) {
    cache = { revision: nav.revision, paths: new Map() };
    localRepairs.set(nav, cache);
  }
  const key = `${start.x},${start.y}/${end.x},${end.y}/${profile.mask}/${profile.radius}/${profile.team ?? '*'}`;
  const cached = cache.paths.get(key);
  if (cached) return cached.map(point => ({ ...point }));
  const path = latticePath(nav, start, end, profile, true);
  if (cache.paths.size === 64) cache.paths.delete(cache.paths.keys().next().value!);
  cache.paths.set(key, path.map(point => ({ ...point })));
  return path;
}

export function findClearancePath(nav: NavGrid, start: Vec2i, goal: Vec2i, profile: TravelProfile,
                                  guide?: Vec2i[]): Vec2i[] {
  const resolved = nav.resolveGoal(goal, profile.mask, profile.team);
  if (!resolved || !clearSweep(nav, start, start, profile)) return [];
  const end = standingPoint(nav, resolved, profile);
  if (!end) return [];
  if (!guide && clearShortcut(nav, start, end, profile)) return [end];
  const tiles = guide ?? nav.findPath(start, end, profile.mask, undefined, profile.team, false);
  if (!tiles.length) return [];
  const points: Vec2i[] = [];
  let previous = start;
  // A swept disc between any two points in the radius-inset rectangle of an
  // open chunk fits throughout. Long HPA guides visit many such points per chunk.
  let left = 0, right = -1, top = 0, bottom = -1;
  let chunkX = -1, chunkY = -1;
  const span = CHUNK_SIZE * MILLI_TILE;
  const upperInset = Math.max(1, profile.radius);
  for (const tile of tiles) {
    if (!profile.excludedTiles) {
      const cx = Math.floor(tile.x / span), cy = Math.floor(tile.y / span);
      if (cx !== chunkX || cy !== chunkY) {
        chunkX = cx; chunkY = cy;
        left = cx * span + profile.radius;
        right = nav.openChunk(cx, cy, profile.mask)
          ? Math.min((cx + 1) * span, nav.width * MILLI_TILE) - upperInset : -1;
        top = cy * span + profile.radius;
        bottom = Math.min((cy + 1) * span, nav.height * MILLI_TILE) - upperInset;
      }
      if (previous.x >= left && previous.x <= right && previous.y >= top && previous.y <= bottom &&
          tile.x >= left && tile.x <= right && tile.y >= top && tile.y <= bottom) {
        points.push(tile);
        previous = tile;
        continue;
      }
    }
    // A clear swept disc includes its endpoint. Most guides are long runs of
    // ordinary tile centres, which need neither a second sweep nor a new point.
    if (clearSweep(nav, previous, tile, profile)) {
      points.push(tile);
      previous = tile;
      continue;
    }
    const point = standingPoint(nav, tile, profile);
    if (!point) break;
    if (point === tile || !clearSweep(nav, previous, point, profile)) {
      if (Math.abs(previous.x - point.x) > 2 * MILLI_TILE || Math.abs(previous.y - point.y) > 2 * MILLI_TILE) break;
      const repair = repairEdge(nav, previous, point, profile);
      if (!repair.length) break;
      points.push(...repair);
    } else points.push(point);
    previous = point;
  }
  if (previous.x === end.x && previous.y === end.y) return pull(nav, start, points, profile);
  return latticePath(nav, start, end, profile);
}

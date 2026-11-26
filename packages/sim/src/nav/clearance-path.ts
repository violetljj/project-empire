import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { clearSweep, standingPoint, type TravelProfile } from './clearance.js';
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
export function findClearancePath(nav: NavGrid, start: Vec2i, goal: Vec2i, profile: TravelProfile): Vec2i[] {
  const resolved = nav.resolveGoal(goal, profile.mask, profile.team);
  if (!resolved || !clearSweep(nav, start, start, profile)) return [];
  const end = standingPoint(nav, resolved, profile);
  if (!end) return [];
  if (clearSweep(nav, start, end, profile)) return [end];

  const width = 2 * nav.width + 1;
  const height = 2 * nav.height + 1;
  const distances = new Int32Array(width * height).fill(0x3fffffff);
  const previous = new Int32Array(width * height);
  const closed = new Uint8Array(width * height);
  const buckets: number[][] = [];
  const goalX = Math.round(end.x / HALF_TILE);
  const goalY = Math.round(end.y / HALF_TILE);
  let nextScore = Number.MAX_SAFE_INTEGER;
  let entries = 0;

  function enqueue(x: number, y: number, cost: number, parent: number): void {
    const id = y * width + x;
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
    return { x: (id % width) * HALF_TILE, y: Math.floor(id / width) * HALF_TILE };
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
      const result: Vec2i[] = [];
      let anchor = start;
      for (let i = 1; i < path.length; i++) {
        if (clearSweep(nav, anchor, path[i]!, profile)) continue;
        anchor = path[i - 1]!;
        result.push(anchor);
      }
      result.push(end);
      return result;
    }

    const x = id % width;
    const y = Math.floor(id / width);
    for (const [dx, dy, weight] of MOVES) {
      const nx = x + dx;
      const ny = y + dy;
      if (nx < 0 || nx >= width || ny < 0 || ny >= height) continue;
      const next = ny * width + nx;
      const cost = distances[id]! + weight;
      if (closed[next] || cost >= distances[next]!) continue;
      const q = { x: nx * HALF_TILE, y: ny * HALF_TILE };
      if (clearSweep(nav, p, q, profile)) enqueue(nx, ny, cost, id);
    }
  }
  return [];
}

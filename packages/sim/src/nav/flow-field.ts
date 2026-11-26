import type { Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';

// Octile costs and a fixed tie order. Diagonal travel requires both side tiles.
const STEPS = [
  [0, -1, 10], [1, 0, 10], [0, 1, 10], [-1, 0, 10],
  [1, -1, 14], [1, 1, 14], [-1, 1, 14], [-1, -1, 14],
] as const;

/** Reverse Dijkstra shared by every member moving toward the same goal tile. */
export class FlowField {
  readonly revision: number;
  private readonly costs: Int32Array;
  private readonly settled: Uint8Array;
  private readonly walkability: Uint8Array;
  // Dial's queue: the largest edge costs 14, so 15 buckets cannot alias live costs.
  private readonly buckets = Array.from({ length: 15 }, (): number[] => []);
  private cursor = 0;
  private pending = 1;

  constructor(
    private readonly nav: NavGrid,
    readonly goalTile: number,
    readonly mask: number,
    readonly team?: number,
  ) {
    this.revision = nav.revision;
    const cells = nav.width * nav.height;
    this.costs = new Int32Array(cells).fill(-1);
    this.settled = new Uint8Array(cells);
    this.walkability = new Uint8Array(cells);
    this.costs[goalTile] = 0;
    this.buckets[0]!.push(goalTile);
  }

  private open(x: number, y: number): boolean {
    if (!this.nav.inBounds(x, y)) return false;
    const id = this.nav.index(x, y);
    let value = this.walkability[id]!;
    if (value === 0) {
      value = this.nav.isWalkable(x, y, this.mask, this.team) ? 1 : 2;
      this.walkability[id] = value;
    }
    return value === 1;
  }

  private canStep(x: number, y: number, dx: number, dy: number): boolean {
    return this.open(x + dx, y + dy)
      && (dx === 0 || dy === 0 || (this.open(x + dx, y) && this.open(x, y + dy)));
  }

  private tileAt(point: Vec2i): number {
    const x = milliToTile(point.x);
    const y = milliToTile(point.y);
    return this.nav.inBounds(x, y) ? this.nav.index(x, y) : -1;
  }

  /** 10 per straight tile, 14 per diagonal. Returns -1 for unreachable or stale fields. */
  distance(from: Vec2i): number {
    if (this.revision !== this.nav.revision) return -1;
    const tile = this.tileAt(from);
    if (tile < 0 || !this.open(milliToTile(from.x), milliToTile(from.y))) return -1;
    // Stop once the caller has a final integration cost. Later callers resume this queue.
    while (this.pending > 0 && this.settled[tile] === 0) {
      const bucket = this.buckets[this.cursor % this.buckets.length]!;
      if (bucket.length === 0) {
        this.cursor++;
        continue;
      }
      const id = bucket.pop()!;
      this.pending--;
      if (this.costs[id] !== this.cursor || this.settled[id] === 1) continue;
      this.settled[id] = 1;
      const x = id % this.nav.width;
      const y = Math.floor(id / this.nav.width);
      for (const [dx, dy, edgeCost] of STEPS) {
        if (!this.canStep(x, y, dx, dy)) continue;
        const neighbor = this.nav.index(x + dx, y + dy);
        const candidate = this.cursor + edgeCost;
        const old = this.costs[neighbor]!;
        if (old >= 0 && old <= candidate) continue;
        this.costs[neighbor] = candidate;
        this.buckets[candidate % this.buckets.length]!.push(neighbor);
        this.pending++;
      }
    }
    return this.costs[tile]!;
  }

  private downhill(tile: number): number {
    const x = tile % this.nav.width;
    const y = Math.floor(tile / this.nav.width);
    const gx = this.goalTile % this.nav.width;
    const gy = Math.floor(this.goalTile / this.nav.width);
    let best = tile;
    let nearest = Number.MAX_SAFE_INTEGER;
    for (const [dx, dy, edgeCost] of STEPS) {
      if (!this.canStep(x, y, dx, dy)) continue;
      const next = this.nav.index(x + dx, y + dy);
      if (this.settled[next] !== 1 || this.costs[next]! + edgeCost !== this.costs[tile]!) continue;
      const ex = gx - x - dx;
      const ey = gy - y - dy;
      const score = ex * ex + ey * ey;
      if (score < nearest) {
        nearest = score;
        best = next;
      }
    }
    return best;
  }

  /** A visible downhill waypoint, or null on arrival, across a disconnection, or after an edit. */
  next(from: Vec2i, lookAhead = true): Vec2i | null {
    if (this.distance(from) <= 0) return null;
    const originX = milliToTile(from.x);
    const originY = milliToTile(from.y);
    let tile = this.nav.index(originX, originY);
    let waypoint: Vec2i | null = null;
    for (let i = 0; i < (lookAhead ? 4 : 1) && tile !== this.goalTile; i++) {
      const next = this.downhill(tile);
      if (next === tile) break;
      const x = next % this.nav.width;
      const y = Math.floor(next / this.nav.width);
      // Keep parallel lanes when the field runs down a straight, two-tile-wide passage.
      const point = {
        x: lookAhead && x === originX ? from.x : tileToMilliCenter(x),
        y: lookAhead && y === originY ? from.y : tileToMilliCenter(y),
      };
      if (!this.nav.canTravel(from, point, this.mask, this.team)) break;
      waypoint = point;
      tile = next;
    }
    return waypoint;
  }
}

/** Bounded LRU, oldest first. Stamping a tile only bumps the NavGrid revision. */
export class FlowFieldCache {
  private readonly entries: FlowField[] = [];
  private revision = -1;
  constructor(private readonly nav: NavGrid, private readonly capacity = 8) {}

  get(goal: Vec2i, mask: number, team?: number): FlowField | null {
    if (this.revision !== this.nav.revision) {
      this.entries.length = 0;
      this.revision = this.nav.revision;
    }
    const resolved = this.nav.resolveGoal(goal, mask, team);
    if (!resolved) return null;
    const tile = this.nav.index(milliToTile(resolved.x), milliToTile(resolved.y));
    const index = this.entries.findIndex(f => f.goalTile === tile && f.mask === mask && f.team === team);
    if (index >= 0) {
      const hit = this.entries[index]!;
      if (index !== this.entries.length - 1) {
        this.entries.splice(index, 1);
        this.entries.push(hit);
      }
      return hit;
    }
    const field = new FlowField(this.nav, tile, mask, team);
    this.entries.push(field);
    if (this.entries.length > this.capacity) this.entries.shift();
    return field;
  }
}

import type { Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';
import { CHUNK_SIZE } from './hpa-pathfinder.js';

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
  private readonly stride: number;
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
    // The costs array doubles as a padded walkability mask. A blocked neighbour
    // has cost -1, so it never accepts a relaxation, including at map edges.
    this.stride = nav.width + 2;
    const cells = this.stride * (nav.height + 2);
    this.costs = new Int32Array(cells).fill(-1);
    this.settled = new Uint8Array(cells);
    for (let top = 0; top < nav.height; top += CHUNK_SIZE) {
      for (let left = 0; left < nav.width; left += CHUNK_SIZE) {
        const free = nav.openChunk(left >> 4, top >> 4, mask);
        const right = Math.min(left + CHUNK_SIZE, nav.width);
        const bottom = Math.min(top + CHUNK_SIZE, nav.height);
        for (let y = top; y < bottom; y++) {
          const row = (y + 1) * this.stride + 1;
          if (free) this.costs.fill(0x7fffffff, row + left, row + right);
          else for (let x = left; x < right; x++) {
            if (nav.isWalkable(x, y, mask, team)) this.costs[row + x] = 0x7fffffff;
          }
        }
      }
    }
    const goal = this.paddedIndex(goalTile % nav.width, Math.floor(goalTile / nav.width));
    this.costs[goal] = 0;
    this.buckets[0]!.push(goal);
  }

  private paddedIndex(x: number, y: number): number {
    return (y + 1) * this.stride + x + 1;
  }

  /** 10 per straight tile, 14 per diagonal. Returns -1 for unreachable or stale fields. */
  distance(from: Vec2i): number {
    if (this.revision !== this.nav.revision) return -1;
    const x = milliToTile(from.x), y = milliToTile(from.y);
    if (!this.nav.inBounds(x, y)) return -1;
    const tile = this.paddedIndex(x, y);
    const costs = this.costs;
    if (costs[tile]! < 0) return -1;
    const stride = this.stride;
    const relax = (id: number, cost: number, bucket: number[]) => {
      if (cost >= costs[id]!) return;
      costs[id] = cost;
      bucket.push(id);
      this.pending++;
    };
    // Settle a whole cost bucket at a time; all its nodes share the same two
    // destination buckets. Later queries resume exactly where this one stopped.
    while (this.pending > 0 && this.settled[tile] === 0) {
      const score = this.cursor, bucket = this.buckets[score % 15]!;
      const straight = this.buckets[(score + 10) % 15]!;
      const diagonal = this.buckets[(score + 14) % 15]!;
      while (bucket.length) {
        const id = bucket.pop()!;
        this.pending--;
        if (costs[id] !== score) continue;
        this.settled[id] = 1;
        const n = id - stride, e = id + 1, s = id + stride, w = id - 1;
        relax(n, score + 10, straight);
        relax(e, score + 10, straight);
        relax(s, score + 10, straight);
        relax(w, score + 10, straight);
        // A diagonal may never cross the common corner of two solid cells.
        if (costs[e]! >= 0 && costs[n]! >= 0) relax(n + 1, score + 14, diagonal);
        if (costs[e]! >= 0 && costs[s]! >= 0) relax(s + 1, score + 14, diagonal);
        if (costs[w]! >= 0 && costs[s]! >= 0) relax(s - 1, score + 14, diagonal);
        if (costs[w]! >= 0 && costs[n]! >= 0) relax(n - 1, score + 14, diagonal);
        if (id === tile) return score;
      }
      this.cursor++;
    }
    return this.settled[tile] ? costs[tile]! : -1;
  }

  private downhill(tile: number): number {
    const x = tile % this.nav.width;
    const y = Math.floor(tile / this.nav.width);
    const gx = this.goalTile % this.nav.width;
    const gy = Math.floor(this.goalTile / this.nav.width);
    const origin = this.paddedIndex(x, y);
    let best = tile;
    let nearest = Number.MAX_SAFE_INTEGER;
    for (const [dx, dy, edgeCost] of STEPS) {
      const neighbor = origin + dx + dy * this.stride;
      if (this.settled[neighbor] !== 1 || this.costs[neighbor]! + edgeCost !== this.costs[origin]!) continue;
      if (dx && dy && (this.costs[origin + dx]! < 0 || this.costs[origin + dy * this.stride]! < 0)) continue;
      const ex = gx - x - dx;
      const ey = gy - y - dy;
      const score = ex * ex + ey * ey;
      if (score < nearest) {
        nearest = score;
        best = this.nav.index(x + dx, y + dy);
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

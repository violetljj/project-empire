import type { Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';
import { CHUNK_SIZE } from './hpa-pathfinder.js';
import { FlowBuffers } from './flow-buffers.js';

// Octile costs and a fixed tie order. Diagonal travel requires both side tiles.
const STEPS = [
  [0, -1, 10], [1, 0, 10], [0, 1, 10], [-1, 0, 10],
  [1, -1, 14], [1, 1, 14], [-1, 1, 14], [-1, -1, 14],
] as const;

/** Reverse Dijkstra shared by every member moving toward the same goal tile. */
export class FlowField {
  readonly revision: number;
  private checkedAt: number;
  private stale = false;
  private readonly chunks: number[] = [];
  private readonly columns: number;
  private work?: FlowBuffers;
  private readonly stride: number;
  private cursor = 0;
  private pending = 1;

  constructor(
    private readonly nav: NavGrid,
    readonly goalTile: number,
    readonly mask: number,
    readonly team?: number,
    private readonly pool?: FlowBuffers[],
  ) {
    this.checkedAt = this.revision = nav.revision;
    this.stride = nav.width + 2;
    this.columns = Math.ceil(nav.width / CHUNK_SIZE);
    this.chunks.push((Math.floor(goalTile / nav.width) >> 4) * this.columns + ((goalTile % nav.width) >> 4));
  }

  isCurrent(): boolean {
    if (this.checkedAt !== this.nav.revision && !this.stale) {
      this.stale = this.nav.changedChunksSince(this.chunks, this.checkedAt);
      if (!this.stale) this.checkedAt = this.nav.revision;
    }
    return !this.stale;
  }

  release(): void {
    if (this.work && this.pool && this.pool.length < 2) this.pool.push(this.work);
    this.work = undefined;
  }

  /** Transfer a proven inner wave to the replacement. The stale handle stays invalid.
   * No path cheaper than the octile distance to an edited region can traverse it.
   * Include a one-tile halo because diagonal edges depend on the two side tiles. */
  afterEdit(): FlowField {
    const nav = this.nav;
    const next = new FlowField(nav, this.goalTile, this.mask, this.team, this.pool);
    const work = this.work;
    if (!work) return next;
    const gx = this.goalTile % nav.width, gy = Math.floor(this.goalTile / nav.width);
    const dirty: number[] = [];
    let cut = this.cursor + 1;
    for (const id of this.chunks) {
      const cx = id % this.columns, cy = Math.floor(id / this.columns);
      if (nav.chunkVersion(cx, cy) <= this.checkedAt) continue;
      dirty.push(id);
      const dx = Math.max(0, cx * CHUNK_SIZE - 1 - gx, gx - (cx + 1) * CHUNK_SIZE);
      const dy = Math.max(0, cy * CHUNK_SIZE - 1 - gy, gy - (cy + 1) * CHUNK_SIZE);
      cut = Math.min(cut, 10 * Math.max(dx, dy) + 4 * Math.min(dx, dy));
    }
    // The last 28 cost units (one wet diagonal) must propagate again in either case.
    if (cut <= 28) { this.release(); return next; }
    const { buckets, costs, settled, expanded } = work;
    for (const bucket of buckets) {
      for (const id of bucket) if (!settled[id]) costs[id] = 0x7fffffff;
      bucket.length = 0;
    }
    next.pending = 0;
    next.cursor = cut;
    while (work.expandedCount) {
      const id = expanded[work.expandedCount - 1]!, score = costs[id]!;
      if (score < cut - 28) break;
      work.expandedCount--;
      settled[id] = 0;
      if (score >= cut) costs[id] = 0x7fffffff;
      else {
        buckets[score % 29]!.push(id);
        next.cursor = score;
        next.pending++;
      }
    }
    next.chunks.length = 0;
    for (const id of dirty) work.loaded[id] = 0;
    for (const id of this.chunks) if (work.loaded[id]) next.chunks.push(id);
    for (const id of dirty) next.loadChunk(id % this.columns, Math.floor(id / this.columns), work);
    next.work = work;
    this.work = undefined;
    return next;
  }

  private start(): FlowBuffers {
    const work = this.pool?.pop() ?? new FlowBuffers(this.nav);
    work.reset();
    this.chunks.length = 0;
    const x = this.goalTile % this.nav.width, y = Math.floor(this.goalTile / this.nav.width);
    this.loadChunk(x >> 4, y >> 4, work);
    const goal = this.paddedIndex(x, y);
    work.costs[goal] = 0;
    work.buckets[0]!.push(goal);
    this.cursor = 0;
    this.pending = 1;
    return this.work = work;
  }

  private loadChunk(cx: number, cy: number, work: FlowBuffers): void {
    const id = cy * this.columns + cx;
    if (work.loaded[id]) return;
    work.loaded[id] = 1;
    this.chunks.push(id);
    const nav = this.nav, left = cx * CHUNK_SIZE, top = cy * CHUNK_SIZE;
    const right = Math.min(left + CHUNK_SIZE, nav.width), bottom = Math.min(top + CHUNK_SIZE, nav.height);
    const free = nav.openChunk(cx, cy, this.mask);
    const wet = work.wading && nav.shortcutMask(this.mask) !== this.mask && nav.hasShallowsInChunk(cx, cy);
    for (let y = top; y < bottom; y++) {
      const row = (y + 1) * this.stride + 1;
      work.settled.fill(0, row + left, row + right);
      if (wet) for (let x = left; x < right; x++) work.wading![row + x] = +nav.isUnfrozenShallows(nav.index(x, y));
      else work.wading?.fill(0, row + left, row + right);
      if (free) work.costs.fill(0x7fffffff, row + left, row + right);
      else for (let x = left; x < right; x++) work.costs[row + x] = nav.isWalkable(x, y, this.mask, this.team) ? 0x7fffffff : -1;
    }
  }

  private paddedIndex(x: number, y: number): number {
    return (y + 1) * this.stride + x + 1;
  }

  /** 10 per straight tile, 14 per diagonal. Returns -1 for unreachable or stale fields. */
  distance(from: Vec2i): number {
    if (!this.isCurrent()) return -1;
    const x = milliToTile(from.x), y = milliToTile(from.y);
    if (!this.nav.inBounds(x, y)) return -1;
    const tile = this.paddedIndex(x, y);
    const work = this.work ?? this.start();
    this.loadChunk(x >> 4, y >> 4, work);
    const { costs, settled, buckets, wading } = work;
    if (costs[tile]! < 0) return -1;
    const stride = this.stride;
    const relax = (id: number, cost: number, bucket: number[]) => {
      if (cost >= costs[id]!) return;
      costs[id] = cost;
      bucket.push(id);
      this.pending++;
    };
    // Later queries resume exactly where this reverse search stopped.
    while (this.pending > 0 && settled[tile] === 0) {
      const score = this.cursor, bucket = buckets[score % 29]!;
      const dryCard = buckets[(score + 10) % 29]!, dryDiag = buckets[(score + 14) % 29]!;
      const wetCard = buckets[(score + 20) % 29]!, wetDiag = buckets[(score + 28) % 29]!;
      while (bucket.length) {
        const id = bucket.pop()!;
        this.pending--;
        if (costs[id] !== score) continue;
        settled[id] = 1;
        work.expanded[work.expandedCount++] = id;
        const rx = (id % stride) - 1, ry = Math.floor(id / stride) - 1;
        const cx = rx >> 4, cy = ry >> 4;
        const adjX = (rx & 15) === 0 && rx > 0 ? -1 : (rx & 15) === 15 && rx + 1 < this.nav.width ? 1 : 0;
        const adjY = (ry & 15) === 0 && ry > 0 ? -1 : (ry & 15) === 15 && ry + 1 < this.nav.height ? 1 : 0;
        if (adjX) this.loadChunk(cx + adjX, cy, work);
        if (adjY) this.loadChunk(cx, cy + adjY, work);
        if (adjX && adjY) this.loadChunk(cx + adjX, cy + adjY, work);
        const n = id - stride, e = id + 1, s = id + stride, w = id - 1;
        // Reverse search pays for entering this tile in forward travel.
        const wet = wading?.[id];
        const straight = score + (wet ? 20 : 10), diagonal = score + (wet ? 28 : 14);
        const card = wet ? wetCard : dryCard, diag = wet ? wetDiag : dryDiag;
        const rail = this.nav.hasBridgeRailings;
        const em = rail ? this.nav.edgeBlockMask(rx, ry) : 0;
        if (!(em & 1)) relax(n, straight, card);
        if (!(em & 4)) relax(e, straight, card);
        if (!(em & 8)) relax(s, straight, card);
        if (!(em & 2)) relax(w, straight, card);
        // A diagonal may never cross the common corner of two solid cells or a bridge railing.
        if (costs[e]! >= 0 && costs[n]! >= 0 && (!rail || !this.nav.isStepBlockedByRailing(rx, ry, rx + 1, ry - 1))) relax(n + 1, diagonal, diag);
        if (costs[e]! >= 0 && costs[s]! >= 0 && (!rail || !this.nav.isStepBlockedByRailing(rx, ry, rx + 1, ry + 1))) relax(s + 1, diagonal, diag);
        if (costs[w]! >= 0 && costs[s]! >= 0 && (!rail || !this.nav.isStepBlockedByRailing(rx, ry, rx - 1, ry + 1))) relax(s - 1, diagonal, diag);
        if (costs[w]! >= 0 && costs[n]! >= 0 && (!rail || !this.nav.isStepBlockedByRailing(rx, ry, rx - 1, ry - 1))) relax(n - 1, diagonal, diag);
        if (id === tile) return score;
      }
      this.cursor++;
    }
    return settled[tile] ? costs[tile]! : -1;
  }

  private downhill(tile: number): number {
    const x = tile % this.nav.width;
    const y = Math.floor(tile / this.nav.width);
    const gx = this.goalTile % this.nav.width;
    const gy = Math.floor(this.goalTile / this.nav.width);
    const origin = this.paddedIndex(x, y);
    const { costs, settled, wading } = this.work!;
    let best = tile;
    let nearest = Number.MAX_SAFE_INTEGER;
    for (const [dx, dy, edgeCost] of STEPS) {
      if (this.nav.hasBridgeRailings && this.nav.isStepBlockedByRailing(x, y, x + dx, y + dy)) continue;
      const neighbor = origin + dx + dy * this.stride;
      const cost = wading?.[neighbor] ? 2 * edgeCost : edgeCost;
      if (settled[neighbor] !== 1 || costs[neighbor]! + cost !== costs[origin]!) continue;
      if (dx && dy && (costs[origin + dx]! < 0 || costs[origin + dy * this.stride]! < 0)) continue;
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
      if (!this.nav.canTravel(from, point, i ? this.nav.shortcutMask(this.mask) : this.mask, this.team)) break;
      waypoint = point;
      tile = next;
    }
    return waypoint;
  }
}

/** Bounded LRU, oldest first. Stamping a tile only bumps the NavGrid revision. */
export class FlowFieldCache {
  private readonly entries: FlowField[] = [];
  private readonly pool: FlowBuffers[] = [];
  constructor(private readonly nav: NavGrid, private readonly capacity = 8) {}

  get(goal: Vec2i, mask: number, team?: number): FlowField | null {
    const resolved = this.nav.resolveGoal(goal, mask, team);
    if (!resolved) return null;
    const tile = this.nav.index(milliToTile(resolved.x), milliToTile(resolved.y));
    const index = this.entries.findIndex(f => f.goalTile === tile && f.mask === mask && f.team === team);
    if (index >= 0) {
      const hit = this.entries[index]!;
      if (hit.isCurrent()) {
        if (index !== this.entries.length - 1) {
          this.entries.splice(index, 1);
          this.entries.push(hit);
        }
        return hit;
      }
      const repaired = hit.afterEdit();
      this.entries.splice(index, 1);
      this.entries.push(repaired);
      return repaired;
    }
    const field = new FlowField(this.nav, tile, mask, team, this.pool);
    this.entries.push(field);
    if (this.entries.length > this.capacity) this.entries.shift()!.release();
    return field;
  }
}

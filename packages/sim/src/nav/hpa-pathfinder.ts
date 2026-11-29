import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { NavGrid } from './nav-grid.js';
import { DisconnectedRoutes } from './disconnected-routes.js';

export const CHUNK_SIZE = 16;
const STRIDE = CHUNK_SIZE + 2;
const CELLS = STRIDE * STRIDE;
const ADJACENT = [-STRIDE, -1, 1, STRIDE] as const;
const ROUTE_CACHE_SIZE = 256;
const MAX_CACHED_WAYPOINTS = 256;
const OPEN_CHUNK = new Uint8Array(0);

interface Portal {
  tile: number;
  local: number;
  crossings: number[];
  distances?: Int16Array;
}

interface Chunk {
  id: number;
  version: number;
  x: number;
  y: number;
  clear: boolean;
  weighted: boolean;
  open: Uint8Array;
  blockedEdges?: Uint8Array;
  portals: Portal[];
  byTile: Map<number, Portal>;
}

// The one-cell padding lets every local expansion use the same four checked moves.
function flood(chunk: Chunk, source: number, queue: Uint16Array): Int16Array {
  const distance = new Int16Array(CELLS).fill(-1);
  distance[source] = 0;
  const edges = chunk.blockedEdges;
  if (chunk.weighted) {
    // Only wet chunks need Dijkstra. A cost-one/two edge fits three cyclic buckets.
    const buckets: number[][] = [[source], [], []];
    let pending = 1;
    for (let cost = 0; pending; cost++) {
      const currentBucket = buckets[cost % 3]!;
      while (currentBucket.length) {
        const current = currentBucket.pop()!;
        pending--;
        if (distance[current] !== cost) continue;
        const edgeMask = edges ? edges[current]! : 0;
        for (let dir = 0; dir < 4; dir++) {
          if (edgeMask & (1 << dir)) continue;
          const next = current + ADJACENT[dir]!, weight = chunk.open[next]!;
          if (!weight) continue;
          const candidate = cost + Math.max(chunk.open[current]!, weight);
          if (distance[next] !== -1 && distance[next]! <= candidate) continue;
          distance[next] = candidate;
          buckets[candidate % 3]!.push(next);
          pending++;
        }
      }
    }
    return distance;
  }
  queue[0] = source;
  let end = 1;
  for (let head = 0; head < end; head++) {
    const current = queue[head]!;
    const edgeMask = edges ? edges[current]! : 0;
    for (let dir = 0; dir < 4; dir++) {
      if (edgeMask & (1 << dir)) continue;
      const next = current + ADJACENT[dir]!;
      if (chunk.open[next] === 1 && distance[next] === -1) {
        distance[next] = distance[current]! + 1;
        queue[end++] = next;
      }
    }
  }
  return distance;
}

function localDistance(a: number, b: number, distances?: Int16Array): number {
  if (distances) return distances[b]!;
  return Math.abs(a % STRIDE - b % STRIDE) + Math.abs(Math.floor(a / STRIDE) - Math.floor(b / STRIDE));
}

function distancesFrom(chunk: Chunk, source: number, queue: Uint16Array, portal?: Portal): Int16Array | undefined {
  if (chunk.clear) return;
  if (!portal) return flood(chunk, source, queue);
  return portal.distances ??= flood(chunk, source, queue);
}

/** Trace a previously checked segment between tile centers into adjacent grid steps. */
function appendCenters(points: Vec2i[], from: Vec2i, to: Vec2i): void {
  let x = from.x, y = from.y;
  const endX = to.x, endY = to.y;
  const dx = Math.abs(endX - x);
  const dy = Math.abs(endY - y);
  let crossX = dy;
  let crossY = dx;
  const stepX = Math.sign(endX - x) * MILLI_TILE;
  const stepY = Math.sign(endY - y) * MILLI_TILE;
  while (x !== endX || y !== endY) {
    const advanceX = x !== endX && (y === endY || crossX <= crossY);
    const advanceY = y !== endY && (x === endX || crossY <= crossX);
    if (advanceX) { x += stepX; crossX += 2 * dy; }
    if (advanceY) { y += stepY; crossY += 2 * dx; }
    points.push({ x, y });
  }
}

interface FrontierNode {
  tile: number;
  cost: number;
  priority: number;
}

function before(a: FrontierNode, b: FrontierNode): boolean {
  if (a.priority !== b.priority) return a.priority < b.priority;
  if (a.cost !== b.cost) return a.cost > b.cost;
  return a.tile < b.tile;
}

class Frontier {
  private readonly nodes: FrontierNode[] = [];
  length = 0;

  push(tile: number, cost: number, priority: number): void {
    let slot = this.length++;
    const node = this.nodes[slot] ?? { tile, cost, priority };
    node.tile = tile; node.cost = cost; node.priority = priority;
    while (slot > 0) {
      const parent = (slot - 1) >> 1;
      if (!before(node, this.nodes[parent]!)) break;
      this.nodes[slot] = this.nodes[parent]!;
      slot = parent;
    }
    this.nodes[slot] = node;
  }

  pop(): FrontierNode | undefined {
    if (!this.length) return;
    const first = this.nodes[0]!;
    const last = this.nodes[--this.length]!;
    // The caller reads tile and cost before relaxing edges. Recycle the popped
    // slot on the next insertion, keeping heap order and its tie breaks intact.
    this.nodes[this.length] = first;
    if (!this.length) return first;
    let slot = 0;
    for (let child = 1; child < this.length; child = 2 * slot + 1) {
      if (child + 1 < this.length && before(this.nodes[child + 1]!, this.nodes[child]!)) child++;
      if (!before(this.nodes[child]!, last)) break;
      this.nodes[slot] = this.nodes[child]!;
      slot = child;
    }
    this.nodes[slot] = last;
    return first;
  }
}

export class HpaPathfinder {
  private readonly chunkColumns: number;
  private readonly layers = new Map<string, Array<Chunk | undefined>>();
  private readonly routes = new Map<string, { path: Vec2i[]; chunks: number[]; revision: number }>();
  private readonly searchedChunks = new Set<number>();
  private readonly frontier = new Frontier();
  private readonly floodQueue = new Uint16Array(CHUNK_SIZE * CHUNK_SIZE);
  private disconnected?: DisconnectedRoutes;
  // Search stamps avoid O(map area) initialization on each individual order.
  private readonly seen: Uint32Array;
  private readonly costs: Int32Array;
  private readonly parent: Int32Array;
  private searchId = 0;

  constructor(private readonly grid: NavGrid) {
    this.chunkColumns = Math.ceil(grid.width / CHUNK_SIZE);
    const tiles = grid.width * grid.height;
    this.seen = new Uint32Array(tiles);
    this.costs = new Int32Array(tiles);
    this.parent = new Int32Array(tiles);
  }

  private chunkId(x: number, y: number): number {
    return (y >> 4) * this.chunkColumns + (x >> 4);
  }

  /** String-pulling can cross chunks outside the portal chain, even on a rejected ray. */
  private watchSegment(from: Vec2i, to: Vec2i): void {
    const span = CHUNK_SIZE * MILLI_TILE;
    let x = Math.floor(from.x / span), y = Math.floor(from.y / span);
    const ex = Math.floor(to.x / span), ey = Math.floor(to.y / span);
    const dx = Math.abs(to.x - from.x), dy = Math.abs(to.y - from.y);
    const sx = Math.sign(to.x - from.x), sy = Math.sign(to.y - from.y);
    let crossX = Math.abs((x + Number(sx > 0)) * span - from.x) * dy;
    let crossY = Math.abs((y + Number(sy > 0)) * span - from.y) * dx;
    while (x !== ex || y !== ey) {
      const moveX = x !== ex && (y === ey || crossX <= crossY);
      const moveY = y !== ey && (x === ex || crossY <= crossX);
      if (moveX && moveY) {
        this.searchedChunks.add(y * this.chunkColumns + x + sx);
        this.searchedChunks.add((y + sy) * this.chunkColumns + x);
      }
      if (moveX) { x += sx; crossX += span * dy; }
      if (moveY) { y += sy; crossY += span * dx; }
      this.searchedChunks.add(y * this.chunkColumns + x);
    }
  }

  private localTile(chunk: Chunk, tile: number): number {
    return (Math.floor(tile / this.grid.width) - chunk.y + 1) * STRIDE + tile % this.grid.width - chunk.x + 1;
  }

  private center(tile: number): Vec2i {
    return { x: tileToMilliCenter(tile % this.grid.width), y: tileToMilliCenter(Math.floor(tile / this.grid.width)) };
  }

  private buildChunk(id: number, version: number, mask: number, team?: number): Chunk {
    const x = (id % this.chunkColumns) * CHUNK_SIZE;
    const y = Math.floor(id / this.chunkColumns) * CHUNK_SIZE;
    const w = Math.min(CHUNK_SIZE, this.grid.width - x);
    const h = Math.min(CHUNK_SIZE, this.grid.height - y);
    const wades = this.grid.shortcutMask(mask) !== mask;
    const hasRailing = this.grid.hasBridgeRailingsInChunk(x >> 4, y >> 4);
    const uniformOpen = (cx: number, cy: number) => this.grid.openChunk(cx, cy, mask) &&
      !(wades && this.grid.hasShallowsInChunk(cx, cy)) && !this.grid.hasBridgeRailingsInChunk(cx, cy);
    const knownOpen = uniformOpen(x >> 4, y >> 4);
    const blockedEdges = hasRailing ? new Uint8Array(CELLS) : undefined;
    const chunk: Chunk = { id, version, x, y, clear: !hasRailing, weighted: false, open: knownOpen ? OPEN_CHUNK : new Uint8Array(CELLS), blockedEdges, portals: [], byTile: new Map() };
    for (let dy = 0; !knownOpen && dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const tx = x + dx, ty = y + dy;
        const local = (dy + 1) * STRIDE + dx + 1;
        if (blockedEdges) blockedEdges[local] = this.grid.edgeBlockMask(tx, ty);
        if (!this.grid.isWalkable(tx, ty, mask, team)) { chunk.clear = false; continue; }
        const wet = wades && this.grid.isUnfrozenShallows(this.grid.index(tx, ty));
        chunk.open[local] = wet ? 2 : 1;
        if (wet) { chunk.clear = false; chunk.weighted = true; }
      }
    }

    // Each maximal open run on a shared edge has the same representative on both sides.
    const scan = (sx: number, sy: number, ax: number, ay: number, nx: number, ny: number, count: number) => {
      const wetEdge = wades && (this.grid.hasShallowsInChunk(x >> 4, y >> 4) ||
        this.grid.hasShallowsInChunk((sx + nx) >> 4, (sy + ny) >> 4));
      const addPortal = (offset: number) => {
        const tile = this.grid.index(sx + ax * offset, sy + ay * offset);
        let portal = chunk.byTile.get(tile);
        if (!portal) {
          portal = { tile, local: this.localTile(chunk, tile), crossings: [] };
          chunk.byTile.set(tile, portal);
          chunk.portals.push(portal);
        }
        portal.crossings.push(tile + ny * this.grid.width + nx);
      };
      const addRun = (start: number, end: number) => {
        addPortal((start + end - 1) >> 1);
        // A midpoint many tiles inland can hide a bridge approach immediately
        // across the chunk boundary. Retain the bank ends of long wet-edge runs.
        if (wetEdge && end - start >= 3) { addPortal(start); addPortal(end - 1); }
      };
      if (chunk.clear && uniformOpen((sx + nx) >> 4, (sy + ny) >> 4)) {
        addRun(0, count);
        return;
      }
      let start = 0, previous = 0;
      for (let i = 0; i <= count; i++) {
        const tx = sx + ax * i;
        const ty = sy + ay * i;
        const pass = i < count && !this.grid.isStepBlockedByRailing(tx, ty, tx + nx, ty + ny) &&
          this.grid.isWalkable(tx, ty, mask, team) && this.grid.isWalkable(tx + nx, ty + ny, mask, team);
        const wet = pass && wades && (this.grid.isUnfrozenShallows(this.grid.index(tx, ty)) ||
          this.grid.isUnfrozenShallows(this.grid.index(tx + nx, ty + ny)));
        const cost = pass ? (wet ? 2 : 1) : 0;
        if (cost === previous) continue;
        if (previous) addRun(start, i);
        start = i;
        previous = cost;
      }
    };
    if (x > 0) scan(x, y, 0, 1, -1, 0, h);
    if (x + w < this.grid.width) scan(x + w - 1, y, 0, 1, 1, 0, h);
    if (y > 0) scan(x, y, 1, 0, 0, -1, w);
    if (y + h < this.grid.height) scan(x, y + h - 1, 1, 0, 0, 1, w);
    return chunk;
  }

  findPath(start: Vec2i, requested: Vec2i, mask: number, maxExpansions = this.seen.length, team?: number, smooth = true): Vec2i[] {
    const grid = this.grid;
    const goal = grid.resolveGoal(requested, mask, team);
    const sx = milliToTile(start.x), sy = milliToTile(start.y);
    if (!goal || !grid.isWalkable(sx, sy, mask, team)) return [];
    if (smooth && grid.canTravel(start, goal, grid.shortcutMask(mask), team)) return [goal];

    const layer = mask + '/' + (team ?? '*');
    if (this.disconnected?.separates(layer, grid.index(sx, sy), grid.index(milliToTile(goal.x), milliToTile(goal.y)))) return [];
    const key = `${start.x},${start.y}/${goal.x},${goal.y}/${mask}/${team ?? '*'}/${maxExpansions}/${+smooth}`;
    const cached = this.routes.get(key);
    if (cached) {
      if (cached.revision === grid.revision || !grid.changedChunksSince(cached.chunks, cached.revision)) {
        cached.revision = grid.revision;
        return cached.path.map(p => ({ ...p }));
      }
      this.routes.delete(key);
    }

    this.searchedChunks.clear();
    const path = this.search(start, goal, mask, maxExpansions, team, smooth);
    if (path.length <= MAX_CACHED_WAYPOINTS) {
      if (this.routes.size === ROUTE_CACHE_SIZE) this.routes.delete(this.routes.keys().next().value!);
      // Movement owns the returned waypoints and can consume or edit them.
      // A negative search also watches every expanded region, including blocked portals.
      this.routes.set(key, { path: path.map(p => ({ ...p })), chunks: [...this.searchedChunks], revision: grid.revision });
    }
    return path;
  }

  private search(start: Vec2i, goal: Vec2i, mask: number, maxExpansions: number, team: number | undefined, smooth: boolean): Vec2i[] {
    const grid = this.grid;
    const shortcut = grid.shortcutMask(mask);
    const layerKey = mask + '/' + (team ?? '*');
    let layer = this.layers.get(layerKey);
    if (!layer) { layer = []; this.layers.set(layerKey, layer); }
    const lookup = (tile: number): Chunk => {
      const x = tile % grid.width;
      const y = Math.floor(tile / grid.width);
      const id = this.chunkId(x, y);
      this.searchedChunks.add(id);
      const version = grid.chunkVersion(x >> 4, y >> 4);
      let chunk = layer[id];
      if (!chunk || version !== chunk.version) layer[id] = chunk = this.buildChunk(id, version, mask, team);
      return chunk;
    };

    const startTile = grid.index(milliToTile(start.x), milliToTile(start.y));
    const gx = milliToTile(goal.x);
    const gy = milliToTile(goal.y);
    const goalTile = grid.index(gx, gy);
    const first = lookup(startTile);
    const last = lookup(goalTile);
    const goalLocal = this.localTile(last, goalTile);
    const goalDistances = distancesFrom(last, goalLocal, this.floodQueue, last.byTile.get(goalTile));

    const serial = this.searchId = (this.searchId + 1) >>> 0 || 1;
    if (serial === 1) this.seen.fill(0);
    const frontier = this.frontier;
    frontier.length = 0;
    const visit = (tile: number, cost: number, parent: number) => {
      if (this.seen[tile] === serial && this.costs[tile]! <= cost) return;
      this.seen[tile] = serial;
      this.costs[tile] = cost;
      this.parent[tile] = parent;
      const h = Math.abs(tile % grid.width - gx) + Math.abs(Math.floor(tile / grid.width) - gy);
      frontier.push(tile, cost, cost + h);
    };
    visit(startTile, 0, -1);
    let expansions = 0;
    for (let node = frontier.pop(); node && expansions < maxExpansions; node = frontier.pop()) {
      const { tile, cost } = node;
      if (cost !== this.costs[tile]) continue;
      if (tile === goalTile) break;
      expansions++;
      const chunk = tile === startTile ? first : lookup(tile);
      const from = chunk.byTile.get(tile);
      // Distances within a chunk are exact. A predecessor in this same chunk
      // already relaxed every reachable portal and the goal at equal or lower
      // cost. Only its exit crossing can improve a path through this portal.
      if (tile === startTile || from?.crossings.includes(this.parent[tile]!)) {
        const local = from ? from.local : this.localTile(chunk, tile);
        const distances = distancesFrom(chunk, local, this.floodQueue, from);
        if (chunk.id === last.id) {
          const distance = localDistance(goalLocal, local, goalDistances);
          if (distance >= 0) visit(goalTile, cost + distance, tile);
        }
        for (const portal of chunk.portals) {
          if (tile === portal.tile) continue;
          const distance = localDistance(local, portal.local, distances);
          if (distance >= 0) visit(portal.tile, cost + distance, tile);
        }
      }
      if (from) for (const other of from.crossings) {
        const wet = mask !== shortcut && (grid.isUnfrozenShallows(tile) || grid.isUnfrozenShallows(other));
        visit(other, cost + (wet ? 2 : 1), tile);
      }
    }
    if (this.seen[goalTile] !== serial) {
      if (expansions < maxExpansions) {
        (this.disconnected ??= new DisconnectedRoutes(grid)).learn(layerKey, startTile, goalTile, mask, team);
      }
      return [];
    }

    const chain: number[] = [];
    for (let tile = goalTile; tile !== startTile; tile = this.parent[tile]!) chain.push(tile);
    chain.reverse();
    const points: Vec2i[] = [this.center(startTile)];
    let prev = startTile;
    let chunk = first;
    for (const tile of chain) {
      const nextChunk = lookup(tile);
      const end = this.center(tile);
      if (chunk.id === nextChunk.id && !chunk.clear && !grid.canTravel(points[points.length - 1]!, end, shortcut, team)) {
        const distances = tile === goalTile ? goalDistances : distancesFrom(chunk, this.localTile(chunk, tile), this.floodQueue, chunk.byTile.get(tile));
        if (!distances) throw new Error('Missing intra-chunk portal distances');
        let local = this.localTile(chunk, prev);
        const edges = chunk.blockedEdges;
        while (distances[local]! > 0) {
          const currentDistance = distances[local]!;
          const edgeMask = edges ? edges[local]! : 0;
          for (let dir = 0; dir < 4; dir++) {
            if (edgeMask & (1 << dir)) continue;
            const step = ADJACENT[dir]!;
            const edge = Math.max(chunk.open[local]!, chunk.open[local + step]!);
            if (distances[local + step]! < 0 || distances[local + step] !== currentDistance - edge) continue;
            local += step;
            break;
          }
          points.push({
            x: tileToMilliCenter(chunk.x + local % STRIDE - 1),
            y: tileToMilliCenter(chunk.y + Math.floor(local / STRIDE) - 1),
          });
        }
      } else if (smooth) {
        points.push(end);
      } else {
        appendCenters(points, points[points.length - 1]!, end);
      }
      prev = tile;
      chunk = nextChunk;
    }
    const end = points[points.length - 1]!;
    if (end.x !== goal.x || end.y !== goal.y) points.push(goal);
    if (!smooth) {
      if (points.length > 1 && points[0]!.x === start.x && points[0]!.y === start.y) points.shift();
      return points;
    }
    const pulled: Vec2i[] = [];
    let anchor = start;
    // The previous candidate is always visible from the anchor. Keep it when the next bends behind terrain.
    for (let i = 1; i < points.length; i++) {
      this.watchSegment(anchor, points[i]!);
      if (grid.canTravel(anchor, points[i]!, shortcut, team)) continue;
      anchor = points[i - 1]!;
      pulled.push(anchor);
    }
    pulled.push(goal);
    return pulled;
  }
}

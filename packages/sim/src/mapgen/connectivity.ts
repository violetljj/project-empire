import { BASE_CONTENT_PACK } from '@empire/data';
import { RmsLayoutError, type RmsBoard } from './board.js';

const entities = new Map(BASE_CONTENT_PACK.entities.map(d => [d.id, d]));

interface Destination {
  name: string;
  access: number[];
  pocket?: boolean;
}

// Cardinal connectivity matches a disc moving between adjacent tile centres.
// Four-connected checks cannot certify a route through a diagonal corner.
function adjacent(i: number, width: number, count: number, visit: (n: number) => void): void {
  const x = i % width;
  if (x > 0) visit(i - 1);
  if (x + 1 < width) visit(i + 1);
  if (i >= width) visit(i - width);
  if (i + width < count) visit(i + width);
}

function walkable(board: RmsBoard, i: number): boolean {
  return !board.blocked[i] && (board.map.terrain[i] !== 'deep_water' || board.bridgeDeck[i] === 1);
}

function reachable(board: RmsBoard, start: number): Uint8Array {
  const { width, elevation } = board.map;
  const count = board.blocked.length;
  const seen = new Uint8Array(count);
  if (!walkable(board, start)) return seen;
  const queue = new Int32Array(count);
  let tail = 1;
  queue[0] = start;
  seen[start] = 1;
  let level: number;
  const visit = (n: number) => {
    if (seen[n] || !walkable(board, n) || Math.abs(elevation[n]! - level) > 1) return;
    seen[n] = 1;
    queue[tail++] = n;
  };
  for (let head = 0; head < tail; head++) {
    const i = queue[head]!;
    level = elevation[i]!;
    adjacent(i, width, count, visit);
  }
  return seen;
}

/** Ships stay in four-connected deep water; an army may also traverse shallows.
 * Check the latter without trees, so chopping a woodline can never join two islands. */
function certifyArchipelago(board: RmsBoard): void {
  const { width: w, height: h, terrain, elevation, playerStarts } = board.map;
  const count = terrain.length, components = new Uint16Array(count), queue = new Int32Array(count);
  let label = 0, seas = 0;
  for (let start = 0; start < count; start++) {
    if (components[start]) continue;
    const sea = terrain[start] === 'deep_water';
    if (sea) seas++;
    components[start] = ++label;
    let tail = 1;
    queue[0] = start;
    const visit = (n: number) => {
      if (components[n] || (terrain[n] === 'deep_water') !== sea) return;
      components[n] = label;
      queue[tail++] = n;
    };
    for (let head = 0; head < tail; head++) adjacent(queue[head]!, w, count, visit);
  }
  if (seas !== 1) throw new RmsLayoutError('Island harbours do not share one open sea');
  const islands = new Set<number>();
  for (const s of playerStarts) {
    const tc = s.tileY * w + s.tileX, island = components[tc]!;
    if (islands.has(island)) throw new RmsLayoutError('Land bridge between island starts');
    islands.add(island);
    const dry = (i: number) => terrain[i] !== 'deep_water' && terrain[i] !== 'shallow_water';
    for (let dy = -2; dy <= 1; dy++) for (let dx = -2; dx <= 1; dx++) {
      const i = tc + dy * w + dx;
      if (!dry(i) || elevation[i] !== elevation[tc]) throw new RmsLayoutError('Uneven island TC');
    }
    const seen = reachable(board, tc + 3 * w);
    let farm = false;
    const launches = new Set<number>();
    let left = s.tileX, right = left, top = s.tileY, bottom = top;
    for (let t = 0; t < count; t++) if (seen[t]) {
      const x = t % w, y = Math.floor(t / w);
      left = Math.min(left, x); right = Math.max(right, x);
      top = Math.min(top, y); bottom = Math.max(bottom, y);
    }
    for (let y = Math.max(2, top - 2); y <= Math.min(h - 3, bottom + 2) && (!farm || launches.size < 8); y++) {
      for (let x = Math.max(2, left - 2); x <= Math.min(w - 3, right + 2) && (!farm || launches.size < 8); x++) {
        const i = y * w + x;
        if (launches.size < 8) {
          // Use a coastal dock's actual footprint and its exterior launch ring.
          let land = false, water = false, clear = true;
          for (let dy = -1; dy <= 1 && clear; dy++) for (let dx = -1; dx <= 1; dx++) {
            const t = i + dy * w + dx;
            if (board.blocked[t] || elevation[t]! > 1) { clear = false; break; }
            if (seen[t] && dry(t)) land = true;
            if (!dry(t)) water = true;
          }
          if (clear && water) {
            const apron: number[] = [];
            for (let d = -1; d <= 1; d++) for (const t of [i - 2 * w + d, i + 2 * w + d, i + d * w - 2, i + d * w + 2]) {
              if (seen[t] && dry(t)) land = true;
              if (terrain[t] === 'deep_water' && !board.blocked[t]) apron.push(t);
            }
            if (land) for (const t of apron) launches.add(t);
          }
        }
        if (!farm && Math.abs(x - s.tileX) <= 7 && Math.abs(y - s.tileY) <= 7 && seen[i]) {
          farm = true;
          for (let dy = -1; dy <= 1 && farm; dy++) for (let dx = -1; dx <= 1; dx++) {
            const t = i + dy * w + dx;
            if (!dry(t) || board.occupied[t] || !seen[t] || elevation[t] !== elevation[i]) { farm = false; break; }
          }
        }
      }
    }
    if (!farm || launches.size < 8) throw new RmsLayoutError(`Island ${s.playerIndex}: farm=${farm}, coastal launches=${launches.size}`);
  }
}

/** Partition unseen walkable ground only; all tiles in a component are interchangeable goals. */
function pockets(board: RmsBoard, reached: Uint8Array): Destination[] {
  const { width, elevation } = board.map;
  const count = reached.length;
  const visited = reached.slice();
  const out: Destination[] = [];
  for (let i = 0; i < count; i++) {
    if (visited[i] || !walkable(board, i)) continue;
    const access = [i];
    visited[i] = 1;
    for (let k = 0; k < access.length; k++) {
      const tile = access[k]!;
      adjacent(tile, width, count, n => {
        if (visited[n] || !walkable(board, n) || Math.abs(elevation[n]! - elevation[tile]!) > 1) return;
        visited[n] = 1;
        access.push(n);
      });
    }
    out.push({ name: 'isolated ground', access, pocket: true });
  }
  return out;
}

/** A forest can close the last tile between a small glade and the main battlefield.
 * Prove each opening touches both components before removing any trees. */
function openGlades(board: RmsBoard, missing: Destination[], reached: Uint8Array): boolean {
  const { width, elevation } = board.map;
  const openings: number[] = [];
  for (const pocket of missing) {
    if (!pocket.pocket) return false;
    let opening = -1;
    for (const tile of pocket.access) {
      adjacent(tile, width, reached.length, tree => {
        if (opening >= 0 || !board.woodland[tree] || !board.blocked[tree] || board.protected[tree] ||
            Math.abs(elevation[tree]! - elevation[tile]!) > 1) return;
        adjacent(tree, width, reached.length, outside => {
          if (reached[outside] && Math.abs(elevation[outside]! - elevation[tree]!) <= 1) opening = tree;
        });
      });
      if (opening >= 0) break;
    }
    if (opening < 0) return false;
    openings.push(opening);
  }
  for (const i of openings) board.clear(i % width, Math.floor(i / width));
  return true;
}

function destinations(board: RmsBoard): Destination[] {
  const { map } = board;
  const { width, playerStarts } = map;
  const count = board.blocked.length;
  const out: Destination[] = [];
  for (const s of playerStarts) {
    // The real TC occupies [x-2,x+1] × [y-2,y+1]; villagers spawn to its south.
    const spawn = (s.tileY + 3) * width + s.tileX;
    out.push({ name: 'TC ' + s.playerIndex, access: [spawn] });
    const exits: number[] = [];
    for (let d = -2; d < 2; d++) {
      exits.push((s.tileY - 3) * width + s.tileX + d, (s.tileY + 2) * width + s.tileX + d,
        (s.tileY + d) * width + s.tileX - 3, (s.tileY + d) * width + s.tileX + 2);
    }
    out.push({ name: 'TC perimeter ' + s.playerIndex, access: exits });
  }

  const resource = new Array<string | undefined>(count);
  for (const p of map.placements) {
    const i = p.tileY * width + p.tileX;
    if (!board.protected[i] || !board.occupied[i]) continue;
    if (!board.blocked[i]) {
      out.push({ name: p.defId, access: [i] });
      continue;
    }
    const def = entities.get(p.defId)!;
    if (def.resourceNode && (def.gatherRateMultiplierPct ?? 100) === 100) {
      resource[i] = def.resourceNode.resourceType;
      continue;
    }
    // A trade endpoint or rich deposit needs its own reachable interaction face.
    // A 2×2 market may be accessible only from its east or south side.
    const access: number[] = [];
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    for (let dx = 0; dx < w; dx++) {
      if (p.tileY > 0) access.push(i + dx - width);
      if (p.tileY + h < map.height) access.push(i + dx + h * width);
    }
    for (let dy = 0; dy < h; dy++) {
      if (p.tileX > 0) access.push(i + dy * width - 1);
      if (p.tileX + w < width) access.push(i + dy * width + w);
    }
    out.push({ name: p.defId, access: access.filter(n => !(board.protected[n] && board.blocked[n])) });
  }
  // A mine/woodline is harvestable from any exterior face. Requiring immediate
  // access to its interior would destroy the cluster to prove a false requirement.
  for (const p of map.placements) {
    const first = p.tileY * width + p.tileX;
    const kind = resource[first];
    if (kind === undefined) continue;
    resource[first] = undefined;
    const cluster = [first];
    const access: number[] = [];
    for (let head = 0; head < cluster.length; head++) {
      const i = cluster[head]!;
      adjacent(i, width, count, n => {
        if (!(board.protected[n] && board.blocked[n])) access.push(n);
        if (resource[n] === kind) {
          resource[n] = undefined;
          cluster.push(n);
        }
      });
    }
    if (access.length) out.push({ name: kind, access });
    else throw new RmsLayoutError('RMS resource cluster has no harvest face: ' + kind + ' at ' + first);
  }
  return out;
}

function brush(i: number, width: number, visit: (n: number) => void): void {
  for (let dy = -1; dy <= 1; dy++) {
    const row = i + dy * width;
    for (let dx = -1; dx <= 1; dx++) visit(row + dx);
  }
}

// Heap priority is cost first, tile index second. All costs remain exact integers.
class Frontier {
  private readonly heap: number[] = [];
  constructor(private readonly stride: number) {}
  push(tile: number, cost: number): void {
    const key = cost * this.stride + tile;
    let child = this.heap.length;
    this.heap.push(key);
    while (child > 0) {
      const parent = (child - 1) >> 1;
      if (this.heap[parent]! <= key) break;
      this.heap[child] = this.heap[parent]!;
      child = parent;
    }
    this.heap[child] = key;
  }
  pop(): number | undefined {
    if (!this.heap.length) return;
    const first = this.heap[0]!;
    const last = this.heap.pop()!;
    const size = this.heap.length;
    if (!size) return first;
    let i = 0;
    while (2 * i + 1 < size) {
      let child = 2 * i + 1;
      if (child + 1 < size && this.heap[child + 1]! < this.heap[child]!) child++;
      if (this.heap[child]! >= last) break;
      this.heap[i] = this.heap[child]!;
      i = child;
    }
    this.heap[i] = last;
    return first;
  }
}

/**
 * Grade old walkable edges and new road sections together. The two integer
 * envelopes preserve flat starts, preserve every previously traversable edge,
 * and propagate a new slope only as far as its 0..5 elevation difference.
 */
function grade(board: RmsBoard, roads: Uint8Array, original: Uint8Array): void {
  const { width, elevation, terrain, playerStarts } = board.map;
  const count = original.length;
  const lower = new Uint8Array(count);
  // A blocked trunk is still part of the hillside. Include its original
  // one-step edges and the zero-step edges of berry beds when cutting passes.
  const roots = new Uint8Array(count);
  for (const p of board.map.placements) {
    const i = p.tileY * width + p.tileX;
    if (!board.occupied[i]) continue;
    if (p.defId === 'berry_bush') roots[i] = 2;
    else if (p.defId.endsWith('_tree') || p.defId === 'bamboo_grove') roots[i] = 1;
  }
  const high: number[][] = Array.from({ length: 6 }, () => []);
  const low: number[][] = Array.from({ length: 6 }, () => []);
  function pin(i: number): void {
    if (!walkable(board, i)) return;
    const z = original[i]!;
    if (z > lower[i]!) { lower[i] = z; high[z]!.push(i); }
  }
  for (const s of playerStarts) {
    for (let dy = -6; dy <= 6; dy++) {
      for (let dx = -6; dx <= 6; dx++) {
        if (dx * dx + dy * dy <= 36) pin((s.tileY + dy) * width + s.tileX + dx);
      }
    }
  }
  for (const p of board.map.placements) {
    const i = p.tileY * width + p.tileX;
    if (board.protected[i] && board.occupied[i]) pin(i);
  }
  function edgeCost(a: number, b: number): number {
    const delta = Math.abs(original[a]! - original[b]!);
    if ((roots[a] === 2 || roots[b] === 2) && delta === 0) return 0;
    if ((roots[a] || roots[b]) && delta <= 1) return 1;
    return walkable(board, a) && walkable(board, b) && (delta <= 1 || roads[a] && roads[b]) ? 1 : 6;
  }
  for (let z = 5; z > 0; z--) {
    for (const i of high[z]!) {
      if (lower[i] !== z) continue;
      adjacent(i, width, count, n => {
        const floor = z - edgeCost(i, n);
        if (lower[n]! >= floor) return;
        lower[n] = floor;
        high[floor]!.push(n);
      });
    }
  }
  for (let i = 0; i < count; i++) {
    const z = Math.max(original[i]!, lower[i]!);
    elevation[i] = z;
    low[z]!.push(i);
  }
  for (let z = 0; z <= 5; z++) {
    for (const i of low[z]!) {
      if (elevation[i] !== z) continue;
      adjacent(i, width, count, n => {
        const ceiling = z + edgeCost(i, n);
        if (elevation[n]! <= ceiling) return;
        elevation[n] = ceiling;
        low[ceiling]!.push(n);
      });
    }
  }
  for (let i = 0; i < count; i++) {
    if (!board.protected[i] && terrain[i] === 'rock' && original[i]! - elevation[i]! >= 2) terrain[i] = 'dirt';
  }
}

/** Certify generated TC exits and protected resource access; only excavate when needed. */
export function ensureConnectivity(board: RmsBoard): void {
  if (board.template.biome === 'archipelago') return certifyArchipelago(board);
  const { width, height, terrain, elevation, seed } = board.map;
  const targets = destinations(board);
  const root = targets[0]?.access[0];
  if (root === undefined) return;
  const count = width * height;
  const seen = reachable(board, root);
  if (!seen[root]) throw new RmsLayoutError('RMS blocked starting spawn at tile ' + root);
  const missing = targets.filter(t => !t.access.some(i => seen[i]));
  missing.push(...pockets(board, seen));
  if (!missing.length || openGlades(board, missing, seen)) return;

  const original = Uint8Array.from(elevation);
  const dig = new Int32Array(count).fill(-1);
  const roughness = new Uint8Array(count);
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const i = y * width + x;
      // Seeded low-frequency variation bends equal-cost cuts around terrain patches.
      roughness[i] = ((Math.imul(x >> 2, 73) ^ Math.imul(y >> 2, 219) ^ seed) >>> 1) & 3;
      let cost = 0;
      let hard = false;
      brush(i, width, n => {
        if (board.protected[n] && board.blocked[n]) hard = true;
        else if (terrain[n] === 'deep_water' && !board.bridgeDeck[n]) {
          if (board.template.biome === 'riverlands') hard = true; // Only the template may author a ford.
          else cost += 32_768;
        }
        else if (board.blocked[n]) cost += 90;
      });
      if (!hard) dig[i] = cost;
    }
  }

  // One multi-source Dijkstra supplies every isolated destination. Excavation is
  // priced for the entire three-wide section, so an existing ford wins over new water cuts.
  const infinity = 0x7fffffff;
  const dist = new Int32Array(count).fill(infinity);
  const parent = new Int32Array(count).fill(-1);
  const frontier = new Frontier(count);
  for (let i = 0; i < count; i++) {
    if (!seen[i]) continue;
    dist[i] = 0;
    let boundary = false;
    adjacent(i, width, count, n => { if (!seen[n]) boundary = true; });
    if (boundary) frontier.push(i, 0);
  }
  for (let key = frontier.pop(); key !== undefined; key = frontier.pop()) {
    const i = key % count;
    const cost = Math.floor(key / count);
    if (cost !== dist[i]) continue;
    adjacent(i, width, count, n => {
      if (seen[n] || board.protected[n] && board.blocked[n]) return;
      const slope = Math.abs(original[i]! - original[n]!);
      const cutting = !walkable(board, n) || slope > 1;
      if (cutting && (dig[n]! < 0 || slope > 1 && dig[i]! < 0)) return;
      const extra = cutting ? 25 + dig[n]! + Math.max(slope - 1, 0) * 32 : 0;
      const next = cost + 5 + roughness[n]! + extra;
      if (next >= dist[n]!) return;
      dist[n] = next;
      parent[n] = i;
      frontier.push(n, next);
    });
  }

  const roads = new Uint8Array(count);
  const paint = (center: number) => brush(center, width, i => { roads[i] = 1; });
  let apronCost: Int32Array | undefined;
  const apronParent = new Int32Array(count).fill(-1);
  // Some shore or resource faces have a hard obstacle on either side. Extend
  // the nearest legal wide corridor with a local footpath; its brush never
  // crosses water, a protected entity, or the map edge. Build the fringe once.
  function apronCosts(): Int32Array {
    if (apronCost) return apronCost;
    const costs = dist.slice();
    const work = new Frontier(count);
    const usable = (i: number) => !(board.protected[i] && board.blocked[i]) && terrain[i] !== 'deep_water';
    for (let i = 0; i < count; i++) {
      if (dist[i] === infinity) continue;
      let border = false;
      adjacent(i, width, count, n => { if (dist[n] === infinity && usable(n)) border = true; });
      if (border) work.push(i, dist[i]!);
    }
    for (let key = work.pop(); key !== undefined; key = work.pop()) {
      const i = key % count;
      const cost = Math.floor(key / count);
      if (cost !== costs[i]) continue;
      adjacent(i, width, count, n => {
        if (dist[n] !== infinity || !usable(n)) return;
        const climb = Math.max(0, Math.abs(original[n]! - original[i]!) - 1);
        const next = cost + 5 + roughness[n]! + 90 * board.blocked[n]! + 32 * climb;
        if (next >= costs[n]!) return;
        costs[n] = next;
        apronParent[n] = i;
        work.push(n, next);
      });
    }
    apronCost = costs;
    return costs;
  }
  function approachBrush(i: number): void {
    roads[i] = 1;
    adjacent(i, width, count, n => {
      if (!board.protected[n] && terrain[n] !== 'deep_water') roads[n] = 1;
    });
  }
  for (const t of missing) {
    let last = -1;
    let face = -1;
    let bestCost = infinity;
    for (const i of t.access) {
      if (dist[i]! < bestCost) { bestCost = dist[i]!; last = i; face = -1; }
      // The side of a wide cut can expose a resource face whose centre cannot be
      // excavated without hitting the guaranteed resource itself.
      const x = i % width;
      const y = Math.floor(i / width);
      for (let by = Math.max(1, y - 1); by <= Math.min(height - 2, y + 1); by++) {
        for (let bx = Math.max(1, x - 1); bx <= Math.min(width - 2, x + 1); bx++) {
          const n = by * width + bx;
          if (dig[n]! < 0 || dist[n] === infinity) continue;
          const cost = dist[n]! + 25 + dig[n]!;
          if (cost < bestCost) { bestCost = cost; last = n; face = n; }
        }
      }
    }
    if (last < 0 && t.pocket) {
      const costs = apronCosts();
      for (const n of t.access) {
        if (costs[n]! < bestCost) { bestCost = costs[n]!; last = n; }
      }
      while (last >= 0 && apronParent[last]! >= 0) {
        const from = apronParent[last]!;
        if (!walkable(board, last)) approachBrush(last);
        if (Math.abs(original[last]! - original[from]!) > 1) { approachBrush(last); approachBrush(from); }
        last = from;
      }
    }
    if (last < 0) throw new RmsLayoutError('RMS cannot connect ' + t.name + ' near tile ' + t.access[0]);
    if (face >= 0) paint(face);
    for (let i = last; parent[i]! >= 0; i = parent[i]!) {
      const from = parent[i]!;
      if (!walkable(board, i)) paint(i);
      if (Math.abs(original[i]! - original[from]!) > 1) { paint(i); paint(from); }
    }
  }
  let needsGrading = false;
  for (let i = 0; i < count; i++) {
    if (!roads[i] || board.protected[i]) continue;
    if (board.blocked[i]) {
      if (board.woodland[i]) terrain[i] = 'dirt';
      board.clear(i % width, Math.floor(i / width));
    }
    board.woodland[i] = 0;
    if (terrain[i] === 'deep_water' && !board.bridgeDeck[i]) terrain[i] = 'shallow_water';
  }
  // Removing trees on level ground opens a route without changing any elevation.
  // Only roads that introduced a steep edge need the full terrain grading pass.
  for (let i = 0; i < count && !needsGrading; i++) {
    if (!roads[i] || !walkable(board, i)) continue;
    if (i % width && roads[i - 1] && walkable(board, i - 1) && Math.abs(original[i]! - original[i - 1]!) > 1 ||
        i >= width && roads[i - width] && walkable(board, i - width) && Math.abs(original[i]! - original[i - width]!) > 1) {
      needsGrading = true;
    }
  }
  if (needsGrading) grade(board, roads, original);
  const checked = reachable(board, root);
  const failed = targets.find(t => !t.access.some(i => checked[i]));
  // A computed, committed path must pass verification. An invariant failure
  // here indicates a repair bug and must not be hidden by a layout retry.
  if (failed) throw new Error('RMS road verification failed for ' + failed.name + ' near tile ' + failed.access[0]);
  for (let i = 0; i < count; i++) {
    if (!checked[i] && walkable(board, i)) throw new Error('RMS road left isolated ground at tile ' + i);
  }
}

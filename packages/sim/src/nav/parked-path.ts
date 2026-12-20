import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { isqrt, milliToTile } from '@empire/math';
import { clearSweep, type TravelProfile } from './clearance.js';
import type { NavGrid } from './nav-grid.js';
import { queryNeighbors, type NeighborIndex, type OrcaAgent } from './orca.js';
import { StartEnclosure } from './parked-enclosure.js';
import { PARKED_COARSE_BUDGET, PARKED_FINE_BUDGET, ParkedWorkspace, type Disc, type Portal } from './parked-workspace.js';

function passesDisc(ax: number, ay: number, dx: number, dy: number, lengthSq: number, disc: Disc): boolean {
  const px = disc.x - ax;
  const py = disc.y - ay;
  const along = px * dx + py * dy;
  // An already overlapping unit may move monotonically away from its neighbour.
  if (along <= 0) return dx !== 0 || dy !== 0 || px * px + py * py >= disc.radiusSq;
  if (along >= lengthSq) return (px - dx) ** 2 + (py - dy) ** 2 >= disc.radiusSq;
  const cross = px * dy - py * dx;
  const squared = cross * cross, threshold = disc.radiusSq * lengthSq;
  return squared > threshold || squared === threshold && (Number.isSafeInteger(threshold) ||
    BigInt(cross) ** 2n >= BigInt(disc.radiusSq) * BigInt(lengthSq));
}

const stepX = [1, -1, 0, 0, 1, 1, -1, -1];
const stepY = [0, 0, 1, -1, 1, -1, 1, -1];
const wallX = [-1000, 0, 1000, -1000, 0, 1000, -1000, 0, 1000];
const wallY = [-1000, -1000, -1000, 0, 0, 0, 1000, 1000, 1000];

// 3x3 blocked-tile mask in row order around the node. The swept segment is
// in the rectangle between the two points. If that rectangle clears a tile,
// so does its capsule. A diagonal grazing a corner still takes the exact test.
function wallEdge(walls: number, x: number, y: number, bx: number, by: number, radiusSq: number): number {
  let uncertain = 0;
  while (walls) {
    const bit = 31 - Math.clz32(walls);
    walls ^= 1 << bit;
    const l = wallX[bit]!, t = wallY[bit]!;
    const dx = Math.max(l - bx, 0, bx - l - MILLI_TILE), dy = Math.max(t - by, 0, by - t - MILLI_TILE);
    if (dx * dx + dy * dy < radiusSq) return 1; // Child itself is inside the static margin.
    const sx = Math.max(l - Math.max(x, bx), 0, Math.min(x, bx) - l - MILLI_TILE);
    const sy = Math.max(t - Math.max(y, by), 0, Math.min(y, by) - t - MILLI_TILE);
    if (sx * sx + sy * sy < radiusSq) uncertain = 2;
  }
  return uncertain;
}
const workspaces = new WeakMap<NavGrid, ParkedSearch>();
export interface ParkedAgent extends OrcaAgent { stalled?: boolean }
export interface ParkedQuery {
  includeStalled: boolean;
  blocked: boolean;
  empty: Vec2i[];
}
function comparePortals(a: Portal, b: Portal): number {
  return a.distanceSq - b.distanceSq || a.y - b.y || a.x - b.x;
}

function siftPortal(heap: Portal[], i: number, count: number): void {
  const value = heap[i]!;
  for (let child = i * 2 + 1; child < count; child = i * 2 + 1) {
    if (child + 1 < count && comparePortals(heap[child + 1]!, heap[child]!) < 0) child++;
    if (comparePortals(heap[child]!, value) >= 0) break;
    heap[i] = heap[child]!;
    i = child;
  }
  heap[i] = value;
}

/** Local detour around parked bodies; routes returned to a caller own their points. */
export function aroundParked(
  nav: NavGrid, start: OrcaAgent, goal: Vec2i, profile: TravelProfile,
  spatial: NeighborIndex, agents: ReadonlyMap<number, ParkedAgent>,
  largestRadius?: number, skipFineOnExhaustion = false, query?: ParkedQuery,
): Vec2i[] {
  if (query) query.blocked = false;
  let largest = largestRadius;
  if (largest === undefined) {
    largest = 0;
    for (const a of agents.values()) {
      if (a.layer === start.layer && (!a.moving || query?.includeStalled && a.stalled)) largest = Math.max(largest, a.radius);
    }
  }
  if (!largest) return query?.empty ?? [];
  let w = workspaces.get(nav);
  if (!w) {
    w = new ParkedSearch(nav);
    workspaces.set(nav, w);
  }
  return w.route(start, goal, profile, spatial, agents, largest, skipFineOnExhaustion, query) ?? query?.empty ?? [];
}

class ParkedSearch extends ParkedWorkspace {
  private left = 0;
  private right = 0;
  private top = 0;
  private bottom = 0;
  private visit = 0;
  private exhausted = false;
  private readonly enclosure = new StartEnclosure();
  private readonly neighbors: number[] = [];
  private readonly pocketQueue = new Uint32Array(96);
  private readonly pocketSeen: Uint32Array;
  private pocketStamp = 0;
  private sealedPocket = false;

  constructor(private readonly nav: NavGrid) {
    super(nav.width * nav.height);
    this.pocketSeen = new Uint32Array(nav.width * nav.height);
  }

  route(start: OrcaAgent, goal: Vec2i, profile: TravelProfile, spatial: NeighborIndex,
        agents: ReadonlyMap<number, ParkedAgent>, largest: number, skipFineOnExhaustion: boolean,
        out?: ParkedQuery): Vec2i[] | undefined {
    const nav = this.nav;
    const padding = 12 * MILLI_TILE;
    this.left = Math.max(0, Math.min(start.x, goal.x) - padding);
    this.right = Math.min(nav.width * MILLI_TILE - 1, Math.max(start.x, goal.x) + padding);
    this.top = Math.max(0, Math.min(start.y, goal.y) - padding);
    this.bottom = Math.min(nav.height * MILLI_TILE - 1, Math.max(start.y, goal.y) + padding);
    const { left, right, top, bottom } = this;
    const query = Math.ceil(Math.max(right - left, bottom - top) / 2) + largest + start.radius + 128;
    this.beginDiscs();
    this.visit = 0;
    let directBlocked = false;
    let minX = left, minY = top, maxX = right, maxY = bottom;
    const dx = goal.x - start.x, dy = goal.y - start.y, directSq = dx * dx + dy * dy;
    const ids = queryNeighbors(spatial, Math.floor((left + right) / 2), Math.floor((top + bottom) / 2), query, this.neighbors);
    for (const id of ids) {
      const a = agents.get(id);
      if (!a || a.id === start.id || a.layer !== start.layer || (a.moving && !(out?.includeStalled && a.stalled))) continue;
      const minimum = start.radius + a.radius;
      const endSq = (goal.x - a.x) ** 2 + (goal.y - a.y) ** 2;
      if (endSq < minimum * minimum) {
        if (out) out.blocked = true;
        return;
      }
      // Only tight docking slots need an integer square root.
      const cap = minimum + 16, capSq = cap * cap;
      const startSq = (start.x - a.x) ** 2 + (start.y - a.y) ** 2;
      const nearest = Math.min(startSq, endSq);
      const radius = nearest >= capSq ? cap : Math.max(minimum, isqrt(nearest));
      const disc = this.addDisc(id, a.x, a.y, radius, startSq);
      // Bisector portals may lie beyond the fine lattice, between two of these centres.
      minX = Math.min(minX, a.x); maxX = Math.max(maxX, a.x);
      minY = Math.min(minY, a.y); maxY = Math.max(maxY, a.y);
      if (!directBlocked && !passesDisc(start.x, start.y, dx, dy, directSq, disc)) directBlocked = true;
    }
    if (!directBlocked) return;
    const margin = profile.radius + 2 * MILLI_TILE;
    const region = nav.areaRevision(minX - margin, minY - margin, maxX + margin, maxY + margin);
    if (this.previousMiss(start.id, start, goal, profile, region)) {
      if (out) out.blocked = true;
      return;
    }
    if (!clearSweep(nav, goal, goal, profile)) return;
    for (let i = 0; i < this.discCount; i++) {
      const d = this.discs[i]!;
      const x0 = Math.max(0, milliToTile(d.x - d.radius));
      const x1 = Math.min(nav.width - 1, milliToTile(d.x + d.radius));
      const y0 = Math.max(0, milliToTile(d.y - d.radius));
      const y1 = Math.min(nav.height - 1, milliToTile(d.y + d.radius));
      for (let y = y0; y <= y1; y++) {
        for (let x = x0; x <= x1; x++) this.insert(y * nav.width + x, d);
      }
    }
    this.collectPortals();
    // A local docking fix must not drag the walker back across a whole district.
    if (nav.streetTraffic) {
      const pad = 2 * MILLI_TILE;
      let kept = 0;
      for (const p of this.portals) {
        if (p.x >= Math.min(start.x, goal.x) - pad && p.x <= Math.max(start.x, goal.x) + pad &&
            p.y >= Math.min(start.y, goal.y) - pad && p.y <= Math.max(start.y, goal.y) + pad) this.portals[kept++] = p;
      }
      this.portals.length = kept;
    }
    if (this.portals.length) {
      this.nearestPortals(start, profile, this.entrances);
      if (this.entrances.length) {
        this.nearestPortals(goal, profile, this.exits);
        for (const entry of this.entrances) {
          if (this.canPass(entry, goal, profile)) return [{ x: entry.x, y: entry.y }, goal];
          for (const exit of this.exits) {
            if (this.canPass(entry, exit, profile)) return [{ x: entry.x, y: entry.y }, { x: exit.x, y: exit.y }, goal];
          }
        }
      }
    }
    // An exhausted budget is distinct from a coarse grid that missed a narrow opening.
    if (out) out.blocked = true;
    this.sealedPocket = false;
    const coarse = this.search(160, start, goal, profile);
    if (coarse || (this.exhausted && skipFineOnExhaustion)) return coarse;
    const fine = this.sealedPocket ? undefined : this.search(40, start, goal, profile);
    if (fine) return fine;
    this.rememberMiss(start.id, start, goal, profile, region);
  }

  private clearPeople(a: Vec2i, b: Vec2i): boolean {
    const visit = ++this.visit;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const lengthSq = dx * dx + dy * dy;
    const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / MILLI_TILE));
    let tx = milliToTile(a.x);
    let ty = milliToTile(a.y);
    for (let i = 1; i <= steps; i++) {
      const nx = milliToTile(a.x + Math.trunc(dx * i / steps));
      const ny = milliToTile(a.y + Math.trunc(dy * i / steps));
      for (let y = Math.min(ty, ny); y <= Math.max(ty, ny); y++) {
        for (let x = Math.min(tx, nx); x <= Math.max(tx, nx); x++) {
          const bucket = this.bucket(y * this.nav.width + x);
          if (!bucket) continue;
          for (const disc of bucket) {
            if (disc.visit === visit) continue;
            disc.visit = visit;
            if (!passesDisc(a.x, a.y, dx, dy, lengthSq, disc)) return false;
          }
        }
      }
      tx = nx;
      ty = ny;
    }
    return true;
  }

  private canPass(a: Vec2i, b: Vec2i, profile: TravelProfile): boolean {
    return this.clearPeople(a, b) && clearSweep(this.nav, a, b, profile);
  }

  /** A disc centre crossing a tile face must fit somewhere along its full length.
   * Keep tangent points open. Rounding each obstacle interval inward can only
   * admit extra crossings, so a sealed face rules out both search resolutions. */
  private sealedFace(x: number, y: number, nx: number, ny: number, discs: Disc[], profile: TravelProfile): boolean {
    const vertical = x !== nx;
    const fixed = (vertical ? Math.max(x, nx) : Math.max(y, ny)) * MILLI_TILE;
    const start = (vertical ? y : x) * MILLI_TILE;
    const sx = vertical ? 0 : 1, sy = vertical ? 1 : 0;
    const { nav } = this;
    const { mask, team, excludedTiles, radius } = profile;
    let open = start, end = start + MILLI_TILE;
    if (!nav.isWalkable(x - sx, y - sy, mask, team, excludedTiles) ||
        !nav.isWalkable(nx - sx, ny - sy, mask, team, excludedTiles)) open += radius;
    if (!nav.isWalkable(x + sx, y + sy, mask, team, excludedTiles) ||
        !nav.isWalkable(nx + sx, ny + sy, mask, team, excludedTiles)) end -= radius;
    while (open <= end) {
      let covered = open;
      for (const d of discs) {
        const normal = fixed - (vertical ? d.x : d.y), along = vertical ? d.y : d.x;
        const spanSq = d.reachableRadiusSq - normal * normal;
        if ((open - along) ** 2 >= spanSq) continue;
        covered = Math.max(covered, along + isqrt(spanSq));
      }
      if (covered === open) return false;
      open = covered;
    }
    return true;
  }

  /** Flood a superset of continuous paths from the start before exhausting the
   * lattice on the far side of a sealed gate. A legal corner crossing with a
   * positive body radius also admits a face crossing through its adjacent tile. */
  private inSealedPocket(start: Vec2i, goal: Vec2i, profile: TravelProfile): boolean {
    if (!profile.radius) return false;
    const { nav, pocketSeen: seen, pocketQueue: queue } = this;
    if (++this.pocketStamp > 0xffffffff) { seen.fill(0); this.pocketStamp = 1; }
    const stamp = this.pocketStamp, width = nav.width;
    const tx = milliToTile(start.x), ty = milliToTile(start.y);
    const home = ty * width + tx, target = milliToTile(goal.y) * width + milliToTile(goal.x);
    const left = milliToTile(this.left), right = milliToTile(this.right);
    const top = milliToTile(this.top), bottom = milliToTile(this.bottom);
    queue[0] = home;
    seen[home] = stamp;
    for (let head = 0, tail = 1; head < tail; head++) {
      const id = queue[head]!;
      if (id === target) return false;
      const x = id % width, y = Math.floor(id / width);
      const discs = this.bucket(id);
      for (let i = 0; i < 4; i++) {
        const nx = x + stepX[i]!, ny = y + stepY[i]!;
        const next = ny * width + nx;
        if (nx < left || nx > right || ny < top || ny > bottom || seen[next] === stamp) continue;
        if (!nav.isWalkable(nx, ny, profile.mask, profile.team, profile.excludedTiles)) {
          seen[next] = stamp;
          continue;
        }
        if (discs && this.sealedFace(x, y, nx, ny, discs, profile)) continue;
        if (tail === queue.length) return false; // A large open area is inconclusive.
        seen[next] = stamp;
        queue[tail++] = next;
      }
    }
    return true;
  }

  // A rotated formation's narrow passages follow the adjoining discs' bisectors.
  private collectPortals(): void {
    const nav = this.nav;
    for (let i = 0; i < this.discCount; i++) {
      const a = this.discs[i]!;
      const reach = a.radius + 350;
      const visit = ++this.visit;
      for (let y = milliToTile(a.y - reach); y <= milliToTile(a.y + reach); y++) {
        for (let x = milliToTile(a.x - reach); x <= milliToTile(a.x + reach); x++) {
          const bucket = this.bucket(y * nav.width + x);
          if (!bucket) continue;
          for (const b of bucket) {
            if (b.id <= a.id || b.visit === visit) continue;
            b.visit = visit;
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const squared = dx * dx + dy * dy;
            const inner = a.radius + b.radius, outer = inner + 351;
            if (squared < inner * inner || squared >= outer * outer) continue;
            const separation = isqrt(squared);
            const gap = separation - a.radius - b.radius;
            const offset = a.radius + Math.trunc(gap / 2);
            const p = this.portalPool[this.portals.length] ??= { x: 0, y: 0, distanceSq: 0 };
            p.x = a.x + Math.trunc(dx * offset / separation);
            p.y = a.y + Math.trunc(dy * offset / separation);
            this.portals.push(p);
          }
        }
      }
    }
  }

  private nearestPortals(origin: Vec2i, profile: TravelProfile, out: Vec2i[]): void {
    out.length = 0;
    // Pop only as far as the eighth visible portal. The tail keeps all points
    // in the same buffer for the second ranking from the opposite endpoint.
    const heap = this.portals;
    for (const p of heap) p.distanceSq = (p.x - origin.x) ** 2 + (p.y - origin.y) ** 2;
    let count = heap.length;
    for (let i = (count >> 1) - 1; i >= 0; i--) siftPortal(heap, i, count);
    while (count && out.length < 8) {
      const p = heap[0]!;
      if (this.canPass(origin, p, profile)) out.push(p);
      heap[0] = heap[--count]!;
      heap[count] = p;
      if (count > 1) siftPortal(heap, 0, count);
    }
  }

  private openEdges(tx: number, ty: number, key: number, profile: TravelProfile): number {
    const { nav, step } = this;
    if (this.clearanceGen[key] === this.edgeStamp) return this.clearanceFlags[key]!;
    let flags = 1; // evaluated
    // A short edge stays in this 3x3 tile neighborhood. Collect the disc
    // list once per tile; the exact sweep below stays directed child -> parent.
    let nearby = this.nearTiles[key];
    if (nearby) nearby.length = 0;
    const minX = tx * MILLI_TILE - step, maxX = (tx + 1) * MILLI_TILE - 1 + step;
    const minY = ty * MILLI_TILE - step, maxY = (ty + 1) * MILLI_TILE - 1 + step;
    const visit = ++this.visit;
    for (let y = Math.max(0, ty - 1); y <= Math.min(nav.height - 1, ty + 1); y++) {
      for (let x = Math.max(0, tx - 1); x <= Math.min(nav.width - 1, tx + 1); x++) {
        const bucket = this.bucket(y * nav.width + x);
        if (!bucket) continue;
        for (const disc of bucket) {
          if (disc.visit === visit) continue;
          disc.visit = visit;
          const dx = Math.max(minX - disc.x, 0, disc.x - maxX);
          const dy = Math.max(minY - disc.y, 0, disc.y - maxY);
          if (dx * dx + dy * dy < disc.radiusSq) {
            if (!nearby) this.nearTiles[key] = nearby = [];
            nearby.push(disc);
          }
        }
      }
    }
    if (!nearby?.length) flags |= 2;
    flags |= this.terrainFlag(nav, tx, ty, key, profile);
    this.clearanceGen[key] = this.edgeStamp;
    this.clearanceFlags[key] = flags;
    return flags;
  }

  private search(step: number, start: Vec2i, goal: Vec2i, profile: TravelProfile): Vec2i[] | undefined {
    this.beginEdges(step);
    this.exhausted = false;
    const { nav, left, right, top, bottom, candidate, p, risks, offsets } = this;
    // Search backwards from the exact slot. A vacant slot sealed by occupied
    // ranks then exhausts its small interior instead of exploring the entire map.
    const x0 = goal.x - step * Math.floor((goal.x - left) / step);
    const y0 = goal.y - step * Math.floor((goal.y - top) / step);
    const width = 1 + Math.floor((right - x0) / step);
    const height = 1 + Math.floor((bottom - y0) / step);
    if (width <= 0 || height <= 0) return;
    const targetX = Math.round((start.x - x0) / step);
    const targetY = Math.round((start.y - y0) / step);
    // These are the only lattice nodes that can terminate a search. A unit
    // boxed into an obstacle may have no legal first segment to any of them.
    let canEnter = false;
    for (let y = Math.max(0, targetY - 2); !canEnter && y <= Math.min(height - 1, targetY + 2); y++) {
      for (let x = Math.max(0, targetX - 2); x <= Math.min(width - 1, targetX + 2); x++) {
        candidate.x = x0 + x * step; candidate.y = y0 + y * step;
        if (this.canPass(start, candidate, profile)) { canEnter = true; break; }
      }
    }
    if (!canEnter) return;
    const shift = 32 - Math.clz32(width - 1), stride = 2 ** shift, xMask = stride - 1;
    const home = ((goal.y - y0) / step) * stride + (goal.x - x0) / step;
    offsets[0] = 1; offsets[1] = -1; offsets[2] = stride; offsets[3] = -stride;
    offsets[4] = stride + 1; offsets[5] = 1 - stride; offsets[6] = stride - 1; offsets[7] = -1 - stride;
    const { parents: dense, heads, sparse } = this.begin(stride * height, width, height, targetX, targetY);
    if (dense) dense[home] = 9;
    else sparse.set(home, 9);
    this.push(home, 0);
    let entries = 1;
    let priority = 0;
    const budget = step === 160 ? PARKED_COARSE_BUDGET : PARKED_FINE_BUDGET;
    const stepSq = step * step;
    const margin = step + profile.radius, radiusSq = profile.radius * profile.radius;
    this.beginTerrain(nav, profile, Math.ceil(margin / MILLI_TILE));
    // A few isolated bodies usually yield a cheap coarse detour. Defer the
    // face flood to the fine pass there; crowded formations justify it sooner.
    const checkPocket = step === 40 || this.discCount >= 8;
    for (let expanded = 0; entries > 0 && expanded < budget; expanded++) {
      if (expanded === 256 && checkPocket && this.inSealedPocket(start, goal, profile)) {
        this.sealedPocket = true;
        return;
      }
      if (expanded === 512 && step === 40 &&
          this.enclosure.sealed(nav, this, profile, x0, y0, targetX, targetY, width, height, step, goal)) return;
      while (!heads[priority]) priority++;
      const slot = heads[priority]!;
      const id = this.nodes[slot]!;
      heads[priority] = this.next[slot]!;
      entries--;
      const x = id & xMask, y = id >>> shift;
      p.x = x0 + x * step;
      p.y = y0 + y * step;
      if (Math.abs(x - targetX) <= 2 && Math.abs(y - targetY) <= 2 && this.canPass(start, p, profile)) {
        const path = this.path;
        path.length = 0;
        let anchor: Vec2i = start;
        let prevX = p.x, prevY = p.y;
        for (let node = id; node !== home;) {
          const edge = dense ? dense[node]! : sparse.get(node)!;
          node -= offsets[edge - 1]!;
          candidate.x = x0 + (node & xMask) * step;
          candidate.y = y0 + (node >>> shift) * step;
          if (!this.canPass(anchor, candidate, profile)) {
            anchor = this.bendPool[path.length] ??= { x: 0, y: 0 };
            anchor.x = prevX; anchor.y = prevY;
            path.push(anchor);
          }
          prevX = candidate.x; prevY = candidate.y;
        }
        path.push(goal);
        // The search can skirt individual scallops of a long occupied rank. A
        // farther corner can be visible even when an intermediate scallop is not.
        const corners: Vec2i[] = [];
        anchor = start;
        for (let first = 0; first < path.length;) {
          let last = path.length - 1;
          while (last > first && !this.canPass(anchor, path[last]!, profile)) last--;
          anchor = path[last]!;
          corners.push(anchor === goal ? goal : { x: anchor.x, y: anchor.y });
          first = last + 1;
        }
        return corners;
      }
      let available = 255;
      if (dense) {
        const up = id - stride, down = id + stride;
        available = (dense[id + 1] ? 0 : 1) | (dense[id - 1] ? 0 : 2) |
          (dense[down] ? 0 : 4) | (dense[up] ? 0 : 8) |
          (dense[down + 1] ? 0 : 16) | (dense[up + 1] ? 0 : 32) |
          (dense[down - 1] ? 0 : 64) | (dense[up - 1] ? 0 : 128);
      }
      if (x === 0) available &= ~(2 | 64 | 128);
      if (x === width - 1) available &= ~(1 | 16 | 32);
      if (y === 0) available &= ~(8 | 32 | 128);
      if (y === height - 1) available &= ~(4 | 16 | 64);
      if (!available) continue;
      const tx = milliToTile(p.x), ty = milliToTile(p.y), tile = ty * nav.width + tx;
      const clear = this.openEdges(tx, ty, tile, profile);
      const localX = p.x - tx * MILLI_TILE, localY = p.y - ty * MILLI_TILE;
      let walls = clear >>> 3;
      let testTerrain = !(clear & 4);
      if (walls) {
        const columns = 0x092 | (localX < margin ? 0x049 : 0) | (localX > MILLI_TILE - margin ? 0x124 : 0);
        const rows = 0x038 | (localY < margin ? 0x007 : 0) | (localY > MILLI_TILE - margin ? 0x1c0 : 0);
        walls &= columns & rows;
        testTerrain = walls !== 0;
      }
      let riskCount = 0;
      if (!(clear & 2)) for (const disc of this.nearTiles[tile]!) {
        // Distance to the bounding square of all eight edges rejects only
        // discs that every segment clears (tangency is allowed).
        const dx = Math.max(0, Math.abs(disc.x - p.x) - step);
        const dy = Math.max(0, Math.abs(disc.y - p.y) - step);
        if (dx * dx + dy * dy < disc.radiusSq) risks[riskCount++] = disc;
      }
      neighbor: while (available) {
        const n = 31 - Math.clz32(available & -available);
        available &= available - 1;
        const dx = stepX[n]!, dy = stepY[n]!;
        const nx = x + dx;
        const ny = y + dy;
        const child = id + offsets[n]!;
        if (!dense && sparse.has(child)) continue;
        if (riskCount || testTerrain) {
          const ex = dx * step, ey = dy * step, edgeSq = n < 4 ? stepSq : 2 * stepSq;
          candidate.x = p.x + ex;
          candidate.y = p.y + ey;
          for (let i = 0; i < riskCount; i++) {
            if (!passesDisc(candidate.x, candidate.y, -ex, -ey, edgeSq, risks[i]!)) continue neighbor;
          }
          if (testTerrain) {
            const state = walls ? wallEdge(walls, localX, localY, localX + dx * step, localY + dy * step, radiusSq) : 2;
            if (state === 1) { this.reject(child); continue; }
            if (state === 2 && !clearSweep(nav, candidate, p, profile)) continue;
          }
        }
        if (dense) dense[child] = n + 1;
        else sparse.set(child, n + 1);
        const rank = Math.abs(nx - targetX) + Math.abs(ny - targetY);
        this.push(child, rank);
        priority = Math.min(priority, rank);
        entries++;
      }
    }
    this.exhausted = entries > 0;
  }
}

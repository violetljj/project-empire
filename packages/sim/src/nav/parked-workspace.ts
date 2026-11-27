import type { Vec2i } from '@empire/contracts';
import type { NavGrid } from './nav-grid.js';
import type { TravelProfile } from './clearance.js';

export const PARKED_FINE_BUDGET = 16384;
export const PARKED_COARSE_BUDGET = 8192;

export interface Disc extends Vec2i {
  id: number;
  radius: number;
  radiusSq: number;
  reachableRadiusSq: number;
  visit: number;
}

export interface Portal extends Vec2i {
  distanceSq: number;
}

interface FailedSearch {
  id: number;
  startX: number;
  startY: number;
  goalX: number;
  goalY: number;
  mask: number;
  team?: number;
  radius: number;
  revision: number;
  discs: number[];
}

function nextStamp(stamp: number, stamps: Uint32Array): number {
  if (stamp < 0xffffffff) return stamp + 1;
  stamps.fill(0);
  return 1;
}

/** Per-nav scratch. Bucket tops and links use zero as the empty sentinel,
 * so equal-priority nodes are popped last-in, first-out. */
export class ParkedWorkspace {
  private dense = new Uint8Array(0);
  parents?: Uint8Array;
  private lastDense = false;
  private used = 0;
  private rejected = 0;
  heads = new Uint32Array(0);
  readonly sparse = new Map<number, number>();
  // At most eight insertions per expansion, plus the home node and sentinel.
  nodes = new Uint32Array(0);
  next = new Uint32Array(0);
  readonly discs: Disc[] = [];
  discCount = 0;
  private readonly cellGen: Uint32Array;
  private cellStamp = 0;
  private readonly cells: Array<Disc[] | undefined> = [];
  readonly clearanceGen: Uint32Array;
  readonly clearanceFlags: Uint16Array;
  readonly nearTiles: Array<Disc[] | undefined> = [];
  edgeStamp = 0;
  step = 0;
  readonly risks: Disc[] = [];
  readonly offsets = new Int32Array(8);
  readonly p: Vec2i = { x: 0, y: 0 };
  readonly candidate: Vec2i = { x: 0, y: 0 };
  readonly path: Vec2i[] = [];
  readonly bendPool: Vec2i[] = [];
  readonly portalPool: Portal[] = [];
  readonly portals: Portal[] = [];
  readonly entrances: Vec2i[] = [];
  readonly exits: Vec2i[] = [];
  private readonly terrainGen: Uint32Array;
  private readonly terrainFlags: Uint16Array;
  private terrainStamp = 0;
  private terrainRevision = -1;
  private mask = -1;
  private team?: number;
  private pad = -1;
  private pointProfile = false;
  private readonly failures: Array<FailedSearch | undefined> = [];

  constructor(tiles = 0) {
    this.cellGen = new Uint32Array(tiles);
    this.clearanceGen = new Uint32Array(tiles);
    this.clearanceFlags = new Uint16Array(tiles);
    this.terrainGen = new Uint32Array(tiles);
    this.terrainFlags = new Uint16Array(tiles);
  }

  beginDiscs(): void {
    this.discCount = 0;
    this.cellStamp = nextStamp(this.cellStamp, this.cellGen);
    this.portals.length = 0;
  }

  addDisc(id: number, x: number, y: number, radius: number, startSq: number): Disc {
    const index = this.discCount++;
    const d = this.discs[index] ??= { id, x, y, radius, radiusSq: 0, reachableRadiusSq: 0, visit: 0 };
    d.id = id; d.x = x; d.y = y; d.radius = radius;
    d.radiusSq = radius * radius; d.visit = 0;
    d.reachableRadiusSq = Math.min(startSq, d.radiusSq);
    return d;
  }

  insert(key: number, disc: Disc): void {
    const bucket = this.cells[key] ??= [];
    if (this.cellGen[key] !== this.cellStamp) {
      bucket.length = 0;
      this.cellGen[key] = this.cellStamp;
    }
    bucket.push(disc);
  }

  bucket(key: number): Disc[] | undefined {
    return this.cellGen[key] === this.cellStamp ? this.cells[key] : undefined;
  }

  beginEdges(step: number): void {
    this.step = step;
    this.edgeStamp = nextStamp(this.edgeStamp, this.clearanceGen);
  }

  /** The unconditional terrain test depends on the margin in whole tiles, not
   * the sub-tile edge length. Mutable per-order exclusions are never cached. */
  beginTerrain(nav: NavGrid, profile: TravelProfile, pad: number): void {
    // Zero-radius agents use the tile raycast, including corner crossings.
    const pointProfile = profile.radius === 0;
    if (this.terrainRevision === nav.revision && this.mask === profile.mask &&
        this.team === profile.team && this.pad === pad && this.pointProfile === pointProfile) return;
    this.terrainStamp = nextStamp(this.terrainStamp, this.terrainGen);
    this.terrainRevision = nav.revision; this.mask = profile.mask;
    this.team = profile.team; this.pad = pad; this.pointProfile = pointProfile;
  }

  terrainFlag(nav: NavGrid, tx: number, ty: number, key: number, profile: TravelProfile): number {
    if (!profile.excludedTiles && this.terrainGen[key] === this.terrainStamp) return this.terrainFlags[key]!;
    const pad = this.pad;
    let flag = 4;
    let bit = 1;
    scan: for (let y = ty - pad; y <= ty + pad; y++) {
      for (let x = tx - pad; x <= tx + pad; x++) {
        if (!nav.isWalkable(x, y, profile.mask, profile.team, profile.excludedTiles)) {
          if (pad !== 1 || !profile.radius) { flag = 0; break scan; }
          flag = (flag & ~4) | (bit << 3);
        }
        bit <<= 1;
      }
    }
    if (!profile.excludedTiles) {
      this.terrainGen[key] = this.terrainStamp;
      this.terrainFlags[key] = flag;
    }
    return flag;
  }

  // Bounded direct-mapped memo. A collision just replaces an old unit's miss.
  // Compare the actual sorted disc inputs, so a departing blocker, changed
  // margin or topology edit wakes a unit even with a warm planner workspace.
  previousMiss(id: number, start: Vec2i, goal: Vec2i, p: TravelProfile, revision: number): boolean {
    const f = this.failures[id & 63];
    if (p.excludedTiles || !f || f.id !== id || f.startX !== start.x || f.startY !== start.y ||
        f.goalX !== goal.x || f.goalY !== goal.y || f.mask !== p.mask || f.team !== p.team ||
        f.radius !== p.radius || f.revision !== revision || f.discs.length !== this.discCount * 4) return false;
    for (let i = 0; i < this.discCount; i++) {
      const d = this.discs[i]!, k = i * 4;
      if (d.id !== f.discs[k] || d.x !== f.discs[k + 1] || d.y !== f.discs[k + 2] || d.radius !== f.discs[k + 3]) return false;
    }
    return true;
  }

  rememberMiss(id: number, start: Vec2i, goal: Vec2i, p: TravelProfile, revision: number): void {
    if (p.excludedTiles) return;
    const f = this.failures[id & 63] ??= {
      id, startX: 0, startY: 0, goalX: 0, goalY: 0, mask: 0, radius: 0, revision, discs: [],
    };
    f.id = id; f.startX = start.x; f.startY = start.y; f.goalX = goal.x; f.goalY = goal.y;
    f.mask = p.mask; f.team = p.team; f.radius = p.radius; f.revision = revision;
    f.discs.length = this.discCount * 4;
    for (let i = 0; i < this.discCount; i++) {
      const d = this.discs[i]!, k = i * 4;
      f.discs[k] = d.id; f.discs[k + 1] = d.x; f.discs[k + 2] = d.y; f.discs[k + 3] = d.radius;
    }
  }

  begin(area: number, width: number, height: number, targetX: number, targetY: number) {
    if (!this.nodes.length) {
      this.nodes = new Uint32Array(8 * PARKED_FINE_BUDGET + 2);
      this.next = new Uint32Array(this.nodes.length);
    }
    if (this.lastDense) {
      for (let i = 1; i <= this.used; i++) this.dense[this.nodes[i]!] = 0;
      for (let i = 1; i <= this.rejected; i++) this.dense[this.nodes[this.nodes.length - i]!] = 0;
    }
    // Only one parent direction byte per lattice node. Very large diagonal
    // orders keep the bounded visited subset instead of indexing the whole map.
    this.lastDense = area <= 4_194_304;
    if (this.lastDense && this.dense.length < area) this.dense = new Uint8Array(2 ** (32 - Math.clz32(area - 1)));
    this.parents = this.lastDense ? this.dense : undefined;
    if (!this.lastDense) this.sparse.clear();
    // The farthest lattice corner gives the exact maximum Manhattan rank,
    // including when rounding puts the target outside either lattice edge.
    const ranks = 1 + Math.max(targetX, width - 1 - targetX) + Math.max(targetY, height - 1 - targetY);
    if (this.heads.length < ranks) this.heads = new Uint32Array(ranks);
    else this.heads.fill(0, 0, ranks);
    this.used = 0;
    this.rejected = 0;
    return this;
  }

  reject(node: number): void {
    // Nodes fully inside static clearance cannot be a predecessor of any edge.
    // Each expansion discovers at most eight new nodes, including these rejects.
    if (this.parents) {
      this.dense[node] = 10;
      this.nodes[this.nodes.length - ++this.rejected] = node;
    } else this.sparse.set(node, 10);
  }

  push(node: number, rank: number): void {
    const slot = ++this.used;
    this.nodes[slot] = node;
    this.next[slot] = this.heads[rank]!;
    this.heads[rank] = slot;
  }
}

import type { PlayerStartSlot } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';

interface Patch {
  id: string;
  kind: number;
  count: number;
  inner: number;
  outer: number;
}

// Every tile in the patch, including its tails, must be inside its TC's annulus.
const PATCHES: readonly Patch[] = [
  { id: 'sheep',      kind: 1,  count: 4, inner: 4,  outer: 6 },
  { id: 'berry_bush', kind: 2,  count: 5, inner: 6,  outer: 10 },
  { id: 'wood',       kind: 4,  count: 8, inner: 7,  outer: 13 },
  { id: 'gold_mine',  kind: 8,  count: 7, inner: 8,  outer: 13 },
  { id: 'wood',       kind: 4,  count: 8, inner: 7,  outer: 13 },
  { id: 'stone_mine', kind: 16, count: 5, inner: 10, outer: 16 },
  { id: 'deer',       kind: 32, count: 4, inner: 9,  outer: 15 },
  { id: 'gold_mine',  kind: 8,  count: 4, inner: 15, outer: 22 },
];
// Same squared-distance and row-major tie order as the exhaustive annulus search.
const NEAR_IDEAL = Array.from({ length: 49 }, (_, i) => ({ dx: i % 7 - 3, dy: Math.floor(i / 7) - 3 }))
  .filter(d => d.dx * d.dx + d.dy * d.dy <= 9)
  .sort((a, b) => a.dx * a.dx + a.dy * a.dy - b.dx * b.dx - b.dy * b.dy || a.dy - b.dy || a.dx - b.dx);
const AX = [1, 0, -1, 0] as const;
const AY = [0, 1, 0, -1] as const;
interface Node { id: string; tile: number }
const SOLID = new Set(BASE_CONTENT_PACK.entities.filter(e => e.footprint.blocksMovement).map(e => e.id));

// Counts per eight-tree woodline. Every TC in this biome gets the same quantity
// of each species, so their different wood yields never bias a starting seat.
const WOODLINES: Record<string, { oak: number; palm: number }> = {
  temperate: { oak: 4, palm: 0 },
  forest: { oak: 1, palm: 0 },
  golden_highland: { oak: 3, palm: 0 },
  riverlands: { oak: 5, palm: 2 },
  alpine: { oak: 8, palm: 0 },
  desert: { oak: 0, palm: 8 },
};

/** Work on a provisional board. Nothing gets committed unless every TC can harvest every patch. */
class ResourceLayout {
  readonly nodes: Node[] = [];
  readonly reserved: Uint8Array;
  private readonly used: Uint8Array;
  private readonly solid: Uint8Array;
  private readonly halo: Uint8Array;
  private readonly visits: Int32Array;
  private readonly parents: Int32Array;
  private readonly faces: Uint16Array;
  private readonly queue: Int32Array;
  private readonly groups: Array<{ start: PlayerStartSlot; nodes: number[] }> = [];
  private generation = 0;
  private readonly w: number;
  private readonly h: number;

  constructor(private readonly board: RmsBoard) {
    const { map } = board;
    this.w = map.width;
    this.h = map.height;
    const size = map.width * map.height;
    this.used = board.occupied.slice();
    this.solid = board.blocked.slice();
    this.reserved = board.reserved.slice();
    this.halo = new Uint8Array(size);
    this.visits = new Int32Array(size);
    this.parents = new Int32Array(size);
    this.faces = new Uint16Array(size);
    this.queue = new Int32Array(size);
  }

  private neighbor(t: number, d: number): number {
    const x = t % this.w + AX[d]!;
    const y = Math.floor(t / this.w) + AY[d]!;
    return x < 0 || y < 0 || x >= this.w || y >= this.h ? -1 : y * this.w + x;
  }

  private free(s: PlayerStartSlot, p: Patch, x: number, y: number): boolean {
    if (x < 0 || x >= this.w || y < 0 || y >= this.h) return false;
    const ds = (x - s.tileX) ** 2 + (y - s.tileY) ** 2;
    if (ds < p.inner * p.inner || ds > p.outer * p.outer) return false;
    const t = y * this.w + x;
    const ground = this.board.map.terrain[t];
    return !this.used[t] && !this.reserved[t] && !this.board.blocked[t] && !(this.halo[t]! & p.kind)
      && ground !== 'shallow_water' && ground !== 'deep_water';
  }

  private pattern(s: PlayerStartSlot, p: Patch, anchor: number, orientation: number): number[] {
    const x = anchor % this.w;
    const y = Math.floor(anchor / this.w);
    const arm = (orientation + 1) % 4;
    const nodes: number[] = [];
    // Two short touching strips. Even the inside of a seven-tile vein has an exposed face.
    for (let i = 0; i < p.count; i++) {
      const across = Math.floor(i / 2) - Math.floor((p.count - 1) / 4);
      const depth = i % 2;
      const nx = x + AX[orientation]! * across + AX[arm]! * depth;
      const ny = y + AY[orientation]! * across + AY[arm]! * depth;
      if (!this.free(s, p, nx, ny)) return [];
      nodes.push(ny * this.w + nx);
    }
    return nodes;
  }

  /** A curved strip can fit between reservations when a compact rectangle cannot. */
  private grow(s: PlayerStartSlot, p: Patch, first: number, orientation: number): number[] {
    const nodes = [first];
    for (let head = 0; head < nodes.length && nodes.length < p.count; head++) {
      for (let k = 0; k < 4 && nodes.length < p.count; k++) {
        const next = this.neighbor(nodes[head]!, (k + orientation) % 4);
        if (next < 0 || nodes.includes(next)) continue;
        if (this.free(s, p, next % this.w, Math.floor(next / this.w))) nodes.push(next);
      }
    }
    return nodes.length === p.count ? nodes : [];
  }

  /** A connected solid patch cannot cut off formerly walkable ground if all its
   * exposed neighboring cells are still in the spawn component after stamping it. */
  private connect(s: PlayerStartSlot, nodes: readonly number[], final = false): boolean {
    const touched: number[] = [];
    const access: number[] = [];
    const blocking = this.solid[nodes[0]!] === 1;
    for (let i = 0; i < nodes.length; i++) {
      // Herd animals are themselves valid standing cells. A mine needs an exposed face.
      for (let d = blocking ? 0 : -1; d < 4; d++) {
        const n = d < 0 ? nodes[i]! : this.neighbor(nodes[i]!, d);
        if (n < 0 || this.solid[n] || this.board.map.terrain[n] === 'deep_water') continue;
        if (!this.faces[n]) touched.push(n);
        this.faces[n] = this.faces[n]! | (1 << i);
      }
    }
    let wanted = (1 << nodes.length) - 1;
    let boundary = blocking ? touched.length : 0;
    const root = (s.tileY + 3) * this.w + s.tileX;
    const generation = ++this.generation;
    let tail = 1;
    this.queue[0] = root;
    this.visits[root] = generation;
    this.parents[root] = -1;
    for (let head = 0; head < tail && (wanted || boundary > 0); head++) {
      const tile = this.queue[head]!;
      if (blocking && this.faces[tile]) boundary--;
      const serviced = this.faces[tile]! & wanted;
      if (serviced) {
        wanted &= ~serviced;
        access.push(tile);
      }
      for (let d = 0; d < 4; d++) {
        const n = this.neighbor(tile, d);
        if (n < 0 || this.visits[n] === generation || this.solid[n] ||
            this.board.map.terrain[n] === 'deep_water' ||
            Math.abs(this.board.map.elevation[n]! - this.board.map.elevation[tile]!) > 1) continue;
        this.visits[n] = generation;
        this.parents[n] = tile;
        this.queue[tail++] = n;
      }
    }
    for (const tile of touched) this.faces[tile] = 0;
    if (wanted || boundary > 0) return false;
    // Provisional routes may be rerouted by another player's gold or woodland.
    // Keep the actual harvest face free now and reserve its complete path once all berths are known.
    for (const face of access) {
      this.reserved[face] = 1;
      if (final) for (let t = face; t >= 0; t = this.parents[t]!) this.reserved[t] = 1;
    }
    return true;
  }

  private tryAnchor(s: PlayerStartSlot, p: Patch, tile: number, orientation: number, flexible: boolean): boolean {
    for (let i = 0; i < 4; i++) {
      const dir = (orientation + i) % 4;
      const nodes = flexible ? this.grow(s, p, tile, dir) : this.pattern(s, p, tile, dir);
      if (!nodes.length) continue;
      const blocking = p.id === 'wood' || SOLID.has(p.id);
      if (blocking) for (const t of nodes) this.solid[t] = 1;
      if (!this.connect(s, nodes)) {
        if (blocking) for (const t of nodes) this.solid[t] = 0;
        continue;
      }
      this.groups.push({ start: s, nodes });
      const recipe = WOODLINES[this.board.template.biome] ?? WOODLINES.temperate!;
      for (let j = 0; j < nodes.length; j++) {
        const t = nodes[j]!;
        this.used[t] = 1;
        const species = (5 * j + dir) % 8;
        const id = p.id === 'wood'
          ? (species < recipe.oak ? 'oak_tree' : species < recipe.oak + recipe.palm ? 'palm_tree' : 'pine_tree')
          : p.id;
        this.nodes.push({ id, tile: t });
        for (let d = 0; d < 4; d++) {
          const n = this.neighbor(t, d);
          if (n >= 0) this.halo[n] = this.halo[n]! | p.kind;
        }
      }
      return true;
    }
    return false;
  }

  place(s: PlayerStartSlot, p: Patch, bearing: number, orientation: number): boolean {
    const radius = Math.floor((p.inner + p.outer) / 2);
    const idealX = s.tileX + Math.trunc(radius * cosDegMilli(bearing) / 1000);
    const idealY = s.tileY + Math.trunc(radius * sinDegMilli(bearing) / 1000);
    const starts = this.board.map.playerStarts;
    const separate = starts.every(other => s === other ||
      (s.tileX - other.tileX) ** 2 + (s.tileY - other.tileY) ** 2 > (2 * p.outer) ** 2);
    if (separate) {
      for (const { dx, dy } of NEAR_IDEAL) {
        const x = idealX + dx;
        const y = idealY + dy;
        if (this.free(s, p, x, y) && this.tryAnchor(s, p, y * this.w + x, orientation, false)) return true;
      }
    }
    const candidates: Array<{ tile: number; score: number }> = [];
    for (let y = Math.max(0, s.tileY - p.outer); y <= Math.min(this.h - 1, s.tileY + p.outer); y++) {
      for (let x = Math.max(0, s.tileX - p.outer); x <= Math.min(this.w - 1, s.tileX + p.outer); x++) {
        if (!this.free(s, p, x, y)) continue;
        let enemySq = this.w * this.w + this.h * this.h;
        for (const other of starts) {
          if (s !== other) enemySq = Math.min(enemySq, (x - other.tileX) ** 2 + (y - other.tileY) ** 2);
        }
        // Prefer our side of an overlapping annulus, without excluding legal small-map placements.
        const homeSq = (x - s.tileX) ** 2 + (y - s.tileY) ** 2;
        const score = (x - idealX) ** 2 + (y - idealY) ** 2 + 3 * Math.max(0, homeSq - enemySq);
        candidates.push({ tile: y * this.w + x, score });
      }
    }
    candidates.sort((a, b) => a.score - b.score || a.tile - b.tile);
    for (const flexible of [false, true]) {
      for (const { tile } of candidates) {
        if (this.tryAnchor(s, p, tile, orientation, flexible)) return true;
      }
    }
    return false;
  }

  canServiceAll(): boolean {
    return this.groups.every(g => this.connect(g.start, g.nodes, true));
  }

  commit(): void {
    for (const { id, tile } of this.nodes) {
      if (!this.board.place(id, tile % this.w, Math.floor(tile / this.w), true)) {
        throw new Error(`RMS resource reservation changed before commit at tile ${tile}`);
      }
    }
    // The neutral ecological pass cannot merge two independent starting woodlines or ore veins.
    for (let t = 0; t < this.halo.length; t++) {
      if (this.halo[t] && !this.used[t]) this.reserved[t] = 1;
    }
    this.board.reserved.set(this.reserved);
  }
}

/** Keep a dry, open apron around contested deposits and trade endpoints. */
function clearApproach(board: RmsBoard, x: number, y: number, w: number, h: number): boolean {
  const { width, terrain } = board.map;
  for (let dy = -1; dy <= h; dy++) for (let dx = -1; dx <= w; dx++) {
    const i = (y + dy) * width + x + dx;
    if (board.occupied[i] || board.blocked[i] || terrain[i] === 'deep_water' || terrain[i] === 'shallow_water') return false;
    if (dx >= 0 && dx < w && dy >= 0 && dy < h && board.reserved[i]) return false;
  }
  return true;
}

function placeOppositePair(board: RmsBoard, id: string, x: number, y: number, w: number, h: number): void {
  const { width, height } = board.map;
  for (const [tx, ty] of [[x, y], [width - w - x, height - h - y]] as const) {
    board.place(id, tx, ty, true);
    for (let row = ty - 1; row <= ty + h; row++) {
      board.reserved.fill(1, row * width + tx - 1, row * width + tx + w + 1);
    }
  }
}

function placeNeutralMarkets(board: RmsBoard): void {
  const { width, height, playerStarts } = board.map;
  const silkRoad = board.template.biome === 'desert';
  // The top and left edges cover one representative of every mirrored pair.
  for (let inset = 1; inset < Math.min(width, height) / 4; inset++) {
    let bestTile = -1, bestScore = -Infinity;
    function consider(x: number, y: number): void {
      const mx = width - 2 - x, my = height - 2 - y;
      if (!clearApproach(board, x, y, 2, 2) || !clearApproach(board, mx, my, 2, 2)) return;
      let distance = Infinity;
      for (const s of playerStarts) {
        distance = Math.min(distance, (x + 1 - s.tileX) ** 2 + (y + 1 - s.tileY) ** 2,
          (mx + 1 - s.tileX) ** 2 + (my + 1 - s.tileY) ** 2);
      }
      const score = silkRoad ? -Math.abs(2 * y + 6 - height) : distance;
      if (distance >= 7 ** 2 && score > bestScore) {
        bestScore = score;
        bestTile = y * width + x;
      }
    }
    if (!silkRoad) for (let x = inset; x <= width - 2 - inset; x++) consider(x, inset);
    for (let y = inset + 1; y < height - 2 - inset; y++) consider(inset, y);
    if (bestTile >= 0) {
      const x = bestTile % width, y = Math.floor(bestTile / width);
      placeOppositePair(board, 'neutral_market', x, y, 2, 2);
      return;
    }
  }
  throw new RmsLayoutError('No clear mirrored neutral market sites on ' + board.map.id);
}

/** Distribute paired strategic objectives around the disputed central ring. */
function placeStrategicNodes(board: RmsBoard): void {
  const { width, height, playerStarts } = board.map;
  const nodes = BASE_CONTENT_PACK.entities.filter(def => def.isTradeWaystation || (def.gatherRateMultiplierPct ?? 100) > 100);
  const radius = Math.floor(Math.min(width, height) / 6);
  const clearance = Math.max(8, Math.floor(Math.min(width, height) / 10));
  for (const [index, def] of nodes.entries()) {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const bearing = Math.floor(180 * index / nodes.length);
    const idealX = Math.floor((width - w) / 2) + Math.trunc(radius * cosDegMilli(bearing) / 1000);
    const idealY = Math.floor((height - h) / 2) - Math.trunc(radius * sinDegMilli(bearing) / 1000);
    let best = -1;
    for (let ring = 0; best < 0 && ring <= width + height; ring++) {
      for (let dx = -ring; dx <= ring && best < 0; dx++) {
        const x = idealX + dx, dy = ring - Math.abs(dx);
        if (4 * x < width || 4 * x > 3 * width) continue;
        for (const y of dy === 0 ? [idealY] : [idealY - dy, idealY + dy]) {
          if (4 * y < height || 4 * y > 3 * height) continue;
          const mx = width - w - x, my = height - h - y;
          if ((mx - x) ** 2 + (my - y) ** 2 < radius ** 2) continue;
          if (playerStarts.some(s => (x - s.tileX) ** 2 + (y - s.tileY) ** 2 < clearance ** 2 ||
              (mx - s.tileX) ** 2 + (my - s.tileY) ** 2 < clearance ** 2)) continue;
          if (!clearApproach(board, x, y, w, h) || !clearApproach(board, mx, my, w, h)) continue;
          best = y * width + x;
          break;
        }
      }
    }
    if (best < 0) throw new RmsLayoutError('No mirrored ' + def.id + ' sites on ' + board.map.id);
    placeOppositePair(board, def.id, best % width, Math.floor(best / width), w, h);
  }
}

/** Mirror the neutral harvests across the lake. Starting claims and their access lanes have first choice. */
export function placeOasisResources(board: RmsBoard): void {
  const { width, height, terrain } = board.map;
  const pairs: { i: number; x: number; y: number }[] = [];
  for (let i = 0; i < terrain.length / 2; i++) {
    const j = terrain.length - 1 - i;
    const x = Math.trunc((2 * (i % width) - width + 1) * 128 / width);
    const y = Math.trunc((2 * Math.floor(i / width) - height + 1) * 128 / height);
    const rim = 4 * x * x + 9 * y * y;
    if (rim < 109 ** 2 || rim > 160 ** 2) continue;
    if ([i, j].every(t => (terrain[t] === 'grass' || terrain[t] === 'meadow') && !board.reserved[t] && !board.occupied[t])) {
      pairs.push({ i, x, y });
    }
  }
  const groves = [
    { id: 'gold_mine', x: -45, y: -35, count: 4 },
    { id: 'berry_bush', x: 48, y: -30, count: 4 },
    { id: 'deer', x: 15, y: -44, count: 3 },
    { id: 'palm_tree', x: -61, y: -16, count: 4 },
  ];
  for (const grove of groves) {
    const distance = (p: { x: number; y: number }) => (p.x - grove.x) ** 2 + (p.y - grove.y) ** 2;
    pairs.sort((a, b) => distance(a) - distance(b) || a.i - b.i);
    let count = 0;
    for (const { i } of pairs) {
      if (board.occupied[i]) continue;
      for (const t of [i, terrain.length - 1 - i]) board.place(grove.id, t % width, Math.floor(t / width), true);
      if (++count === grove.count) break;
    }
  }
}

/** Pick opposite clearings in midfield after every starting economy has been secured. */
function placeSacredSites(board: RmsBoard): void {
  const { width, height, terrain, playerStarts } = board.map;
  const shortSide = Math.min(width, height);
  const radius = Math.floor(shortSide / 6);
  const clearance = Math.max(8, Math.floor(shortSide / 10));
  const vacant = (tile: number) => !board.reserved[tile] && !board.occupied[tile] &&
    !board.blocked[tile] && terrain[tile] !== 'deep_water' && terrain[tile] !== 'shallow_water';
  let best = -1, bestScore = Infinity;
  for (let y = Math.floor(height / 4); y < Math.ceil(height / 2); y++) {
    for (let x = Math.floor(width / 4); x < Math.ceil(3 * width / 4); x++) {
      const tile = y * width + x;
      const opposite = terrain.length - 1 - tile;
      if (tile >= opposite || !vacant(tile) || !vacant(opposite)) continue;
      const mx = width - 1 - x, my = height - 1 - y;
      const separationSq = (mx - x) ** 2 + (my - y) ** 2;
      if (separationSq < radius ** 2) continue;
      let nearestHome = Infinity;
      for (const s of playerStarts) {
        nearestHome = Math.min(nearestHome, (s.tileX - x) ** 2 + (s.tileY - y) ** 2,
          (s.tileX - mx) ** 2 + (s.tileY - my) ** 2);
      }
      if (nearestHome < clearance ** 2) continue;
      // Favour the central ring, then its open flanks away from either base.
      const score = Math.abs(separationSq - 4 * radius ** 2) * 4 - nearestHome;
      if (score < bestScore) { best = tile; bestScore = score; }
    }
  }
  if (best < 0) throw new RmsLayoutError('No mirrored sacred sites in midfield on ' + board.map.id);
  for (const tile of [best, terrain.length - 1 - best]) {
    // Protected, walkable placements are included in the final connectivity certificate.
    board.place('sacred_site', tile % width, Math.floor(tile / width), true);
  }
}

export function placeStartingResources(board: RmsBoard, rng: SeededRng): void {
  const starts = board.map.playerStarts;
  if (!starts.length) return;
  placeNeutralMarkets(board);
  placeStrategicNodes(board);
  let failed = '';
  for (let attempt = 0; attempt < 12; attempt++) {
    const layout = new ResourceLayout(board);
    const phases = starts.map(() => rng.nextInt(0, 359));
    let complete = true;
    for (let k = 0; k < PATCHES.length && complete; k++) {
      const p = PATCHES[k]!;
      const first = rng.nextInt(0, starts.length - 1);
      for (let j = 0; j < starts.length; j++) {
        const i = (first + j) % starts.length;
        const bearing = (phases[i]! + k * 137 + rng.nextInt(-12, 12)) % 360;
        if (!layout.place(starts[i]!, p, bearing, rng.nextInt(0, 3))) {
          failed = `${p.id} at TC ${i} in [${p.inner},${p.outer}]`;
          complete = false;
          break;
        }
      }
    }
    if (complete) {
      if (layout.canServiceAll()) {
        layout.commit();
        placeSacredSites(board);
        return;
      }
      failed = 'a harvesting route after resolving overlapping resource rings';
    }
  }
  throw new RmsLayoutError(`RMS could not allocate ${failed} on ${board.map.templateId} seed ${board.map.seed}`);
}

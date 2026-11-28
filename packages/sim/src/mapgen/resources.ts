import type { PlayerStartSlot } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';
import { placeStrategicSites } from './strategic-sites.js';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { equipForestBanks, isCompactBlackForest, placeCompactGlades } from './extreme-land.js';
import { needsForestBanks } from './starts.js';
import { culturalOpening, culturalTree, plantHomeFringe, plantOasisBanks } from './cultural-maps.js';
import { canSettle, habitatScore } from './habitat.js';

export { placeMapEcology } from './ecology.js';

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
// The new hunting grounds exchange two starting deer for the pair of boars.
const MIXED_GAME_PATCHES = PATCHES.map(p => p.id === 'deer' ? { ...p, count: 2 } : p);
// Rich seams concentrate the opening ore supply into a smaller village footprint.
const COMPACT_VILLAGE_PATCHES: readonly Patch[] = [
  PATCHES[0]!, PATCHES[1]!, { ...PATCHES[2]!, count: 6, outer: 10 },
  { id: 'rich_gold_mine', kind: 8, count: 1, inner: 7, outer: 10 },
  { id: 'gold_mine', kind: 8, count: 4, inner: 8, outer: 11 },
  { id: 'rich_stone_mine', kind: 16, count: 1, inner: 8, outer: 11 },
  { id: 'deer', kind: 32, count: 2, inner: 9, outer: 12 },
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
  riverlands: { oak: 7, palm: 0 },
  alpine: { oak: 8, palm: 0 },
  desert: { oak: 0, palm: 8 },
  archipelago: { oak: 4, palm: 4 },
  mineral_crater: { oak: 4, palm: 0 },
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
  private readonly compactForest: boolean;
  private readonly trees: string[];

  constructor(private readonly board: RmsBoard) {
    const { map } = board;
    this.w = map.width;
    this.h = map.height;
    this.compactForest = isCompactBlackForest(board);
    const recipe = WOODLINES[board.template.biome] ?? WOODLINES.temperate!;
    const native = culturalTree(board);
    this.trees = Array.from({ length: 8 }, (_, i) =>
      native ?? (i < recipe.oak ? 'oak_tree' : i < recipe.oak + recipe.palm ? 'palm_tree' : 'pine_tree'));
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
      && ground !== 'shallow_water' && ground !== 'deep_water'
      && (p.id === 'wood' || canSettle(this.board, p.id, t));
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
  private connect(s: PlayerStartSlot, nodes: readonly number[], final = false, reserve = true): boolean {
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
    if (!reserve) return true;
    // Provisional routes may be rerouted by another player's gold or woodland.
    // Keep the actual harvest face free now and reserve its complete path once all berths are known.
    // A woodland village works a compact contiguous seam from its first face;
    // after that tile depletes the next face opens. Do not clear parallel tracks
    // to every trunk and every ore tile in the same small patch.
    for (const face of this.compactForest ? access.slice(0, 1) : access) {
      this.reserved[face] = 1;
      if (final) for (let t = face; t >= 0; t = this.parents[t]!) this.reserved[t] = 1;
    }
    return true;
  }

  private claim(s: PlayerStartSlot, p: Patch, nodes: number[], dir: number, preview = false): boolean {
    if (p.id === 'wood' && nodes.some((t, j) => !canSettle(this.board, this.trees[(5 * j + dir) % 8]!, t))) return false;
    const blocking = p.id === 'wood' || SOLID.has(p.id);
    if (blocking) for (const t of nodes) this.solid[t] = 1;
    const reachable = this.connect(s, nodes, false, !preview);
    if (!reachable || preview) {
      if (blocking) for (const t of nodes) this.solid[t] = 0;
      return reachable;
    }
    this.groups.push({ start: s, nodes });
    for (const [j, t] of nodes.entries()) {
      this.used[t] = 1;
      const id = p.id === 'wood' ? this.trees[(5 * j + dir) % 8]! : p.id;
      this.nodes.push({ id, tile: t });
      for (let d = 0; d < 4; d++) {
        const n = this.neighbor(t, d);
        if (n >= 0) this.halo[n] = this.halo[n]! | p.kind;
      }
    }
    return true;
  }

  private tryAnchor(s: PlayerStartSlot, p: Patch, tile: number, orientation: number, flexible: boolean): boolean {
    for (let i = 0; i < 4; i++) {
      const dir = (orientation + i) % 4;
      const nodes = flexible ? this.grow(s, p, tile, dir) : this.pattern(s, p, tile, dir);
      if (nodes.length && this.claim(s, p, nodes, dir)) return true;
    }
    return false;
  }

  /** Fit the same deposit in every district by rotations/reflections about its TC.
   * This preserves every individual node's distance and species, including both gold veins. */
  placeMatching(starts: PlayerStartSlot[], p: Patch, rng: SeededRng): boolean {
    const turns = starts.map(() => rng.nextInt(0, 7));
    const phase = rng.nextInt(0, 44);
    const radius = Math.floor((p.inner + p.outer) / 2);
    for (let attempt = 0; attempt < 12; attempt++) {
      const angle = (phase + attempt * 17) % 45;
      const ax = Math.trunc(radius * cosDegMilli(angle) / 1000);
      const ay = Math.trunc(radius * sinDegMilli(angle) / 1000);
      const claims: number[][] = [];
      const fringe = new Set<number>();
      for (const s of starts) {
        const options: { nodes: number[]; score: number }[] = [];
        let chosen: number[] | undefined;
        for (let trial = 0; trial < 8 && !chosen; trial++) {
          const turn = (turns[s.playerIndex]! + trial) % 8;
          const nodes: number[] = [];
          for (let j = 0; j < p.count; j++) {
            const u = ax + (j % 2), v = ay + (j >> 1) - Math.floor((p.count - 1) / 4);
            const dx = (turn & 1 ? u : v) * (turn & 2 ? -1 : 1);
            const dy = (turn & 1 ? v : u) * (turn & 4 ? -1 : 1);
            const x = s.tileX + dx, y = s.tileY + dy, t = y * this.w + x;
            if (!this.free(s, p, x, y) || fringe.has(t)) break;
            nodes.push(t);
          }
          if (nodes.length === p.count) {
            let score = 0, preferred = true;
            for (let j = 0; j < nodes.length; j++) {
              const value = habitatScore(this.board, p.id === 'wood' ? this.trees[(5 * j) % 8]! : p.id, nodes[j]!);
              score += value;
              // Once all nodes have a natural habitat there is no reason to
              // survey further rotations. Ore favors an outcrop or foothill.
              if (value < (p.kind === 8 || p.kind === 16 ? 3 : 1)) preferred = false;
            }
            if (!preferred) options.push({ nodes, score });
            else if (this.claim(s, p, nodes, 0, true)) chosen = nodes;
          }
        }
        // All rotations have exactly the same distances; favor an existing
        // meadow or geological seam before making any changes to the ground.
        options.sort((a, b) => b.score - a.score);
        chosen ??= options.find(o => this.claim(s, p, o.nodes, 0, true))?.nodes;
        if (!chosen) break;
        claims.push(chosen);
        for (const t of chosen) {
          fringe.add(t);
          for (let d = 0; d < 4; d++) fringe.add(this.neighbor(t, d));
        }
      }
      if (claims.length === starts.length) return starts.every((s, i) => this.claim(s, p, claims[i]!, 0));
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
        const suitability = habitatScore(this.board, p.id === 'wood' ? this.trees[0]! : p.id, y * this.w + x);
        const score = (x - idealX) ** 2 + (y - idealY) ** 2 + 3 * Math.max(0, homeSq - enemySq) - suitability;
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
    if (!this.compactForest) {
      for (let t = 0; t < this.halo.length; t++) {
        if (this.halo[t] && !this.used[t]) this.reserved[t] = 1;
      }
    }
    this.board.reserved.set(this.reserved);
    plantOasisBanks(this.board);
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
    { id: 'deer', x: 15, y: -44, count: 1 },
    { id: 'palm_tree', x: -61, y: -16, count: 4 },
  ];
  for (const grove of groves) {
    const distance = (p: { x: number; y: number }) => (p.x - grove.x) ** 2 + (p.y - grove.y) ** 2;
    pairs.sort((a, b) => distance(a) - distance(b) || a.i - b.i);
    let count = 0;
    for (const { i } of pairs) {
      const pair = [i, terrain.length - 1 - i];
      if (!pair.every(t => !board.occupied[t] && canSettle(board, grove.id, t))) continue;
      for (const t of pair) board.place(grove.id, t % width, Math.floor(t / width), true);
      if (++count === grove.count) break;
    }
  }
}

export function placeStartingResources(board: RmsBoard, rng: SeededRng): void {
  const starts = board.map.playerStarts;
  if (!starts.length) return;
  plantHomeFringe(board);
  const compact = isCompactBlackForest(board);
  if (compact && needsForestBanks(board.map.width, board.map.height, starts.length)) {
    placeCompactGlades(board, rng);
    equipForestBanks(board);
    placeStrategicSites(board);
    return;
  }
  // A crowded fjord has less dry ground than a forest. Concentrate the village's
  // ore into high-yield seams so mining claims leave room for the harbour roads.
  const crowdedFjord = board.template.biome === 'nordic_fjord' && board.map.width * board.map.height < starts.length * 384;
  const patches = compact || crowdedFjord ? COMPACT_VILLAGE_PATCHES : board.template.id === 'black_forest_maze' ||
    board.template.biome === 'mineral_crater' || board.template.biome === 'archipelago' ? MIXED_GAME_PATCHES : culturalOpening(board, PATCHES);
  placeStrategicSites(board);
  if (compact) placeCompactGlades(board, rng);
  let failed = '';
  for (let attempt = 0; attempt < 12; attempt++) {
    const layout = new ResourceLayout(board);
    // Tightly packed shore districts can need a curved patch inside the same certified annulus.
    if (attempt < 2 && Math.min(board.map.width, board.map.height) >= 64) {
      if (patches.every(p => layout.placeMatching(starts, p, rng)) && layout.canServiceAll()) {
        layout.commit();
        return;
      }
      continue;
    }
    const phases = starts.map(() => rng.nextInt(0, 359));
    let complete = true;
    for (let k = 0; k < patches.length && complete; k++) {
      const p = patches[k]!;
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
        return;
      }
      failed = 'a harvesting route after resolving overlapping resource rings';
    }
  }
  throw new RmsLayoutError(`RMS could not allocate ${failed} on ${board.map.templateId} seed ${board.map.seed}`);
}

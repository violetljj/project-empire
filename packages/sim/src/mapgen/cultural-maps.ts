import type { PlayerStartSlot, TerrainType } from '@empire/contracts';
import { sinDegMilli, type SeededRng } from '@empire/math';
import type { RmsBoard } from './board.js';
import { habitatScore } from './habitat.js';
import { noiseField } from './noise.js';

type Surface = [TerrainType, number, number];
type Relief = (u: number, v: number, grain: number) => Surface;
const wave = (coord: number, phase: number) => sinDegMilli(Math.trunc(coord * 180 / 1000) + phase);
const octagon = (u: number, v: number) =>
  Math.max(Math.abs(u), Math.abs(v)) + Math.floor(Math.min(Math.abs(u), Math.abs(v)) * 3 / 8);
const tree = (grain: number, threshold: number, species = 2) => grain > threshold ? species : 0;

function canals(phase: number): Relief {
  const lanes = [-630, -218, 226, 648];
  return (u, v, grain) => {
    const bendX = Math.trunc(wave(v * 2, phase) / 32), bendY = Math.trunc(wave(u * 2, phase + 70) / 30);
    let vertical = 2000, horizontal = 2000;
    for (const lane of lanes) {
      vertical = Math.min(vertical, Math.abs(u - lane - bendX));
      horizontal = Math.min(horizontal, Math.abs(v - lane - bendY));
    }
    const bank = Math.min(vertical, horizontal);
    if (bank < 38) {
      // Each paddy, including the central shrine and the outermost villages,
      // has a crossing along both axes through its neighboring canal banks.
      const along = Math.abs(vertical < horizontal ? v : u);
      const ford = Math.min(along, Math.abs(along - 428), Math.abs(along - 825)) < 48;
      return [bank < 24 && !ford ? 'deep_water' : 'shallow_water', 0, 0];
    }
    const inner = octagon(u, v);
    return [inner < 106 ? 'rock' : bank < 66 || grain < 120 ? 'meadow' : 'grass',
      inner < 108 ? 2 : 1, inner < 125 ? 0 : tree(grain, 119)];
  };
}

function shrine(phase: number, width: number, height: number): Relief {
  return (u, v, grain) => {
    const r = octagon(u, v);
    const moat = Math.abs(r - 520 - Math.trunc(wave(u * 3 + v, phase) / 25));
    const diagonal = Math.abs(Math.abs(u) - Math.abs(v)) < 19;
    const path = Math.min(Math.abs(u), Math.abs(v)) < 19 || diagonal;
    // Constrict the moat around its four ceremonial gates, tapering back to
    // the winding lake margin. Channel widths stay in tile scale on giant maps.
    const along = Math.min(Math.abs(u), Math.abs(v));
    const crossSize = Math.abs(u) > Math.abs(v) ? width : height;
    const halfWidth = Math.min(95, Math.floor(9000 / crossSize) + Math.max(0, along - 55));
    if (moat < halfWidth && !diagonal) return [moat * 2 < halfWidth ? 'deep_water' : 'shallow_water', 0, 0];
    const z = r < 135 ? 3 : r < 298 ? 2 : r < 463 ? 1 : r < 622 ? 0 : r > 870 && grain > 105 ? 2 : 1;
    return [path ? 'dirt' : r < 146 ? 'rock' : grain < 118 ? 'meadow' : 'grass', z,
      path || r < 138 ? 0 : tree(grain, 122)];
  };
}

function rhineAxis(v: number, phase: number): number {
  return Math.trunc(v * 59 / 100) + Math.trunc(wave(v * 2, phase) / 25);
}

function rhine(phase: number, width: number, height: number): Relief {
  const fordBand = Math.max(22, Math.ceil(3900 / height));
  return (u, v, grain) => {
    const bank = Math.abs(u - rhineAxis(v, phase));
    const reach = Math.min(Math.abs(v + 660), Math.abs(v + 20), Math.abs(v - 640));
    const halfWidth = Math.min(198, Math.floor(10000 / width) + Math.max(0, reach - 42));
    if (bank < halfWidth) {
      const ford = Math.min(Math.abs(v + 632), Math.abs(v), Math.abs(v - 618)) < fordBand;
      return [ford || 5 * bank > 4 * halfWidth ? 'shallow_water' : 'deep_water', 0, 0];
    }
    const z = bank < 254 ? 1 : bank < 331 ? 2 : bank < 490 ? 3 : 4;
    return [z === 2 || (z >= 3 && grain < 108) ? 'rock' : grain > 135 ? 'grass' : 'meadow',
      z, tree(grain, z === 2 ? 159 : 119)];
  };
}

function oasis(phase: number): Relief {
  const shift = Math.trunc(wave(100, phase) / 17);
  const lakes = [[-485, -124 + shift, 330, 244], [449, 135 - shift, 331, 250], [-10, -650, 255, 166]] as const;
  return (u, v, grain) => {
    let margin = 1000;
    for (const [x, y, a, b] of lakes) {
      const dx = u - x, dy = v - y;
      const ellipse = Math.trunc(100 * dx * dx / a ** 2) + Math.trunc(100 * dy * dy / b ** 2);
      const notch = Math.trunc(100 * (dx - Math.trunc(a * 3 / 5)) ** 2 / a ** 2) +
        Math.trunc(100 * (dy + Math.trunc(b * 3 / 5)) ** 2 / b ** 2);
      margin = Math.min(margin, Math.max(ellipse - 100, 50 - notch));
    }
    if (margin < 0) return [margin < -17 ? 'deep_water' : 'shallow_water', 0, 0];
    if (margin < 38) return [margin < 10 ? 'sand' : 'meadow', 1, tree(grain, 69, 3)];
    const dune = wave(u * 3 + v * 5, phase) + 3 * (grain - 128);
    const basin = octagon(u, v) < 196;
    return [!basin && dune > 703 ? 'rock' : 'sand', basin ? 0 : dune > 180 ? 2 : 1,
      margin < 114 ? tree(grain, 125, 3) : 0];
  };
}

function fjords(phase: number, width: number): Relief {
  return (u, v, grain) => {
    const rim = Math.max(Math.abs(u), Math.abs(v));
    const bend = Math.trunc(wave(u * 3, phase) / 14);
    // The two marine valleys reach inland from opposite ends of the coast.
    const arm = Math.abs(v - (u < 0 ? 225 : -240) - bend) - Math.max(0, Math.floor((Math.abs(u) - 250) / 9));
    const bay = Math.abs(u) > 270 && arm < 50;
    const r = octagon(u, v);
    const islandRing = r > 112 && r < 224;
    const outside = rim > 838 + Math.trunc(wave(u - v, phase) / 35);
    if (outside || bay || islandRing) return [(!outside && bay && arm > 32) || (islandRing && (r < 140 || Math.abs(v) < 38)) ?
      'shallow_water' : 'deep_water', 0, 0];
    const landing = r < 224 + Math.ceil(6000 / width);
    const z = rim > 765 || r < 248 ? 1 : !landing && grain > 148 ? 3 : 2;
    return [z === 3 && grain > 170 ? 'rock' : 'snow', z, tree(grain, 125, 1)];
  };
}

/** Distances use signed thousandths of a map radius. Feature widths scale
 * smoothly while a ford always retains several traversable tiles. */
export function paintCulturalLandscape(board: RmsBoard, rng: SeededRng): boolean {
  const { width, height, elevation, terrain, playerStarts } = board.map;
  const biome = board.template.biome;
  if (!['east_asia_jiangnan', 'japanese_sakura', 'european_valley', 'desert_oasis', 'nordic_fjord'].includes(biome)) return false;
  const phase = rng.nextInt(0, 359);
  const relief = biome === 'east_asia_jiangnan' ? canals(phase) : biome === 'japanese_sakura' ? shrine(phase, width, height) :
    biome === 'european_valley' ? rhine(phase, width, height) :
    biome === 'desert_oasis' ? oasis(phase) : fjords(phase, width);
  const noise = noiseField(width, height, Math.max(4, Math.floor(Math.min(width, height) / 14)), rng);
  const tightFjord = biome === 'nordic_fjord' && width * height < playerStarts.length * 512;
  for (let y = 0; y < height; y++) {
    const v = Math.trunc(((2 * y + 1) - height) * 1000 / height);
    for (let x = 0; x < width; x++) {
      const i = y * width + x, u = Math.trunc(((2 * x + 1) - width) * 1000 / width);
      const [ground, band, forest] = relief(u, v, noise[i]!);
      const s = playerStarts[board.local[i]! - 1];
      if (s) {
        const dx = x - s.tileX, dy = y - s.tileY;
        const taper = Math.max(0, Math.max(Math.abs(dx), Math.abs(dy)) - 7);
        const wet = ground === 'deep_water' || ground === 'shallow_water';
        const reclaim = wet && dx * dx + dy * dy <= 49;
        // Keep the village level and taper each adjacent terrace by one band.
        // A round apron leaves canals and lakes between tightly packed villages.
        elevation[i] = wet && !reclaim ? 0 : Math.max(1 - taper, Math.min(band, 1 + taper));
        // In a crowded fjord the square TC terraces meet across both outer ridges.
        // Keep their dry shoulders one step above the village, outside its six-tile apron.
        if (tightFjord && !wet && u * v > 0 && u * u + v * v > 500 ** 2 && dx * dx + dy * dy >= 49) {
          elevation[i] = Math.max(2, elevation[i]!);
        }
        terrain[i] = reclaim ? (biome === 'nordic_fjord' ? 'snow' : 'meadow') : ground;
      } else { terrain[i] = ground; elevation[i] = band; }
      board.woodland[i] = forest;
    }
  }
  if (biome === 'nordic_fjord') {
    cutVillageBays(board);
    openIslandSound(board);
  }
  if (biome === 'european_valley') castleShelves(board, phase);
  return true;
}

/** First shallow tile outside the village. Positive offsets point to open sea. */
export function fjordHarbor(board: RmsBoard, s: PlayerStartSlot) {
  const { width, height } = board.map;
  const edges = [s.tileX, width - 1 - s.tileX, s.tileY, height - 1 - s.tileY];
  const side = edges.indexOf(Math.min(...edges));
  const dx = [-1, 1, 0, 0][side]!, dy = [0, 0, -1, 1][side]!;
  const distance = Math.min(8, Math.max(6, edges[side]! - 2));
  return { x: s.tileX + distance * dx, y: s.tileY + distance * dy, dx, dy };
}

const culturalForests = new Map<string, string>([
  ['east_asia_jiangnan', 'bamboo_grove'], ['japanese_sakura', 'sakura_tree'],
  ['european_valley', 'oak_tree'], ['desert_oasis', 'palm_tree'], ['nordic_fjord', 'pine_tree'],
]);

export function culturalTree(board: RmsBoard): string | undefined {
  return culturalForests.get(board.template.biome);
}

/** Both the spawning TC and its first villagers need a short path to the
 * first cut. The second, larger timber line can serve a dedicated lumber camp. */
export function culturalOpening<T extends { id: string; inner: number; outer: number; count: number }>(
  board: RmsBoard, patches: readonly T[],
): readonly T[] {
  if (!culturalTree(board)) return patches;
  const firstWood = patches.findIndex(p => p.id === 'wood');
  return patches.map((p, i) => i === firstWood ? { ...p, inner: 5, outer: 8, count: 6 } : p);
}

/** Two native trees flank the southern village exit. In the fjord they supply
 * the first dock and fishing boat while the main timber stand stays inland. */
export function plantHomeFringe(board: RmsBoard): void {
  const biome = board.template.biome;
  if (biome !== 'east_asia_jiangnan' && biome !== 'japanese_sakura' && biome !== 'nordic_fjord') return;
  const native = culturalTree(board)!;
  for (const s of board.map.playerStarts) for (const side of [-1, 1]) {
    for (const [across, south] of [[2, 4], [3, 3], [4, 2], [4, 1], [3, 4]] as const) {
      if (board.place(native, s.tileX + side * across, s.tileY + south, true)) break;
    }
  }
}

/** Date palms and edible bushes trace the banks that actually survived the
 * starting clearings. The middle of a dry dune never receives an oasis grove. */
export function plantOasisBanks(board: RmsBoard): void {
  if (board.template.biome !== 'desert_oasis') return;
  const { width, height, terrain, playerStarts } = board.map;
  const groves: { x: number; y: number }[] = [];
  const spacing = Math.max(7, Math.floor(Math.min(width, height) / 12));
  // The first dry tile is a sloping beach. Look just inland for a level,
  // fertile shelf fed by the lake without planting bushes on the tidal strip.
  for (let y = 3; y < height - 3; y++) for (let x = 3; x < width - 3; x++) {
    const i = y * width + x;
    if (board.reserved[i] || board.occupied[i] || habitatScore(board, 'berry_bush', i) < 0) continue;
    let nearWater = false;
    for (let dy = -3; dy <= 3 && !nearWater; dy++) for (let dx = -3; dx <= 3; dx++) {
      if (dx * dx + dy * dy > 9) continue;
      const ground = terrain[i + dy * width + dx];
      if (ground === 'shallow_water' || ground === 'deep_water') { nearWater = true; break; }
    }
    if (!nearWater) continue;
    if (playerStarts.some(s => (x - s.tileX) ** 2 + (y - s.tileY) ** 2 < 9 ** 2) ||
        groves.some(g => (x - g.x) ** 2 + (y - g.y) ** 2 < spacing ** 2)) continue;
    if (!board.place('berry_bush', x, y, true)) continue;
    groves.push({ x, y });
    for (const [dx, dy] of [[1, 1], [-1, 0], [0, -2]] as const) board.place('palm_tree', x + dx, y + dy);
  }
}

type PlaceSite = (id: string, w: number, h: number, x: number, y: number, pair: boolean,
  qualifies?: (x: number, y: number) => boolean) => void;

/** The mirror search used for normal neutral objectives also certifies each
 * of these anchors against the actual footprint, dry terrain and nearby TCs. */
export function placeCulturalSites(board: RmsBoard, place: PlaceSite): boolean {
  const biome = board.template.biome;
  if (!culturalTree(board)) return false;
  const { width, height, playerStarts } = board.map;
  const cx = Math.floor(width / 2), cy = Math.floor(height / 2), span = Math.min(width, height);
  const step = Math.max(4, Math.floor(span / 12));
  const pair = (id: string, dx: number, dy: number) => place(id, 1, 1, cx + dx, cy + dy, true);
  if (biome === 'desert_oasis') {
    place('trade_waystation', 2, 2, cx - 1, cy - 1, false);
    pair('rich_gold_mine', step, -2);
    pair('rich_gold_mine', -step + 2, -step);
    pair('rich_stone_mine', 2 * step, step);
    pair('sacred_site', step * 2, -step);
    return true;
  }
  if (biome === 'european_valley') {
    pair('rich_stone_mine', -step, step * 2);
    pair('rich_gold_mine', -2 * step, step);
    pair('sacred_site', 2 * step, 0);
  } else {
    place('sacred_site', 1, 1, cx, cy, false);
    if (biome === 'japanese_sakura' || biome === 'nordic_fjord') {
      // The public central shrine has a relic in addition to regional relics.
      if (!board.map.placements.some(p => p.defId === 'relic' && (p.tileX - cx) ** 2 + (p.tileY - cy) ** 2 <= 25)) {
        place('relic', 1, 1, cx - 2, cy + 2, false);
      }
    }
    const onOuterRidge = (x: number, y: number) => board.map.elevation[y * width + x]! >= 2 &&
      (x - cx) ** 2 + (y - cy) ** 2 > Math.floor(span / 4) ** 2 &&
      playerStarts.every(s => (x - s.tileX) ** 2 + (y - s.tileY) ** 2 >= Math.min(14, Math.floor(span / 7)) ** 2);
    if (biome === 'japanese_sakura') {
      // Opposing ridges do not have identical noise. Fit each work face on
      // its own high ground instead of reflecting one mine onto a low meadow.
      for (const side of [-1, 1]) {
        place('rich_gold_mine', 1, 1, cx + side * 5 * step, cy - side * 3 * step, false, onOuterRidge);
        place('rich_stone_mine', 1, 1, cx + side * 5 * step, cy - side * (3 * step - 3), false, onOuterRidge);
      }
    } else {
      if (biome === 'nordic_fjord') {
        // Claim the few mirrored ridge sites before the unrestricted central deposits.
        const fjordRidge = (x: number, y: number) => (2 * x + 1 - width) * (2 * y + 1 - height) > 0 && onOuterRidge(x, y);
        place('rich_gold_mine', 1, 1, cx - 3 * step, cy - 2 * step, true, fjordRidge);
        place('relic', 1, 1, cx - 3 * step + 3, cy - 2 * step, true, fjordRidge);
      }
      pair('rich_gold_mine', 3, 2);
      pair('rich_stone_mine', -step * 2, step);
    }
    if (playerStarts.length >= 5) pair('sacred_site', 2 * step, -step);
  }
  place('trade_waystation', 2, 2, cx + step, cy - step, true);
  return true;
}

/** Guarantee a fishing spot beside each fjord berth before the generic
 * bay-by-bay stocking pass. Keep fish outside the three-tile slipway. */
export function stockFjordHarbors(board: RmsBoard, stock: (x: number, y: number, kind: number, allowReserved?: boolean) => boolean): void {
  if (board.template.biome !== 'nordic_fjord') return;
  const { width, height, playerStarts } = board.map;
  for (const seat of playerStarts) {
    const { x, y, dx, dy } = fjordHarbor(board, seat);
    for (const kind of [1, 2]) {
      const candidates: { x: number; y: number; cost: number }[] = [];
      for (let outward = -4; outward <= 10; outward++) for (let across = -10; across <= 10; across++) {
        const tx = x + dx * outward - dy * across, ty = y + dy * outward + dx * across;
        if (tx < 0 || ty < 0 || tx >= width || ty >= height) continue;
        const tile = ty * width + tx, ground = board.map.terrain[tile];
        if (ground !== (kind === 1 ? 'shallow_water' : 'deep_water')) continue;
        const neighbors = [tx > 0 ? tile - 1 : -1, tx + 1 < width ? tile + 1 : -1, tile - width, tile + width]
          .filter(i => i >= 0 && i < width * height).map(i => board.map.terrain[i]);
        if (kind === 1 ? !neighbors.some(t => t !== 'deep_water' && t !== 'shallow_water') :
            neighbors.filter(t => t === 'deep_water').length < 2) continue;
        if (Math.abs(across) < 2 && outward <= 2) continue;
        const cost = (tx - seat.tileX) ** 2 + (ty - seat.tileY) ** 2;
        candidates.push({ x: tx, y: ty, cost });
      }
      candidates.sort((a, b) => a.cost - b.cost || a.y - b.y || a.x - b.x);
      let placed = 0;
      for (const p of candidates) {
        if (stock(p.x, p.y, kind, true) && ++placed >= (kind === 1 ? 2 : 1)) break;
      }
    }
  }
}

function cutVillageBays(board: RmsBoard): void {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  for (const s of playerStarts) {
    const port = fjordHarbor(board, s);
    for (let depth = -3; ; depth++) {
      const ax = port.x + depth * port.dx, ay = port.y + depth * port.dy;
      if (ax < 0 || ay < 0 || ax >= width || ay >= height) break;
      const half = 4 + Math.max(0, depth >> 2);
      for (let side = -half; side <= half; side++) {
        const x = ax - side * port.dy, y = ay + side * port.dx;
        if (x < 0 || y < 0 || x >= width || y >= height) continue;
        const i = y * width + x;
        if (depth < 0) { terrain[i] = 'snow'; elevation[i] = 1; }
        else { terrain[i] = depth === 0 || Math.abs(side) === half ? 'shallow_water' : 'deep_water'; elevation[i] = 0; }
        board.woodland[i] = 0;
        if (depth >= -2 && depth <= 1 && Math.abs(side) <= 1) board.reserved[i] = 1;
      }
    }
  }
}

/** Follow the existing western inlet to the island. A village can cover an
 * entire inlet at 64 tiles, so choose a course around its actual raised apron.
 * Each column extends the cheapest navigable course from the previous one. */
function openIslandSound(board: RmsBoard): void {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  const endX = Math.floor(width * 43 / 100), endY = Math.floor(height * 56 / 100);
  const radius = Math.max(1, Math.floor(Math.min(width, height) / 72));
  const rise = Math.max(1, Math.ceil(height / width));
  const previous = new Int16Array((endX + 1) * height);
  let cost = new Int32Array(height), next = new Int32Array(height);
  const wet = (i: number) => terrain[i] === 'deep_water' || terrain[i] === 'shallow_water';
  for (let x = 1; x <= endX; x++) {
    for (let y = 0; y < height; y++) {
      let best = y, price = cost[y]!;
      for (let j = Math.max(0, y - rise); j <= Math.min(height - 1, y + rise); j++) {
        const travel = cost[j]! + Math.abs(j - y);
        if (travel < price) { price = travel; best = j; }
      }
      const i = y * width + x, seat = playerStarts[board.local[i]! - 1];
      const nearVillage = seat && (seat.tileX - x) ** 2 + (seat.tileY - y) ** 2 <= (8 + radius) ** 2;
      const bank = Math.abs(y - endY) + 2 * radius >= Math.floor(height / 3);
      next[y] = price + (nearVillage || bank ? 10000 : 0) + (wet(i) ? 0 : 18) + Math.floor(Math.abs(y - endY) / 8);
      previous[x * height + y] = best;
    }
    [cost, next] = [next, cost];
  }
  const ford = Math.trunc(width / 4);
  for (let x = endX, y = endY; x >= 0; x--) {
    const last = x ? previous[x * height + y]! : y;
    for (let row = Math.max(0, Math.min(last, y) - radius - 2); row <= Math.min(height - 1, Math.max(last, y) + radius + 2); row++) {
      const i = row * width + x;
      const edge = Math.max(0, row - Math.max(last, y), Math.min(last, y) - row) - radius;
      if (edge > 0) {
        elevation[i] = Math.min(elevation[i]!, edge);
      } else {
        if (Math.abs(x - ford) <= radius + 1) terrain[i] = 'shallow_water';
        else if (!wet(i)) terrain[i] = edge === 0 ? 'shallow_water' : 'deep_water';
        elevation[i] = board.woodland[i] = 0;
      }
    }
    y = last;
  }
}

function castleShelves(board: RmsBoard, phase: number): void {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  for (const bank of [-1, 1]) {
    // Choose an unused limestone ledge overlooking the river; reserve the level
    // five-by-five building site and leave a one-tile rim for the construction crew.
    let middle = -1, best = -Infinity;
    for (let y = 6; y < height - 6; y++) {
      const v = Math.trunc((2 * y + 1 - height) * 1000 / height);
      const x = Math.trunc(width * (1000 + rhineAxis(v, phase) + bank * 444) / 2000);
      if (x < 6 || x >= width - 6) continue;
      const clearance = Math.min(...playerStarts.map(s => (s.tileX - x) ** 2 + (s.tileY - y) ** 2));
      const score = Math.min(425, clearance) - Math.abs(y - Math.trunc(height * (bank < 0 ? 3 : 7) / 10));
      if (clearance >= 100 && score > best) { best = score; middle = y * width + x; }
    }
    if (middle < 0) continue;
    const px = middle % width, py = Math.floor(middle / width);
    for (let j = -3; j <= 3; j++) for (let i = -3; i <= 3; i++) {
      const at = (py + j) * width + px + i;
      terrain[at] = 'rock'; elevation[at] = 3; board.woodland[at] = 0; board.reserved[at] = 1;
    }
  }
}

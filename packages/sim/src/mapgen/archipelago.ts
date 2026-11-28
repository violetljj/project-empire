import type { MapGeneratorConfig, PlayerStartSlot } from '@empire/contracts';
import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { canSettle, habitatScore } from './habitat.js';
import { noiseField } from './noise.js';

// Eight outer islands surround the shrine. In smaller matches the unclaimed
// islands remain available for naval expansion. All harbours face the open sea.
const RING = [[0, 0], [1, 0], [2, 0], [2, 1], [2, 2], [1, 2], [0, 2], [0, 1]] as const;

function island(width: number, height: number, col: number, row: number) {
  const x0 = Math.floor(col * width / 3), x1 = Math.floor((col + 1) * width / 3);
  const y0 = Math.floor(row * height / 3), y1 = Math.floor((row + 1) * height / 3);
  return { x0, x1, y0, y1, x: (x0 + x1 - 1) >> 1, y: (y0 + y1 - 1) >> 1 };
}

export function archipelagoStarts(config: MapGeneratorConfig, rng: SeededRng): PlayerStartSlot[] {
  const { width, height, playerCount } = config;
  const phase = rng.nextInt(0, 7), direction = rng.nextInt(0, 1) ? 1 : -1;
  return Array.from({ length: playerCount }, (_, i) => {
    const [col, row] = RING[(8 + phase + direction * Math.floor(8 * i / playerCount)) % 8]!;
    const home = island(width, height, col, row);
    // On compact boards the seaward TC leaves a long inland hunting ground.
    const dx = Math.max(3, Math.floor((home.x1 - home.x0) / 10));
    const dy = Math.max(3, Math.floor((home.y1 - home.y0) / 10));
    const compact = Math.min(home.x1 - home.x0, home.y1 - home.y0) <= 22;
    const xSide = compact && col === 1 ? row - 1 : col - 1;
    const ySide = compact && row === 1 ? 1 - col : row - 1;
    let x = home.x + dx * xSide, y = home.y + dy * ySide;
    // On minimum-size seas the four middle harbours are staggered along
    // the outer shore, leaving an unclaimed 20-tile wildlife buffer at the shrine.
    if (width <= 54 && row === 1) { x = col === 0 ? 2 : width - 4; y = home.y + 5 * ySide; }
    if (height <= 54 && col === 1) { y = row === 0 ? 2 : height - 5; x = home.x + 5 * xSide; }
    return { playerIndex: i, tileX: x, tileY: y };
  });
}

type Island = ReturnType<typeof island>;

function coast(board: RmsBoard, site: Island, central: boolean, grain: Uint8Array): void {
  const { width, height, terrain, elevation } = board.map;
  const w = site.x1 - site.x0, h = site.y1 - site.y0;
  // Radii are in thousandths of a tile; coastline tests compare squared
  // integer distances so the border of a narrow cape is reproducible.
  const radius = (s: number) => Math.min((s - 2) * 500, central ? s * 320 : Math.max(7000, s * 371));
  const rx = radius(w), ry = radius(h);
  const col = site.x0 === 0 ? -1 : site.x1 === width ? 1 : 0;
  const row = site.y0 === 0 ? -1 : site.y1 === height ? 1 : 0;
  const compact = !central && Math.min(w, h) <= 22;
  const slant = (col || row) * (row || -col);
  for (let y = site.y0 + 1; y < site.y1 - 1; y++) for (let x = site.x0 + 1; x < site.x1 - 1; x++) {
    const i = y * width + x;
    const u = Math.trunc((x - site.x) * 1_000_000 / rx), v = Math.trunc((y - site.y) * 1_000_000 / ry);
    const dx = Math.abs(u), dy = Math.abs(v);
    const noise = grain[i]!;
    const shore = 1000 + Math.trunc((noise - 128) * 1000 / 1350);
    // Long diagonal capes leave a private 11–18 tile hunt even on a 48×48
    // eight-player sea, while the two side coves retain open water and tidal flats.
    const distance2 = compact ? (u + slant * v) ** 2 + 6 * (u - slant * v) ** 2
      : (2 * (Math.max(dx, dy) + Math.trunc(33 * Math.min(dx, dy) / 100))) ** 2;
    if (distance2 > (2 * shore) ** 2) continue;
    terrain[i] = distance2 > (2 * (shore - 180)) ** 2 ? 'sand' : noise < 100 ? 'meadow' : 'grass';
    elevation[i] = central && distance2 < 980 ** 2 ? 2 : 1;
  }
}

function shallows(board: RmsBoard, grain: Uint8Array): void {
  const { width: w, height: h, terrain } = board.map;
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x;
    if (terrain[i] !== 'deep_water') continue;
    // Leave a continuous two-cell deep seam between every pair of districts.
    if (x === Math.floor(w / 3) - 1 || x === Math.floor(w / 3) || x === Math.floor(2 * w / 3) - 1 || x === Math.floor(2 * w / 3) ||
      y === Math.floor(h / 3) - 1 || y === Math.floor(h / 3) || y === Math.floor(2 * h / 3) - 1 || y === Math.floor(2 * h / 3)) continue;
    const beach = (t: number) => terrain[t] !== 'deep_water' && terrain[t] !== 'shallow_water';
    // Opposite banks alternate between sandy tidal flats and direct deep-water landings.
    const lee = ((x + 2 * y + (grain[i]! >> 5)) % 13) < 7;
    if (lee && (beach(i - 1) || beach(i + 1) || beach(i - w) || beach(i + w))) terrain[i] = 'shallow_water';
  }
}

const KIT = [
  ['sheep', 4, 5], ['berry_bush', 5, 8], ['gold_mine', 7, 10], ['palm_tree', 8, 9], ['stone_mine', 5, 13],
  ['deer', 2, 12], ['oak_tree', 8, 10], ['gold_mine', 4, 18],
] as const;

function equipHome(board: RmsBoard, site: Island, s: PlayerStartSlot, phase: number, clearings: Uint8Array): void {
  const { width, terrain, elevation, playerStarts } = board.map;
  const boarGround: number[] = [];
  for (let y = site.y0 + 1; y < site.y1 - 1; y++) for (let x = site.x0 + 1; x < site.x1 - 1; x++) {
    const i = y * width + x;
    if (terrain[i] === 'deep_water' || terrain[i] === 'shallow_water') continue;
    const d = (x - s.tileX) ** 2 + (y - s.tileY) ** 2;
    if (d >= 121 && d <= 324 && !board.reserved[i] && playerStarts.every(p =>
      p === s || (x - p.tileX) ** 2 + (y - p.tileY) ** 2 > d)) boarGround.push(i);
    // Two clear, crossing paths give builders and hunters land access to the sea.
    if (x === s.tileX || y === s.tileY + 3) board.reserved[i] = 1;
  }
  const hunt = new Set(boarGround.filter(t => !board.reserved[t]).slice(0, 4));
  let farm = false;
  // A three-by-three level farm next to the TC survives resource and scenery passes.
  for (let r = 2; r <= 6 && !farm; r++) for (let dy = -r; dy <= r && !farm; dy++) for (let dx = -r; dx <= r && !farm; dx++) {
    if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;
    const x = s.tileX + dx, y = s.tileY + dy;
    if (x <= site.x0 + 1 || x >= site.x1 - 2 || y <= site.y0 + 1 || y >= site.y1 - 2) continue;
    const t = y * width + x;
    const cells = [t - width - 1, t - width, t - width + 1, t - 1, t, t + 1, t + width - 1, t + width, t + width + 1];
    if (cells.some(i => board.blocked[i] || elevation[i] !== 1 || hunt.has(i))) continue;
    for (const i of cells) board.reserved[i] = 1;
    farm = true;
  }
  if (!farm) throw new RmsLayoutError('No level farm on island ' + s.playerIndex);
  for (const i of hunt) clearings[i] = 1;
  const span = Math.min(site.x1 - site.x0, site.y1 - site.y0);
  for (const [k, [id, count, idealRadius]] of KIT.entries()) {
    const radius = Math.min(idealRadius, Math.floor(span / 3));
    const bearing = (phase + k * 137) % 360;
    const x = s.tileX + Math.trunc(radius * cosDegMilli(bearing) / 1000);
    const y = s.tileY + Math.trunc(radius * sinDegMilli(bearing) / 1000);
    let added = 0;
    const candidates: { tile: number; score: number }[] = [];
    for (let py = site.y0 + 1; py < site.y1 - 1; py++) for (let px = site.x0 + 1; px < site.x1 - 1; px++) {
      const tile = py * width + px;
      if (hunt.has(tile) || board.occupied[tile] || board.reserved[tile] || !canSettle(board, id, tile)) continue;
      const distance = (px - x) ** 2 + (py - y) ** 2;
      const fromTown = (px - s.tileX) ** 2 + (py - s.tileY) ** 2;
      // Bend the patch along a cove at an equal walk from each TC instead of
      // pushing a whole herd closer to one player when its bearing hits water.
      const outside = Math.max(0, (radius - 1) ** 2 - fromTown, fromTown - (radius + 1) ** 2);
      candidates.push({ tile, score: outside * 64 + distance * 4 - habitatScore(board, id, tile) });
    }
    candidates.sort((a, b) => a.score - b.score || a.tile - b.tile);
    for (const { tile } of candidates) {
      if (!board.place(id, tile % width, Math.floor(tile / width), true)) continue;
      for (const face of [tile - 1, tile + 1, tile - width, tile + width]) clearings[face] = 1;
      if (++added === count) break;
    }
    if (added !== count) throw new RmsLayoutError('No room for island starting ' + id);
  }
}

function groves(board: RmsBoard, site: Island, grain: Uint8Array, clearings: Uint8Array, home?: PlayerStartSlot): void {
  const { width, terrain } = board.map;
  const patches = Array.from({ length: 32 }, () => [] as number[]);
  let dry = 0;
  for (let y = site.y0 + 1; y < site.y1 - 1; y++) for (let x = site.x0 + 1; x < site.x1 - 1; x++) {
    const i = y * width + x;
    if (terrain[i] === 'deep_water' || terrain[i] === 'shallow_water') continue;
    dry++;
    if (terrain[i] === 'sand' || board.occupied[i] || board.reserved[i] || clearings[i] ||
      home && (x - home.tileX) ** 2 + (y - home.tileY) ** 2 <= 36) continue;
    // Open woodland paths lead out to the sandy landing strip; high noise
    // cells fill first, so the dense stands follow coves and ridges.
    if ((x - site.x0) % 6 === 2 || (y - site.y0) % 6 === 2) continue;
    patches[grain[i]! >> 3]!.push(i);
  }
  let remaining = Math.round(dry * board.template.forestDensityPercent / 100) - (home ? 16 : 0);
  for (let k = patches.length - 1; k >= 0 && remaining > 0; k--) for (const i of patches[k]!) {
    const id = remaining % 4 === 0 ? 'oak_tree' : 'palm_tree';
    if (board.place(id, i % width, Math.floor(i / width))) {
      board.woodland[i] = 1;
      if (--remaining === 0) break;
    }
  }
}

export function archipelagoRelicCount(players: number): number {
  return Math.max(3, Math.min(players + 1, 7));
}

function treasureIsland(board: RmsBoard, heart: Island, clearings: Uint8Array): void {
  const { width, playerStarts } = board.map;
  const place = (id: string, dx: number, dy: number) => {
    const x = heart.x + dx, y = heart.y + dy;
    if (!board.place(id, x, y, true)) throw new RmsLayoutError('No space for treasure island ' + id);
    // Leave room for a worker at every face and for a second worker to walk past.
    for (let yy = y - 2; yy <= y + 2; yy++) {
      clearings.fill(1, yy * width + x - 2, yy * width + x + 3);
    }
  };
  place('sacred_site', 0, 0);
  for (const x of [-2, 2]) {
    place('rich_gold_mine', x, -2);
    place('rich_stone_mine', x, 2);
  }
  const count = archipelagoRelicCount(playerStarts.length);
  const r = Math.max(3, Math.floor(Math.min(heart.x1 - heart.x0, heart.y1 - heart.y0) / 6));
  const pairs = [[r, 0], [0, r], [r, -Math.floor(r / 2)]] as const;
  if (count % 2) place('relic', 0, 1);
  for (const [dx, dy] of pairs.slice(0, Math.floor(count / 2))) {
    place('relic', dx, dy);
    place('relic', -dx, -dy);
  }
  // Two landing lanes lead from opposite beaches all the way to the shrine.
  clearings.fill(1, heart.y * width + heart.x0, heart.y * width + heart.x1);
}

export function buildArchipelago(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  terrain.fill('deep_water');
  elevation.fill(0);
  const grain = noiseField(width, height, 8, rng);
  const sites = RING.map(([col, row]) => island(width, height, col, row));
  const heart = island(width, height, 1, 1);
  const clearings = new Uint8Array(width * height);
  for (const site of sites) coast(board, site, false, grain);
  coast(board, heart, true, grain);
  for (const s of playerStarts) {
    for (let dy = -3; dy <= 4; dy++) for (let dx = -3; dx <= 2; dx++) {
      if (dy === 4 && Math.abs(dx) > 1) continue;
      const x = s.tileX + dx, y = s.tileY + dy;
      if (x < 0 || x >= width || y < 0 || y >= height) continue;
      const i = y * width + x;
      terrain[i] = 'grass';
      elevation[i] = 1;
    }
  }
  shallows(board, grain);
  const phase = rng.nextInt(0, 359);
  for (const site of sites) {
    const s = playerStarts.find(p => p.tileX >= site.x0 && p.tileX < site.x1 && p.tileY >= site.y0 && p.tileY < site.y1);
    if (s) equipHome(board, site, s, phase, clearings);
    groves(board, site, grain, clearings, s);
  }
  treasureIsland(board, heart, clearings);
  groves(board, heart, grain, clearings);
}

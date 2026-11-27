import type { SeededRng } from '@empire/math';
import { BASE_CONTENT_PACK } from '@empire/data';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { culturalTree, paintCulturalLandscape } from './cultural-maps.js';
import { habitatScore } from './habitat.js';
import { placeBoars } from './ecology.js';
import { placeOasisResources } from './resources.js';
import { paintLandscape as paintClassicLandscape } from './epic-templates.js';
import { paintExtremeLand, placeCraterVeins, plantBlackForest } from './extreme-land.js';

export function paintLandscape(board: RmsBoard, rng: SeededRng): void {
  if (paintCulturalLandscape(board, rng)) return;
  if (board.template.id === 'black_forest_maze' || board.template.biome === 'mineral_crater') {
    paintExtremeLand(board, rng);
  } else {
    paintClassicLandscape(board, rng);
  }
}

const TREES = ['', 'pine_tree', 'oak_tree', 'palm_tree'] as const;

/** Removing a passable tile preserves connectivity iff all its incident neighbours
 * can still reach one another without using it. Most searches finish in the 3x3 ring. */
function mineConnectivity(board: RmsBoard): (tile: number) => boolean {
  const { width, elevation, terrain } = board.map;
  const count = board.blocked.length;
  const queue = new Int32Array(count);
  const seen = new Uint32Array(count);
  const steps = [-width, 1, width, -1];
  let query = 0;
  return (tile: number): boolean => {
    // Candidates are inside the central basin, hence all four neighbour indices exist.
    const sides = steps.map(d => tile + d).filter(i =>
      !board.blocked[i] && terrain[i] !== 'deep_water' && Math.abs(elevation[i]! - elevation[tile]!) <= 1);
    if (sides.length < 2) return true;
    query++;
    seen[tile] = query; // Test the graph after this proposed deposit is placed.
    seen[sides[0]!] = query;
    queue[0] = sides[0]!;
    let tail = 1;
    let needed = sides.length - 1;
    for (let head = 0; head < tail; head++) {
      const i = queue[head]!;
      const x = i % width;
      for (const d of steps) {
        const n = i + d;
        if (n < 0 || n >= count || (d === 1 && x === width - 1) || (d === -1 && x === 0)) continue;
        if (seen[n] === query || board.blocked[n] || terrain[n] === 'deep_water' ||
            Math.abs(elevation[i]! - elevation[n]!) > 1) continue;
        seen[n] = query;
        if (sides.includes(n) && --needed === 0) return true;
        queue[tail++] = n;
      }
    }
    return false;
  };
}

function mineBasin(board: RmsBoard, rng: SeededRng, buffer: Uint8Array): void {
  const { width, height, playerStarts } = board.map;
  const cx = Math.floor(width / 2);
  const cy = Math.floor(height / 2);
  const radius = Math.max(7, Math.floor(Math.min(width, height) / 9));
  const delta = Math.max(2, Math.floor(radius / 2));
  const flip = rng.nextInt(0, 1) ? 1 : -1;
  const veins = [
    { id: 'gold_mine', x: cx - delta, y: cy - flip * delta, count: 7 + playerStarts.length },
    { id: 'gold_mine', x: cx + delta, y: cy + flip * delta, count: 7 + playerStarts.length },
    { id: 'stone_mine', x: cx + flip * delta, y: cy - delta, count: 6 + playerStarts.length },
  ];
  const crowded = width * height < playerStarts.length * 420;
  const limit = crowded ? radius + 5 : radius;
  const deposits = veins.map(vein => {
    const candidates: Array<{ x: number; y: number; score: number }> = [];
    for (let y = cy - limit; y <= cy + limit; y++) {
      for (let x = cx - limit; x <= cx + limit; x++) {
        const r2 = (x - cx) ** 2 + (y - cy) ** 2;
        if (r2 > limit * limit) continue;
        const i = y * width + x;
        if (buffer[i] || board.reserved[i] || board.occupied[i]) continue;
        if (board.local[i] && playerStarts.some(s => (x - s.tileX) ** 2 + (y - s.tileY) ** 2 <= 36)) continue;
        const geology = habitatScore(board, vein.id, i);
        if (geology < 0) continue;
        const dx = x - vein.x;
        const dy = y - vein.y;
        const margin = r2 > radius * radius ? 8192 : 0;
        candidates.push({ x, y, score: margin + (dx * dx + 2 * dy * dy) * 4 - geology * 4 + rng.nextInt(0, 7) });
      }
    }
    candidates.sort((a, b) => a.score - b.score || a.y - b.y || a.x - b.x);
    return { vein, candidates, used: 0, placed: 0 };
  });
  const preservesAccess = mineConnectivity(board);
  const ore = new Uint8Array(width * height);
  const neighbors = [-width, -1, 1, width];
  // Interleave the veins: even when eight towns compete for a tiny map's centre,
  // both stone and gold retain separate faces near the plateau.
  for (let round = 0; round < Math.max(...veins.map(v => v.count)); round++) {
    for (const deposit of deposits) {
      if (deposit.placed >= deposit.vein.count) continue;
      while (deposit.used < deposit.candidates.length) {
        const p = deposit.candidates[deposit.used++]!;
        const tile = p.y * width + p.x;
        const mineral = deposit.vein.id === 'gold_mine' ? 1 : 2;
        if (neighbors.some(d => ore[tile + d] && ore[tile + d] !== mineral)) continue;
        if (board.occupied[tile] || !preservesAccess(tile)) continue;
        if (board.place(deposit.vein.id, p.x, p.y, true)) {
          ore[tile] = mineral;
          deposit.placed++;
          break;
        }
      }
    }
  }
  for (const deposit of deposits) {
    const minimum = crowded ? (deposit.vein.id === 'gold_mine' ? 7 : 5) : deposit.vein.count;
    if (deposit.placed < minimum) {
      throw new RmsLayoutError('RMS has insufficient connected ground for central ' + deposit.vein.id);
    }
  }
}

export function placeNeutralLandscape(board: RmsBoard, rng: SeededRng): void {
  const { width, height } = board.map;
  const buffer = new Uint8Array(width * height);
  for (let i = 0; i < buffer.length; i++) {
    if (!board.protected[i]) continue;
    const x = i % width;
    const y = Math.floor(i / width);
    for (let dy = Math.max(0, y - 1); dy <= Math.min(height - 1, y + 1); dy++) {
      buffer.fill(1, dy * width + Math.max(0, x - 1), dy * width + Math.min(width, x + 2));
    }
  }
  if (board.template.id === 'black_forest_maze') {
    // Reserve two foraging clearings per village before the dense canopy closes.
    placeBoars(board, rng.fork(1));
    plantBlackForest(board, rng, buffer);
    return;
  }
  if (board.template.biome === 'mineral_crater') placeCraterVeins(board, rng, buffer);
  if (board.template.id === 'silk_road_oasis') placeOasisResources(board);
  else if (board.template.id === 'golden_basin' || board.template.id === 'frostspine_highlands') mineBasin(board, rng, buffer);
  // Leave a clearing around each destination. The surrounding wooded bank gives
  // blackwood's hidden shrines and veins a visible entrance from the trade road.
  const clearing = board.template.id === 'blackwood_pass' ? 4 : 2;
  for (const p of board.map.placements) {
    if (p.defId !== 'relic' && p.defId !== 'sacred_site' && !p.defId.startsWith('rich_')) continue;
    for (let dy = -clearing; dy <= clearing; dy++) {
      const y = p.tileY + dy;
      if (y < 0 || y >= height) continue;
      const r = clearing - (Math.abs(dy) >> 1);
      buffer.fill(1, y * width + Math.max(0, p.tileX - r), y * width + Math.min(width, p.tileX + r + 1));
    }
  }
  const nativeTree = culturalTree(board);
  for (let i = 0; i < board.woodland.length; i++) {
    const kind = board.woodland[i]!;
    if (kind && !buffer[i] && !board.occupied[i] && !board.reserved[i]) {
      board.place(nativeTree ?? TREES[kind]!, i % width, Math.floor(i / width));
    }
  }
}

/** Reclaim the shoulders of surveyed paths on small forest maps after the last
 * connectivity repair. Keep the actual road, interaction faces and building plots. */
export function fillCompactForestEdges(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation, playerStarts, placements } = board.map;
  const target = Math.round(width * height * board.template.forestDensityPercent / 100);
  let trees = placements.filter(p => p.defId.endsWith('_tree') && board.blocked[p.tileY * width + p.tileX]).length;
  if (trees >= target) return;

  const keep = new Uint8Array(terrain.length);
  const footprints = new Map(BASE_CONTENT_PACK.entities.map(e => [e.id, e.footprint]));
  function keepFace(x: number, y: number, w: number, h: number): void {
    let best = -1, bestScore = -1;
    function consider(tx: number, ty: number) {
      if (tx < 0 || tx >= width || ty < 0 || ty >= height) return;
      const t = ty * width + tx;
      if (board.blocked[t] || terrain[t] === 'deep_water') return;
      const score = (terrain[t] === 'dirt' ? 4 : 0) + (keep[t] ? 2 : 0) + (board.occupied[t] ? 1 : 0);
      if (score > bestScore) { best = t; bestScore = score; }
    }
    for (let dx = 0; dx < w; dx++) { consider(x + dx, y - 1); consider(x + dx, y + h); }
    for (let dy = 0; dy < h; dy++) { consider(x - 1, y + dy); consider(x + w, y + dy); }
    if (best >= 0) keep[best] = 1;
  }
  for (const p of placements) {
    const t = p.tileY * width + p.tileX;
    // A woodline is harvested from its outside edge. Mines and buildings
    // still need a free face even after the nearby trees grow in.
    if (!board.protected[t] || !board.blocked[t] || p.defId.endsWith('_tree')) continue;
    const f = footprints.get(p.defId)!;
    keepFace(p.tileX, p.tileY, f.tilesX ?? 1, f.tilesY ?? 1);
  }
  for (const s of playerStarts) {
    for (let dy = 2; dy <= 4; dy++) {
      const exit = (s.tileY + dy) * width + s.tileX;
      keep.fill(1, exit - 1, exit + 2);
    }
    // Reuse the village square for construction when it is level. Prefer an
    // already open approach if the square itself cannot fit the footprint.
    let best = -1, bestScore = -Infinity;
    for (let dy = -6; dy <= 6; dy++) for (let dx = -6; dx <= 6; dx++) {
      const x = s.tileX + dx, y = s.tileY + dy;
      if (x < 0 || x + 3 > width || y < 0 || y + 3 > height) continue;
      const t = y * width + x;
      let clear = true, score = -Math.abs(dy - 2) - Math.abs(dx + 1);
      for (let j = 0; j < 3 && clear; j++) for (let k = 0; k < 3; k++) {
        const n = t + j * width + k;
        if (board.blocked[n] || board.occupied[n] || elevation[n] !== elevation[t] ||
            terrain[n] === 'deep_water' || terrain[n] === 'shallow_water') clear = false;
        if (keep[n] || terrain[n] === 'dirt') score += 12;
      }
      if (clear && score > bestScore) { best = t; bestScore = score; }
    }
    if (best >= 0) for (let j = 0; j < 3; j++) keep.fill(1, best + j * width, best + j * width + 3);
  }
  // Grow a spanning tree from the existing road, then plant its optional leaves
  // from the outside in. Every retained harvest face and house plot keeps its path.
  const road = terrain.findIndex((t, i) => t === 'dirt' && board.reserved[i] && !board.blocked[i]);
  if (road < 0) return;
  const order = new Int32Array(terrain.length), parent = new Int32Array(terrain.length).fill(-1);
  const step = [-width, 1, width, -1], turn = rng.nextInt(0, 3);
  parent[road] = road;
  let current = [road], next: number[] = [], visited = 0;
  function canPlant(i: number): boolean {
    return !keep[i] && !board.occupied[i] &&
      habitatScore(board, terrain[i] === 'meadow' ? 'pine_tree' : 'oak_tree', i) >= 0;
  }
  // Crossing a potential forest tile costs one, following any existing
  // clearing costs zero. One trail can thus serve a whole shoreline or village.
  while (current.length) {
    const p = current.pop()!, x = p % width;
    order[visited++] = p;
    for (let d = 0; d < 4; d++) {
      const delta = step[(d + turn) % 4]!, n = p + delta;
      if (n < 0 || n >= terrain.length || (delta === 1 && x === width - 1) || (delta === -1 && x === 0) ||
          parent[n] !== -1 || board.blocked[n] || terrain[n] === 'deep_water' ||
          Math.abs(elevation[p]! - elevation[n]!) > 1) continue;
      if (canPlant(n)) next.push(n);
      else current.push(n);
      parent[n] = p;
    }
    if (!current.length) [current, next] = [next, current];
  }
  for (let k = visited - 1; k > 0 && trees < target; k--) {
    const i = order[k]!;
    if (!canPlant(i)) {
      keep[parent[i]!] = 1;
    } else {
      board.reserved[i] = 0;
      if (board.place(terrain[i] === 'meadow' ? 'pine_tree' : 'oak_tree', i % width, Math.floor(i / width))) trees++;
      else keep[parent[i]!] = 1;
    }
  }
}

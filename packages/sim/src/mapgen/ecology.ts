import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { culturalTree, stockFjordHarbors } from './cultural-maps.js';
import { canSettle, habitatScore } from './habitat.js';

interface Tile { tileX: number; tileY: number }
const sqDistance = (a: Tile, x: number, y: number) => (a.tileX - x) ** 2 + (a.tileY - y) ** 2;
const isWater = (ground: string | undefined) => ground === 'deep_water' || ground === 'shallow_water';

/** Shallows belong to the walkable island. A reef on a neighbouring islet cannot count as home fishing. */
function homeIslands(board: RmsBoard): Uint8Array {
  const { width, height, terrain, playerStarts } = board.map;
  const owners = new Uint8Array(width * height);
  const queue = new Int32Array(owners.length);
  for (const seat of playerStarts) {
    const owner = seat.playerIndex + 1;
    const origin = seat.tileY * width + seat.tileX;
    owners[origin] = owner;
    queue[0] = origin;
    let tail = 1;
    const visit = (i: number) => {
      if (!owners[i] && terrain[i] !== 'deep_water') { owners[i] = owner; queue[tail++] = i; }
    };
    for (let head = 0; head < tail; head++) {
      const t = queue[head]!;
      if (t % width) visit(t - 1);
      if (t % width < width - 1) visit(t + 1);
      if (t >= width) visit(t - width);
      if (t + width < owners.length) visit(t + width);
    }
  }
  return owners;
}

const BOAR_GROUNDS: Tile[] = [];
const INNER_GROUNDS: Tile[] = [];
for (let y = -18; y <= 18; y++) for (let x = -18; x <= 18; x++) {
  const d = x * x + y * y;
  if (d >= 121 && d <= 324) BOAR_GROUNDS.push({ tileX: x, tileY: y });
  else if (d >= 49 && d < 121) INNER_GROUNDS.push({ tileX: x, tileY: y });
}

export function placeBoars(board: RmsBoard, rng: SeededRng, islands?: Uint8Array): void {
  const { width, height, playerStarts } = board.map;
  const bearings = playerStarts.map(() => rng.nextInt(0, 359));
  const counts = new Uint8Array(playerStarts.length);
  // On a crowded fjord a town's entire 11–18 tile belt may lie offshore.
  // Keep both animals on its own dry headland, outside the six-tile TC apron.
  const crampedCoast = board.template.biome === 'nordic_fjord' && width * height < 512 * playerStarts.length;
  for (const pass of ['private', crampedCoast ? 'headland' : 'shared'] as const) for (const seat of playerStarts) {
    const owner = seat.playerIndex + 1;
    for (let n = counts[seat.playerIndex]!; n < 2; n++) {
      const angle = (bearings[seat.playerIndex]! + 137 * n) % 360;
      const targetX = Math.trunc((13 + 2 * n) * cosDegMilli(angle) / 1000);
      const targetY = Math.trunc((13 + 2 * n) * sinDegMilli(angle) / 1000);
      let best = -1, bestScore = Infinity;
      for (const offset of pass === 'headland' ? INNER_GROUNDS : BOAR_GROUNDS) {
        const x = seat.tileX + offset.tileX, y = seat.tileY + offset.tileY, t = y * width + x;
        if (x < 0 || y < 0 || x >= width || y >= height || (pass !== 'shared' && board.local[t] !== owner) ||
            islands && islands[t] !== owner || board.bridgeDeck[t] || board.occupied[t] ||
            board.blocked[t] || !canSettle(board, 'wild_boar', t)) continue;
        // Even a shared hunt remains >=10 tiles from every TC, including spawn exits.
        if (pass === 'shared' && playerStarts.some(other => sqDistance(other, x, y) < 100)) continue;
        // Keep the pair in its hunting ring; prefer existing forage to a reclaimed clearing.
        const habitat = habitatScore(board, 'wild_boar', t);
        const score = (offset.tileX - targetX) ** 2 + (offset.tileY - targetY) ** 2 +
          (board.reserved[t] ? 4096 : 0) + (habitat < 0 ? 8192 : 0) +
          (pass === 'headland' && sqDistance(seat, x, y) < 64 ? 16384 : 0);
        if (score < bestScore) { best = t; bestScore = score; }
      }
      if (best < 0 && pass === 'private') break;
      if (best < 0 || !board.place('wild_boar', best % width, Math.floor(best / width), true, true)) {
        throw new RmsLayoutError('No boar hunting ground for player ' + seat.playerIndex + ' on ' + board.map.id);
      }
      counts[seat.playerIndex] = n + 1;
    }
  }
}

function placeFish(board: RmsBoard, rng: SeededRng, islands?: Uint8Array): void {
  const { terrain, width, height, playerStarts } = board.map;
  // 1 = wadeable shoreline with a land approach, 2 = a shoal of contiguous deep-water cells.
  const habitat = new Uint8Array(terrain.length);
  let wet = false;
  for (let i = 0; i < terrain.length; i++) {
    if (!isWater(terrain[i]) || board.reserved[i] || board.occupied[i]) continue;
    const x = i % width;
    const neighbors = [x > 0 ? i - 1 : -1, x + 1 < width ? i + 1 : -1, i - width, i + width];
    let land = 0, deep = 0;
    for (const n of neighbors) {
      if (n < 0 || n >= terrain.length) continue;
      if (terrain[n] === 'deep_water') deep++;
      else if (!isWater(terrain[n])) land++;
    }
    if (terrain[i] === 'shallow_water' && land) habitat[i] = 1;
    if (terrain[i] === 'deep_water' && deep >= 2) habitat[i] = 2;
    wet ||= !!habitat[i];
  }
  if (!wet) return;
  const used = new Uint8Array(terrain.length);
  function stock(x: number, y: number, kind: number, allowReserved = false): boolean {
    if ((used[y * width + x]! & kind) || !board.place(kind === 1 ? 'shore_fish' : 'deep_fish', x, y, true, allowReserved)) return false;
    // Keep separate fishing spots a boat length apart even across generation blocks.
    for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) {
      const tx = x + dx, ty = y + dy;
      if (dx * dx + dy * dy < 16 && tx >= 0 && ty >= 0 && tx < width && ty < height) {
        const t = ty * width + tx;
        used[t] = used[t]! | kind;
      }
    }
    return true;
  }
  stockFjordHarbors(board, stock);
  if (islands) for (const s of playerStarts) {
    const needed = [0, 3, 4];
    // Expand out from the TC. Rotate each search ring so tied bearings vary with the seed.
    for (let radius = 1; radius < Math.max(width, height) && (needed[1] || needed[2]); radius++) {
      const phase = rng.nextInt(0, radius * 8 - 1);
      for (let step = 0; step < radius * 8; step++) {
        const side = (step + phase) % (radius * 8), along = side % (radius * 2) - radius;
        const edge = Math.floor(side / (radius * 2));
        const x = s.tileX + [along, radius, -along, -radius][edge]!;
        const y = s.tileY + [-radius, along, radius, -along][edge]!;
        if (x < 0 || y < 0 || x >= width || y >= height) continue;
        const t = y * width + x, kind = habitat[t]!;
        if (!needed[kind] || (used[t]! & kind) || kind === 1 && islands[t] !== s.playerIndex + 1) continue;
        const ds = sqDistance(s, x, y);
        if (playerStarts.some(other => other !== s && sqDistance(other, x, y) <= ds)) continue;
        if (stock(x, y, kind)) needed[kind] = needed[kind]! - 1;
      }
    }
    if (needed[1] || needed[2]) throw new RmsLayoutError('Insufficient fishing grounds near P' + s.playerIndex);
  }
  // One candidate per habitat per 15x15 bay. Inspect the entire block when a river is only one tile wide.
  const stride = 15;
  for (let y = 0; y < height; y += stride) for (let x = 0; x < width; x += stride) {
    const w = Math.min(stride, width - x), h = Math.min(stride, height - y), area = w * h;
    const phase = rng.nextInt(0, area - 1);
    let stocked = 0;
    for (let j = 0; j < area && stocked !== 3; j++) {
      const k = (phase + j) % area;
      const tx = x + k % w, ty = y + Math.floor(k / w), t = ty * width + tx;
      const kind = habitat[t]!;
      if (kind && !(kind & (stocked | used[t]!)) && stock(tx, ty, kind)) stocked |= kind;
    }
  }
}

const DEN_OFFSETS: Tile[] = [];
for (let y = -6; y <= 6; y++) for (let x = -6; x <= 6; x++) {
  if (x * x + y * y <= 36) DEN_OFFSETS.push({ tileX: x, tileY: y });
}
DEN_OFFSETS.sort((a, b) => sqDistance(a, 0, 0) - sqDistance(b, 0, 0));

function guardSite(board: RmsBoard, site: Tile, defId: string, count: number, turn: number): boolean {
  const { width, height } = board.map;
  const available: Tile[] = [];
  const culture = culturalTree(board);
  for (const d of DEN_OFFSETS) {
    const x = site.tileX + (turn & 1 ? d.tileY : d.tileX) * (turn & 2 ? -1 : 1);
    const y = site.tileY + (turn & 1 ? d.tileX : d.tileY) * (turn & 4 ? -1 : 1);
    const t = y * width + x;
    const guardClearance = board.map.playerStarts.length >= 6 && Math.min(width, height) <= 72 ? 11 : 14;
    const nearTown = board.local[t] && (!culture || board.map.playerStarts.some(s => sqDistance(s, x, y) < guardClearance ** 2));
    if (x < 0 || y < 0 || x >= width || y >= height || nearTown || board.reserved[t] ||
        board.occupied[t] || board.blocked[t] || habitatScore(board, defId, t) < 0) continue;
    available.push({ tileX: x, tileY: y });
  }
  for (const center of available) {
    const pack = available.filter(p => sqDistance(p, center.tileX, center.tileY) <= 4).slice(0, count);
    if (pack.length !== count) continue;
    for (const p of pack) board.place(defId, p.tileX, p.tileY, true);
    return true;
  }
  return false;
}

function placePredators(board: RmsBoard, rng: SeededRng): void {
  if (board.template.biome === 'east_asia_jiangnan') return;
  const { placements, playerStarts, width, height } = board.map;
  const relics = placements.filter(p => p.defId === 'relic');
  const gold = placements.filter(p => p.defId === 'rich_gold_mine');
  const center = { tileX: Math.floor(width / 2), tileY: Math.floor(height / 2) };
  const maze = board.template.id === 'black_forest_maze';
  const clearings = maze ? relics.filter(p => gold.some(g => sqDistance(g, p.tileX, p.tileY) <= 25)) : [];
  const shrine = board.template.biome === 'japanese_sakura';
  if (shrine) guardSite(board, center, 'deer', 2, 0);
  const sites = shrine ? [...gold, ...placements.filter(p => p.defId === 'rich_stone_mine')] :
    [...clearings, center, ...gold, ...relics, ...placements.filter(p => p.defId === 'sacred_site')];
  const guarded: Tile[] = [];
  const limit = maze ? Math.max(4, clearings.length) : Math.max(2, Math.ceil(playerStarts.length / 2));
  const desert = board.template.biome === 'desert' || board.template.biome === 'desert_oasis';
  const bears = !culturalTree(board) || board.template.biome === 'nordic_fjord';
  for (const site of sites) {
    if (guarded.some(p => sqDistance(p, site.tileX, site.tileY) < 36)) continue;
    const turn = rng.nextInt(0, 7);
    const count = board.template.biome === 'desert' ? 1 : rng.nextInt(2, 3);
    if (!guardSite(board, site, desert ? 'desert_lion' : 'gray_wolf', count, turn)) continue;
    if (!desert && bears && guarded.length % 3 === 0) guardSite(board, site, 'brown_bear', 1, turn ^ 6);
    guarded.push(site);
    if (guarded.length >= limit) break;
  }
}

export function placeMapEcology(board: RmsBoard, rng: SeededRng): void {
  const islands = board.template.biome === 'archipelago' ? homeIslands(board) : undefined;
  if (board.template.id !== 'black_forest_maze') placeBoars(board, rng.fork(1), islands);
  placeFish(board, rng.fork(2), islands);
  placePredators(board, rng.fork(3));
}

import { type PlayerStartSlot } from '@empire/contracts';
import { atan2MilliDeg, type SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { noiseField } from './noise.js';
import { placeOasisResources } from './resources.js';

const TREES = ['', 'pine_tree', 'oak_tree', 'palm_tree'] as const;

function cutTrail(board: RmsBoard, a: PlayerStartSlot, b: PlayerStartSlot, bend: number, radius: number): void {
  const { width, height } = board.map;
  const dx = b.tileX - a.tileX;
  const dy = b.tileY - a.tileY;
  const span = Math.max(Math.abs(dx), Math.abs(dy));
  if (!span) return;
  for (let k = 0; k <= span; k++) {
    // Parabolic offset is zero at the towns and reaches bend at the saddle.
    const offset = Math.trunc(4 * k * (span - k) * bend / (span * span));
    const cx = a.tileX + Math.round((dx * k - dy * offset) / span);
    const cy = a.tileY + Math.round((dy * k + dx * offset) / span);
    for (let y = Math.max(0, cy - radius); y <= Math.min(height - 1, cy + radius); y++) {
      for (let x = Math.max(0, cx - radius); x <= Math.min(width - 1, cx + radius); x++) {
        const i = y * width + x;
        if (board.woodland[i] && !board.local[i]) board.reserved[i] = 1;
        board.woodland[i] = 0;
      }
    }
  }
}

function forestPasses(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts } = board.map;
  const angle = (s: PlayerStartSlot) => atan2MilliDeg(2 * s.tileY - height, 2 * s.tileX - width);
  const ring = [...playerStarts].sort((a, b) => angle(a) - angle(b) || a.playerIndex - b.playerIndex);
  const scale = Math.min(width, height);
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i]!;
    const b = ring[(i + 1) % ring.length]!;
    // With two towns the two directions bow to opposite sides of the same wall.
    const bend = ring.length === 2
      ? Math.max(6, Math.trunc(scale / 6)) : rng.nextInt(-Math.floor(scale / 12), Math.floor(scale / 12));
    cutTrail(board, a, b, bend, rng.nextInt(1, 2));
  }
}

function ponds(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  const count = Math.max(1, Math.min(5, Math.floor(width * height / 4200) + 1));
  const radius = Math.min(10, Math.max(2, Math.floor(Math.min(width, height) / 20)));
  const used: Array<{ x: number; y: number }> = [];
  for (let i = 0; i < count; i++) {
    const rx = rng.nextInt(Math.max(2, radius - 1), radius + 1);
    const ry = rng.nextInt(Math.max(2, radius - 2), radius);
    for (let attempt = 0; attempt < 64; attempt++) {
      const cx = rng.nextInt(rx + 2, width - rx - 3);
      const cy = rng.nextInt(ry + 2, height - ry - 3);
      if (playerStarts.some(s => (cx - s.tileX) ** 2 + (cy - s.tileY) ** 2 < (8 + rx) ** 2)) continue;
      if (used.some(s => (cx - s.x) ** 2 + (cy - s.y) ** 2 < (rx * 3) ** 2)) continue;
      used.push({ x: cx, y: cy });
      const limit = rx * rx * ry * ry;
      for (let y = cy - ry - 1; y <= cy + ry + 1; y++) {
        for (let x = cx - rx - 1; x <= cx + rx + 1; x++) {
          const cost = ((x - cx) * ry) ** 2 + ((y - cy) * rx) ** 2;
          const j = y * width + x;
          if (cost < limit) {
            terrain[j] = 'shallow_water';
            elevation[j] = 0;
            board.woodland[j] = 0;
          } else if (cost < 2 * limit) {
            terrain[j] = 'sand';
            elevation[j] = 1;
          }
        }
      }
      break;
    }
  }
}

function rivers(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  const vertical = height >= width;
  const length = vertical ? height : width;
  const span = vertical ? width : height;
  const index = (bank: number, row: number) => vertical ? row * width + bank : bank * width + row;
  const near = playerStarts.map(s => vertical ? s.tileX : s.tileY);
  const leftBank = Math.max(1, ...near.filter(x => 2 * x < span).map(x => x + 7));
  const rightBank = Math.min(span - 2, ...near.filter(x => 2 * x >= span).map(x => x - 7));
  const available = rightBank - leftBank + 1;
  const island = Math.max(3, Math.trunc(span / 22));
  // Eight towns on a 48-wide board need most dry ground for their guaranteed ore and wood.
  const shortOfLand = width * height < playerStarts.length * 420;
  const channel = shortOfLand ? 2 : Math.max(2, Math.min(Math.floor((available - island - 2) / 2),
    Math.round(span * board.template.waterCoveragePercent / 200)));
  const gap = Math.max(island, Math.floor(span * 16 / 100) - channel);
  const sway = noiseField(length, 1, Math.max(11, Math.floor(length / 5)), rng);
  const islandNoise = noiseField(length, 1, Math.max(13, Math.floor(length / 4)), rng);
  const amplitude = Math.max(0, Math.floor((available - 2 * channel - gap) / 4));
  const fords = rng.nextInt(2, 3);
  const fordRows = new Uint8Array(length);
  for (let f = 0; f < fords; f++) {
    const jitter = Math.floor(length / (8 * fords));
    const middle = Math.floor((2 * f + 1) * length / (2 * fords)) + rng.nextInt(-jitter, jitter);
    const r = rng.nextInt(1, 2);
    fordRows.fill(1, middle - r, middle + r + 1);
  }
  for (let row = 0; row < length; row++) {
    const turn = Math.trunc((sway[row]! - 128) * amplitude / 128);
    const middle = Math.floor((leftBank + rightBank) / 2) + turn;
    const split = Math.min(available - channel * 2, gap + Math.trunc(islandNoise[row]! * amplitude / 512));
    const start = Math.max(leftBank, Math.min(rightBank + 1 - split - channel * 2,
      middle - Math.floor((split + channel * 2) / 2)));
    const end = start + 2 * channel + split;
    for (let x = start - 2; x < end + 2; x++) {
      if (x < 0 || x >= span) continue;
      const j = index(x, row);
      const inWater = (x >= start && x < start + channel) || (x >= end - channel && x < end);
      if (inWater) {
        terrain[j] = fordRows[row] ? 'shallow_water' : 'deep_water';
        elevation[j] = 0;
        board.woodland[j] = 0;
      } else if (x === start - 1 || x === start + channel || x === end - channel - 1 || x === end) {
        terrain[j] = 'sand';
        elevation[j] = 1;
      }
      // A crossing is a continuous lane over both rivers and their island.
      if (fordRows[row]) {
        board.woodland[j] = 0;
        if (!shortOfLand || x >= start && x < end) board.reserved[j] = 1;
      }
    }
  }
}

function paintFrostspine(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation } = board.map;
  const canopy = noiseField(width, height, Math.max(4, Math.floor(Math.min(width, height) / 15)), rng);
  for (let y = 0; y < height; y++) {
    const ay = Math.abs(Math.trunc((2 * y - height + 1) * 128 / height));
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const ax = Math.abs(Math.trunc((2 * x - width + 1) * 128 / width));
      const grove = canopy[Math.min(y, height - 1 - y) * width + Math.min(x, width - 1 - x)]!;
      const across = Math.min(ax, ay);
      const ridge = Math.max(ax, ay) + Math.trunc(across / 2) + Math.trunc((grove - 128) / 28);
      const pass = across <= 12;
      // A two-level cliff rims the summit except for four broad, stepped saddles.
      const z = ridge < 51 ? 4 : pass && ridge < 67 ? 3 : ridge < 84 ? 2 : 1;
      elevation[i] = z;
      terrain[i] = z === 4 ? 'snow' : z > 1 ? 'rock' : grove < 105 ? 'meadow' : 'grass';
      if (pass && ridge >= 47 && ridge < 85) {
        if (z < 4) terrain[i] = 'dirt';
        board.reserved[i] = 1;
      } else if ((z === 2 || (z === 4 && ridge > 38 && !pass)) && grove > 140) board.woodland[i] = 1;
      else if (z === 1 && grove > 169) board.woodland[i] = 2;
    }
  }
}

function paintSilkRoad(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation } = board.map;
  const dunes = noiseField(width, height, Math.max(4, Math.floor(Math.min(width, height) / 12)), rng);
  for (let y = 0; y < height; y++) {
    const ay = Math.abs(Math.trunc((2 * y - height + 1) * 128 / height));
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const ax = Math.abs(Math.trunc((2 * x - width + 1) * 128 / width));
      const grain = dunes[Math.min(i, dunes.length - 1 - i)]!;
      const lake = 4 * ax * ax + 9 * ay * ay;
      const shore = 114 + Math.trunc((grain - 128) / 26);
      if (lake < shore * shore) {
        // The old west–east causeway lies under shallow water between two deeper pools.
        terrain[i] = lake < 78 * 78 && ay > 8 ? 'deep_water' : 'shallow_water';
        elevation[i] = 0;
        continue;
      }
      const meadow = lake < (shore + 40) ** 2;
      // The caravan track forks along either shore and rejoins at the other terminus.
      const bankRoad = Math.max(0, 47 - Math.trunc(Math.max(0, ax - 24) * 47 / 58));
      const road = ay <= 3 || Math.abs(ay - bankRoad) <= 3;
      terrain[i] = road ? 'dirt' : meadow ? (grain > 115 ? 'meadow' : 'grass') : 'sand';
      elevation[i] = !meadow && !road && grain > 187 ? 2 : 1;
      if (!road && (meadow ? grain > 139 : grain > 214)) board.woodland[i] = 3;
      if (road && ax < 92 && ay <= 3) board.reserved[i] = 1;
    }
  }
}

export function paintLandscape(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  const recipe = board.template;
  if (recipe.biome === 'alpine') return paintFrostspine(board, rng);
  if (recipe.biome === 'desert') return paintSilkRoad(board, rng);
  const forest = recipe.biome === 'forest';
  const basin = recipe.centerResourceCluster;
  const wet = recipe.biome === 'riverlands';
  const span = Math.min(width, height);
  const hills = noiseField(width, height, Math.max(10, Math.floor(span / 5)), rng);
  const canopy = noiseField(width, height, Math.max(6, Math.floor(span / 12)), rng);
  const detail = noiseField(width, height, 4, rng);
  for (let y = 0; y < height; y++) {
    const ny = Math.trunc((2 * y - height + 1) * 128 / height);
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const nx = Math.trunc((2 * x - width + 1) * 128 / width);
      const rr = nx * nx + ny * ny;
      const broad = hills[i]!;
      const grove = canopy[i]!;
      const grain = detail[i]!;
      const level = Math.min(5, 1 + Math.floor((broad * 3 + grain) * recipe.elevationBands / 1024));
      let high = level;
      if (basin && rr < 1900 + grove * 3) high = Math.min(5, level + (rr < 750 + grove * 2 ? 2 : 1));
      elevation[i] = high;
      terrain[i] = basin && rr < 1200 ? (grain > 130 ? 'rock' : 'dirt')
        : high > 2 && grain > 150 ? 'rock' : grove < 87 ? 'meadow' : grain < 62 ? 'dirt' : 'grass';
      let nearest = Number.MAX_SAFE_INTEGER;
      let second = Number.MAX_SAFE_INTEGER;
      let firstTown = 0;
      let nextTown = 0;
      for (let p = 0; p < playerStarts.length; p++) {
        const s = playerStarts[p]!;
        const sq = (s.tileX - x) ** 2 + (s.tileY - y) ** 2;
        if (sq < nearest) {
          second = nearest; nextTown = firstTown;
          nearest = sq; firstTown = p;
        } else if (sq < second) {
          second = sq;
          nextTown = p;
        }
      }
      if (nearest <= 36) {
        terrain[i] = 'grass';
        elevation[i] = 1;
        continue;
      }
      let woods = grove * 3 + grain > 4 * (215 - recipe.forestDensityPercent * 2);
      if (forest && playerStarts.length > 1) {
        const a = playerStarts[firstTown]!;
        const b = playerStarts[nextTown]!;
        const spanBetween = Math.max(Math.abs(a.tileX - b.tileX), Math.abs(a.tileY - b.tileY));
        // The difference of squared distances grows linearly away from the bisector.
        // Fill it solidly to separate clearings; noise shapes the outer forest edge.
        const ridge = Math.max(2, Math.trunc(span / 35)) + Math.trunc(grove / 34);
        woods = second - nearest <= 2 * spanBetween * ridge || (grove > 127 && nearest > 260);
      }
      if ((nearest < 110 && !forest) || (basin && rr < 1800)) woods = false;
      if (woods) board.woodland[i] = wet && broad > 158 ? 3 : broad + grain > 277 ? 2 : 1;
    }
  }
  if (forest) forestPasses(board, rng);
  else if (wet) rivers(board, rng);
  else if (!basin && recipe.waterCoveragePercent > 0) ponds(board, rng);

  // The Manhattan lower envelope grades every shoreline and the apron of each town.
  // This prevents a tiny impassable cliff from forcing excavation into a deep riverbank.
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      if (x) elevation[i] = Math.min(elevation[i]!, elevation[i - 1]! + 1);
      if (y) elevation[i] = Math.min(elevation[i]!, elevation[i - width]! + 1);
    }
  }
  for (let y = height - 1; y >= 0; y--) {
    for (let x = width - 1; x >= 0; x--) {
      const i = y * width + x;
      if (x + 1 < width) elevation[i] = Math.min(elevation[i]!, elevation[i + 1]! + 1);
      if (y + 1 < height) elevation[i] = Math.min(elevation[i]!, elevation[i + width]! + 1);
    }
  }
}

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
        const dx = x - vein.x;
        const dy = y - vein.y;
        const margin = r2 > radius * radius ? 8192 : 0;
        candidates.push({ x, y, score: margin + (dx * dx + 2 * dy * dy) * 4 + rng.nextInt(0, 7) });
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
  if (board.template.biome === 'desert') placeOasisResources(board);
  else if (board.template.centerResourceCluster) mineBasin(board, rng, buffer);
  for (let i = 0; i < board.woodland.length; i++) {
    const kind = board.woodland[i]!;
    if (kind && !buffer[i] && !board.occupied[i] && !board.reserved[i]) {
      board.place(TREES[kind]!, i % width, Math.floor(i / width));
    }
  }
}

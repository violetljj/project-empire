import { BASE_CONTENT_PACK } from '@empire/data';
import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { canSettle, habitatScore } from './habitat.js';
import { noiseField } from './noise.js';
import { needsForestBanks } from './starts.js';

export function isCompactBlackForest(board: RmsBoard): boolean {
  return board.template.id === 'black_forest_maze' && board.map.width * board.map.height <= 96 ** 2;
}

/** At the minimum custom size the bank lane doubles as a gathering aisle.
 * Two high-grade outcrops fit the rim without carving another road per village. */
export function equipForestBanks(board: RmsBoard): void {
  const { width, height, elevation, playerStarts } = board.map;
  const kit = [
    ...Array<string>(4).fill('sheep'), ...Array<string>(5).fill('berry_bush'),
    'oak_tree', 'pine_tree', 'deer', 'deer',
    'rich_gold_mine', 'rich_gold_mine', 'rich_stone_mine',
  ];
  for (const s of playerStarts) {
    const inward = s.tileX < width/2 ? 1 : -1;
    const spine = s.tileX + 5 * inward;
    let placed = 0;
    for (const dy of [0,1,-1,2,-2,3,-3,4,-4,5,-5,6,-6]) {
      const y = s.tileY + dy;
      if (y < 0 || y >= height) continue;
      for (const side of [inward,-inward]) {
        const x = spine + side;
        if (placed >= kit.length || x < 0 || x >= width || spine < 0 || spine >= width) continue;
        const t = y * width + x, original = elevation[t]!;
        // Habitat and hauling must be checked against the final grade beside the lane.
        // An occupied or unsuitable plot keeps its original terrain.
        elevation[t] = Math.min(original, elevation[y * width + spine]! + 1);
        if (board.place(kit[placed]!, x, y, true)) placed++;
        else elevation[t] = original;
      }
    }
    if (placed !== kit.length) throw new RmsLayoutError('Insufficient forest village plots at TC ' + s.playerIndex);
  }
}

/** Claim the four woodland vaults while the rim economies are still unassigned.
 * Seek distinct chambers with a dry 5×3 floor, an exposed seam and room for a pack. */
export function placeCompactGlades(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain } = board.map;
  if (needsForestBanks(width, height, playerStarts.length)) {
    for (const s of playerStarts) {
      const candidates: { t: number; score: number }[] = [];
      const inward = s.tileX < width/2 ? 1 : -1;
      for (let dy = -6; dy <= 6; dy++) for (let dx = 10; dx <= 17; dx++) {
        const x = s.tileX + inward*dx, y = s.tileY + dy, d = dx*dx + dy*dy;
        if (x < 0 || x >= width || y < 0 || y >= height || d < 121 || d > 324) continue;
        const t = y*width+x;
        if (board.occupied[t] || board.reserved[t] || !canSettle(board, 'wild_boar', t) ||
            playerStarts.some(other => other !== s && (other.tileX-x)**2 + (other.tileY-y)**2 <= d)) continue;
        candidates.push({ t, score: (dx-13)**2 + dy*dy });
      }
      candidates.sort((a,b) => a.score-b.score || a.t-b.t);
      for (const candidate of candidates.slice(0,2)) board.reserved[candidate.t] = 1;
    }
  }
  const candidates: { x: number; y: number; clearance: number; spread: number; tie: number }[] = [];
  for (let y = 3 + rng.nextInt(0,1); y < height-3; y += 2) {
    for (let x = 3 + rng.nextInt(0,1); x < width-3; x += 2) {
      let dry = true;
      for (let dy = -1; dry && dy <= 1; dy++) for (let dx = -2; dx <= 2; dx++) {
        const t = (y+dy)*width+x+dx;
        if (board.occupied[t] || board.reserved[t] || terrain[t] === 'deep_water' || terrain[t] === 'shallow_water') dry = false;
      }
      if (!dry) continue;
      if (!canSettle(board, 'rich_gold_mine', y * width + x - 1) &&
          !canSettle(board, 'rich_gold_mine', y * width + x + 1)) continue;
      const clearance = Math.min(...playerStarts.map(s => (s.tileX-x)**2 + (s.tileY-y)**2));
      candidates.push({ x, y, clearance, spread: width*width + height*height, tie: rng.nextUint32() });
    }
  }
  for (let k = 0; k < 4; k++) {
    let best: typeof candidates[number] | undefined, score = -Infinity;
    for (const cell of candidates) {
      if (cell.spread < 49) continue;
      // Prefer a safe den. Saturating clearance distributes vaults around the
      // woodland instead of packing all four into the very centre.
      const safeFloor = cell.clearance >= 22**2 ? 3 : cell.clearance >= 20**2 ? 2 : cell.clearance >= 17**2 ? 1 : 0;
      const priority = 2000 * safeFloor +
        Math.min(23**2, cell.clearance) + Math.min(30**2, cell.spread);
      if (priority > score || priority === score && cell.tie < best!.tie) { best = cell; score = priority; }
    }
    if (!best) throw new RmsLayoutError('No space for a hidden forest clearing on ' + board.map.id);
    let side = rng.nextInt(0, 1) ? 1 : -1;
    if (!canSettle(board, 'rich_gold_mine', best.y * width + best.x + side)) side = -side;
    if (!board.place('relic', best.x-side, best.y, true) ||
        !board.place('rich_gold_mine', best.x+side, best.y, true)) {
      throw new RmsLayoutError(`Incomplete forest clearing at (${best.x}, ${best.y}) on ${board.map.id}`);
    }
    for (const cell of candidates) cell.spread = Math.min(cell.spread, (cell.x-best.x)**2 + (cell.y-best.y)**2);
  }
}

/** A spring feeds each of the four forest hollows. The crater's pools sit inside
 * the caldera, leaving its high rim and its ore-bearing central floor intact. */
export function paintExtremeLand(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  const crater = board.template.biome === 'mineral_crater';
  const span = Math.min(width, height);
  const grove = noiseField(width, height, Math.max(4, Math.floor(span / 15)), rng);
  const phase = rng.nextInt(0, 89);
  const pools = Array.from({ length: 4 }, (_, j) => {
    const angle = phase + j * 90, radius = crater ? 43 : 56;
    return [Math.trunc(radius * cosDegMilli(angle) / 1000), Math.trunc(radius * sinDegMilli(angle) / 1000)] as const;
  });
  for (let y = 0; y < height; y++) {
    const ny = Math.trunc((2*y+1-height) * 128 / height);
    for (let x = 0; x < width; x++) {
      const nx = Math.trunc((2*x+1-width) * 128 / width), i = y * width + x;
      const grain = grove[i]!, ripple = (grain - 128) >> 5;
      const radius = nx * nx + ny * ny + 40 * ripple;
      let z = crater ? (radius < 28**2 ? 0 : radius < 49**2 ? 1 : radius < 71**2 ? 2 :
        radius < 87**2 ? 3 : radius < 116**2 ? 4 : radius < 134**2 ? 3 : 2) : (grain > 127 ? 2 : 1);
      // Start plateaus meet the rim across one-level steps, including diagonal corners.
      const home = board.local[i];
      if (home) {
        const s = playerStarts[home-1]!;
        // The crater's high rim needs a level shelf for the whole berry patch,
        // including its four immediate neighbours, before the first uphill step.
        const apron = crater ? 8 : 5;
        z = Math.min(z, Math.max(1, Math.max(Math.abs(s.tileX-x), Math.abs(s.tileY-y)) - apron));
      }
      elevation[i] = z;
      terrain[i] = crater && (z === 0 || z >= 3 && grain > 95) ? 'rock' : grain > 148 ? 'grass' : 'meadow';
      board.woodland[i] = crater ? (radius > 55**2 && grain > 181 ? (grain > 199 ? 1 : 2) : 0) :
        (grain > 152 ? 2 : 1);
      for (const [cx, cy] of pools) {
        const d = (nx - cx) ** 2 + 2 * (ny - cy) ** 2;
        const bank = (crater ? 20 : 17) + ripple;
        if (d > (bank+2)**2) continue;
        terrain[i] = d > bank**2 ? 'sand' : d > (bank-4)**2 ? 'shallow_water' : 'deep_water';
        board.woodland[i] = 0;
        break;
      }
    }
  }
}

/** Keep a relic and a rich seam in the same small chamber. The existing reserved
 * relic trail still reaches it after the surrounding old-growth forest is planted. */
function glades(board: RmsBoard, buffer: Uint8Array, rng: SeededRng): void {
  const { width, height, placements, playerStarts } = board.map;
  const relics = placements.filter(p => p.defId === 'relic');
  // Start at an outlying relic; the first relic is normally right at the road junction.
  const count = Math.max(4, Math.min(8, 2 + Math.floor(width*height/(512*playerStarts.length))));
  let made = 0;
  for (let j = 0; j < relics.length && made < count; j++) {
    const p = relics[(j+1) % relics.length]!;
    const phase = rng.nextInt(0, 359);
    for (let k = 0; k < 24; k++) {
      const angle = phase + (k % 12) * 30;
      const radius = k < 12 ? 3 : 5;
      const x = p.tileX + Math.trunc(radius * cosDegMilli(angle) / 1000);
      const y = p.tileY + Math.trunc(radius * sinDegMilli(angle) / 1000);
      if (x < 1 || y < 1 || x+1 >= width || y+1 >= height || buffer[y*width+x] ||
          playerStarts.some(s => (x-s.tileX)**2 + (y-s.tileY)**2 < 400) ||
          !board.place('rich_gold_mine', x, y, true)) continue;
      for (let dy = -3; dy <= 3; dy++) {
        const row = p.tileY+dy;
        if (row < 0 || row >= height) continue;
        const r = 4 - Math.abs(dy);
        buffer.fill(1, row*width+Math.max(0,p.tileX-r), row*width+Math.min(width,p.tileX+r+1));
      }
      for (let row = y-1; row <= y+1; row++) buffer.fill(1, row*width+x-1, row*width+x+2);
      made++;
      break;
    }
  }
}

export function plantBlackForest(board: RmsBoard, rng: SeededRng, buffer: Uint8Array): void {
  const { width, height, placements, terrain, playerStarts } = board.map;
  const compact = isCompactBlackForest(board);
  // The two banks share one road at this scale. Plant the whole canopy in the
  // final pass once every clearing, quarry entrance and fishery has an approach.
  if (needsForestBanks(width, height, playerStarts.length)) return;
  if (compact) {
    // The village kits already reserved their actual collecting faces and
    // paths to each TC. Blanket halos around them would consume the entire valley.
    buffer.fill(0);
    for (const p of placements) {
      if (p.defId !== 'relic') continue;
      for (let dy = -3; dy <= 3; dy++) {
        const r = 4 - Math.abs(dy), y = p.tileY+dy;
        if (y < 0 || y >= height) continue;
        buffer.fill(1, y*width+Math.max(0,p.tileX-r), y*width+Math.min(width,p.tileX+r+1));
      }
    }
  } else {
    glades(board, buffer, rng);
  }
  const area = width * height;
  let trees = placements.filter(p => p.defId === 'oak_tree' || p.defId === 'pine_tree').length;
  for (let i = 0; i < area; i++) {
    // The TC's existing gate reservation remains open. The rest of its level
    // six-tile apron can meet the forest edge without changing the terrain.
    if (compact && board.local[i] && terrain[i] === 'grass') board.woodland[i] ||= 1;
    if (buffer[i] || board.reserved[i] || board.occupied[i] || (board.woodland[i] &&
        habitatScore(board, board.woodland[i] === 1 ? 'pine_tree' : 'oak_tree', i) < 0)) board.woodland[i] = 0;
    if (board.woodland[i]) trees++;
  }
  // Open settlement valleys outwards from already accessible gates. Stopping
  // at the actual tree quota leaves dense, continuous forest between the old roads.
  const target = Math.round(area * board.template.forestDensityPercent / 100);
  // After the kits are committed, compact valleys can regrow along their survey
  // routes. Keep the TC clearings, the road itself and the mining aprons open;
  // the final land flood certifies (and cuts through) these secondary stands.
  for (let i = 0; !compact && trees < target && i < area; i++) {
    if (!board.reserved[i] || board.occupied[i] || buffer[i] ||
        (terrain[i] !== 'grass' && terrain[i] !== 'meadow') ||
        habitatScore(board, terrain[i] === 'grass' ? 'oak_tree' : 'pine_tree', i) < 0) continue;
    const x = i % width, y = Math.floor(i/width), s = playerStarts[board.local[i]! - 1];
    if (s && (x - s.tileX)**2 + (y - s.tileY)**2 <= 36) continue;
    board.reserved[i] = 0;
    board.woodland[i] = terrain[i] === 'grass' ? 2 : 1;
    trees++;
  }
  let toOpen = trees - target;
  const queue = new Int32Array(area), seen = new Uint8Array(area);
  let tail = 0;
  function offer(i: number): void {
    if (i < 0 || i >= area || seen[i] || terrain[i] === 'deep_water' || board.blocked[i]) return;
    seen[i] = 1;
    queue[tail++] = i;
    if (board.woodland[i] && toOpen > 0) { board.woodland[i] = 0; toOpen--; }
  }
  for (const s of playerStarts) offer((s.tileY+3)*width+s.tileX);
  for (const p of placements) {
    if (p.defId !== 'neutral_market' && p.defId !== 'trade_waystation') continue;
    if (p.tileX) offer(p.tileY*width+p.tileX-1);
  }
  for (let head = 0; head < tail && toOpen > 0; head++) {
    const i = queue[head]!, x = i % width;
    if (x) offer(i-1);
    if (x+1 < width) offer(i+1);
    if (i >= width) offer(i-width);
    if (i+width < area) offer(i+width);
  }
  for (let i = 0; i < area; i++) {
    const kind = board.woodland[i]!;
    if (kind) board.place(kind === 1 ? 'pine_tree' : 'oak_tree', i % width, Math.floor(i/width));
  }
}

const oreYields = new Map(BASE_CONTENT_PACK.entities.filter(e =>
  e.resourceNode?.resourceType === 'gold' || e.resourceNode?.resourceType === 'stone')
  .map(e => [e.id, e.resourceNode!.initialAmount]));

/** Every third row is left as a working face. A spreading, stepped vein can
 * occupy the other two rows without enclosing unmineable interior deposits. */
export function placeCraterVeins(board: RmsBoard, rng: SeededRng, buffer: Uint8Array): void {
  const { width, height, placements, terrain, playerStarts } = board.map;
  const phase = rng.nextInt(0, 359), offset = rng.nextInt(0, 2);
  for (const [kindIndex, kind] of (['gold', 'stone'] as const).entries()) {
    const ordinary = kind + '_mine', rich = 'rich_' + ordinary;
    const unit = oreYields.get(ordinary)!, high = oreYields.get(rich)!;
    const baseline = placements.reduce((sum,p) => sum + (p.defId === ordinary ? unit : p.defId === rich ? high : 0), 0);
    const extra = Math.round(1.8 * baseline);
    const richCount = Math.max(2, Math.round(extra * .36 / high));
    const normalCount = Math.max(0, Math.ceil((extra - richCount * high) / unit));
    const seams = Array.from({ length: 8 }, (_, j) => {
      const outer = j >= 4, angle = phase + j % 4 * 90 + kindIndex * 45 + (outer ? 19 : 0);
      const radius = outer ? 31 : 9;
      return [Math.floor(width/2 + width*radius*cosDegMilli(angle)/100000),
        Math.floor(height/2 + height*radius*sinDegMilli(angle)/100000)] as const;
    });
    let placed = 0;
    for (let r = 0; r < Math.max(width, height) && placed < richCount + normalCount; r++) {
      for (let j = 0; j < seams.length; j++) {
        const [cx,cy] = seams[j]!;
        for (let dy = -r; dy <= r && placed < richCount + normalCount; dy++) {
          const y = cy+dy;
          if (y < 2 || y+2 >= height || (y+offset) % 3 === 0) continue;
          for (let dx = -r; dx <= r && placed < richCount + normalCount; dx += Math.abs(dy) === r ? 1 : Math.max(1,2*r)) {
            const x = cx+dx;
            if (x < 2 || x+2 >= width) continue;
            // Crosscuts break long seams into galleries, each with a side exit.
            if ((x + offset) % 5 === 0) continue;
            const i = y*width+x;
            const face = (y + offset) % 3 === 1 ? i-width : i+width;
            if (buffer[i] || buffer[face] || terrain[face] === 'deep_water' ||
                terrain[face-1] === 'deep_water' || terrain[face+1] === 'deep_water' ||
                playerStarts.some(s => (s.tileX-x)**2 + (s.tileY-y)**2 < 81)) continue;
            if (!board.place(placed < richCount ? rich : ordinary, x, y, true)) continue;
            board.woodland[i] = board.woodland[face] = 0;
            placed++;
          }
        }
      }
    }
    // Eight towns on a tiny custom map can occupy almost every broad gallery.
    // Expose higher-grade pockets in its remaining cuts to retain the ore budget.
    let shortfall = extra - Math.min(placed, richCount) * high - Math.max(0, placed-richCount) * unit;
    for (let r = 1; shortfall > 0 && r < Math.max(width, height); r++) {
      for (let dy = -r; dy <= r && shortfall > 0; dy++) {
        const y = (height >> 1) + dy;
        if (y < 2 || y+2 >= height) continue;
        for (let dx = -r; dx <= r && shortfall > 0; dx += Math.abs(dy) === r ? 1 : 2*r) {
          const x = (width >> 1) + dx;
          if (x < 2 || x+2 >= width || (x+y) % 2 !== kindIndex) continue;
          const i = y*width+x;
          if (playerStarts.some(s => (s.tileX-x)**2 + (s.tileY-y)**2 <= 36)) continue;
          // An existing guaranteed walking route is the safest face in a packed valley.
          if (![i-width,i+1,i+width,i-1].some(t => board.reserved[t] && !board.blocked[t] &&
              terrain[t] !== 'deep_water' && Math.abs(board.map.elevation[t]!-board.map.elevation[i]!) <= 1)) continue;
          if (!board.place(rich, x, y, true)) continue;
          board.woodland[i] = 0;
          shortfall -= high;
        }
      }
    }
  }
}

import { BASE_CONTENT_PACK } from '@empire/data';
import { cosDegMilli, sinDegMilli } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { culturalTree } from './cultural-maps.js';
import { isCompactBlackForest } from './extreme-land.js';
import { needsForestBanks } from './starts.js';

const roadStops = new Set(['neutral_market', 'trade_waystation', 'sacred_site']);
const footprints = new Map(BASE_CONTENT_PACK.entities.filter(d => roadStops.has(d.id)).map(d => [d.id, d.footprint]));

/** Before claims are staked, crowded villages share two service lanes and
 * one cross-isthmus road. A TC's actual southern exit opens into its bank lane. */
export function prepareTinyForestRoads(board: RmsBoard): boolean {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  if (board.template.id !== 'black_forest_maze' || !needsForestBanks(width, height, playerStarts.length)) return false;
  const west = Math.min(...playerStarts.map(s => s.tileX)) + 5;
  const east = Math.max(...playerStarts.map(s => s.tileX)) - 5;
  const wet = (tile: number) => terrain[tile] === 'shallow_water' || terrain[tile] === 'deep_water';
  function lay(x: number, y: number): void {
    const tile = y * width + x;
    const ford = wet(tile);
    board.reserved[tile] = 1;
    board.woodland[tile] = 0;
    terrain[tile] = ford ? 'shallow_water' : 'dirt';
    elevation[tile] = ford ? 0 : 1;
  }
  for (let y = 0; y < height; y++) {
    lay(west, y); lay(east, y);
  }
  for (const s of playerStarts) {
    const lane = s.tileX < west ? west : east;
    for (let x = Math.min(lane,s.tileX); x <= Math.max(lane,s.tileX); x++) lay(x,s.tileY+3);
  }
  // Cross between the middle villages, away from their inland hunting strips.
  // A dry transect wins; a pond intercepting every transect gets one three-wide ford.
  const middle = height >> 1;
  let best = middle, bestCost = Infinity;
  for (let center = middle-2; center <= middle+2; center++) {
    let cost = Math.abs(center-middle);
    for (let y = center-1; y <= center+1; y++) for (let x = west+1; x < east; x++) {
      if (wet(y*width+x)) cost += 4;
    }
    if (cost < bestCost) { bestCost = cost; best = center; }
  }
  for (let y = best-1; y <= best+1; y++) for (let x = west+1; x < east; x++) lay(x,y);
  return true;
}

/** Route through existing passes and fords. The anchor of a full-width road is
 * its northwestern tile; cardinal steps keep the two-tile carriageway joined. */
class RoadSurvey {
  private readonly cost: Uint8Array;
  private readonly wide: Uint8Array;
  private readonly built: Uint8Array;
  private readonly visit: Uint16Array;
  private readonly distance: Int32Array;
  private readonly previous: Int32Array;
  private readonly forestRoad: boolean;
  private routeId = 0;

  constructor(private readonly board: RmsBoard) {
    const { terrain, width, elevation } = board.map;
    const n = terrain.length;
    this.forestRoad = board.template.id === 'black_forest_maze';
    this.cost = new Uint8Array(n);
    this.wide = new Uint8Array(n);
    this.built = new Uint8Array(n);
    this.visit = new Uint16Array(n);
    this.distance = new Int32Array(n);
    this.previous = new Int32Array(n);
    for (let i = n - 1; i >= 0; i--) {
      if ((terrain[i] === 'deep_water' && !board.bridgeDeck[i]) || board.blocked[i] || board.occupied[i]) continue;
      this.cost[i] = board.bridgeDeck[i] ? 3 : 4 + (board.woodland[i] ? 3 : 0)
        + (terrain[i] === 'shallow_water' ? (board.template.biome === 'desert' ? 24 : 5) : 0);
      if (i + width + 1 >= n || i % width === width - 1) continue;
      const right = i + 1, down = i + width, corner = down + 1;
      if (this.cost[right] && this.cost[down] && this.cost[corner] &&
          !board.occupied[i] && !board.occupied[right] && !board.occupied[down] && !board.occupied[corner] &&
          Math.abs(elevation[right]! - elevation[i]!) <= 1 && Math.abs(elevation[down]! - elevation[i]!) <= 1 &&
          Math.abs(elevation[corner]! - elevation[right]!) <= 1 && Math.abs(elevation[corner]! - elevation[down]!) <= 1) {
        this.wide[i] = 1;
      }
    }
  }

  /** Move a proposed waypoint off an impassable bay, cliff or mining claim. */
  dryAnchor(x: number, y: number): number {
    const { width, height, terrain } = this.board.map;
    for (let r = 0; r < Math.max(width, height); r++) {
      let best = -1, bestDistance = Infinity;
      for (let dy = -r; dy <= r; dy++) {
        const ty = y + dy;
        if (ty < 0 || ty >= height) continue;
        const step = Math.abs(dy) === r ? 1 : Math.max(1, 2 * r);
        for (let dx = -r; dx <= r; dx += step) {
          const tx = x + dx;
          if (tx < 0 || tx >= width) continue;
          const i = ty * width + tx, d = dx * dx + dy * dy;
          if (d < bestDistance && this.wide[i] && terrain[i] !== 'shallow_water' && terrain[i] !== 'deep_water') {
            best = i; bestDistance = d;
          }
        }
      }
      if (best >= 0) return best;
    }
    throw new RmsLayoutError('No dry road approach on ' + this.board.map.id);
  }

  private paint(i: number): void {
    if (this.built[i]) return;
    const { terrain } = this.board.map;
    this.built[i] = this.board.reserved[i] = 1;
    this.board.woodland[i] = 0;
    if (terrain[i] !== 'shallow_water' && terrain[i] !== 'deep_water') terrain[i] = 'dirt';
  }

  /** Integer A* with bounded terrain costs. A small cross-track penalty keeps
   * a diagonal approach on its intended bearing instead of making two long right angles. */
  connect(from: number, to: number, thirdLane = this.forestRoad): void {
    const { width, terrain, elevation } = this.board.map;
    const dx = to % width - from % width, dy = Math.floor(to / width) - Math.floor(from / width);
    const tx = to % width, ty = Math.floor(to / width);
    const span = Math.max(1, Math.abs(dx), Math.abs(dy));
    const run = ++this.routeId;
    const buckets: number[][] = [];
    let rank = 6 * (Math.abs(dx) + Math.abs(dy)), pending = 1;
    buckets[rank] = [from];
    this.visit[from] = run;
    this.distance[from] = 0;
    while (pending) {
      const bucket = buckets[rank];
      if (!bucket?.length) { rank++; continue; }
      const i = bucket.pop()!;
      pending--;
      if (i === to) {
        for (let tile = to; ; tile = this.previous[tile]!) {
          this.paint(tile);
          if (this.wide[tile]) {
            this.paint(tile + 1); this.paint(tile + width); this.paint(tile + width + 1);
            // A third cart lane in the deep forest, wherever the shoulder is dry and unclaimed.
            if (thirdLane) {
              const x = tile % width;
              for (const side of [x + 2 < width ? tile + 2 : -1, tile + 2 * width]) {
                if (this.cost[side] && !this.board.occupied[side]) this.paint(side);
              }
            }
          }
          if (tile === from) return;
        }
      }
      const x = i % width, y = Math.floor(i / width);
      const g = this.distance[i]!;
      if (g + 6 * (Math.abs(tx - x) + Math.abs(ty - y)) !== rank) continue;
      const expand = (next: number, nx: number, ny: number) => {
        const cost = this.cost[next]!;
        const slope = Math.abs(elevation[next]! - elevation[i]!);
        if (!cost || slope > 1) return;
        const offLine = Math.abs((nx - tx) * dy - (ny - ty) * dx);
        const movement = this.built[next] ? 3 : cost + (this.wide[next] ? 0 : 12);
        const distance = g + movement + 2 * slope + Math.min(4, Math.floor(offLine / span));
        if (this.visit[next] === run && this.distance[next]! <= distance) return;
        this.visit[next] = run;
        this.distance[next] = distance;
        this.previous[next] = i;
        const f = distance + 6 * (Math.abs(tx - nx) + Math.abs(ty - ny));
        (buckets[f] ??= []).push(next);
        pending++;
        if (f < rank) rank = f;
      };
      if (x > 0) expand(i - 1, x - 1, y);
      if (x + 1 < width) expand(i + 1, x + 1, y);
      if (i >= width) expand(i - width, x, y - 1);
      if (i + width < terrain.length) expand(i + width, x, y + 1);
    }
    throw new RmsLayoutError('Isolated road stop on ' + this.board.map.id);
  }

  /** Pick a real entrance on the footprint perimeter and tie it into the nearest trunk. */
  attach(entrances: number[]): void {
    const { width, height } = this.board.map;
    const doors = entrances.filter(i => this.cost[i] && !this.board.occupied[i])
      .map(i => ({ i, x: i % width, y: Math.floor(i / width) }));
    if (!doors.length) throw new RmsLayoutError('No entrance to the imperial road on ' + this.board.map.id);
    const x0 = Math.min(...doors.map(d => d.x)), x1 = Math.max(...doors.map(d => d.x));
    const y0 = Math.min(...doors.map(d => d.y)), y1 = Math.max(...doors.map(d => d.y));
    let best = -1, trunk = -1, score = Infinity;
    // Outside this growing rectangle, even the nearest door is at least r tiles
    // away. Search only the local junction instead of testing every road on the map.
    for (let r = 0; r * r <= score; r++) {
      for (let y = Math.max(0, y0 - r); y <= Math.min(height - 1, y1 + r); y++) {
        const edge = !r || y === y0 - r || y === y1 + r;
        const step = edge ? 1 : x1 - x0 + 2 * r;
        for (let x = x0 - r; x <= x1 + r; x += step) {
          if (x < 0 || x >= width || !this.built[y * width + x]) continue;
          for (const door of doors) {
            const d = (door.x - x) ** 2 + (door.y - y) ** 2;
            if (d < score) { score = d; best = door.i; trunk = y * width + x; }
          }
        }
      }
    }
    // The compact forest has one three-wide trunk. Two-wide village feeders
    // reach its junctions without opening a second carriageway through every stand.
    this.connect(best, trunk, this.forestRoad && !isCompactBlackForest(this.board));
  }
}

export function layImperialRoads(board: RmsBoard): void {
  const { width, height, seed, playerStarts, placements } = board.map;
  const survey = new RoadSurvey(board);
  const cx = Math.floor(width / 2), cy = Math.floor(height / 2);
  const scalePoint = (angle: number, radius: number) => survey.dryAnchor(
    cx + Math.trunc(width * radius * cosDegMilli(angle) / 100000),
    cy + Math.trunc(height * radius * sinDegMilli(angle) / 100000));
  const crown = board.template.id === 'imperial_crown';
  const alpine = board.template.id === 'frostspine_highlands';
  const desert = board.template.biome === 'desert';
  const phase = seed >>> 0;
  const hub = survey.dryAnchor(cx, cy);
  if (culturalTree(board)) {
    // Cultural landscapes already have fords and processional avenues.
    // Connect towns and trade stops to the central junction over those passes.
    survey.connect(hub, hub);
  } else if (board.template.id === 'black_forest_maze') {
    // A winding trunk with branching lumber roads leaves defensible narrows.
    // On compact maps a second imperial ring would consume entire forest stands.
    const bend = phase % 360;
    survey.connect(scalePoint(bend, 20), hub);
    survey.connect(hub, scalePoint((bend + 135) % 360, 20));
  } else {
    const ring = Array.from({ length: 16 }, (_, i) => {
      const angle = Math.round(i * 360 / 16);
      const radius = 32 + (crown ? 0 : Math.trunc(2 * sinDegMilli((3 * angle + phase % 360) % 360) / 1000));
      return scalePoint(angle, radius);
    });
    for (let i = 0; i < ring.length; i++) survey.connect(ring[i]!, ring[(i + 1) % ring.length]!);
    const spokes = desert ? 2 : crown && playerStarts.length >= 5 ? 8 : 4;
    for (let i = 0; i < spokes; i++) {
      const angle = i * (360 / spokes);
      const saddle = scalePoint((360 + angle + (alpine ? 27 : crown ? 0 : 8)) % 360, 15);
      survey.connect(ring[i * ring.length / spokes]!, saddle);
      survey.connect(saddle, hub);
    }
  }

  for (const deck of board.map.bridges ?? []) {
    const start = deck.startTileY * width + deck.startTileX, end = deck.endTileY * width + deck.endTileX;
    survey.attach([start]);
    survey.connect(start, end);
  }
  for (const s of playerStarts) survey.attach([(s.tileY + 4) * width + s.tileX]);
  for (const p of placements) {
    const shape = footprints.get(p.defId);
    if (!shape) continue;
    const w = shape.tilesX ?? 1, h = shape.tilesY ?? 1, entrances: number[] = [];
    for (let x = p.tileX; x < p.tileX + w; x++) {
      if (p.tileY > 0) entrances.push((p.tileY - 1) * width + x);
      if (p.tileY + h < height) entrances.push((p.tileY + h) * width + x);
    }
    for (let y = p.tileY; y < p.tileY + h; y++) {
      if (p.tileX > 0) entrances.push(y * width + p.tileX - 1);
      if (p.tileX + w < width) entrances.push(y * width + p.tileX + w);
    }
    survey.attach(entrances);
  }
}

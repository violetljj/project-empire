import { bridgeTileBounds, type MapBridge } from '@empire/contracts';
import { RmsLayoutError, type RmsBoard } from './board.js';

const bridgeStyles = new Map<string, MapBridge['style']>([
  ['open_plains', 'wood'], ['twin_rivers', 'stone'], ['rhine_castles', 'stone'],
  ['jiangnan_mist', 'east_asia'], ['sakura_shrine', 'east_asia'], ['valhalla_fjord', 'stone'],
  ['highland_fjords', 'stone'], ['imperial_crown', 'stone'],
]);

/** Survey a transect near a trunk road. All three lanes need solid ground at
 * both ends, a wet channel between them, and an unclaimed approach on each bank. */
function crossing(board: RmsBoard, horizontal: boolean, alongPct: number, acrossPct: number,
  style: MapBridge['style'], lanes = 3, allowFord = false, wholeRiver = false): void {
  const { width, height, terrain, elevation } = board.map;
  const along = horizontal ? width : height, across = horizontal ? height : width;
  const target = Math.floor(along * alongPct / 100), line = Math.floor(across * acrossPct / 100);
  const index = (u: number, v: number) => horizontal ? v * width + u : u * width + v;
  const wet = (u: number, v: number) => {
    const t = terrain[index(u, v)];
    return t === 'shallow_water' || t === 'deep_water';
  };
  const radius = wholeRiver ? across : Math.max(4, Math.min(12, Math.floor(across / 12)));
  const firstLane = lanes === 3 ? -1 : 0;
  const shrine = board.template.biome === 'japanese_sakura';
  const minSpan = shrine ? 9 : 7;
  const maxSpan = shrine || board.template.biome === 'european_valley' ? 14 : 16;
  let best: { a: number; b: number; v: number; cost: number } | undefined;
  for (let v = Math.max(2, line - radius); v <= Math.min(across - 3, line + radius); v++) {
    for (let u = 2; u < along - 2; u++) {
      if (!wet(u, v) || wet(u - 1, v)) continue;
      const begin = u;
      while (u < along - 1 && wet(u, v)) u++;
      const mid = (begin + u - 1) >> 1;
      if (u - begin + 2 > maxSpan || (!wholeRiver && Math.abs(mid - target) > Math.max(5, along / 7))) continue;
      // Trace a single connected water interval on EACH lane. An island must
      // terminate the transect, even when the neighbouring lanes are all water.
      let a = begin - 1, b = u, innerLeft = a, innerRight = b;
      for (let lane = v + firstLane; lane <= v + 1; lane++) {
        if (!wet(mid, lane)) { innerRight = -1; break; }
        let left = mid, right = mid;
        while (left > 0 && wet(left, lane)) left--;
        while (right < along - 1 && wet(right, lane)) right++;
        a = Math.min(a, left); b = Math.max(b, right);
        innerLeft = Math.max(innerLeft, left); innerRight = Math.min(innerRight, right);
      }
      const extra = Math.max(0, minSpan - (b - a + 1));
      a -= extra >> 1; b += extra - (extra >> 1);
      // Square just the shallow lip of each abutment (at most two tiles).
      if (a < 2 || b > along - 3 || b - a + 1 > maxSpan || innerLeft - a > 2 || b - innerRight > 2) continue;
      let clear = true, deep = 0;
      for (let lane = v + firstLane; lane <= v + 1 && clear; lane++) {
        for (let p = a - 1; p <= b + 1; p++) {
          const i = index(p, lane);
          const inside = p > a && p < b, water = wet(p, lane);
          if (board.occupied[i] || board.reserved[i] || board.blocked[i] ||
              (!water && elevation[i]! > 2) || (!inside && water)) { clear = false; break; }
          // Squaring a bank may clear its shallow lip, but cannot excavate a
          // six-tile TC plateau. A road on an already-level apron remains legal.
          if (inside && !water) {
            const home = board.map.playerStarts[board.local[i]! - 1];
            if (home && ((horizontal ? p : lane) - home.tileX) ** 2 +
                ((horizontal ? lane : p) - home.tileY) ** 2 <= 36) { clear = false; break; }
          }
          if (terrain[i] === 'deep_water') deep++;
        }
      }
      if (!clear || (!deep && !allowFord)) continue;
      const cost = 4 * Math.abs(v - line) + 3 * Math.abs(mid - target) + (b - a);
      if (!best || cost < best.cost) best = { a, b, v, cost };
    }
  }
  if (!best) return;
  const { a, b, v } = best;
  const bridge: MapBridge = {
    id: `bridge_${horizontal ? 'x' : 'y'}_${a}_${v}`, style,
    startTileX: horizontal ? a : v, startTileY: horizontal ? v : a,
    endTileX: horizontal ? b : v, endTileY: horizontal ? v : b, widthTiles: lanes,
    deckHeightOffset: style === 'stone' ? 0.40 : style === 'east_asia' ? 0.32 : 0.20,
  };
  board.map.bridges!.push(bridge);
  for (let lane = v + firstLane; lane <= v + 1; lane++) for (let p = a - 1; p <= b + 1; p++) {
    const i = index(p, lane);
    board.reserved[i] = 1;
    board.woodland[i] = 0;
    if (p >= a && p <= b) board.bridgeDeck[i] = 1;
    if (p <= a || p >= b) { terrain[i] = 'dirt'; elevation[i] = 1; }
    else if (!wet(p, lane)) { terrain[i] = 'shallow_water'; elevation[i] = 0; }
  }
}

/** Rivers and island approaches have crossings. Open lakes and the naval
 * archipelago keep their shore roads and navigable open water. */
export function placeBridges(board: RmsBoard): void {
  const { id, biome } = board.template;
  const cross = (h: boolean, along: number, across: number, style: MapBridge['style']) =>
    crossing(board, h, along, across, style);
  if (id === 'open_plains') {
    for (const x of [23, 50, 77]) cross(false, 50, x, 'wood');
  } else if (id === 'twin_rivers') {
    const horizontal = board.map.height >= board.map.width;
    for (const v of [35, 65]) for (const u of [42, 58]) cross(horizontal, u, v, 'stone');
  } else if (biome === 'european_valley') {
    for (const v of [17, 49, 82]) cross(true, 50 + Math.trunc((v - 50) * 59 / 100), v, 'stone');
  } else if (biome === 'east_asia_jiangnan') {
    // Longitudinal and transverse trading avenues through the central paddies.
    for (const v of [29, 50, 71]) for (const h of [true, false])
      for (const u of [18, 39, 61, 82]) cross(h, u, v, 'east_asia');
  } else if (biome === 'japanese_sakura' || id === 'imperial_crown') {
    const style = biome === 'japanese_sakura' ? 'east_asia' : 'stone';
    for (const h of [true, false]) for (const u of [25, 75]) cross(h, u, 50, style);
  } else if (id === 'highland_fjords') {
    for (const u of [28, 72]) for (const v of [28, 72]) cross(true, u, v, 'stone');
  } else if (biome === 'nordic_fjord') {
    // Opposite approaches to the central island, clear of the western sea inlet.
    cross(true, 41, 47, 'stone');
    cross(true, 59, 53, 'stone');
  }
  const style = bridgeStyles.get(id);
  if (!style || board.map.bridges!.length) return;
  // Crowded starts can reclaim every authored sill. Survey the entire river
  // for a two-lane throat, preferring deep crossings to traversable fords.
  for (const ford of [false, true]) for (const horizontal of [true, false]) {
    crossing(board, horizontal, 50, 50, style, 2, ford, true);
    if (board.map.bridges!.length) return;
  }
  throw new RmsLayoutError(`No unobstructed river crossing on ${id}`);
}

/** Prove that each lane actually connects two reachable land approaches over water. */
export function certifyBridges(board: RmsBoard, reached: Uint8Array): void {
  const { bridges = [], width, height, terrain, elevation } = board.map;
  if (!bridges.length && bridgeStyles.has(board.template.id)) throw new RmsLayoutError('Missing river crossing');
  for (const bridge of bridges) {
    const { minX, minY, maxX, maxY } = bridgeTileBounds(bridge);
    const horizontal = bridge.startTileY === bridge.endTileY;
    const start = horizontal ? minX : minY, end = horizontal ? maxX : maxY;
    if (minX < (horizontal ? 1 : 0) || minY < (horizontal ? 0 : 1) ||
        maxX >= width - (horizontal ? 1 : 0) || maxY >= height - (horizontal ? 0 : 1)) {
      throw new RmsLayoutError(`Missing bank for ${bridge.id}`);
    }
    for (let lane = horizontal ? minY : minX; lane <= (horizontal ? maxY : maxX); lane++) {
      for (let pos = start - 1; pos <= end + 1; pos++) {
        const i = horizontal ? lane * width + pos : pos * width + lane;
        const wet = terrain[i] === 'deep_water' || terrain[i] === 'shallow_water';
        if (!reached[i] || board.blocked[i] || (pos >= start && pos <= end && !board.bridgeDeck[i]) ||
            wet !== (pos > start && pos < end) ||
            (pos > start - 1 && Math.abs(elevation[i]! - elevation[i - (horizontal ? 1 : width)]!) > 1)) {
          throw new RmsLayoutError(`Broken crossing on ${bridge.id} at tile ${i}`);
        }
      }
    }
  }
}

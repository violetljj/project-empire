import type { MapBridge } from '@empire/contracts';
import type { RmsBoard } from './board.js';

/** Survey a transect near a trunk road. All three lanes need solid ground at
 * both ends, a wet channel between them, and an unclaimed approach on each bank. */
function crossing(board: RmsBoard, horizontal: boolean, alongPct: number, acrossPct: number,
  style: MapBridge['style'], lanes = 3, allowFord = false): void {
  const { width, height, terrain, elevation } = board.map;
  const along = horizontal ? width : height, across = horizontal ? height : width;
  const target = Math.floor(along * alongPct / 100), line = Math.floor(across * acrossPct / 100);
  const index = (u: number, v: number) => horizontal ? v * width + u : u * width + v;
  const wet = (u: number, v: number) => {
    const t = terrain[index(u, v)];
    return t === 'shallow_water' || t === 'deep_water';
  };
  const radius = Math.max(4, Math.min(12, Math.floor(across / 12)));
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
      if (u - begin + 2 > maxSpan || Math.abs(mid - target) > Math.max(5, along / 7)) continue;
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
          if (board.occupied[i] || board.reserved[i] || board.blocked[i] ||
              (!wet(p, lane) && elevation[i]! > 2) || ((p <= a || p >= b) && wet(p, lane))) { clear = false; break; }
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
  // On tiny crowded maps a village can cover an entire sill. Prefer deep
  // water, then reuse a wet ford if the remaining deep reaches are offshore.
  if (!board.map.bridges!.length && (id === 'highland_fjords' || id === 'imperial_crown')) {
    for (const ford of [false, true]) for (const horizontal of [true, false]) {
      for (const v of [15, 35, 65, 85]) for (const u of [15, 35, 65, 85]) {
        crossing(board, horizontal, u, v, 'stone', 2, ford);
        if (board.map.bridges!.length) return;
      }
    }
  }
}

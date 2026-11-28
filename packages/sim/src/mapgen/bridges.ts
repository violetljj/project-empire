import type { MapBridge } from '@empire/contracts';
import type { RmsBoard } from './board.js';

/** Survey a transect near a trunk road. All three lanes need solid ground at
 * both ends, a wet channel between them, and an unclaimed approach on each bank. */
function crossing(board: RmsBoard, horizontal: boolean, alongPct: number, acrossPct: number, style: MapBridge['style'], lanes = 3): void {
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
  let best: { a: number; b: number; v: number; cost: number } | undefined;
  for (let v = Math.max(2, line - radius); v <= Math.min(across - 3, line + radius); v++) {
    for (let u = 2; u < along - 2; u++) {
      if (!wet(u, v) || wet(u - 1, v)) continue;
      const begin = u;
      while (u < along - 1 && wet(u, v)) u++;
      let a = begin - 1, b = u;
      const mid = (a + b) >> 1;
      if (Math.abs(mid - target) > Math.max(5, along / 7) || !wet(mid, v + firstLane) || !wet(mid, v + 1)) continue;
      for (const side of [v + firstLane, v + 1]) {
        while (a > 1 && wet(a, side)) a--;
        while (b < along - 2 && wet(b, side)) b++;
      }
      if (a < 2 || b > along - 3 || b - a > Math.max(8, Math.ceil(along / 4))) continue;
      let clear = true, deep = 0;
      for (let lane = v + firstLane; lane <= v + 1 && clear; lane++) {
        for (let p = a - 1; p <= b + 1; p++) {
          const i = index(p, lane);
          if (board.occupied[i] || board.reserved[i] || board.blocked[i] ||
              ((p <= a || p >= b) && (wet(p, lane) || elevation[i]! > 2))) { clear = false; break; }
          if (terrain[i] === 'deep_water') deep++;
        }
      }
      if (!clear) continue;
      const cost = 4 * Math.abs(v - line) + 3 * Math.abs(mid - target) + (b - a) + (deep ? 0 : 24);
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
    if (!wet(p, lane)) { terrain[i] = 'dirt'; elevation[i] = 1; }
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
    // Close villages can flare over the original sills. Look for a narrower
    // two-lane landing on the remaining wet reach of the same inlet.
    if (!board.map.bridges!.length)
      for (const v of [15, 35, 65, 85]) for (const u of [15, 35, 65, 85]) {
        crossing(board, true, u, v, 'stone', 2);
        if (board.map.bridges!.length) return;
      }
  } else if (biome === 'nordic_fjord') {
    for (const u of [41, 59]) cross(true, u, 50, 'stone');
  }
}

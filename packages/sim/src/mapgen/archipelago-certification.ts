import { RmsLayoutError, type RmsBoard } from './board.js';
import { adjacent, reachable } from './cardinal-access.js';
import { archipelagoRelicCount } from './archipelago.js';

function certifyTreasureIsland(board: RmsBoard, components: Uint16Array, homes: Set<number>): void {
  const { width, height, placements, terrain, elevation, playerStarts } = board.map;
  const center = Math.floor(height / 2) * width + Math.floor(width / 2);
  const island = components[center]!;
  if (terrain[center] === 'deep_water' || homes.has(island)) throw new RmsLayoutError('Treasure island is not isolated');
  const treasures = placements.filter(p => p.defId === 'relic' || p.defId === 'sacred_site' ||
    p.defId === 'rich_gold_mine' || p.defId === 'rich_stone_mine');
  const shrine = treasures.find(p => p.defId === 'sacred_site');
  if (!shrine || treasures.filter(p => p.defId === 'relic').length < archipelagoRelicCount(playerStarts.length) ||
      !treasures.some(p => p.defId === 'rich_gold_mine') || !treasures.some(p => p.defId === 'rich_stone_mine')) {
    throw new RmsLayoutError('Treasure island missing shrine, relics or deposits');
  }
  const reached = reachable(board, shrine.tileY * width + shrine.tileX);
  for (const p of treasures) {
    const t = p.tileY * width + p.tileX;
    let accessible = !!reached[t];
    if (p.defId === 'rich_gold_mine' || p.defId === 'rich_stone_mine') {
      adjacent(t, width, reached.length, face => {
        if (reached[face] && Math.abs(elevation[t]! - elevation[face]!) <= 1) accessible = true;
      });
    }
    if (components[t] !== island || !accessible) throw new RmsLayoutError('Unreachable treasure island ' + p.defId);
  }
  // The deep-water sea was already proved to be one component. At least one
  // unobstructed unloading tile must lead inland to that same shrine component.
  for (let t = 0; t < reached.length; t++) {
    if (!reached[t] || elevation[t]! > 1) continue;
    let seaAccess = false;
    adjacent(t, width, reached.length, n => {
      if (!board.blocked[n] && terrain[n] === 'deep_water') seaAccess = true;
    });
    if (seaAccess) return;
  }
  throw new RmsLayoutError('Treasure island has no accessible landing');
}

/** Ships stay in four-connected deep water; an army may also traverse shallows.
 * Check the latter without trees, so chopping a woodline can never join two islands. */
export function certifyArchipelago(board: RmsBoard): void {
  const { width: w, height: h, terrain, elevation, playerStarts } = board.map;
  const count = terrain.length, components = new Uint16Array(count), queue = new Int32Array(count);
  let label = 0, seas = 0;
  for (let start = 0; start < count; start++) {
    if (components[start]) continue;
    const sea = terrain[start] === 'deep_water';
    if (sea) seas++;
    components[start] = ++label;
    let tail = 1;
    queue[0] = start;
    const visit = (n: number) => {
      if (components[n] || (terrain[n] === 'deep_water') !== sea) return;
      components[n] = label;
      queue[tail++] = n;
    };
    for (let head = 0; head < tail; head++) adjacent(queue[head]!, w, count, visit);
  }
  if (seas !== 1) throw new RmsLayoutError('Island harbours do not share one open sea');
  const islands = new Set<number>();
  for (const s of playerStarts) {
    const tc = s.tileY * w + s.tileX, island = components[tc]!;
    if (islands.has(island)) throw new RmsLayoutError('Land bridge between island starts');
    islands.add(island);
    const dry = (i: number) => terrain[i] !== 'deep_water' && terrain[i] !== 'shallow_water';
    for (let dy = -2; dy <= 1; dy++) for (let dx = -2; dx <= 1; dx++) {
      const i = tc + dy * w + dx;
      if (!dry(i) || elevation[i] !== elevation[tc]) throw new RmsLayoutError('Uneven island TC');
    }
    const seen = reachable(board, tc + 3 * w);
    let farm = false;
    const launches = new Set<number>();
    let left = s.tileX, right = left, top = s.tileY, bottom = top;
    for (let t = 0; t < count; t++) if (seen[t]) {
      const x = t % w, y = Math.floor(t / w);
      left = Math.min(left, x); right = Math.max(right, x);
      top = Math.min(top, y); bottom = Math.max(bottom, y);
    }
    for (let y = Math.max(2, top - 2); y <= Math.min(h - 3, bottom + 2) && (!farm || launches.size < 8); y++) {
      for (let x = Math.max(2, left - 2); x <= Math.min(w - 3, right + 2) && (!farm || launches.size < 8); x++) {
        const i = y * w + x;
        if (launches.size < 8) {
          // Use a coastal dock's actual footprint and its exterior launch ring.
          let land = false, water = false, clear = true;
          for (let dy = -1; dy <= 1 && clear; dy++) for (let dx = -1; dx <= 1; dx++) {
            const t = i + dy * w + dx;
            if (board.blocked[t] || elevation[t]! > 1) { clear = false; break; }
            if (seen[t] && dry(t)) land = true;
            if (!dry(t)) water = true;
          }
          if (clear && water) {
            const apron: number[] = [];
            for (let d = -1; d <= 1; d++) for (const t of [i - 2 * w + d, i + 2 * w + d, i + d * w - 2, i + d * w + 2]) {
              if (seen[t] && dry(t)) land = true;
              if (terrain[t] === 'deep_water' && !board.blocked[t]) apron.push(t);
            }
            if (land) for (const t of apron) launches.add(t);
          }
        }
        if (!farm && Math.abs(x - s.tileX) <= 7 && Math.abs(y - s.tileY) <= 7 && seen[i]) {
          farm = true;
          for (let dy = -1; dy <= 1 && farm; dy++) for (let dx = -1; dx <= 1; dx++) {
            const t = i + dy * w + dx;
            if (!dry(t) || board.occupied[t] || !seen[t] || elevation[t] !== elevation[i]) { farm = false; break; }
          }
        }
      }
    }
    if (!farm || launches.size < 8) throw new RmsLayoutError(`Island ${s.playerIndex}: farm=${farm}, coastal launches=${launches.size}`);
  }
  certifyTreasureIsland(board, components, islands);
}

import { afterAll, describe, expect, it } from 'vitest';
import { bridgeTileBounds, GAIA_PLAYER_ID, type MapDocument, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const templates = [
  'open_plains', 'blackwood_pass', 'golden_basin', 'twin_rivers',
  'frostspine_highlands', 'silk_road_oasis', 'imperial_crown', 'highland_fjords',
] as const;
const objectiveIds = ['neutral_market', 'trade_waystation', 'rich_gold_mine', 'rich_stone_mine', 'sacred_site', 'relic'];
const timings224: number[] = [];

// The worker receives only this document. Reconstruct movement from public footprints and elevations.
function audit(map: MapDocument) {
  const { width, height, playerStarts, terrain, elevation, placements } = map;
  const area = width * height;
  const context = `${map.templateId} ${width}×${height} seed=${map.seed}`;
  const index = (x: number, y: number) => y * width + x;
  const steps = [-width, 1, width, -1];
  const inside = (tile: number, direction: number) =>
    direction === 0 ? tile >= width : direction === 1 ? tile % width !== width - 1 :
      direction === 2 ? tile < area - width : tile % width !== 0;
  const open = Uint8Array.from(terrain, t => Number(t !== 'deep_water'));
  const deck = new Uint8Array(area);
  for (const b of map.bridges ?? []) {
    const { minX, maxX, minY, maxY } = bridgeTileBounds(b);
    for (let y = minY; y <= maxY; y++) for (let x = minX; x <= maxX; x++) deck[index(x,y)] = open[index(x,y)] = 1;
  }
  const occupied = new Uint8Array(area);
  const deposits = new Map<number, { kind: string; yield: number }>();
  const objectives = placements.filter(p => objectiveIds.includes(p.defId));
  const footprint = (id: string) => registry.getEntity(id).footprint;

  function occupy(id: string, x: number, y: number) {
    const f = footprint(id), w = f.tilesX ?? 1, h = f.tilesY ?? 1;
    const isFish = id === 'shore_fish' || id === 'deep_fish';
    if (x < 0 || y < 0 || x + w > width || y + h > height) throw Error(`${context} ${id} outside map`);
    for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) {
      const tile = index(x + dx, y + dy);
      if (isFish) {
        const expected = id === 'shore_fish' ? 'shallow_water' : 'deep_water';
        if (occupied[tile] || terrain[tile] !== expected) {
          throw Error(`${context} ${id} invalid water placement at ${x + dx},${y + dy}`);
        }
      } else if (occupied[tile] || terrain[tile] === 'deep_water' || terrain[tile] === 'shallow_water') {
        throw Error(`${context} ${id} overlaps another footprint or water at ${x + dx},${y + dy}`);
      }
      occupied[tile] = 1;
      if (f.blocksMovement) open[tile] = 0;
    }
  }
  for (const s of playerStarts) occupy('town_center', s.tileX - 2, s.tileY - 2);
  for (const p of placements) {
    occupy(p.defId, p.tileX, p.tileY);
    const node = registry.getEntity(p.defId).resourceNode;
    if (node) deposits.set(index(p.tileX, p.tileY), {
      kind: node.resourceType === 'wood' ? 'wood' : p.defId, yield: node.initialAmount,
    });
  }
  const roadTile = (i: number) => terrain[i] === 'dirt' || terrain[i] === 'shallow_water' || deck[i] === 1;
  const queue = new Int32Array(area);
  function flood(seeds: number[], roadsOnly: boolean) {
    const seen = new Uint8Array(area);
    let tail = 0;
    for (const tile of seeds) {
      if (!open[tile] || seen[tile] || (roadsOnly && !roadTile(tile))) continue;
      seen[tile] = 1;
      queue[tail++] = tile;
    }
    for (let head = 0; head < tail; head++) {
      const tile = queue[head]!;
      for (let d = 0; d < steps.length; d++) {
        const next = tile + steps[d]!;
        if (!inside(tile, d) || seen[next] || !open[next] || (roadsOnly && !roadTile(next))) continue;
        if (Math.abs(elevation[tile]! - elevation[next]!) > 1) continue;
        seen[next] = 1;
        queue[tail++] = next;
      }
    }
    return seen;
  }
  function approaches(p: MapEntityPlacement) {
    const f = footprint(p.defId), w = f.tilesX ?? 1, h = f.tilesY ?? 1;
    const cells: number[] = [];
    for (let y = p.tileY; y < p.tileY + h; y++) {
      if (p.tileX > 0) cells.push(index(p.tileX - 1, y));
      if (p.tileX + w < width) cells.push(index(p.tileX + w, y));
    }
    for (let x = p.tileX; x < p.tileX + w; x++) {
      if (p.tileY > 0) cells.push(index(x, p.tileY - 1));
      if (p.tileY + h < height) cells.push(index(x, p.tileY + h));
    }
    return cells;
  }
  expect(playerStarts.map(s => s.playerIndex), context).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
  const first = playerStarts[0]!;
  const reached = flood([index(first.tileX, first.tileY + 3)], false);
  expect(open.findIndex((walkable, i) => walkable && !reached[i]), context + ' isolated walkable tile').toBe(-1);
  for (const s of playerStarts) {
    const level = elevation[index(s.tileX, s.tileY)];
    for (let dy = -6; dy <= 6; dy++) for (let dx = -6; dx <= 6; dx++) {
      if (dx * dx + dy * dy > 36) continue;
      const tile = index(s.tileX + dx, s.tileY + dy);
      if (elevation[tile] !== level || terrain[tile] === 'deep_water' || terrain[tile] === 'shallow_water') {
        throw Error(context + ' flooded or uneven starting ground for P' + s.playerIndex);
      }
    }
    for (const [x, y] of [[-1, 3], [0, 3], [1, 3], [-1, 4]] as const) {
      const spawn = index(s.tileX + x, s.tileY + y);
      expect(!occupied[spawn] && reached[spawn], context + ' starting unit exits').toBeTruthy();
    }
  }
  const byId = (id: string) => objectives.filter(p => p.defId === id);
  const markets = byId('neutral_market');
  expect(markets, context).toHaveLength(4);
  expect(byId('relic'), context).toHaveLength(playerStarts.length + 3);
  const siteCount = byId('sacred_site').length;
  expect(siteCount >= 3 && siteCount <= 5, context + ' sacred site count').toBe(true);
  for (const id of ['rich_gold_mine', 'rich_stone_mine', 'trade_waystation']) {
    expect(byId(id).length, context + ' ' + id).toBeGreaterThan(2);
  }
  const roads = flood(approaches(markets[0]!), true);
  for (const p of objectives) {
    const cells = approaches(p);
    expect(p.ownerId, context + ' neutral ' + p.defId).toBe(GAIA_PLAYER_ID);
    expect(cells.some(i => reached[i]), context + ' approach ' + p.defId).toBe(true);
    if (p.defId === 'neutral_market' || p.defId === 'trade_waystation') {
      expect(cells.some(i => roads[i]), context + ' road to ' + p.defId).toBe(true);
    }
  }
  for (const s of playerStarts) {
    let roadAccess = false;
    for (let dy = -12; dy <= 12 && !roadAccess; dy++) for (let dx = -12; dx <= 12; dx++) {
      const x = s.tileX + dx, y = s.tileY + dy;
      if (x >= 0 && x < width && y >= 0 && y < height && dx * dx + dy * dy <= 144 && roads[index(x, y)]) {
        roadAccess = true;
      }
    }
    expect(roadAccess, context + ' backbone near P' + s.playerIndex).toBe(true);
  }

  // Identify complete physical patches rather than counting stray trees in a TC's search radius.
  const visited = new Uint8Array(area);
  const patches: { kind: string; amount: number; cells: number[] }[] = [];
  for (const [tile, deposit] of deposits) {
    if (visited[tile]) continue;
    queue[0] = tile;
    visited[tile] = 1;
    let tail = 1, amount = 0, accessible = false;
    for (let head = 0; head < tail; head++) {
      const current = queue[head]!;
      amount += deposits.get(current)!.yield;
      accessible ||= !!reached[current];
      for (let d = 0; d < steps.length; d++) {
        if (!inside(current, d)) continue;
        const next = current + steps[d]!;
        accessible ||= !!reached[next];
        if (visited[next] || deposits.get(next)?.kind !== deposit.kind) continue;
        visited[next] = 1;
        queue[tail++] = next;
      }
    }
    if (accessible && tail <= 8) patches.push({ kind: deposit.kind, amount, cells: Array.from(queue.subarray(0, tail)) });
  }
  const starterKit = [
    ['sheep', 4, 4, 6], ['berry_bush', 5, 6, 10], ['deer', 4, 9, 15], ['wood', 8, 7, 13],
    ['gold_mine', 7, 8, 13], ['gold_mine', 4, 15, 22], ['stone_mine', 5, 10, 16],
  ] as const;
  for (const [kind, count, inner, outer] of starterKit) {
    // Only wood varies in yield by species. Require the same yield and two distinct woodlines per seat.
    const relevant = patches.filter(p => p.kind === kind && p.cells.length === count);
    const yields = new Set(relevant.map(p => p.amount));
    const equalKit = [...yields].some(amount => {
      const candidates = playerStarts.flatMap(s => {
        const matching = relevant.flatMap((p, i) => p.amount === amount && p.cells.every(tile => {
          const d = (tile % width - s.tileX) ** 2 + (Math.floor(tile / width) - s.tileY) ** 2;
          return d >= inner ** 2 && d <= outer ** 2;
        }) ? [i] : []);
        return kind === 'wood' ? [matching, matching] : [matching];
      });
      // One deposit between two TCs cannot satisfy both players' guarantee.
      const claimed = new Map<number, number>();
      function assign(slot: number, seen: Set<number>): boolean {
        for (const id of candidates[slot]!) {
          if (seen.has(id)) continue;
          seen.add(id);
          const prior = claimed.get(id);
          if (prior === undefined || assign(prior, seen)) { claimed.set(id, slot); return true; }
        }
        return false;
      }
      return candidates.every((_, i) => assign(i, new Set()));
    });
    expect(equalKit, context + ' equal accessible ' + kind + ' patches of ' + count).toBe(true);
  }
  if (map.templateId === 'imperial_crown') {
    const sacredSummit = byId('sacred_site').some(p =>
      (p.tileX - width / 2) ** 2 + (p.tileY - height / 2) ** 2 <= (width / 8) ** 2 &&
      elevation[index(p.tileX, p.tileY)]! >= elevation[index(first.tileX, first.tileY)]! + 3);
    expect(sacredSummit, context + ' central tiered sanctuary').toBe(true);
  }
  if (map.templateId === 'imperial_crown' || map.templateId === 'highland_fjords' || map.templateId === 'twin_rivers') {
    expect(terrain.includes('deep_water') && terrain.some((t, i) => t === 'shallow_water' && roads[i]),
      context + ' road network crossing fords').toBe(true);
  }
  if (map.templateId === 'highland_fjords') {
    // At least one transect must cut two deep bays separated by land, a single lake cannot pass.
    const divided = [false, true].some(column => {
      for (let line = 0; line < (column ? width : height); line++) {
        let bays = 0, deep = false;
        for (let k = 0; k < (column ? height : width); k++) {
          const t = terrain[column ? index(line, k) : index(k, line)];
          if (t === 'deep_water' && !deep) { deep = true; bays++; }
          if (t !== 'shallow_water' && t !== 'deep_water') deep = false;
        }
        if (bays >= 2) return true;
      }
      return false;
    });
    expect(divided, context + ' bays divided by peninsulas').toBe(true);
  }
}

describe('eight-player epic RMS', () => {
  it.each(templates)('%s certifies every seat and objective on two giant sizes and two seeds', templateId => {
    expect(registry.mapTemplates.has(templateId)).toBe(true);
    for (const size of [160, 224]) for (const seed of [94, 0x6d2b79f5]) {
      const config = { templateId, seed, width: size, height: size, playerCount: 8 };
      function generate() {
        const start = performance.now();
        const map = generateStarterMap(config);
        const elapsed = performance.now() - start;
        if (size === 224) {
          timings224.push(elapsed);
          expect(elapsed, templateId + ' 224×224 seed=' + seed).toBeLessThan(300);
        }
        return map;
      }
      const map = generate();
      expect([map.width, map.height, map.templateId, map.seed]).toEqual([size, size, templateId, seed]);
      audit(map);
      const serialized = Buffer.from(JSON.stringify(map));
      expect(serialized.equals(Buffer.from(JSON.stringify(generate()))), 'byte-identical replay map').toBe(true);
    }
  }, 15000);

  afterAll(() => {
    timings224.sort((a, b) => a - b);
    if (timings224.length) console.info('224×224 · 8 players · ' + timings224.length + ' builds: p50=' +
      timings224[Math.floor(timings224.length / 2)]!.toFixed(1) + 'ms, max=' + timings224.at(-1)!.toFixed(1) + 'ms');
  });
});

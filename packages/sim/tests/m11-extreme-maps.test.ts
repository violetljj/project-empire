import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type MapDocument, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const predators = new Set(['gray_wolf', 'brown_bear', 'desert_lion']);
const fish = new Set(['shore_fish', 'deep_fish']);
type Position = Pick<MapEntityPlacement, 'tileX' | 'tileY'>;
const distance2 = (a: Position, b: Position) => (a.tileX - b.tileX) ** 2 + (a.tileY - b.tileY) ** 2;
const tile = (map: MapDocument, p: Position) => p.tileY * map.width + p.tileX;

/** Label cardinal components in the shipped terrain, independently of generation's certification. */
function components(map: MapDocument, open: Uint8Array, checkSlope = false): Uint16Array {
  const labels = new Uint16Array(open.length), queue = new Int32Array(open.length);
  const { width, elevation } = map;
  let id = 0;
  for (let root = 0; root < open.length; root++) {
    if (!open[root] || labels[root]) continue;
    labels[root] = ++id;
    queue[0] = root;
    let tail = 1;
    for (let head = 0; head < tail; head++) {
      const p = queue[head]!, x = p % width;
      function visit(next: number) {
        if (!open[next] || labels[next] || (checkSlope && Math.abs(elevation[p]! - elevation[next]!) > 1)) return;
        labels[next] = id;
        queue[tail++] = next;
      }
      if (x > 0) visit(p - 1);
      if (x + 1 < width) visit(p + 1);
      if (p >= width) visit(p - width);
      if (p + width < open.length) visit(p + width);
    }
  }
  return labels;
}

function occupiedGround(map: MapDocument): Uint8Array {
  const blocked = new Uint8Array(map.terrain.length);
  function stamp(x: number, y: number, w: number, h: number) {
    for (let yy = y; yy < y + h; yy++) blocked.fill(1, yy * map.width + x, yy * map.width + x + w);
  }
  for (const s of map.playerStarts) stamp(s.tileX - 2, s.tileY - 2, 4, 4);
  for (const p of map.placements) {
    const f = registry.getEntity(p.defId).footprint;
    if (f.blocksMovement) stamp(p.tileX, p.tileY, f.tilesX ?? 1, f.tilesY ?? 1);
  }
  return blocked;
}

function checkWildlife(map: MapDocument) {
  const boars = map.placements.filter(p => p.defId === 'wild_boar');
  const counts = map.playerStarts.map(() => 0);
  for (const p of boars) {
    const distances = map.playerStarts.map(s => distance2(s, p));
    const nearest = Math.min(...distances);
    expect(nearest, map.id + ' boar inside the safe start').toBeGreaterThanOrEqual(11 ** 2);
    expect(nearest, map.id + ' boar outside the hunting ring').toBeLessThanOrEqual(18 ** 2);
    counts[distances.indexOf(nearest)]!++;
  }
  expect(counts, map.id + ' unique boars per player').toEqual(map.playerStarts.map(() => 2));
  const guards = map.placements.filter(p => predators.has(p.defId));
  expect(guards.length, map.id + ' predator territories').toBeGreaterThan(0);
  for (const p of guards) {
    expect(map.playerStarts.every(s => distance2(s, p) >= 20 ** 2), map.id + ' unsafe ' + p.defId).toBe(true);
  }
}

function checkFish(map: MapDocument) {
  const schools = map.placements.filter(p => fish.has(p.defId));
  expect(new Set(schools.map(p => tile(map, p))).size, map.id + ' stacked fish').toBe(schools.length);
  for (const p of schools) {
    expect(p.ownerId).toBe(GAIA_PLAYER_ID);
    expect(map.terrain[tile(map, p)], map.id + ' ' + p.defId).toBe(p.defId === 'shore_fish' ? 'shallow_water' : 'deep_water');
  }
  return schools;
}

function checkIslands(map: MapDocument) {
  const { width, height, terrain, playerStarts: starts } = map;
  const land = components(map, Uint8Array.from(terrain, t => Number(t !== 'deep_water')));
  const sea = components(map, Uint8Array.from(terrain, t => Number(t === 'deep_water')));
  const home = starts.map(s => land[tile(map, s)]!);
  expect(home).not.toContain(0);
  expect(new Set(home).size, map.id + ' land bridge').toBe(starts.length);
  const center = land[Math.floor(height / 2) * width + Math.floor(width / 2)];
  expect(center).toBeGreaterThan(0);
  expect(home).not.toContain(center);
  const treasures = map.placements.filter(p => land[tile(map, p)] === center).map(p => p.defId);
  expect(treasures).toEqual(expect.arrayContaining(['rich_gold_mine', 'rich_stone_mine']));
  expect(treasures.some(id => id === 'relic' || id === 'sacred_site')).toBe(true);

  const blocked = occupiedGround(map), launches = home.map(() => new Set<number>());
  const walk = components(map, Uint8Array.from(terrain, (t, i) => Number(t !== 'deep_water' && !blocked[i])), true);
  const exits = starts.map(s => walk[tile(map, s) + 3 * width]!);
  expect(exits).not.toContain(0);
  for (const [n, s] of starts.entries()) {
    let farmland = false;
    for (let dy = -6; dy <= 6 && !farmland; dy++) for (let dx = -6; dx <= 6 && !farmland; dx++) {
      const first = (s.tileY + dy) * width + s.tileX + dx;
      farmland = true;
      for (let y = 0; y < 3; y++) for (let x = 0; x < 3; x++) {
        const i = first + y * width + x;
        farmland &&= walk[i] === exits[n] && terrain[i] !== 'shallow_water' && map.elevation[i] === map.elevation[first];
      }
    }
    expect(farmland, map.id + ' no 3×3 farm by P' + n).toBe(true);
  }
  // A 3x3 dock needs low unobstructed ground, water inside, accessible land,
  // and a deep-water launch on the perimeter. Count distinct sea tiles, not overlapping docks.
  for (let y = 1; y < height - 3; y++) for (let x = 1; x < width - 3; x++) {
    let wet = false, legal = true;
    for (let yy = y; yy < y + 3 && legal; yy++) for (let xx = x; xx < x + 3; xx++) {
      const i = yy * width + xx;
      if (blocked[i] || map.elevation[i]! > 1) { legal = false; break; }
      wet ||= terrain[i] === 'shallow_water' || terrain[i] === 'deep_water';
    }
    if (!legal || !wet) continue;
    let seat = -1;
    const outlets: number[] = [];
    for (let yy = y - 1; yy <= y + 3; yy++) for (let xx = x - 1; xx <= x + 3; xx++) {
      const i = yy * width + xx;
      if (blocked[i]) continue;
      if (terrain[i] !== 'shallow_water' && terrain[i] !== 'deep_water') {
        const near = exits.indexOf(walk[i]!);
        if (near >= 0) seat = near;
      } else if (sea[i] && (xx < x || xx === x + 3 || yy < y || yy === y + 3)) outlets.push(i);
    }
    if (seat >= 0) for (const outlet of outlets) launches[seat]!.add(outlet);
  }
  const navigableSeas = new Set<number>();
  for (const coast of launches) {
    expect(coast.size, map.id + ' insufficient dock launches').toBeGreaterThanOrEqual(8);
    for (const i of coast) navigableSeas.add(sea[i]!);
  }
  expect(navigableSeas.size, map.id + ' disconnected home seas').toBe(1);
  const schools = checkFish(map), deepCounts = home.map(() => 0);
  for (const p of schools.filter(p => p.defId === 'deep_fish')) {
    expect(navigableSeas.has(sea[tile(map, p)]!)).toBe(true);
    const distances = starts.map(s => distance2(s, p));
    deepCounts[distances.indexOf(Math.min(...distances))]!++;
  }
  for (const [n, island] of home.entries()) {
    const shoreCount = schools.filter(p => p.defId === 'shore_fish' && land[tile(map, p)] === island).length;
    expect(shoreCount, map.id + ' island ' + n).toBeGreaterThanOrEqual(3);
    expect(deepCounts[n], map.id + ' island ' + n).toBeGreaterThanOrEqual(4);
  }
}

function checkForest(map: MapDocument) {
  const trees = map.placements.filter(p => p.defId === 'pine_tree' || p.defId === 'oak_tree');
  const cover = trees.length / map.terrain.length;
  expect(cover, map.id).toBeGreaterThanOrEqual(.65);
  expect(cover, map.id).toBeLessThanOrEqual(.72);
  const blocked = occupiedGround(map);
  const roads = components(map, Uint8Array.from(map.terrain, (t, i) =>
    Number(!blocked[i] && (t === 'dirt' || t === 'shallow_water'))), true);
  const entries = map.playerStarts.map(s => {
    const near = new Set<number>();
    for (let y = -5; y <= 5; y++) for (let x = -5; x <= 5; x++) {
      const id = roads[(s.tileY + y) * map.width + s.tileX + x];
      if (id) near.add(id);
    }
    return near;
  });
  expect([...entries[0]!].some(id => entries.every(entry => entry.has(id))), map.id + ' disconnected roads').toBe(true);
  const relics = map.placements.filter(p => p.defId === 'relic');
  const gold = map.placements.filter(p => p.defId === 'rich_gold_mine');
  const clearings = relics.filter(p => gold.some(g => distance2(p, g) <= 6 ** 2));
  expect(clearings.length, map.id + ' rewarded clearings').toBeGreaterThanOrEqual(4);
  return clearings;
}

function mineralYield(map: MapDocument) {
  let amount = 0;
  for (const p of map.placements) {
    const node = registry.getEntity(p.defId).resourceNode;
    if (node?.resourceType === 'gold' || node?.resourceType === 'stone') amount += node.initialAmount;
  }
  return amount;
}

describe('M11 extreme map generation', () => {
  const templates = ['archipelago_seas', 'black_forest_maze', 'mineral_eldorado'];
  it.each(templates.flatMap(templateId => [2, 4, 8].map(players => [templateId, players] as const)))(
    '%s — %i players', (templateId, playerCount) => {
      const size = registry.mapTemplates.get(templateId)!.defaultSizeTiles;
      const config = { templateId, playerCount, seed: 1060 + playerCount, width: size, height: size };
      const map = generateStarterMap(config);
      expect(map.playerStarts).toHaveLength(playerCount);
      expect(Buffer.from(JSON.stringify(map)).equals(Buffer.from(JSON.stringify(generateStarterMap(config))))).toBe(true);
      checkWildlife(map);
      if (templateId === 'archipelago_seas') checkIslands(map);
      if (templateId === 'black_forest_maze') checkForest(map);
      if (templateId === 'mineral_eldorado') {
        const plain = generateStarterMap({ ...config, templateId: 'open_plains' });
        expect(mineralYield(map)).toBeGreaterThanOrEqual(2 * mineralYield(plain));
        const center = { tileX: size >> 1, tileY: size >> 1 };
        const pit = map.placements.filter(p => distance2(p, center) <= (size / 5) ** 2);
        expect(pit.map(p => p.defId)).toEqual(expect.arrayContaining(['rich_gold_mine', 'rich_stone_mine']));
        expect(pit.some(p => predators.has(p.defId))).toBe(true);
      }
    });

  it.each([48, 80])('keeps four guarded clearings and a shared road on a %i-tile eight-player forest', size => {
    const map = generateStarterMap({ templateId: 'black_forest_maze', playerCount: 8, seed: 106, width: size, height: size });
    checkWildlife(map);
    const clearings = checkForest(map);
    const guarded = new Set<number>();
    for (const guard of map.placements.filter(p => predators.has(p.defId))) {
      const distances = clearings.map(relic => distance2(guard, relic));
      const nearest = Math.min(...distances);
      if (nearest <= 6 ** 2) guarded.add(distances.indexOf(nearest));
    }
    expect(guarded.size, map.id + ' distinct guarded clearings').toBeGreaterThanOrEqual(4);
  });

  it('generates each 224×224 eight-player extreme map in under 200 ms', () => {
    for (const templateId of templates) {
      const config = { templateId, playerCount: 8, seed: 106, width: 224, height: 224 };
      const start = performance.now();
      const map = generateStarterMap(config);
      const elapsed = performance.now() - start;
      expect(map.playerStarts).toHaveLength(8);
      expect(elapsed, templateId + ' 224×224 eight-player generation (ms)').toBeLessThan(200);
    }
  });

  it.each(['twin_rivers', 'highland_fjords', 'imperial_crown', 'silk_road_oasis'])(
    'places fish in the available water and guards neutral ground on %s', templateId => {
      const map = generateStarterMap({ templateId, playerCount: 4, seed: 106, width: 128, height: 128 });
      checkWildlife(map);
      const types = new Set(checkFish(map).map(p => p.defId));
      expect(types.has('shore_fish')).toBe(true);
      if (map.terrain.includes('deep_water')) expect(types.has('deep_fish')).toBe(true);
      if (templateId === 'silk_road_oasis') {
        expect(map.placements.filter(p => predators.has(p.defId)).every(p => p.defId === 'desert_lion')).toBe(true);
      }
    });
});

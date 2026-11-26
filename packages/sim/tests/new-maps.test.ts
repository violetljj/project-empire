import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const frostspine = 'frostspine_highlands';
const silkRoad = 'silk_road_oasis';
const cardinal = [[1, 0], [0, 1], [-1, 0], [0, -1]] as const;

function generate(templateId: string, playerCount: number) {
  return generateStarterMap({ templateId, playerCount, seed: 3300 + playerCount, width: 80, height: 80 });
}

/** Check the finished map with its actual footprints and the one-level climb limit. */
function checkRoutes(map: MapDocument) {
  const { width, height, playerStarts, terrain, elevation } = map;
  const ground = Uint8Array.from(terrain, t => Number(t !== 'deep_water'));
  function block(id: string, x: number, y: number) {
    const f = registry.getEntity(id).footprint;
    if (!f.blocksMovement) return;
    for (let dy = 0; dy < (f.tilesY ?? 1); dy++) {
      const start = (y + dy) * width + x;
      ground.fill(0, start, start + (f.tilesX ?? 1));
    }
  }
  for (const s of playerStarts) block('town_center', s.tileX - 2, s.tileY - 2);
  for (const p of map.placements) block(p.defId, p.tileX, p.tileY);

  const exits = playerStarts.map(s => (s.tileY + 3) * width + s.tileX);
  const queue = [exits[0]!];
  expect(ground[queue[0]!]).toBe(1);
  ground[queue[0]!] = 2;
  for (let n = 0; n < queue.length; n++) {
    const i = queue[n]!;
    for (const [dx, dy] of cardinal) {
      const x = i % width + dx, y = Math.floor(i / width) + dy;
      if (x < 0 || x >= width || y < 0 || y >= height) continue;
      const next = y * width + x;
      if (ground[next] !== 1 || Math.abs(elevation[i]! - elevation[next]!) > 1) continue;
      ground[next] = 2;
      queue.push(next);
    }
  }
  expect(exits.every(i => ground[i] === 2), map.id).toBe(true);
  expect(ground.indexOf(1), map.id + ' isolated walkable tile').toBe(-1);
}

function centerPlacements(map: MapDocument) {
  return map.placements.filter(p =>
    Math.abs(2 * p.tileX + 1 - map.width) <= map.width / 2 &&
    Math.abs(2 * p.tileY + 1 - map.height) <= map.height / 2);
}

describe('M5 epic random maps', () => {
  it('reproduces both 2- and 4-player maps and connects every start to the whole battlefield', () => {
    for (const template of [frostspine, silkRoad]) for (const count of [2, 4]) {
      const map = generate(template, count);
      expect(JSON.stringify(generate(template, count))).toBe(JSON.stringify(map));
      expect(map.playerStarts.map(s => s.playerIndex)).toEqual(Array.from({ length: count }, (_, i) => i));
      for (const s of map.playerStarts) {
        const sheep = map.placements.filter(p => p.defId === 'sheep' &&
          (p.tileX - s.tileX) ** 2 + (p.tileY - s.tileY) ** 2 <= 6 ** 2);
        expect(sheep.length).toBeGreaterThanOrEqual(4);
      }
      checkRoutes(map);
    }
  });

  it('raises a snowy, mineral-rich pine ridge above the oak valleys', () => {
    expect(registry.mapTemplates.get(frostspine)).toMatchObject({ biome: 'alpine', elevationBands: 5, centerResourceCluster: true });
    for (const count of [2, 4]) {
      const map = generate(frostspine, count);
      const snow = map.terrain.filter(t => t === 'snow').length;
      const summit = map.elevation.filter(h => h === 4).length;
      expect(snow / map.terrain.length).toBeGreaterThan(0.04);
      expect(map.terrain.filter((t, i) => t === 'snow' && map.elevation[i] === 4).length / summit).toBeGreaterThan(0.5);
      expect(new Set(map.elevation)).toEqual(new Set([1, 2, 3, 4]));
      expect(map.terrain).toContain('rock');
      for (const s of map.playerStarts) {
        const i = s.tileY * map.width + s.tileX;
        expect(map.elevation[i]).toBe(1);
        expect(['grass', 'meadow']).toContain(map.terrain[i]);
      }
      expect(map.placements.some(p => p.defId === 'oak_tree' && map.elevation[p.tileY * map.width + p.tileX] === 1)).toBe(true);
      const ridge = centerPlacements(map).filter(p => map.elevation[p.tileY * map.width + p.tileX]! >= 3);
      expect(ridge.map(p => p.defId)).toEqual(expect.arrayContaining(['pine_tree', 'gold_mine', 'stone_mine', 'relic']));
    }
  });

  it('surrounds a shallow lake with oasis resources and places paired western and eastern trading posts', () => {
    expect(registry.mapTemplates.get(silkRoad)).toMatchObject({ biome: 'desert', waterCoveragePercent: 10, centerResourceCluster: true });
    for (const count of [2, 4]) {
      const map = generate(silkRoad, count);
      const water = map.terrain.filter(t => t === 'shallow_water').length / map.terrain.length;
      expect(water).toBeGreaterThan(0.04);
      expect(water).toBeLessThan(0.16);
      expect(map.terrain.filter(t => t === 'sand').length / map.terrain.length).toBeGreaterThan(0.5);
      const center = Math.floor(map.height / 2) * map.width + Math.floor(map.width / 2);
      expect(map.terrain[center]).toBe('shallow_water');
      expect(map.terrain).toContain('dirt');
      const shore = map.terrain.filter((t, i) => t !== 'shallow_water' && t !== 'deep_water' && cardinal.some(
        ([dx, dy]) => map.terrain[i + dy * map.width + dx] === 'shallow_water'));
      expect(shore.filter(t => t === 'meadow' || t === 'grass').length / shore.length).toBeGreaterThan(0.25);
      expect(centerPlacements(map).map(p => p.defId)).toEqual(expect.arrayContaining(['palm_tree', 'berry_bush', 'deer', 'gold_mine']));
      const posts = map.placements.filter(p => p.defId === 'neutral_market').sort((a, b) => a.tileX - b.tileX);
      expect(posts).toHaveLength(2);
      const [west, east] = [posts[0]!, posts[1]!];
      expect(posts.every(p => p.ownerId === GAIA_PLAYER_ID)).toBe(true);
      expect(west.tileX).toBeLessThan(map.width / 4);
      expect(east.tileX).toBeGreaterThan(3 * map.width / 4);
      const f = registry.getEntity('neutral_market').footprint;
      expect(west.tileX + east.tileX + f.tilesX!).toBe(map.width);
      expect(west.tileY + east.tileY + f.tilesY!).toBe(map.height);
    }
  });
});

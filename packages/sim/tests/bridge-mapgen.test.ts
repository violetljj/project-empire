import { expect, it } from 'vitest';
import { bridgeTileBounds, type MapDocument } from '@empire/contracts';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const wet = (t: MapDocument['terrain'][number]) => t === 'deep_water' || t === 'shallow_water';

it.each([
  ['open_plains', 80, 64, 2, 'wood'], ['jiangnan_mist', 96, 96, 4, 'east_asia'],
  ['sakura_shrine', 88, 80, 4, 'east_asia'], ['rhine_castles', 112, 80, 8, 'stone'],
  ['twin_rivers', 144, 80, 8, 'stone'],
] as const)('surveys repeatable %s crossings with an open approach on every lane', (templateId, width, height, playerCount, style) => {
  const config = { templateId, width, height, playerCount, seed: 195 };
  const map = generateStarterMap(config), bridges = map.bridges!;
  expect(bridges.length).toBeGreaterThan(0);
  expect(generateStarterMap(config).bridges).toEqual(bridges);
  expect(new Set(bridges.map(b => b.id)).size).toBe(bridges.length);
  const occupied = new Set(map.placements.map(e => e.tileY * width + e.tileX));
  const decks = new Set<number>();
  let deepCrossings = 0;
  for (const b of bridges) {
    const horizontal = b.startTileY === b.endTileY;
    const { minX, minY, maxX, maxY } = bridgeTileBounds(b);
    expect(b.style).toBe(style);
    expect([2, 3]).toContain(b.widthTiles);
    let water = false, deep = false;
    for (let y = minY; y <= maxY; y++) for (let x = minX; x <= maxX; x++) {
      const tile = y * width + x;
      expect(decks.has(tile) || occupied.has(tile)).toBe(false);
      decks.add(tile);
      const ground = map.terrain[tile]!;
      if (horizontal ? x === minX || x === maxX : y === minY || y === maxY) expect(ground).toBe('dirt');
      water ||= wet(ground);
      deep ||= ground === 'deep_water';
    }
    expect(water).toBe(true);
    if (deep) deepCrossings++;
  }
  expect(deepCrossings).toBeGreaterThan(0);
});

it('keeps a sea-only archipelago free of land crossings', () => {
  expect(generateStarterMap({ templateId: 'archipelago_seas', width: 80, height: 80, playerCount: 2, seed: 195 }).bridges)
    .toEqual([]);
});

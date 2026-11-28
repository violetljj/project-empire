import { expect, it } from 'vitest';
import { bridgeContainsTile, bridgeTileBounds, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile } from '@empire/math';
import { createSandboxScenario, SimEngine } from '../src/index.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const seeds = [1, 42, 2026];
const minimumCrossings = new Map([
  ['open_plains', 1], ['twin_rivers', 1], ['imperial_crown', 1], ['highland_fjords', 1],
  ['jiangnan_mist', 1], ['sakura_shrine', 4], ['rhine_castles', 3], ['valhalla_fjord', 2],
]);

function checkBridges(map: MapDocument) {
  const deck = new Uint8Array(map.width * map.height);
  const bridges = map.bridges ?? [];
  expect(bridges.length).toBeGreaterThanOrEqual(minimumCrossings.get(map.templateId) ?? 0);
  if (map.templateId === 'archipelago_seas') expect(bridges).toHaveLength(0);
  for (const bridge of bridges) {
    const { minX, maxX, minY, maxY } = bridgeTileBounds(bridge);
    const horizontal = bridge.startTileY === bridge.endTileY;
    const span = 1 + (horizontal ? maxX - minX : maxY - minY);
    let wet = 0, deep = 0;
    const bankHeights = [new Set<number>(), new Set<number>()];
    for (let y = minY; y <= maxY; y++) for (let x = minX; x <= maxX; x++) {
      const tile = y * map.width + x, t = map.terrain[tile];
      const offset = horizontal ? x - minX : y - minY;
      expect(deck[tile], `overlapping decks at ${x},${y}`).toBe(0);
      deck[tile] = 1;
      if (!offset || offset === span - 1) {
        expect(t).toBe('dirt');
        bankHeights[offset === 0 ? 0 : 1]!.add(map.elevation[tile]!);
        const apron = tile + (offset ? 1 : -1) * (horizontal ? 1 : map.width);
        expect(['deep_water', 'shallow_water']).not.toContain(map.terrain[apron]);
        expect(Math.abs(map.elevation[apron]! - map.elevation[tile]!)).toBeLessThanOrEqual(1);
      } else {
        expect(t === 'shallow_water' || t === 'deep_water', `${bridge.id}: dry interior at ${x},${y}`).toBe(true);
        wet++;
        if (t === 'deep_water') deep++;
      }
    }
    for (const heights of bankHeights) expect(heights.size).toBe(1);
    expect(deep).toBeGreaterThan(0);
    expect(wet / (span * bridge.widthTiles)).toBeGreaterThanOrEqual(.70);
    const minimum = map.templateId === 'sakura_shrine' ? 9 : map.templateId === 'rhine_castles' ? 7 : 5;
    expect(span).toBeGreaterThanOrEqual(minimum);
    expect(span).toBeLessThanOrEqual(['sakura_shrine', 'rhine_castles'].includes(map.templateId) ? 14 : 16);
  }
  return deck;
}

// Walk the exported terrain with the placed footprints, including the starting TCs.
// This is independent of the generator's reserved road graph.
function checkStarts(map: MapDocument, deck: Uint8Array) {
  const { width, terrain, elevation } = map;
  const open = Uint8Array.from(terrain, (t, i) => Number(t !== 'deep_water' || deck[i]));
  function block(id: string, x: number, y: number) {
    const f = registry.getEntity(id).footprint;
    if (!f.blocksMovement) return;
    for (let row = 0; row < (f.tilesY ?? 1); row++) {
      const start = (y + row) * width + x;
      open.fill(0, start, start + (f.tilesX ?? 1));
    }
  }
  for (const p of map.placements) block(p.defId, p.tileX, p.tileY);
  for (const p of map.playerStarts) block('town_center', p.tileX - 2, p.tileY - 2);
  const exits = map.playerStarts.map(p => (p.tileY + 3) * width + p.tileX);
  const queue = new Int32Array(open.length), seen = new Uint8Array(open.length);
  queue[0] = exits[0]!;
  expect(open[queue[0]!]).toBe(1);
  seen[queue[0]!] = 1;
  let tail = 1;
  for (let head = 0; head < tail; head++) {
    const tile = queue[head]!, x = tile % width;
    for (const step of [-width, -1, 1, width]) {
      if ((step === -1 && x === 0) || (step === 1 && x === width - 1)) continue;
      const next = tile + step;
      if (!open[next] || seen[next] || Math.abs(elevation[tile]! - elevation[next]!) > 1) continue;
      seen[next] = 1;
      queue[tail++] = next;
    }
  }
  expect(exits.filter(i => seen[i])).toHaveLength(map.templateId === 'archipelago_seas' ? 1 : 4);
}

it.each(BASE_CONTENT_PACK.mapTemplates.map(t => t.id))('%s has clean crossings and connected starting towns on three seeds', templateId => {
  for (const seed of seeds) {
    const map = generateStarterMap({ templateId, seed, width: 128, height: 128, playerCount: 4 });
    checkStarts(map, checkBridges(map));
  }
});

it('fields two imperial armies that cross the stone bridges, engage and replay from the recorded opening orders', () => {
  const seed = 200;
  const scene = createSandboxScenario('epic_late_war', registry, seed);
  const live = new SimEngine(registry, { seed, map: scene.map, players: scene.players });
  const { units, liveBuildings } = live.entities.roster;
  expect(units.length).toBeGreaterThanOrEqual(360);
  expect(units.length).toBeLessThanOrEqual(400);
  expect(liveBuildings.length).toBeGreaterThanOrEqual(50);
  expect(liveBuildings.length).toBeLessThanOrEqual(70);
  const types = new Set(units.map(e => e.defId));
  for (const id of ['pavise_warden', 'field_pioneer', 'hospitaller_standard', 'carbine_dragoon',
    'spearman', 'heavy_crossbowman', 'knight', 'mangonel', 'battering_ram', 'bombard_cannon']) expect(types.has(id), id).toBe(true);
  const bridges = scene.map.bridges!;
  expect(bridges.map(b => b.style)).toEqual(['stone', 'stone']);
  checkBridges(scene.map);
  const rowWidth = scene.map.width;
  const tileAt = (e: { x: number; y: number }) => milliToTile(e.y) * rowWidth + milliToTile(e.x);
  const fromBank = new Set(units.filter(e => scene.map.terrain[tileAt(e)] !== 'deep_water').map(e => e.id));
  scene.setup(live);
  expect([...live.players.values()].map(p => p.age)).toEqual(['imperial', 'imperial']);
  const openingHp = new Map(units.map(e => [e.id, e.hp]));
  const entered = new Map<number, number>();
  const crossed = new Set<number>(), hit = new Set<number>();
  for (let i = 0; i < 480 && (crossed.size < 2 || hit.size < 2); i++) {
    live.step();
    for (const unit of units) {
      if (unit.hp < openingHp.get(unit.id)!) hit.add(unit.ownerId);
      if (!fromBank.has(unit.id)) continue;
      const x = milliToTile(unit.x), y = milliToTile(unit.y);
      if (scene.map.terrain[tileAt(unit)] === 'deep_water') {
        const lane = bridges.findIndex(b => bridgeContainsTile(b, x, y));
        if (lane < 0) throw new Error(`Unit ${unit.id} left the bridge at ${x},${y}`);
        entered.set(unit.id, lane);
      } else {
        const lane = entered.get(unit.id);
        if (lane === undefined) continue;
        const bridge = bridges[lane]!;
        if (unit.ownerId === 0 ? x >= bridge.endTileX : x <= bridge.startTileX) crossed.add(unit.ownerId);
      }
    }
  }
  expect(crossed.size, 'both sides must reach the opposite bank after entering the water on a bridge').toBe(2);
  expect(new Set(entered.values()).size).toBe(2);
  expect(hit.size, 'both armies take damage').toBe(2);
  const restored = createSandboxScenario('epic_late_war', registry, seed);
  const replay = new SimEngine(registry, { seed, map: restored.map, players: restored.players });
  const log = live.exportReplay();
  const orders = new Map(log.commandLog.map(b => [b.tick, b.commands]));
  while (replay.tick < live.tick) replay.step(orders.get(replay.tick));
  expect(replay.computeStateHash()).toBe(live.computeStateHash());
  expect(replay.exportReplay().checksums).toEqual(log.checksums);
});

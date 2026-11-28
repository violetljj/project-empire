import { expect, it, vi } from 'vitest';
import { bridgeTileBounds, type MapDocument, type PlayerStartSlot, type ResourceType } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile, SeededRng } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import { RmsBoard, RmsLayoutError } from '../src/mapgen/board.js';
import { ensureConnectivity } from '../src/mapgen/connectivity.js';
import { placeCompactGlades, plantBlackForest } from '../src/mapgen/extreme-land.js';
import { habitatScore } from '../src/mapgen/habitat.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const bridgeMaps = new Set(['open_plains', 'twin_rivers', 'rhine_castles', 'jiangnan_mist',
  'sakura_shrine', 'valhalla_fjord', 'highland_fjords', 'imperial_crown']);
const table = [{ playerCount: 2, size: 64 }, { playerCount: 4, size: 96 }, { playerCount: 8, size: 128 }];
const seeds = [210, 1729];

// Rebuild the shipped occupancy from actual footprints, independently of RMS's road and reserve masks.
function exportBoard(map: MapDocument) {
  const board = new RmsBoard(map, registry.mapTemplates.get(map.templateId)!, new SeededRng(map.seed));
  for (const p of map.placements) {
    const f = registry.getEntity(p.defId).footprint, w = f.tilesX ?? 1, h = f.tilesY ?? 1;
    if (p.tileX < 0 || p.tileY < 0 || p.tileX + w > map.width || p.tileY + h > map.height) {
      throw new Error(`${map.id}: ${p.defId} outside map at ${p.tileX},${p.tileY}`);
    }
    for (let dy = 0; dy < h; dy++) {
      const i = (p.tileY + dy) * map.width + p.tileX;
      board.occupied.fill(1, i, i + w);
      if (f.blocksMovement) board.blocked.fill(1, i, i + w);
    }
  }
  for (const b of map.bridges ?? []) {
    const { minX, maxX, minY, maxY } = bridgeTileBounds(b);
    for (let y = minY; y <= maxY; y++) board.bridgeDeck.fill(1, y * map.width + minX, y * map.width + maxX + 1);
  }
  return board;
}

function flood(board: RmsBoard, root: number, sea = false) {
  const { map: { width, terrain, elevation }, blocked, bridgeDeck } = board;
  const open = (i: number) => !blocked[i] && (sea ? terrain[i] === 'deep_water' : terrain[i] !== 'deep_water' || bridgeDeck[i]);
  const seen = new Uint8Array(terrain.length), queue = new Int32Array(seen.length);
  if (!open(root)) return seen;
  queue[0] = root;
  seen[root] = 1;
  let tail = 1;
  for (let head = 0; head < tail; head++) {
    const i = queue[head]!, x = i % width;
    const visit = (n: number) => {
      if (seen[n] || !open(n) || (!sea && Math.abs(elevation[i]! - elevation[n]!) > 1)) return;
      seen[n] = 1;
      queue[tail++] = n;
    };
    if (x > 0) visit(i - 1);
    if (x + 1 < width) visit(i + 1);
    if (i >= width) visit(i - width);
    if (i + width < seen.length) visit(i + width);
  }
  return seen;
}

function checkStartingEconomy(map: MapDocument, start: PlayerStartSlot, reached: Uint8Array) {
  const accessible = new Set<ResourceType>();
  for (const p of map.placements) {
    if ((p.tileX - start.tileX) ** 2 + (p.tileY - start.tileY) ** 2 > 20 ** 2) continue;
    const def = registry.getEntity(p.defId), type = def.resourceNode?.resourceType;
    if (!type || accessible.has(type) || def.tags.includes('fish')) continue;
    const x = p.tileX, i = p.tileY * map.width + x;
    if (reached[i] || x > 0 && reached[i - 1] || x + 1 < map.width && reached[i + 1] ||
        i >= map.width && reached[i - map.width] || i + map.width < reached.length && reached[i + map.width]) {
      accessible.add(type);
    }
    if (accessible.size === 4) break;
  }
  expect([...accessible].sort(), map.id + ' local economy of seat ' + start.playerIndex).toEqual(['food', 'gold', 'stone', 'wood']);
}

function checkIslands(board: RmsBoard, gates: number[]) {
  const { map } = board, { width, height, terrain } = map;
  const relics = map.placements.filter(p => p.defId === 'relic');
  expect(relics.length, map.id).toBeGreaterThanOrEqual(Math.min(gates.length + 1, 7));
  const central = map.placements.filter(p => p.tileX >= Math.floor(width / 3) && p.tileX < Math.floor(2 * width / 3) &&
    p.tileY >= Math.floor(height / 3) && p.tileY < Math.floor(2 * height / 3));
  expect(central.map(p => p.defId)).toEqual(expect.arrayContaining(['sacred_site', 'relic', 'rich_gold_mine', 'rich_stone_mine']));
  const shrine = central.find(p => p.defId === 'sacred_site')!;
  const heart = flood(board, shrine.tileY * width + shrine.tileX);
  const ocean = flood(board, terrain.indexOf('deep_water'), true);
  const canLand = (land: Uint8Array) => land.some((seen, i) => !!seen && (
    i % width > 0 && ocean[i - 1] || i % width + 1 < width && ocean[i + 1] ||
    i >= width && ocean[i - width] || i + width < ocean.length && ocean[i + width]));
  expect(canLand(heart), map.id + ' shrine accessible from open sea').toBe(true);
  for (const p of central) {
    const i = p.tileY * width + p.tileX;
    if (p.defId === 'rich_gold_mine' || p.defId === 'rich_stone_mine') {
      expect([i - 1, i + 1, i - width, i + width].some(n => heart[n]), map.id + ' central mining face').toBe(true);
    } else if (p.defId === 'relic' || p.defId === 'sacred_site') {
      expect(heart[i], map.id + ' central pickup/capture').toBe(1);
    }
  }
  for (const [i, gate] of gates.entries()) {
    const home = flood(board, gate);
    checkStartingEconomy(map, map.playerStarts[i]!, home);
    expect(canLand(home), map.id + ' home accessible from the same sea').toBe(true);
    expect(gates.filter(i => home[i])).toEqual([gate]);
    expect(heart[gate]).toBe(0);
  }
}

function checkFjord(map: MapDocument) {
  const { width, height, elevation, placements } = map;
  for (const id of ['rich_gold_mine', 'relic']) {
    const ridge = placements.filter(p => p.defId === id && elevation[p.tileY * width + p.tileX]! >= 2 &&
      (p.tileX - width / 2) ** 2 + (p.tileY - height / 2) ** 2 > (Math.min(width, height) / 4) ** 2);
    expect(ridge.some(p => p.tileX < width / 2 && p.tileY < height / 2 &&
      ridge.some(q => p.tileX + q.tileX === width - 1 && p.tileY + q.tileY === height - 1)),
    map.id + ' mirror pair on the outer ridges: ' + id).toBe(true);
  }
}

it.each(BASE_CONTENT_PACK.mapTemplates.map(t => t.id))('%s certifies two seeds at 2, 4 and 8 seats', templateId => {
  for (const { playerCount, size } of table) for (const seed of seeds) {
    const map = generateStarterMap({ templateId, width: size, height: size, playerCount, seed });
    expect(map.playerStarts).toHaveLength(playerCount);
    const gates = map.playerStarts.map(s => (s.tileY + 3) * size + s.tileX);
    const board = exportBoard(map);
    if (templateId === 'archipelago_seas') { checkIslands(board, gates); continue; }
    const reached = flood(board, gates[0]!);
    expect(gates.every(i => reached[i]), map.id + ' separated starting towns').toBe(true);
    for (const start of map.playerStarts) checkStartingEconomy(map, start, reached);
    if (bridgeMaps.has(templateId)) {
      expect(map.bridges?.length, map.id).toBeGreaterThanOrEqual(1);
      for (const b of map.bridges!) {
        expect(reached[b.startTileY * size + b.startTileX], b.id + ' first bank').toBe(1);
        expect(reached[b.endTileY * size + b.endTileX], b.id + ' far bank').toBe(1);
      }
    }
    if (templateId === 'valhalla_fjord') checkFjord(map);
  }
});

it.each([[7, 1], [8, 11]])('fits mirrored ridge treasures and two boars per seat on a 48² fjord with %i players', (playerCount, seed) => {
  const map = generateStarterMap({ templateId: 'valhalla_fjord', width: 48, height: 48, playerCount, seed });
  checkFjord(map);
  const hunts = Array<number>(playerCount).fill(0);
  for (const boar of map.placements.filter(p => p.defId === 'wild_boar')) {
    const distance = (s: PlayerStartSlot) => (s.tileX - boar.tileX) ** 2 + (s.tileY - boar.tileY) ** 2;
    const seat = map.playerStarts.reduce((a, b) => distance(a) <= distance(b) ? a : b);
    expect(distance(seat)).toBeGreaterThan(36);
    hunts[seat.playerIndex] = hunts[seat.playerIndex]! + 1;
  }
  expect(hunts).toEqual(Array(playerCount).fill(2));
});

it('rejects a treasure island that can be landed on but has a sealed rich mine', () => {
  const map = generateStarterMap({ templateId: 'archipelago_seas', width: 96, height: 96, playerCount: 4, seed: 91 });
  const board = exportBoard(map);
  expect(() => ensureConnectivity(board)).not.toThrow();
  const mine = map.placements.find(p => p.defId === 'rich_gold_mine' &&
    p.tileX >= 32 && p.tileX < 64 && p.tileY >= 32 && p.tileY < 64)!;
  const tile = mine.tileY * map.width + mine.tileX;
  for (const step of [-map.width, -1, 1, map.width]) board.blocked[tile + step] = 1;
  expect(() => ensureConnectivity(board)).toThrow(RmsLayoutError);
});

it('rejects a missing crossing even when a ford or road still connects both towns', () => {
  const map = generateStarterMap({ templateId: 'open_plains', width: 64, height: 64, playerCount: 2, seed: 210 });
  const board = exportBoard({ ...map, bridges: [] });
  expect(() => ensureConnectivity(board)).toThrow(/crossing|bridge/i);
});

it.each([
  ['twin_rivers', 96, 80, 4, 'y'], ['rhine_castles', 96, 80, 4, 'x'],
  ['black_forest_maze', 48, 48, 8, 'x'],
] as const)('%s gives a direct team match separate, mirrored banks', (templateId, width, height, playerCount, axis) => {
  const map = generateStarterMap({ templateId, width, height, playerCount, seed: 37 }), half = playerCount / 2;
  const players = map.playerStarts.map(({ playerIndex: playerId }) => ({ playerId, team: Math.floor(playerId / half),
    colorIndex: playerId, civId: 'aegis_kingdom', name: 'Seat ' + playerId, isAI: false }));
  const sim = new SimEngine(registry, { map, seed: 37, players });
  const centers = sim.entities.roster.buildings.filter(b => b.defId === 'town_center').sort((a, b) => a.ownerId - b.ownerId);
  expect(centers).toHaveLength(playerCount);
  const onLowBank = (n: number) => milliToTile(centers[n]![axis]) < (axis === 'x' ? width : height) / 2;
  for (let i = 0; i < half; i++) {
    expect(onLowBank(i)).toBe(onLowBank(0));
    expect(onLowBank(i + half)).not.toBe(onLowBank(i));
    expect(milliToTile(centers[i]!.x) + milliToTile(centers[i + half]!.x)).toBe(width - 1);
    expect(milliToTile(centers[i]!.y) + milliToTile(centers[i + half]!.y)).toBe(height - 1);
    for (let j = i + 1; j < half; j++) {
      const along = axis === 'x' ? 'y' : 'x';
      expect(Math.abs(milliToTile(centers[i]![along]) - milliToTile(centers[j]![along]))).toBeGreaterThanOrEqual(11);
    }
  }
});

function forestBoard() {
  const width = 48, height = 48;
  return exportBoard({ id: 'edge', name: 'Edge', templateId: 'black_forest_maze', formatVersion: 1, seed: 210,
    width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(1),
    playerStarts: [], placements: [], triggers: [] });
}

it('scores mineral habitat only within the board and clips an edge relic clearing to its own rows', () => {
  const board = forestBoard(), { width, height } = board.map;
  board.map.terrain = new Proxy(board.map.terrain, {
    get(rows, property, receiver) {
      if (typeof property === 'string' && /^-?\d+$/.test(property) && (+property < 0 || +property >= rows.length)) {
        throw new RangeError('terrain read outside map at ' + property);
      }
      return Reflect.get(rows, property, receiver);
    },
  });
  for (const tile of [0, width - 1, (height - 1) * width, width * height - 1]) {
    expect(habitatScore(board, 'gold_mine', tile)).toBe(1);
  }
  expect(board.place('relic', 2, 0, true)).toBe(true);
  const clear = new Uint8Array(width * height);
  plantBlackForest(board, new SeededRng(210), clear);
  expect(clear[2]).toBe(1);
  expect(clear.subarray((height - 3) * width).some(Boolean), 'north clearing wrapped to south edge').toBe(false);
});

it.each(['relic', 'rich_gold_mine'])('fails a compact clearing that cannot place its %s', missing => {
  const board = forestBoard(), place = board.place.bind(board);
  const call = vi.spyOn(board, 'place').mockImplementation((id, ...args) => id !== missing && place(id, ...args));
  expect(() => placeCompactGlades(board, new SeededRng(210))).toThrow(RmsLayoutError);
  expect(call.mock.calls.some(([id]) => id === missing)).toBe(true);
});

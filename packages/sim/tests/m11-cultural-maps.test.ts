import { expect, it } from 'vitest';
import { bridgeContainsTile, GAIA_PLAYER_ID, type MapDocument, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap } from '../src/mapgen/starter-map.js';
import { NavGrid } from '../src/nav/nav-grid.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const cultures = [
  { id: 'jiangnan_mist', biome: 'east_asia_jiangnan', size: 128, water: 28, forest: 30, bands: 3,
    tree: 'bamboo_grove', fauna: ['shore_fish', 'wild_boar', 'deer'] },
  { id: 'sakura_shrine', biome: 'japanese_sakura', size: 128, water: 14, forest: 34, bands: 4,
    tree: 'sakura_tree', fauna: ['gray_wolf', 'deer'] },
  { id: 'rhine_castles', biome: 'european_valley', size: 128, water: 20, forest: 28, bands: 5,
    tree: 'oak_tree', fauna: ['shore_fish', 'gray_wolf', 'wild_boar'] },
  { id: 'golden_oasis', biome: 'desert_oasis', size: 128, water: 12, forest: 16, bands: 3,
    tree: 'palm_tree', fauna: ['shore_fish', 'desert_lion'] },
  { id: 'valhalla_fjord', biome: 'nordic_fjord', size: 144, water: 38, forest: 28, bands: 4,
    tree: 'pine_tree', fauna: ['shore_fish', 'deep_fish', 'gray_wolf', 'brown_bear'] },
] as const;
type Position = Pick<MapEntityPlacement, 'tileX' | 'tileY'>;
const dist2 = (a: Position, b: Position) => (a.tileX - b.tileX) ** 2 + (a.tileY - b.tileY) ** 2;
const cell = (m: MapDocument, p: Position) => p.tileY * m.width + p.tileX;
const wet = (t: MapDocument['terrain'][number]) => t === 'deep_water' || t === 'shallow_water';
const generate = (templateId: string, playerCount: number, width: number, seed = 111) =>
  generateStarterMap({ templateId, playerCount, width, height: width, seed });

/** Rebuild components from the shipped tiles and footprints, including the engine's slope limit. */
function components(m: MapDocument, open: Uint8Array) {
  const ids = new Int32Array(open.length), queue = new Int32Array(open.length);
  let group = 0;
  for (let i = 0; i < open.length; i++) {
    if (!open[i] || ids[i]) continue;
    ids[i] = ++group;
    queue[0] = i;
    let tail = 1;
    for (let head = 0; head < tail; head++) {
      const p = queue[head]!, x = p % m.width;
      const visit = (q: number) => {
        if (!open[q] || ids[q] || Math.abs(m.elevation[p]! - m.elevation[q]!) > 1) return;
        ids[q] = group;
        queue[tail++] = q;
      };
      if (x > 0) visit(p - 1);
      if (x < m.width - 1) visit(p + 1);
      if (p >= m.width) visit(p - m.width);
      if (p + m.width < open.length) visit(p + m.width);
    }
  }
  return ids;
}

function ground(m: MapDocument) {
  const occupied = new Uint8Array(m.terrain.length), blocked = new Uint8Array(occupied.length);
  const stamp = (p: Position, id: string) => {
    const f = registry.getEntity(id).footprint;
    for (let y = p.tileY; y < p.tileY + (f.tilesY ?? 1); y++) {
      for (let x = p.tileX; x < p.tileX + (f.tilesX ?? 1); x++) {
        if (x < 0 || y < 0 || x >= m.width || y >= m.height || occupied[y * m.width + x]) {
          throw new Error(`${m.id}: ${id} outside or overlapping at (${x},${y})`);
        }
        occupied[y * m.width + x] = 1;
        if (f.blocksMovement) blocked[y * m.width + x] = 1;
      }
    }
  };
  for (const p of m.placements) stamp(p, p.defId);
  for (const s of m.playerStarts) stamp({ tileX: s.tileX - 2, tileY: s.tileY - 2 }, 'town_center');
  const land = components(m, Uint8Array.from(m.terrain, (t, i) => Number(!blocked[i] &&
    (t !== 'deep_water' || m.bridges?.some(b => bridgeContainsTile(b, i % m.width, Math.floor(i / m.width)))))));
  const home = land[cell(m, m.playerStarts[0]!) + 3 * m.width]!;
  expect(home, 'walkable TC exit').toBeGreaterThan(0);
  return { occupied, blocked, land, home };
}
type Ground = ReturnType<typeof ground>;

function approaches(m: MapDocument, p: MapEntityPlacement, land: Int32Array, home: number) {
  const f = registry.getEntity(p.defId).footprint;
  if (land[cell(m, p)] === home) return true;
  const w = f.tilesX ?? 1, h = f.tilesY ?? 1;
  for (let dy = 0; dy < h; dy++) {
    const i = cell(m, p) + dy * m.width;
    if ((p.tileX > 0 && land[i - 1] === home) || (p.tileX + w < m.width && land[i + w] === home)) return true;
  }
  for (let dx = 0; dx < w; dx++) {
    const i = cell(m, p) + dx;
    if (land[i - m.width] === home || land[i + h * m.width] === home) return true;
  }
  return false;
}

function checkStarts(m: MapDocument, g: Ground) {
  const maxUnits = Math.max(...[...registry.civilizations.values()].map(c => c.startingUnits.reduce((n, u) => n + u.count, 0)));
  for (const s of m.playerStarts) {
    const label = m.id + ' P' + s.playerIndex;
    for (let i = 0; i < maxUnits; i++) {
      const spawn = cell(m, s) + (3 + Math.floor(i / 3)) * m.width + i % 3 - 1;
      expect(g.occupied[spawn], label + ' unit spawn').toBe(0);
      expect(g.land[spawn], label + ' connected exit').toBe(g.home);
    }
    const local = new Set<string>();
    for (const p of m.placements) {
      if (dist2(s, p) > 20 ** 2 || !approaches(m, p, g.land, g.home)) continue;
      const def = registry.getEntity(p.defId);
      if (def.resourceNode) local.add(def.resourceNode.resourceType);
      if (def.tags.includes('huntable') || def.tags.includes('fish')) local.add('game');
    }
    expect([...local], label + ' accessible starting economy').toEqual(expect.arrayContaining(['wood', 'food', 'stone', 'gold', 'game']));
  }
}

function checkFjord(m: MapDocument, g: Ground) {
  const sea = components(m, Uint8Array.from(m.terrain, (t, i) => Number(wet(t) && !g.blocked[i])));
  const sizes = new Map<number, number>();
  for (const c of sea) if (c) sizes.set(c, (sizes.get(c) ?? 0) + 1);
  const [channel, area] = [...sizes].sort((a, b) => b[1] - a[1])[0]!;
  expect(area, 'contiguous navigable fjord').toBeGreaterThan(m.terrain.length / 16);
  const center = { tileX: Math.floor(m.width / 2), tileY: Math.floor(m.height / 2) };
  for (const defId of ['relic', 'rich_gold_mine']) {
    const treasure = m.placements.filter(p => p.defId === defId).sort((a, b) => dist2(a, center) - dist2(b, center))[0]!;
    expect(treasure, 'island ' + defId).toBeDefined();
    expect(sea.some((id, i) => id === channel && m.terrain[i] === 'deep_water' &&
      dist2({ tileX: i % m.width, tileY: Math.floor(i / m.width) }, treasure) <= (m.width / 8) ** 2),
    'central ' + defId + ' on the common sea').toBe(true);
  }
  for (const defId of ['shore_fish', 'deep_fish']) {
    expect(m.placements.some(p => p.defId === defId && sea[cell(m, p)] === channel), defId + ' on the connected fjord').toBe(true);
  }
  const nav = new NavGrid(m), dock = registry.getEntity('dock').footprint;
  const w = dock.tilesX!, h = dock.tilesY!;
  for (const s of m.playerStarts) {
    for (const defId of ['shore_fish', 'deep_fish']) {
      expect(m.placements.some(p => p.defId === defId && dist2(p, s) <= 20 ** 2 && sea[cell(m, p)] === channel),
        m.id + ' P' + s.playerIndex + ' local ' + defId).toBe(true);
    }
    let launch = false;
    for (let y = Math.max(1, s.tileY - 13); y <= Math.min(m.height - h - 1, s.tileY + 12) && !launch; y++) {
      for (let x = Math.max(1, s.tileX - 13); x <= Math.min(m.width - w - 1, s.tileX + 12) && !launch; x++) {
        if (dist2(s, { tileX: x + 1, tileY: y + 1 }) > 12 ** 2 || !nav.canPlaceBuilding(x, y, w, h, dock.placementRule)) continue;
        let clear = true, builder = false, outlet = false;
        for (let yy = y - 1; yy <= y + h; yy++) for (let xx = x - 1; xx <= x + w; xx++) {
          const i = yy * m.width + xx;
          if (xx >= x && xx < x + w && yy >= y && yy < y + h) clear &&= !g.occupied[i];
          else {
            builder ||= !wet(m.terrain[i]!) && g.land[i] === g.home;
            outlet ||= m.terrain[i] === 'deep_water' && sea[i] === channel;
          }
        }
        launch = clear && builder && outlet;
      }
    }
    expect(launch, m.id + ' P' + s.playerIndex + ' usable 3×3 dock on the common sea').toBe(true);
  }
}

for (const c of cultures) {
  it.each([[2, 64], [4, 192], [8, 224], [8, 64]])(c.id + ' supports %i seats at %i tiles', (players, size) => {
    const m = generate(c.id, players, size);
    expect(m.playerStarts.map(s => s.playerIndex)).toEqual(Array.from({ length: players }, (_, i) => i));
    expect(m.width).toBe(size);
    expect(m.height).toBe(size);
    if (size !== 64 || players !== 8) expect(JSON.stringify(generate(c.id, players, size)) === JSON.stringify(m)).toBe(true);
    const g = ground(m);
    checkStarts(m, g);
    const forest = m.placements.filter(p => registry.getEntity(p.defId).tags.includes('tree'));
    const native = forest.filter(p => p.defId === c.tree).length;
    expect(native, 'substantial native forest').toBeGreaterThanOrEqual(players * 8);
    expect(native, 'native majority').toBeGreaterThan(forest.length / 2);
    expect([...new Set(m.placements.map(p => p.defId))]).toEqual(expect.arrayContaining([...c.fauna]));
    for (const p of m.placements) {
      if (p.defId !== 'shore_fish' && p.defId !== 'deep_fish') continue;
      expect(p.ownerId).toBe(GAIA_PLAYER_ID);
      expect(m.terrain[cell(m, p)]).toBe(p.defId === 'shore_fish' ? 'shallow_water' : 'deep_water');
    }
    if (c.id === 'valhalla_fjord') checkFjord(m, g);
  });
}

it('publishes the cultural templates with their specified terrain and economy settings', () => {
  for (const c of cultures) expect(registry.mapTemplates.get(c.id)).toMatchObject({
    biome: c.biome, defaultSizeTiles: c.size, waterCoveragePercent: c.water, forestDensityPercent: c.forest,
    elevationBands: c.bands, centerResourceCluster: c.id !== 'rhine_castles',
  });
});

it('laces Jiangnan with crossing canals around the raised shrine and rich gold', () => {
  const m = generate('jiangnan_mist', 2, 128), center = { tileX: 64, tileY: 64 };
  for (const defId of ['sacred_site', 'rich_gold_mine']) {
    expect(m.placements.some(p => p.defId === defId && dist2(p, center) < 12 ** 2 && m.elevation[cell(m, p)]! >= 2),
      'on the central river island: ' + defId).toBe(true);
  }
  for (const axis of ['horizontal', 'vertical']) {
    let best = 0;
    for (let k = 0; k < m.width; k++) {
      let count = 0, inside = false;
      for (let n = 0; n < m.width; n++) {
        const water = wet(m.terrain[axis === 'horizontal' ? k * m.width + n : n * m.width + k]!);
        if (water && !inside) count++;
        inside = water;
      }
      best = Math.max(best, count);
    }
    expect(best, axis + ' waterways').toBeGreaterThanOrEqual(3);
  }
});

it('raises the sakura shrine over three terraces with a stream and straight approach roads', () => {
  const m = generate('sakura_shrine', 2, 128), center = { tileX: 64, tileY: 64 };
  const shrine = m.placements.find(p => p.defId === 'sacred_site' && dist2(p, center) <= 6 ** 2)!;
  expect(shrine).toBeDefined();
  expect(m.elevation[cell(m, shrine)]).toBeGreaterThanOrEqual(3);
  expect(m.placements.some(p => p.defId === 'relic' && dist2(p, shrine) <= 10 ** 2)).toBe(true);
  const mines = m.placements.filter(p => ['stone', 'gold'].includes(registry.getEntity(p.defId).resourceNode?.resourceType ?? '') &&
    m.elevation[cell(m, p)]! >= 2 && dist2(p, center) > (m.width / 4) ** 2);
  expect(m.placements.some(p => p.defId === 'gray_wolf' && mines.some(mine => dist2(mine, p) <= 8 ** 2)),
    'wolves guard highland ore outside the shrine').toBe(true);
  expect(m.terrain.filter(t => t === 'shallow_water').length).toBeGreaterThan(m.width);
  let approaches = 0;
  for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
    const heights = new Set<number>();
    let road = 0;
    for (let step = 1; step <= 34; step++) {
      const i = (center.tileY + step * dy) * m.width + center.tileX + step * dx;
      heights.add(m.elevation[i]!);
      if (m.terrain[i] === 'dirt') road++;
    }
    if (heights.size >= 3 && road >= 20) approaches++;
  }
  expect(approaches).toBeGreaterThanOrEqual(3);
});

it('gives both Rhine banks usable level castle shelves and three broad river crossings', () => {
  const m = generate('rhine_castles', 2, 128), g = ground(m), nav = new NavGrid(m);
  const banks = new Set<number>(), crossings = new Set<number>();
  // Measure the actual channel row by row. Secondary roads may cut extra narrow fords.
  for (let y = 3; y < m.height - 5; y++) {
    const row = m.terrain.slice(y * m.width, (y + 1) * m.width);
    const first = row.findIndex(wet), last = row.findLastIndex(wet);
    if (last - first < 8) continue;
    if (!row.includes('deep_water') && !m.terrain.slice((y + 1) * m.width, (y + 2) * m.width).includes('deep_water')) {
      crossings.add(Math.floor(y * 3 / m.height));
    }
    for (let x = Math.max(0, first - 22); x <= Math.min(m.width - 5, last + 18); x++) {
      const side = x + 4 < first ? -1 : x > last ? 1 : 0;
      if (!side || banks.has(side) || !nav.canPlaceBuilding(x, y, 5, 5)) continue;
      const z = m.elevation[y * m.width + x]!;
      if (z < 3 || z > 4) continue;
      let clear = true;
      for (let yy = y; yy < y + 5; yy++) for (let xx = x; xx < x + 5; xx++) {
        const i = yy * m.width + xx;
        clear &&= !g.occupied[i] && m.elevation[i] === z && g.land[i] === g.home;
      }
      if (clear) banks.add(side);
    }
  }
  expect(banks.size, 'buildable bank shelves').toBe(2);
  expect(crossings.size, 'ford with two passable rows in each river reach').toBe(3);
});

it('places separate oasis lakes around a gold and trade hub and a snowy fjord around relics', () => {
  const m = generate('golden_oasis', 2, 128), center = { tileX: 64, tileY: 64 };
  const lakes = components(m, Uint8Array.from(m.terrain, t => Number(wet(t))));
  const areas = new Map<number, number>();
  for (const id of lakes) if (id) areas.set(id, (areas.get(id) ?? 0) + 1);
  const substantial = [...areas.values()].filter(a => a >= 100);
  expect(substantial.length).toBeGreaterThanOrEqual(2);
  expect(substantial.length).toBeLessThanOrEqual(3);
  const basin = m.placements.filter(p => dist2(p, center) < 22 ** 2);
  expect(basin.filter(p => p.defId === 'rich_gold_mine').length).toBeGreaterThanOrEqual(2);
  expect(basin.some(p => registry.getEntity(p.defId).isTradeWaystation)).toBe(true);
  const fjord = generate('valhalla_fjord', 2, 144);
  expect(fjord.terrain.filter(t => t === 'snow').length).toBeGreaterThan(fjord.terrain.length / 5);
  const island = fjord.placements.filter(p => dist2(p, { tileX: 72, tileY: 72 }) <= 15 ** 2);
  expect(island.map(p => p.defId)).toEqual(expect.arrayContaining(['relic', 'rich_gold_mine']));
  expect(fjord.placements.some(p => p.defId === 'rich_gold_mine' && fjord.elevation[cell(fjord, p)]! >= 2 &&
    dist2(p, { tileX: 72, tileY: 72 }) > (fjord.width / 4) ** 2), 'separate gold on the mainland ridge').toBe(true);
});

function match(map: MapDocument) {
  return new SimEngine(registry, { seed: map.seed, map, players: map.playerStarts.map(s => ({
    playerId: s.playerIndex, team: s.playerIndex, name: 'P' + s.playerIndex, civId: 'aegis_kingdom',
    colorIndex: s.playerIndex, isAI: true, aiDifficulty: 'grandmaster',
  })) });
}

it.each(cultures.slice(0, 2))('$id grandmasters deliver native timber within 600 ticks and establish a logging camp', c => {
  const sim = match(generate(c.id, 2, c.size));
  const last = new Map<number, { wood: number; native: number; returning: boolean }>(), delivered = [0, 0];
  while (sim.tick < 600) {
    sim.step();
    for (const u of sim.entities.roster.units) {
      if (u.ownerId > 1 || !registry.getEntity(u.defId).gatherer || u.hp <= 0) continue;
      const prev = last.get(u.id), wood = u.carryType === 'wood' ? u.carryAmount : 0;
      let native = prev?.native ?? 0;
      if (prev && prev.wood > 0 && wood === 0) {
        if (prev.returning && u.carryType === 'wood') delivered[u.ownerId]! += native;
        native = 0;
      }
      const delta = wood - (prev?.wood ?? 0);
      if (delta > 0 && u.gatherTargetId !== undefined && sim.entities.get(u.gatherTargetId)?.defId === c.tree) native += delta;
      last.set(u.id, { wood, native, returning: u.action === 'returning' });
    }
  }
  expect(Math.min(...delivered), JSON.stringify(delivered)).toBeGreaterThan(0);
  // Once the wood line has grown beyond the TC, one of the towns should make
  // the return trip shorter by finishing a dedicated camp at native timber.
  const trees = sim.map.placements.filter(p => p.defId === c.tree);
  const hasLoggingCamp = () => sim.entities.roster.buildings.some(e => e.defId === 'lumber_camp' && e.isComplete &&
    trees.some(tree => dist2(tree, { tileX: e.tileX!, tileY: e.tileY! }) <= 8 ** 2));
  while (sim.tick < 10000 && !hasLoggingCamp()) sim.step();
  expect(hasLoggingCamp(), c.tree + ' working lumber camp').toBe(true);
}, 30000);

it('develops a working fishery and a land economy in the same live fjord opening', () => {
  const sim = match(generate('valhalla_fjord', 2, 144)), catches = new Map<number, number>();
  let landed = 0, dock = false, workers = 0;
  const originalWorkers = sim.entities.roster.units.filter(e => e.ownerId === 0 && e.defId === 'villager').length;
  while (sim.tick < 7200 && !(landed > 0 && dock && workers > originalWorkers)) {
    sim.step();
    dock ||= sim.entities.roster.buildings.some(e => e.ownerId === 0 && e.defId === 'dock' && e.isComplete);
    workers = 0;
    for (const u of sim.entities.roster.units) {
      if (u.ownerId !== 0 || u.hp <= 0) continue;
      if (u.defId === 'villager') workers++;
      if (u.defId !== 'fishing_boat') continue;
      const previous = catches.get(u.id) ?? 0;
      if (previous > 0 && !u.carryAmount && u.carryType === 'food') landed += previous;
      catches.set(u.id, u.carryAmount);
    }
  }
  expect(dock, 'physical dock').toBe(true);
  expect(landed, catches.size + ' fishing boats, food delivered to the dock').toBeGreaterThan(0);
  expect(workers).toBeGreaterThan(originalWorkers);
}, 30000);

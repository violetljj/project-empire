import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, MapDocumentSchema } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { createSandboxScenario, SANDBOX_SCENARIOS, SimEngine } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const seed = 3203;

function openTown() {
  const scenario = createSandboxScenario('golden_town', registry, seed);
  const sim = new SimEngine(registry, { seed, map: scenario.map, players: scenario.players });
  scenario.setup(sim);
  return sim;
}

it('opens a castle-age river town with workshops, defended walls and an operating market route', () => {
  expect(SANDBOX_SCENARIOS.filter(s => s.id === 'golden_town')).toHaveLength(1);
  const sim = openTown();
  expect(MapDocumentSchema.safeParse(sim.map).success).toBe(true);
  expect(sim.players.get(0)?.age).toBe('castle');
  expect(sim.map.terrain).toContain('shallow_water');
  expect(sim.map.terrain).toContain('deep_water');
  expect(new Set(sim.map.elevation).size).toBeGreaterThan(1);

  const entities = [...sim.entities.values()];
  const town = entities.filter(e => e.ownerId === 0 && e.hp > 0);
  expect(town.filter(e => e.defId === 'town_center')).toHaveLength(1);
  const houses = town.filter(e => e.defId === 'house');
  expect(houses).toHaveLength(11);
  expect(new Set(houses.map(e => e.facingMilliDeg))).toEqual(new Set([0, 90000, 180000, 270000]));
  for (const [x, y] of [[14, 32], [13, 33], [42, 16], [43, 17], [41, 36], [41, 37]] as const) {
    const occupants = sim.map.placements.filter(p => p.tileX === x && p.tileY === y);
    expect(occupants).toHaveLength(1);
    expect(['oak_tree', 'berry_bush']).toContain(occupants[0]!.defId);
    expect(['grass', 'meadow']).toContain(sim.map.terrain[y * sim.map.width + x]);
  }
  expect(town.map(e => e.defId)).toEqual(expect.arrayContaining([
    'farm', 'mill', 'lumber_camp', 'mining_camp', 'market', 'blacksmith', 'barracks', 'archery_range', 'stone_gate', 'watch_tower',
    'shield_swordsman', 'spearman', 'knight',
  ]));
  expect(entities.some(e => sim.getDefForEntity(e).tags.includes('tree'))).toBe(true);
  expect(entities.map(e => e.defId)).toEqual(expect.arrayContaining(['gold_mine', 'stone_mine']));

  const archers = town.filter(e => e.mountedOnWallId !== undefined);
  expect(archers.length).toBeGreaterThan(0);
  for (const archer of archers) {
    const wall = sim.entities.get(archer.mountedOnWallId!);
    expect(sim.getDefForEntity(archer).tags).toContain('archer');
    expect(wall?.defId).toBe('stone_wall');
    expect(wall?.garrisonedIds).toContain(archer.id);
  }
  const carts = town.filter(e => e.defId === 'trade_cart');
  expect(carts.length).toBeGreaterThan(0);
  for (const cart of carts) {
    expect(cart.action).toBe('trading');
    expect(sim.entities.get(cart.tradeHomeMarketId!)?.defId).toBe('market');
    expect(sim.entities.has(cart.tradeRemoteMarketId!)).toBe(true);
    expect(cart.tradeHomeMarketId).not.toBe(cart.tradeRemoteMarketId);
  }
});

it('keeps both runs in lockstep for 120 ticks while carts travel and villagers harvest', () => {
  const a = openTown(), b = openTown();
  expect(b.map).toEqual(a.map);
  expect(b.computeStateHash()).toBe(a.computeStateHash());
  const carts = [...a.entities.values()].filter(e => e.defId === 'trade_cart')
    .map(e => ({ entity: e, x: e.x, y: e.y }));
  const workers = [...a.entities.values()].filter(e => e.defId === 'villager' && e.gatherTargetId !== undefined);
  const harvest = workers.map(e => a.entities.get(e.gatherTargetId!)!)
    .map(e => ({ node: e, remaining: e.resourceRemaining! }));
  expect(harvest.length).toBeGreaterThan(0);
  const startTick = a.tick;
  for (let tick = 1; tick <= 120; tick++) {
    a.step();
    b.step();
    if (tick % 30 === 0) expect(b.computeStateHash()).toBe(a.computeStateHash());
  }
  expect([a.tick, b.tick]).toEqual([startTick + 120, startTick + 120]);
  expect(carts.some(({ entity, x, y }) => (entity.x - x) ** 2 + (entity.y - y) ** 2 > 1000 ** 2)).toBe(true);
  expect(harvest.some(({ node, remaining }) => node.resourceRemaining! < remaining)).toBe(true);
});

it('places mixed oak and berry pockets on dry grass clear of the castle, bridge and patrol road', () => {
  const { map } = createSandboxScenario('golden_town', registry, seed);
  const bridge = map.bridges![0]!;
  for (const pocket of [
    [[13, 35], [14, 36]],                    // Western meadow
    [[31, 9], [30, 7], [32, 8]],             // Quarry shoulder
    [[51, 36], [53, 38], [50, 37]],          // Far bank
  ] as const) {
    const species = new Set<string>();
    for (const [x, y] of pocket) {
      const occupants = map.placements.filter(p => p.tileX === x && p.tileY === y);
      expect(occupants).toHaveLength(1);
      expect(occupants[0]!.ownerId).toBe(GAIA_PLAYER_ID);
      species.add(occupants[0]!.defId);
      expect(['grass', 'meadow']).toContain(map.terrain[y * map.width + x]);
      expect(x < 16 || x > 39 || y < 15 || y > 38).toBe(true);
      expect(Math.abs(y - bridge.startTileY)).toBeGreaterThan(bridge.widthTiles);
      expect(y < 40 || y > 42 || x < 22 || x > 37).toBe(true);
    }
    expect(species).toEqual(new Set(['oak_tree', 'berry_bush']));
  }
});

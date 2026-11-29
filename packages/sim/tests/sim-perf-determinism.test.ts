import { describe, expect, it, vi } from 'vitest';
import { FogState, GAIA_PLAYER_ID, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SpatialHashGrid, tileToMilliCenter } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import { EntityStore } from '../src/engine/entity-store.js';
import { computeInfluenceBonuses } from '../src/systems/influence.js';

const registry = new ContentRegistry([{
  ...BASE_CONTENT_PACK,
  // These are inputs to the recorded M13 hash checkpoints.
  entities: BASE_CONTENT_PACK.entities.map(def => {
    if (def.id === 'farm' || def.id === 'oak_tree') {
      return { ...def, resourceNode: { ...def.resourceNode!, initialAmount: def.id === 'farm' ? 175 : 120 } };
    }
    if (def.id === 'villager') {
      return { ...def, gatherer: { ...def.gatherer!, gatherPerTickMilli: { ...def.gatherer!.gatherPerTickMilli, wood: 20 } } };
    }
    return def;
  }),
  civilizations: BASE_CONTENT_PACK.civilizations.map(civ => civ.id === 'aegis_kingdom' ? {
    ...civ,
    // Pin the economy used by the replay fixture independently of live balance patches.
    startingResources: { food: 200, wood: 200, gold: 100, stone: 200 },
    modifiers: civ.modifiers.filter(modifier => !modifier.stat.startsWith('gatherer.gatherPerTickMilli.')),
  } : civ),
  economicPolicies: BASE_CONTENT_PACK.economicPolicies?.map(policy => policy.id === 'agrarian' ? {
    ...policy,
    modifiers: [
      { id: 'pol_agr_food', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.08 },
      { id: 'pol_agr_farm', target: { tags: ['farm'] }, stat: 'resourceNode.initialAmount', op: 'mul', value: 1.2 },
      { id: 'pol_agr_wood', target: { tags: ['villager'] }, stat: 'gatherer.gatherPerTickMilli.wood', op: 'mul', value: 0.85 },
    ],
  } : policy),
}]);
const placements = [
  ['town', 'town_center', 0, 1, 1], ['enemyTown', 'town_center', 1, 33, 33],
  ['king', 'king', 0, 5, 2], ['enemyKing', 'king', 1, 32, 35],
  ['cutter', 'villager', 0, 7, 10], ['pine', 'pine_tree', GAIA_PLAYER_ID, 8, 10],
  ['camp', 'lumber_camp', 0, 4, 10], ['farm', 'farm', 0, 15, 8], ['mill', 'mill', 0, 18, 8],
  ['builder', 'villager', 0, 17, 11], ['scout', 'scout_cavalry', 0, 31, 6],
  ['oak', 'oak_tree', GAIA_PLAYER_ID, 32, 6],
] as const;
const id = (name: typeof placements[number][0]) => placements.findIndex(([key]) => key === name) + 1;

function worksite(retainHistory = true) {
  const sim = new SimEngine(registry, {
    seed: 118, victoryMode: 'regicide', retainHistory,
    players: [0, 1].map(playerId => ({
      playerId, team: playerId, colorIndex: playerId, civId: 'aegis_kingdom', name: 'P' + playerId, isAI: false,
    })),
    map: {
      formatVersion: 1, id: 'worksite', name: 'Worksite', templateId: 'open_plains', seed: 118,
      width: 40, height: 40, terrain: Array(1600).fill('grass'), elevation: Array(1600).fill(1),
      playerStarts: [], triggers: [],
      placements: placements.map(([, defId, ownerId, tileX, tileY]) => ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 })),
    },
  });
  sim.entities.get(id('pine'))!.resourceRemaining = 2;
  return sim;
}

const orders = new Map<number, SimCommand[]>([
  [0, [{ type: 'gather', playerId: 0, entityIds: [id('cutter')], resourceEntityId: id('pine') }]],
  [121, [{ type: 'debug_kill_entities', playerId: 0, entityIds: [id('mill'), id('scout')] }]],
  [160, [{ type: 'debug_set_flags', playerId: 0, instantBuild: true },
    { type: 'build', playerId: 0, builderIds: [id('builder')], buildingDefId: 'mill', tileX: 18, tileY: 8 }]],
  [1199, [{ type: 'debug_kill_entities', playerId: 0, entityIds: [id('enemyKing')] }]],
]);

// The first six checkpoints match b2bfa24. M24 removes the defeated king's assets at tick 1,200.
const referenceHashes = new Map([
  [1, 1853818819], [66, 3254132107], [121, 2441092394], [123, 925178651],
  [162, 2696526764], [222, 3419413776], [1200, 1959081889],
]);

describe('optimized simulation preserves authoritative behavior', () => {
  it('records the same 1200 ticks in full, bounded-history and replay runs', () => {
    const full = worksite(), fast = worksite(false);
    const fullHashes = vi.spyOn(full, 'computeStateHash'), fastHashes = vi.spyOn(fast, 'computeStateHash');
    for (let tick = 0; tick < 1200; tick++) {
      full.step(orders.get(tick));
      fast.step(orders.get(tick));
      const expected = referenceHashes.get(full.tick);
      if (expected !== undefined) {
        expect(full.computeStateHash(), 'recorded tick ' + full.tick).toBe(expected);
        expect(fast.computeStateHash(), 'bounded tick ' + fast.tick).toBe(expected);
      }
    }
    const replay = full.exportReplay();
    expect(replay.commandLog.map(entry => entry.tick)).toEqual([...orders.keys()]);
    expect(replay.checksums).toHaveLength(12);
    expect(fullHashes).toHaveBeenCalledTimes(referenceHashes.size + 12);
    expect(fastHashes).toHaveBeenCalledTimes(referenceHashes.size);
    expect(() => fast.exportReplay()).toThrow();
    expect(fast.getRenderSnapshot(0).events).toHaveLength(0);
    expect(full.officialResult).toEqual({ type: 'game_over', tick: 1199, winnerTeam: 0, reason: 'regicide' });
    expect(fast.officialResult).toEqual(full.officialResult);

    const restored = worksite();
    const recorded = new Map(replay.commandLog.map(entry => [entry.tick, entry.commands]));
    while (restored.tick < full.tick) restored.step(recorded.get(restored.tick));
    expect(restored.exportReplay().checksums).toEqual(replay.checksums);
    expect(restored.computeStateHash()).toBe(full.computeStateHash());
  });

  it('executes the next attacker when a lower-ID victim dies in the same combat phase', () => {
    const sim = worksite();
    const firstVictim = sim.spawnEntityAtTile('villager', 1, 20, 20, true);
    const first = sim.spawnEntityAtTile('spearman', 0, 19, 20, true);
    first.x = firstVictim.x - 700;
    const next = sim.spawnEntityAtTile('spearman', 0, 29, 20, true);
    const nextVictim = sim.spawnEntityAtTile('villager', 1, 30, 20, true);
    next.x = nextVictim.x - 700;
    firstVictim.hp = nextVictim.hp = 1;
    sim.step([
      { type: 'attack_target', playerId: 0, entityIds: [first.id], targetEntityId: firstVictim.id },
      { type: 'attack_target', playerId: 0, entityIds: [next.id], targetEntityId: nextVictim.id },
    ]);
    expect([firstVictim.action, nextVictim.action]).toEqual(['dead', 'dead']);
    expect([first.killCount, next.killCount]).toEqual([1, 1]);
  });

  it('updates harvest, fog, resource views and farm influence on the tick their sources change', () => {
    const sim = worksite();
    const advance = (end: number) => { while (sim.tick < end) sim.step(orders.get(sim.tick)); };
    const pine = sim.entities.get(id('pine'))!, mill = sim.entities.get(id('mill'))!;
    const observed = (tree: number) => sim.getPlayerView(0).visibleResources.find(resource => resource.id === tree);
    const bonus = () => computeInfluenceBonuses(sim).get(id('farm'));
    const oakFog = () => sim.fog.getPlayerGrid(0)[6 * sim.map.width + 32];
    const initial = observed(pine.id)!;
    expect(initial.resourceRemaining).toBe(2);
    expect(observed(pine.id)).toBe(initial);
    expect(bonus()).toBe(15);
    expect(oakFog()).toBe(FogState.VISIBLE);

    advance(66);
    expect(pine.resourceFelled).toBe(true);
    expect(observed(pine.id)?.resourceRemaining).toBe(1);
    expect(initial.resourceRemaining).toBe(2);
    advance(121);
    expect(pine.action).toBe('dead');
    expect(sim.entities.get(pine.id)).toBe(pine);
    expect(sim.entities.roster.liveResourcesByType('wood')).not.toContain(pine);
    expect(observed(pine.id)).toBeUndefined();
    advance(123);
    expect(mill.action).toBe('dead');
    expect(sim.entities.roster.liveActors).not.toContain(mill);
    expect(sim.entities.roster.sightSources.some(e => e.id === id('scout'))).toBe(false);
    expect(oakFog()).toBe(FogState.EXPLORED);
    expect(observed(id('oak'))).toBeDefined();
    expect(bonus()).toBeUndefined();
    advance(162);
    expect(bonus()).toBe(15);
    // 200 starting wood + both harvested units deposited - 100 for the rebuilt mill.
    expect(sim.players.get(0)!.resources.wood).toBe(102);
  });

  it('indexes out-of-order inserts, replacements and deaths without changing Map lookups', () => {
    const sim = worksite(), store = new EntityStore(registry);
    const pine = sim.entities.get(id('pine'))!, cutter = sim.entities.get(id('cutter'))!;
    const first = { ...pine, id: 3 }, last = { ...cutter, id: 20 }, middle = { ...pine, id: 9 };
    for (const entity of [last, first, middle]) store.set(entity.id, entity);
    expect(store.roster.liveEntities.map(e => e.id)).toEqual([3, 9, 20]);
    const replacement = { ...cutter, id: 9 };
    store.set(replacement.id, replacement);
    expect(store.roster.liveResourcesByType('wood')).toEqual([first]);
    expect(store.roster.liveGatherers).toEqual([replacement, last]);
    replacement.action = 'dead';
    store.markDead(replacement);
    expect(store.get(9)).toBe(replacement);
    expect(store.roster.liveGatherers).toEqual([last]);
    expect(store.roster.liveEntities).toEqual([first, last]);
    store.delete(last.id);
    store.clear();
    expect(store.size).toBe(0);
    expect(store.roster.liveEntities).toHaveLength(0);
    expect(store.roster.liveStaticResources).toHaveLength(0);
  });

  it('reuses frozen observations and shares stock changes with each explored viewer', () => {
    const sim = worksite();
    sim.spawnEntityAtTile('scout_cavalry', 1, 9, 9, true);
    sim.fog.update(sim.entities.roster.sightSources, sim.players, registry);
    const views = () => [sim.getPlayerView(0), sim.getPlayerView(1)];
    const first = views(), second = views();
    const pine = sim.entities.get(id('pine'))!;
    const treeIn = (view: (typeof first)[number]) => view.visibleResources.find(e => e.id === pine.id);
    expect(second[0]!.visibleResources).toBe(first[0]!.visibleResources);
    expect(second[1]!.visibleResources).toBe(first[1]!.visibleResources);
    expect(Object.isFrozen(second[0]!.visibleResources)).toBe(true);
    expect(first.map(view => treeIn(view)?.resourceRemaining)).toEqual([2, 2]);

    pine.resourceRemaining = 1;
    const refreshed = views();
    expect(refreshed.map(view => treeIn(view)?.resourceRemaining)).toEqual([1, 1]);
    expect(refreshed.map(view => view.exploredRatio)).toEqual(first.map(view => view.exploredRatio));
    expect(first.map(view => treeIn(view)?.resourceRemaining)).toEqual([2, 2]);
    expect(Object.isFrozen(treeIn(refreshed[0]!))).toBe(true);

    pine.resourceRemaining = 0;
    expect(views().every(view => treeIn(view) === undefined)).toBe(true);
    pine.resourceRemaining = 3;
    expect(views().map(view => treeIn(view)?.resourceRemaining)).toEqual([3, 3]);
  });

  it('adds newly explored resources in ID order and updates topology within known fog', () => {
    const sim = worksite(), scout = sim.entities.get(id('scout'))!;
    const tree = sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 23, 29, true);
    const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 24, 29, true);
    const stone = sim.spawnEntityAtTile('stone_mine', GAIA_PLAYER_ID, 25, 29, true);
    const resources = () => sim.getPlayerView(0).visibleResources;
    const ids = () => resources().map(e => e.id);
    const initial = resources();
    expect(ids()).not.toContain(tree.id);

    scout.x = tileToMilliCenter(24);
    scout.y = tileToMilliCenter(31);
    sim.fog.update(sim.entities.roster.sightSources, sim.players, registry);
    expect(ids().filter(id => id >= tree.id)).toEqual([tree.id, relic.id, stone.id]);
    expect(resources().find(e => e.id === initial[0]!.id)).toBe(initial[0]);

    // A replacement and a depletion both update an already explored tile without more scouting.
    const count = sim.fog.getPlayerExploredCount(0);
    const replacement = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 26, 29, true);
    sim.entities.markDead(tree);
    expect(ids().filter(id => id >= tree.id)).toEqual([relic.id, stone.id, replacement.id]);
    expect(sim.fog.getPlayerExploredCount(0)).toBe(count);
  });

  it('indexes high IDs across a 256-tile map and clears only live results between frames', () => {
    const grid = new SpatialHashGrid();
    const far = tileToMilliCenter(255), near = tileToMilliCenter(0);
    grid.insertOrUpdate(64_000, far, far);
    grid.insertOrUpdate(4_096, far, far);
    grid.insertOrUpdate(2, near, near);
    expect(grid.queryRadius(far, far, 1000)).toEqual([4_096, 64_000]);
    grid.insertOrUpdate(4_096, near, near);
    grid.remove(2);
    expect(grid.queryRadius(near, near, 1000)).toEqual([4_096]);
    expect(grid.queryRadius(far, far, 1000)).toEqual([64_000]);
    grid.clear();
    grid.insertOrUpdate(64_000, far, near);
    expect(grid.queryRadius(far, far, 1000)).toEqual([]);
    expect(grid.queryRadius(near, near, 1000)).toEqual([]);
    expect(grid.queryRadius(far, near, 1000)).toEqual([64_000]);
  });
});

import { describe, expect, it } from 'vitest';
import {
  AGE_ORDER, FogState, GAIA_PLAYER_ID, MapDocumentSchema, PassabilityDomain, RenderSnapshotSchema,
  ReplayDocumentSchema, SimCommandSchema, type MapDocument, type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile } from '@empire/math';
import {
  createSandboxScenario, generateStarterMap, SANDBOX_SCENARIOS, SimEngine, type SandboxScenarioId,
} from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const seed = 1010;
const scenarioIds = ['civ_parade', 'slope_march', 'siege_battle', 'eco_stress', 'ai_watch', 'age_evolution', 'm10a_duel', 'naval_clash'] as const;

function fixture(): SimEngine {
  const size = 48;
  const map: MapDocument = {
    formatVersion: 1, seed, id: 'debug_trial', name: 'Debug trial', templateId: 'open_plains',
    width: size, height: size, elevation: Array(size * size).fill(1), terrain: Array(size * size).fill('grass'),
    placements: [], triggers: [],
    playerStarts: [{ playerIndex: 0, tileX: 6, tileY: 6 }, { playerIndex: 1, tileX: 42, tileY: 38 }],
  };
  map.terrain[20 * size + 20] = 'deep_water';
  map.terrain[24 * size + 24] = 'deep_water';
  const players = ['aegis_kingdom', 'steppe_khanate'].map((civId, i) => ({
    playerId: i, name: civId, civId, team: i, colorIndex: i, isAI: false,
  }));
  return new SimEngine(registry, { seed, map, players });
}

function alive(sim: SimEngine, defId: string, ownerId?: number) {
  return [...sim.entities.values()].filter(e => e.defId === defId && e.action !== 'dead' &&
    (ownerId === undefined || e.ownerId === ownerId));
}

function spawn(defId: string, ownerId: number, tileX: number, tileY: number, complete = true): SimCommand {
  return { type: 'debug_spawn_entity', playerId: 0, ownerId, defId, tileX, tileY, complete };
}

function replayCommands(live: SimEngine, replay: SimEngine, recordFromTick = live.tick): number[] {
  // Deserialize the actual command stream; all setup and AI orders must survive the public replay schema.
  const log = ReplayDocumentSchema.parse(JSON.parse(JSON.stringify(live.exportReplay())));
  const bundles = new Map(log.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  const hashes: number[] = [];
  while (replay.tick < live.tick) {
    replay.step(bundles.get(replay.tick));
    if (replay.tick >= recordFromTick) hashes.push(replay.computeStateHash());
  }
  expect(replay.exportReplay().checksums).toEqual(log.checksums);
  return hashes;
}

describe('debug commands', () => {
  it('grants only the requested stockpile, applies civilization age modifiers and replays all five debug commands', () => {
    const sim = fixture();
    const player = sim.players.get(0)!;
    const before = { ...player.resources };
    const enemy = { ...sim.players.get(1)!.resources };
    const bonus = { food: 12, wood: 34, gold: 56, stone: 78 };
    sim.step([spawn('knight', 0, 12, 14), spawn('relic', GAIA_PLAYER_ID, 13, 14)]);
    const knight = alive(sim, 'knight', 0)[0]!;
    const armor = sim.getDefForEntity(knight).health!.armorByClass.melee!;
    sim.step([
      { type: 'debug_grant_resources', playerId: 0, resources: bonus },
      { type: 'debug_set_age', playerId: 0, age: 'castle' },
      { type: 'debug_set_flags', playerId: 0, revealMode: 'visible' },
    ]);
    for (const k of ['food', 'wood', 'gold', 'stone'] as const) expect(player.resources[k]).toBe(before[k] + bonus[k]);
    expect(sim.players.get(1)!.resources).toEqual(enemy);
    expect(player.age).toBe('castle');
    expect(sim.getDefForEntity(knight).health!.armorByClass.melee).toBe(armor + 1);
    expect(sim.getRenderSnapshot(0).events).toContainEqual({ type: 'age_advanced', tick: 1, playerId: 0, newAge: 'castle' });
    expect(alive(sim, 'relic', GAIA_PLAYER_ID)).toHaveLength(1);
    sim.step([{ type: 'debug_kill_entities', playerId: 1, entityIds: [knight.id] }]);
    expect(alive(sim, 'knight')).toHaveLength(0);
    const replay = fixture();
    expect(replayCommands(sim, replay)).toEqual([sim.computeStateHash()]);
    expect(replay.getRenderSnapshot(0).debugFlags).toEqual(sim.getRenderSnapshot(0).debugFlags);
  });

  it('places units and entire building footprints on legal tiles, and releases occupancy and garrisons on deletion', () => {
    const sim = fixture();
    const p = sim.players.get(0)!;
    const cap = p.populationCap;
    sim.step([spawn('militia', 1, 24, 24), spawn('house', 0, 19, 19, false), spawn('pine_tree', GAIA_PLAYER_ID, 30, 20)]);
    const militia = alive(sim, 'militia', 1)[0]!;
    expect((milliToTile(militia.x) - 24) ** 2 + (milliToTile(militia.y) - 24) ** 2).toBe(1);
    const house = alive(sim, 'house', 0)[0]!;
    const x = house.tileX!, y = house.tileY!;
    const { tilesX, tilesY } = sim.getDefForEntity(house).footprint;
    expect((x - 19) ** 2 + (y - 19) ** 2).toBe(1);
    for (let dy = 0; dy < tilesY!; dy++) for (let dx = 0; dx < tilesX!; dx++) {
      expect(sim.map.terrain[(y + dy) * sim.map.width + x + dx]).not.toBe('deep_water');
      expect(sim.nav.isWalkable(x + dx, y + dy, PassabilityDomain.LAND)).toBe(false);
    }
    expect(house.isComplete).toBe(false);
    expect(p.populationCap).toBe(cap);
    const tree = alive(sim, 'pine_tree', GAIA_PLAYER_ID)[0]!;
    expect(sim.nav.isWalkable(30, 20, PassabilityDomain.LAND)).toBe(false);
    const towerX = 12, towerY = 9;
    sim.step([spawn('watch_tower', 0, towerX, towerY), spawn('villager', 0, towerX - 1, towerY)]);
    const tower = alive(sim, 'watch_tower', 0)[0]!;
    const villager = alive(sim, 'villager', 0).at(-1)!;
    sim.step([{ type: 'garrison', playerId: 0, buildingId: tower.id, entityIds: [villager.id] }]);
    expect(tower.garrisonedIds).toContain(villager.id);
    const pop = p.population;
    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [tree.id, villager.id, house.id, house.id] }]);
    expect(tower.garrisonedIds).not.toContain(villager.id);
    expect(p.population).toBe(pop - 1);
    expect(sim.nav.canPlaceBuilding(x, y, tilesX!, tilesY!)).toBe(true);
    expect(sim.nav.isWalkable(30, 20, PassabilityDomain.LAND)).toBe(true);
    const deaths = sim.getRenderSnapshot(0).events.filter(e => e.type === 'entity_died');
    expect(deaths.map(e => e.entityId).sort((a, b) => a - b)).toEqual([house.id, tree.id, villager.id].sort((a, b) => a - b));
  });

  it('removes a stored relic without continuing its income or recreating it on monastery destruction', () => {
    const sim = fixture();
    sim.step([spawn('monastery', 0, 12, 13), spawn('monk', 0, 11, 14), spawn('relic', GAIA_PLAYER_ID, 11, 13)]);
    const home = alive(sim, 'monastery', 0)[0]!;
    const monk = alive(sim, 'monk', 0)[0]!;
    const relic = alive(sim, 'relic', GAIA_PLAYER_ID)[0]!;
    sim.step([{ type: 'gather', playerId: 0, entityIds: [monk.id], resourceEntityId: relic.id }]);
    for (let i = 0; i < 60 && !home.relicCount; i++) sim.step();
    expect(home.relicCount).toBe(1);
    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [relic.id] }]);
    expect(home.relicCount ?? 0).toBe(0);
    const gold = sim.getPlayerView(0).resources.gold;
    for (let i = 0; i < 40; i++) sim.step();
    expect(sim.getPlayerView(0).resources.gold).toBe(gold);
    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [home.id] }]);
    expect(alive(sim, 'relic', GAIA_PLAYER_ID)).toHaveLength(0);
  });

  it('finishes buildings, units, technology and ages in one tick while enabled, and preserves normal queue timing after disable', () => {
    const sim = fixture();
    const player = sim.players.get(0)!;
    const tc = alive(sim, 'town_center', 0)[0]!;
    const villagers = alive(sim, 'villager', 0);
    sim.step([
      { type: 'debug_grant_resources', playerId: 0, resources: { food: 3000, wood: 3000, gold: 3000, stone: 3000 } },
      { type: 'train', playerId: 0, buildingId: tc.id, unitDefId: 'villager', count: 2 },
    ]);
    expect(tc.productionQueue).toHaveLength(2);
    const normalDuration = tc.productionQueue[0]!.totalTicks;
    sim.step([
      { type: 'debug_set_flags', playerId: 0, instantBuild: true },
      { type: 'build', playerId: 0, builderIds: [villagers[0]!.id], buildingDefId: 'house', tileX: 18, tileY: 12 },
    ]);
    const house = alive(sim, 'house', 0)[0]!;
    expect(house.isComplete).toBe(true);
    expect(house.hp).toBe(house.maxHp);
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'building_completed', entityId: house.id }));
    expect(alive(sim, 'villager', 0)).toHaveLength(villagers.length + 1);
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: false }]);
    expect(tc.productionQueue[0]).toMatchObject({ totalTicks: normalDuration, progressTicks: 1 });
    expect(alive(sim, 'villager', 0)).toHaveLength(villagers.length + 1);
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true }]);
    expect(alive(sim, 'villager', 0)).toHaveLength(villagers.length + 2);
    sim.step([{ type: 'research', playerId: 0, buildingId: tc.id, techId: 'loom' }]);
    expect(player.researchedTechIds.has('loom')).toBe(true);
    sim.step([{ type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge: 'feudal' }]);
    expect(player.age).toBe('feudal');
    expect(tc.productionQueue).toHaveLength(0);
    sim.step([
      { type: 'debug_set_flags', playerId: 0, instantBuild: false },
      { type: 'build', playerId: 0, builderIds: [villagers[0]!.id], buildingDefId: 'house', tileX: 19, tileY: 15 },
    ]);
    expect(alive(sim, 'house', 0).at(-1)!.isComplete).toBe(false);
  });

  it('separates spectator fog and optional path overlays from AI sight and live path storage', () => {
    const sim = fixture();
    const villager = alive(sim, 'villager', 0)[0]!;
    const hidden = alive(sim, 'villager', 1)[0]!;
    sim.step([{ type: 'move', playerId: 0, entityIds: [villager.id], target: { x: 15500, y: 14500 } }]);
    const normal = sim.getRenderSnapshot(0);
    expect(normal.debugFlags).toEqual({ instantBuild: false, revealMode: 'normal' });
    expect(normal.entities.some(e => e.id === hidden.id)).toBe(false);
    expect(normal.entities.every(e => e.waypoints === undefined)).toBe(true);
    const { debugFlags: _flags, ...legacy } = normal;
    expect(RenderSnapshotSchema.safeParse(legacy).success).toBe(true);
    expect(SimCommandSchema.safeParse({ type: 'debug_set_flags', playerId: 0, revealMode: 'invalid' }).success).toBe(false);
    const overlay = sim.getRenderSnapshot(0, true).entities.find(e => e.id === villager.id)!.waypoints!;
    expect(overlay.length).toBeGreaterThan(0);
    overlay[0]!.x = -13;
    expect(villager.waypoints[0]!.x).toBeGreaterThanOrEqual(0);

    const hiddenCell = milliToTile(hidden.y) * sim.map.width + milliToTile(hidden.x);
    for (const mode of ['explored', 'visible', 'normal'] as const) {
      sim.step([{ type: 'debug_set_flags', playerId: 0, revealMode: mode }]);
      const snap = sim.getRenderSnapshot(0);
      expect(RenderSnapshotSchema.safeParse(snap).success).toBe(true);
      expect(snap.debugFlags).toEqual({ instantBuild: false, revealMode: mode });
      expect(snap.entities.some(e => e.id === hidden.id)).toBe(mode === 'visible');
      expect(snap.entities.find(e => e.id === villager.id)?.waypoints !== undefined).toBe(mode !== 'normal');
      expect(snap.fogGrid[hiddenCell]).toBe({ normal: FogState.UNEXPLORED, explored: FogState.EXPLORED, visible: FogState.VISIBLE }[mode]);
      if (mode === 'visible') expect(snap.fogGrid.every(v => v === FogState.VISIBLE)).toBe(true);
      if (mode === 'explored') expect(snap.fogGrid.every(v => v >= FogState.EXPLORED)).toBe(true);
      expect(sim.getPlayerView(0).visibleEnemies.some(e => e.id === hidden.id)).toBe(false);
      expect(sim.getPlayerView(0).exploredRatio).toBeLessThan(1);
    }
  });
});

function checkScenario(id: SandboxScenarioId, sim: SimEngine): void {
  const size = id === 'slope_march' || id === 'eco_stress' ? 48 : 64;
  expect([sim.map.width, sim.map.height]).toEqual([size, size]);
  const requireEntities = (defIds: string[], owner?: number) => {
    for (const defId of defIds) expect(alive(sim, defId, owner).length, defId).toBeGreaterThan(0);
  };
  switch (id) {
    case 'civ_parade':
      expect(new Set(sim.map.elevation).size).toBe(1);
      expect(new Set([...sim.players.values()].map(p => p.civId))).toEqual(new Set(registry.civilizations.keys()));
      for (const p of sim.players.values()) requireEntities(['town_center', 'house', 'castle', registry.getCivilization(p.civId).uniqueUnitId], p.playerId);
      requireEntities(['university', 'wonder', 'blacksmith', 'monastery', 'siege_workshop', 'battering_ram', 'mangonel', 'monk', 'relic']);
      break;
    case 'slope_march':
      expect([...new Set(sim.map.elevation)].sort()).toEqual([0, 1, 2, 3, 4]);
      expect(sim.map.terrain).toContain('shallow_water');
      requireEntities(['villager', 'knight', 'archer', 'battering_ram', 'mangonel']);
      expect([...sim.entities.values()].some(e => sim.getDefForEntity(e).tags.includes('infantry'))).toBe(true);
      expect([...sim.entities.values()].some(e => e.waypoints.length > 0)).toBe(true);
      break;
    case 'siege_battle':
      expect([...sim.players.values()].map(p => p.age).sort()).toEqual(['castle', 'imperial']);
      requireEntities(['knight', 'archer', 'spearman', 'monastery'], 0);
      requireEntities(['castle', 'stone_wall'], 1);
      expect(alive(sim, 'watch_tower', 1)).toHaveLength(2);
      expect(alive(sim, 'battering_ram', 0)).toHaveLength(3);
      expect(alive(sim, 'mangonel', 0)).toHaveLength(3);
      expect(alive(sim, 'monk', 0)).toHaveLength(2);
      expect(alive(sim, 'relic', GAIA_PLAYER_ID)).toHaveLength(2);
      break;
    case 'eco_stress':
      expect(alive(sim, 'villager', 0)).toHaveLength(8);
      requireEntities(['pine_tree', 'oak_tree', 'berry_bush', 'gold_mine', 'stone_mine', 'deer', 'sheep'], GAIA_PLAYER_ID);
      requireEntities(['town_center'], 0);
      break;
    case 'ai_watch': {
      expect([...sim.players.values()].map(p => [p.isAI, p.aiDifficulty])).toEqual([[true, 'grandmaster'], [true, 'hard']]);
      const fair = generateStarterMap({ templateId: 'open_plains', width: size, height: size, seed, playerCount: 2 });
      expect(sim.map).toMatchObject({
        terrain: fair.terrain, elevation: fair.elevation, placements: fair.placements, playerStarts: fair.playerStarts,
      });
      break;
    }
    case 'age_evolution': {
      const snap = sim.getRenderSnapshot(0);
      const tcs = snap.entities.filter(e => e.defId === 'town_center' && e.ownerId % 2 === 0);
      expect(tcs.sort((a, b) => a.x - b.x).map(tc => tc.age)).toEqual(AGE_ORDER);
      expect(snap.entities.some(e => e.defId === 'town_center' && e.archStyle === 'east_asia')).toBe(true);
      expect(snap.entities.find(e => e.defId === 'wonder')?.age).toBe('imperial');
      expect(new Set(sim.map.elevation).size).toBe(1);
      requireEntities(['militia', 'spearman', 'archer', 'knight', 'rich_gold_mine', 'rich_stone_mine', 'trade_waystation']);
      requireEntities([...registry.civilizations.values()].map(c => c.uniqueUnitId));
      for (const age of registry.ages.values()) {
        for (const branch of age.branches) if (branch.landmarkBuildingId) requireEntities([branch.landmarkBuildingId]);
      }
      const imperial = sim.players.get(tcs[3]!.ownerId)!;
      for (const tech of ['champion', 'halberdier', 'arbalester', 'cavalier']) expect(imperial.researchedTechIds.has(tech)).toBe(true);
      expect(Math.min(...Object.values(imperial.resources))).toBeGreaterThan(3000);
      break;
    }
    case 'm10a_duel': {
      const players = [...sim.players.values()];
      expect(players.map(p => [p.isAI, p.aiDifficulty])).toEqual([[true, 'grandmaster'], [true, 'grandmaster']]);
      expect(players[0]!.civId).not.toBe(players[1]!.civId);
      expect(players[0]!.team).not.toBe(players[1]!.team);
      for (const p of players) requireEntities(['town_center', 'villager', 'scout_cavalry'], p.playerId);
      const mid = size / 2;
      for (const defId of ['rich_gold_mine', 'rich_stone_mine', 'trade_waystation']) {
        const [node] = alive(sim, defId, GAIA_PLAYER_ID);
        expect(Math.abs(milliToTile(node!.x) - mid)).toBeLessThanOrEqual(1);
      }
      break;
    }
    case 'naval_clash': {
      requireEntities(['dock', 'war_galley', 'fire_ship', 'transport_ship'], 0);
      requireEntities(['dock', 'war_galley', 'castle'], 1);
      requireEntities(['wild_boar', 'gray_wolf'], GAIA_PLAYER_ID);
      break;
    }
  }
  if (id !== 'eco_stress') expect(sim.getRenderSnapshot(0).fogGrid.every(v => v === FogState.VISIBLE)).toBe(true);
}

describe('one-click sandbox scenarios', () => {
  it('lists each public scenario ID exactly once', () => {
    expect(SANDBOX_SCENARIOS.map(s => s.id).sort()).toEqual([...scenarioIds, 'epic_late_war', 'golden_town', 'material_calib'].sort());
  });

  it.each(scenarioIds)('%s starts its advertised scenario and replays every tick from setup', id => {
    const scenario = createSandboxScenario(id, registry, seed);
    const second = createSandboxScenario(id, registry, seed);
    expect(MapDocumentSchema.safeParse(scenario.map).success).toBe(true);
    expect(second.map).toEqual(scenario.map);
    const live = new SimEngine(registry, { seed, map: scenario.map, players: scenario.players });
    const repeat = new SimEngine(registry, { seed, map: second.map, players: second.players });
    scenario.setup(live);
    second.setup(repeat);
    expect(live.getRenderSnapshot(0).debugFlags).toEqual(scenario.initialDebugFlags);
    checkScenario(id, live);
    const startTick = live.tick;
    const hashes = [live.computeStateHash()];
    const movers = [...live.entities.values()].filter(e => e.waypoints.length).map(e => ({ id: e.id, x: e.x, y: e.y }));
    let sawCombat = live.projectiles.length > 0;
    for (let i = 0; i < 60; i++) {
      live.step();
      repeat.step();
      const hash = live.computeStateHash();
      expect(repeat.computeStateHash()).toBe(hash);
      hashes.push(hash);
      sawCombat ||= live.projectiles.length > 0;
    }
    if (id === 'slope_march') expect(movers.some(p => live.entities.get(p.id)!.x !== p.x || live.entities.get(p.id)!.y !== p.y)).toBe(true);
    if (id === 'siege_battle') expect(sawCombat).toBe(true);
    if (id === 'eco_stress') expect(alive(live, 'villager', 0).some(e => e.carryAmount > 0 || e.action === 'gathering')).toBe(true);
    if (id === 'ai_watch' || id === 'm10a_duel') {
      const issued = live.exportReplay().commandLog.flatMap(bundle => bundle.commands).filter(cmd => !cmd.type.startsWith('debug_'));
      expect(new Set(issued.map(cmd => cmd.playerId))).toEqual(new Set([0, 1]));
    }
    const replay = new SimEngine(registry, { seed, map: second.map, players: second.players });
    replay.aiControllers.clear();
    expect(replayCommands(live, replay, startTick)).toEqual(hashes);
  });
});

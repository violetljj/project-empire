import { setImmediate } from 'node:timers/promises';
import { expect, it, vi } from 'vitest';
import { GAIA_PLAYER_ID, SIM_TPS, type AIDifficulty, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';
import { Telemetry } from '../../../tools/sim-arena/src/telemetry.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civs = [...registry.civilizations.keys()];

function seat(playerId: number, aiDifficulty?: AIDifficulty) {
  return { playerId, team: playerId, colorIndex: playerId, name: String(playerId),
    civId: civs[playerId]!, isAI: !!aiDifficulty, aiDifficulty };
}

function at(defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement {
  return { defId, ownerId, tileX, tileY, facingMilliDeg: 0 };
}

function scenario(placements: MapEntityPlacement[], width = 48, count = 2, teams?: number[]) {
  const players = Array.from({ length: count }, (_, i) => ({ ...seat(i), team: teams?.[i] ?? i }));
  return new SimEngine(registry, { seed: 97, players,
    map: { formatVersion: 1, id: 'macro', name: 'Macro', seed: 97, templateId: 'open_plains',
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
      playerStarts: [], triggers: [], placements } });
}

it('turns a gold stockpile into actual timber and food at a built market', () => {
  const sim = scenario([at('town_center', 0, 8, 8), at('market', 0, 15, 8), at('town_center', 1, 37, 37),
    at('house', 0, 7, 15), ...Array.from({ length: 6 }, (_, i) => at('villager', 0, 7 + i, 13))]);
  const p = sim.players.get(0)!;
  p.age = 'feudal';
  p.resources = { food: 5, wood: 29, gold: 2800, stone: 0 };
  sim.setAIController(0, new HierarchicalAIController('standard', registry));
  const observer = new Telemetry(sim, 300);
  for (let t = 0; t < 300; t++) { sim.step(); observer.observe(sim); }
  const result = observer.finish(sim).players[0]!;
  const commands = sim.exportReplay().commandLog.flatMap(frame => frame.commands);
  const bought = commands.flatMap(c => c.type === 'market_trade' && c.action === 'buy' ? [c.resource] : []);
  expect(bought).toEqual(expect.arrayContaining(['food', 'wood']));
  // No harvest nodes exist on this map. Credit counters include purchases spent in the same tick.
  expect(result.income.food).toBeGreaterThanOrEqual(100);
  expect(result.income.wood).toBeGreaterThanOrEqual(100);
  expect(p.resources.gold).toBeLessThan(2500);
});

it('puts idle workers on grouped harvest orders under one passing scout', () => {
  const sim = scenario([at('town_center', 0, 8, 8), at('town_center', 1, 37, 37), at('house', 0, 5, 15),
    ...Array.from({ length: 10 }, (_, i) => at('villager', 0, 7 + i % 5, 12 + Math.floor(i / 5))),
    at('oak_tree', GAIA_PLAYER_ID, 6, 13), at('berry_bush', GAIA_PLAYER_ID, 10, 15),
    at('scout_cavalry', 1, 16, 9)]);
  const p = sim.players.get(0)!;
  p.age = 'feudal';
  p.resources = { food: 160, wood: 0, gold: 0, stone: 0 };
  // Start after tick zero using the normal controller entry point, outside the opening split.
  for (let t = 0; t < 80; t++) sim.step();
  expect(sim.getPlayerView(0).visibleEnemies.some(e => e.defId === 'scout_cavalry')).toBe(true);
  sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
  const observer = new Telemetry(sim, 1000);
  for (let t = 0; t < 1000; t++) { sim.step(); observer.observe(sim); }
  const result = observer.finish(sim).players[0]!;
  const commands = sim.exportReplay().commandLog.flatMap(frame => frame.commands);
  expect(commands.some(c => c.type === 'gather' && c.entityIds.length >= 2)).toBe(true);
  expect(commands.some(c => c.type === 'train' && registry.entities.get(c.unitDefId)?.gatherer)).toBe(true);
  expect(result.delivered.food).toBeGreaterThan(0);
  expect(result.delivered.wood).toBeGreaterThan(0);
  expect(result.idleWorkerPct).toBeLessThan(50);
});

it('prioritizes a vulnerable neighbor, then a scouted wonder, then a home incursion across eight seats', () => {
  const sim = scenario([at('town_center', 0, 8, 8), at('town_center', 1, 27, 8),
    at('town_center', 2, 63, 9), at('town_center', 3, 80, 60), at('wonder', 3, 77, 66),
    at('town_center', 4, 16, 78), at('town_center', 5, 42, 80), at('town_center', 6, 66, 83),
    at('town_center', 7, 80, 35), at('scout_cavalry', 0, 24, 10), at('scout_cavalry', 0, 60, 11),
    at('villager', 1, 26, 13), at('knight', 2, 64, 14), at('spearman', 2, 63, 14)], 96, 8);
  const memory = new ScoutMemory();
  const observe = () => {
    const view = sim.getPlayerView(0);
    memory.observe(view, sim.players.get(0)!.resolvedDefs, registry.entities);
    return view;
  };
  expect(new Set(observe().visibleEnemies.map(e => e.ownerId))).toEqual(new Set([1, 2]));
  expect(memory.focusEnemyId).toBe(1);
  sim.step();
  const announced = observe();
  expect(announced.victoryCountdown).toMatchObject({ kind: 'wonder', ownerPlayerId: 3 });
  expect(announced.visibleEnemies.some(e => e.ownerId === 3)).toBe(false);
  expect(memory.focusEnemyId).toBe(3);
  expect(memory.campaignObjective).toBeUndefined();
  sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
  while (sim.tick <= 2 * DIFFICULTIES.grandmaster.cadence) sim.step();
  const hiddenIds = new Set([...sim.entities.values()].filter(e => e.ownerId === 3).map(e => e.id));
  const orders = sim.exportReplay().commandLog.flatMap(f => f.commands);
  expect(orders.length).toBeGreaterThan(0);
  expect(orders.some(c => c.type === 'attack_target' && hiddenIds.has(c.targetEntityId))).toBe(false);
  sim.spawnEntityAtTile('scout_cavalry', 0, 73, 65, true);
  sim.step();
  sim.step();
  const wonder = observe().visibleEnemies.find(e => e.defId === 'wonder')!;
  expect(wonder).toBeDefined();
  expect(memory.focusEnemyId).toBe(3);
  expect(memory.campaignObjective?.id).toBe(wonder.id);
  sim.spawnEntityAtTile('knight', 4, 12, 10, true);
  sim.spawnEntityAtTile('knight', 4, 13, 10, true);
  sim.step();
  sim.step();
  observe();
  expect(memory.focusEnemyId).toBe(4);
});

it('uses a public sacred-site clock to contest the nearest owned site and respects team clocks', () => {
  for (const [holder, holderTeam] of [[3, 3], [3, 0], [0, 0]] as const) {
    const sim = scenario([at('town_center', 0, 8, 8), at('town_center', 1, 28, 8),
      at('town_center', 2, 65, 9), at('town_center', 3, 72, 76),
      at('scout_cavalry', 0, 24, 10), at('scout_cavalry', 0, 60, 10),
      at('sacred_site', GAIA_PLAYER_ID, 36, 54), at('sacred_site', GAIA_PLAYER_ID, 81, 65)],
    96, 4, [0, 1, 2, holder === 3 ? holderTeam : 3]);
    const sites = [...sim.entities.values()].filter(e => e.defId === 'sacred_site');
    expect(sim.getPlayerView(0).visibleObjectives).toHaveLength(0);
    for (const site of sites) site.sacredOwnerId = holder;
    sim.step();
    const state = sim.getPlayerView(0), memory = new ScoutMemory();
    expect(state.playerTeam).toBe(0);
    expect(state.victoryCountdown).toMatchObject({ kind: 'sacred_sites', ownerPlayerId: holder, ownerTeam: holderTeam });
    expect(state.visibleObjectives?.map(e => e.sacredOwnerId)).toEqual([holder, holder]);
    memory.observe(state, sim.players.get(0)!.resolvedDefs, registry.entities);
    if (holderTeam === state.playerTeam) {
      expect(memory.focusEnemyId).toBe(1);
    } else {
      expect(state.visibleEnemies.some(e => e.ownerId === holder)).toBe(false);
      expect(memory.focusEnemyId).toBe(holder);
      expect(memory.campaignObjective?.id).toBe(sites[0]!.id);
    }
  }
});

it('prioritizes a public relic leader using only previously scouted buildings', () => {
  const sim = scenario([at('town_center', 0, 8, 8), at('town_center', 1, 28, 8),
    at('town_center', 2, 65, 9), at('monastery', 2, 75, 70), at('relic', GAIA_PLAYER_ID, 75, 75),
    at('scout_cavalry', 0, 24, 10), at('scout_cavalry', 0, 61, 10)], 96, 3);
  const relic = [...sim.entities.values()].find(e => e.defId === 'relic')!;
  const monastery = [...sim.entities.values()].find(e => e.defId === 'monastery')!;
  relic.garrisonedInId = monastery.id;
  monastery.garrisonedIds.push(relic.id);
  monastery.relicCount = 1;
  sim.step();
  const memory = new ScoutMemory();
  const observe = () => {
    const state = sim.getPlayerView(0);
    memory.observe(state, sim.players.get(0)!.resolvedDefs, registry.entities);
    return state;
  };
  const first = observe();
  expect(first.victoryCountdown).toMatchObject({ kind: 'relics', ownerPlayerId: 2 });
  expect(first.visibleEnemies.some(e => e.id === monastery.id)).toBe(false);
  expect(memory.focusEnemyId).toBe(2);
  expect(memory.campaignObjective?.id).toBe(first.visibleEnemies.find(e => e.ownerId === 2)!.id);
  sim.spawnEntityAtTile('scout_cavalry', 0, 72, 70, true);
  sim.step();
  sim.step();
  observe();
  expect(memory.campaignObjective?.id).toBe(monastery.id);
});

it('shelters only the exposed worker and reassigns them on the first visible decision after release', () => {
  const sim = scenario([at('town_center', 0, 8, 8), at('town_center', 1, 37, 37),
    at('villager', 0, 7, 10), at('knight', 1, 6, 10), at('berry_bush', GAIA_PLAYER_ID, 9, 14),
    at('oak_tree', GAIA_PLAYER_ID, 13, 13),
    ...Array.from({ length: 6 }, (_, i) => at('villager', 0, 13 + i % 3, 10 + Math.floor(i / 3)))]);
  const p = sim.players.get(0)!;
  p.age = 'feudal';
  p.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  const worker = [...sim.entities.values()].find(e => e.defId === 'villager')!;
  worker.hp = Math.ceil(worker.maxHp / 2);
  const knight = sim.getPlayerView(0).visibleEnemies.find(e => e.defId === 'knight')!;
  const visibility = new Map<number, boolean>(), view = sim.getPlayerView.bind(sim);
  vi.spyOn(sim, 'getPlayerView').mockImplementation(id => {
    const state = view(id);
    visibility.set(state.tick, state.ownEntities.some(e => e.id === worker.id));
    return state;
  });
  sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
  sim.step();
  expect(worker.garrisonedInId).toBeDefined();
  const shelter = worker.garrisonedInId!;
  expect(sim.entities.get(shelter)!.garrisonedIds).toEqual([worker.id]);
  const withdrawal = sim.tick;
  sim.step([{ type: 'delete_entity', playerId: 1, entityIds: [knight.id] }]);
  while (sim.tick - withdrawal <= 35 + DIFFICULTIES.grandmaster.cadence && worker.garrisonedInId !== undefined) sim.step();
  expect(worker.garrisonedInId).toBeUndefined();
  const release = sim.exportReplay().commandLog.find(frame =>
    frame.commands.some(c => c.type === 'ungarrison' && c.buildingId === shelter))!;
  expect(visibility.get(release.tick)).toBe(false);
  expect(release.commands.some(c => c.type === 'gather' && c.entityIds.includes(worker.id))).toBe(false);
  sim.step();
  const firstVisible = release.tick + 1;
  expect(visibility.get(firstVisible)).toBe(true);
  const assignment = sim.exportReplay().commandLog.find(frame => frame.tick === firstVisible);
  expect(assignment?.commands.some(c => c.type === 'gather' && c.entityIds.includes(worker.id))).toBe(true);
  expect(worker.gatherTargetId).toBeDefined();
});

it('spreads eight live controllers across the decision cycle and replays their orders exactly', () => {
  const placements = Array.from({ length: 8 }, (_, playerId) => {
    const x = 4 + (playerId % 4) * 14, y = 6 + Math.floor(playerId / 4) * 30;
    return [at('town_center', playerId, x, y), at('villager', playerId, x + 4, y + 3),
      at('berry_bush', GAIA_PLAYER_ID, x + 5, y + 3)];
  }).flat();
  const live = scenario(placements, 64, 8), replay = scenario(placements, 64, 8);
  const cadence = DIFFICULTIES.grandmaster.cadence;
  const decisions = new Map<number, number>();
  const view = live.getPlayerView.bind(live);
  vi.spyOn(live, 'getPlayerView').mockImplementation(id => {
    if (live.tick >= cadence && live.tick < 2 * cadence) {
      decisions.set(live.tick, (decisions.get(live.tick) ?? 0) + 1);
    }
    return view(id);
  });
  for (let id = 0; id < 8; id++) live.setAIController(id, new HierarchicalAIController('grandmaster', registry));
  while (live.tick < 3 * cadence) live.step();
  expect([...decisions.values()].reduce((a, b) => a + b, 0)).toBe(8);
  expect(decisions.size).toBeGreaterThanOrEqual(Math.min(8, cadence));
  const log = live.exportReplay().commandLog;
  expect(new Set(log.flatMap(frame => frame.commands.map(c => c.playerId))).size).toBe(8);
  let cursor = 0;
  while (replay.tick < live.tick) {
    const frame = log[cursor];
    if (frame?.tick === replay.tick) { replay.step(frame.commands); cursor++; }
    else replay.step();
  }
  expect(replay.exportReplay().commandLog).toEqual(log);
  expect(replay.computeStateHash()).toBe(live.computeStateHash());
});

it('orders a formed assault and an escorted trebuchet against a scouted town center and wins by conquest', () => {
  const sim = scenario([at('town_center', 0, 5, 17), at('villager', 0, 5, 22),
    at('town_center', 1, 28, 17), at('trebuchet', 0, 17, 18),
    ...Array.from({ length: 25 }, (_, i) => at('militia', 0, 16 + i % 5, 16 + Math.floor(i / 5)))]);
  const p = sim.players.get(0)!;
  p.age = 'imperial';
  p.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  const initial = sim.getPlayerView(0);
  const gun = initial.ownEntities.find(e => e.defId === 'trebuchet')!;
  const fort = initial.visibleEnemies.find(e => e.defId === 'town_center')!;
  expect(fort).toBeDefined();
  sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
  while (sim.tick < 2400 && !sim.players.get(1)!.defeated) sim.step();
  const orders = sim.exportReplay().commandLog.flatMap(frame => frame.commands);
  expect(orders.some(c => c.type === 'attack_target' && c.targetEntityId === fort.id &&
    c.entityIds.includes(gun.id))).toBe(true);
  expect(orders.some(c => (c.type === 'attack_target' && c.targetEntityId === fort.id ||
    c.type === 'attack_move' && Math.abs(c.target.x - fort.x) < 2500 && Math.abs(c.target.y - fort.y) < 2500) &&
    c.entityIds.length >= 15)).toBe(true);
  expect(sim.getRenderSnapshot(0).events.find(e => e.type === 'game_over')).toMatchObject({ reason: 'conquest', winnerTeam: 0 });
});

it('reaches Castle in the fifteen-minute arena with a growing workforce, delivered wood and a field army', async () => {
  const seed = 1000;
  const map = generateStarterMap({ seed, templateId: 'open_plains', width: 64, height: 64, playerCount: 2 });
  const sim = new SimEngine(registry, { seed, map, players: [seat(0, 'grandmaster'), seat(1, 'grandmaster')] });
  const sides = [...sim.players.values()];
  const observer = new Telemetry(sim, 600);
  const stalled = [0, 0], longestStall = [0, 0];
  while (sim.tick < 15 * 60 * SIM_TPS && sides.every(p => !p.defeated)) {
    sim.step();
    observer.observe(sim);
    if (sim.tick % 600 === 0) await setImmediate();
    for (const { playerId, resources } of sides) {
      stalled[playerId] = resources.gold >= 2000 && resources.food < 50 && resources.wood < 50
        ? stalled[playerId]! + 1 : 0;
      longestStall[playerId] = Math.max(longestStall[playerId]!, stalled[playerId]!);
    }
  }
  const { players } = observer.finish(sim);
  const actual = players.map(p => ({ civ: p.civId, age: p.age, workers: p.workers,
    deliveredWood: p.delivered.wood, armyPeak: p.armyPeak, longestStall: longestStall[p.playerId] }));
  expect(Math.max(...longestStall), JSON.stringify(actual)).toBeLessThan(30 * SIM_TPS);
  if (sides.some(p => p.defeated)) {
    const victory = sim.getRenderSnapshot(0).events.find(e => e.type === 'game_over');
    expect(victory?.reason).toBe('conquest');
    expect(sides.filter(p => !p.defeated)).toHaveLength(1);
    return;
  }
  expect(players.every(p => p.ageArrivalTicks.castle !== null), JSON.stringify(actual)).toBe(true);
  expect(players.some(p => p.workers >= 30 && p.delivered.wood >= 2000 && p.armyPeak >= 15),
    JSON.stringify(actual)).toBe(true);
}, 120_000);

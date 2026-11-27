import { expect, it } from 'vitest';
import type { MapEntityPlacement, PlayerView, SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { StarterAIController } from '../src/ai/starter-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const at = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const brain = () => new StarterAIController('grandmaster', registry);

function field() {
  const width = 40, height = 32, seed = 138;
  const sim = new SimEngine(registry, {
    seed,
    players: [0, 1].map(playerId => ({
      playerId, team: playerId, colorIndex: playerId, civId: 'aegis_kingdom', name: String(playerId), isAI: false,
    })),
    map: { formatVersion: 1, id: 'wall_defense', name: 'Wall defense', templateId: 'open_plains',
      seed, width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(0),
      playerStarts: [], triggers: [], placements: [at('town_center', 0, 3, 9), at('town_center', 1, 32, 24),
        at('stone_wall', 0, 13, 12), at('archer', 0, 12, 12), at('skirmisher', 0, 13, 11),
        at('cavalry_archer', 0, 13, 13), at('battering_ram', 1, 17, 12)] },
  });
  const units = sim.entities.roster.units;
  const archers = units.filter(e => e.defId === 'archer' || e.defId === 'skirmisher');
  const wall = sim.entities.roster.buildings.find(e => e.defId === 'stone_wall')!;
  const ram = units.find(e => e.defId === 'battering_ram')!;
  return { sim, archers, wall, ram };
}

function until(sim: SimEngine, condition: () => boolean, budget: number) {
  const deadline = sim.tick + budget;
  while (!condition() && sim.tick < deadline) sim.step();
  expect(condition(), `condition at tick ${sim.tick}`).toBe(true);
}

it('mans the rampart with foot archers and evacuates the survivors before a ram breaches it', () => {
  const { sim, archers, wall, ram } = field();
  expect(sim.getPlayerView(0).visibleEnemies.map(e => e.id)).toContain(ram.id);
  sim.setAIController(0, brain());
  sim.step([{ type: 'set_stance', playerId: 1, entityIds: [ram.id], stance: 'no_attack' }]);
  until(sim, () => archers.every(e => e.mountedOnWallId === wall.id), 180);
  const archerIds = archers.map(e => e.id);
  expect(wall.garrisonedIds).toEqual(archerIds);
  const attack: SimCommand = { type: 'attack_target', playerId: 1, entityIds: [ram.id], targetEntityId: wall.id };
  sim.step([attack]);
  until(sim, () => wall.hp > 0 && wall.hp * 4 <= wall.maxHp, 480);
  until(sim, () => !wall.garrisonedIds.length, 80);
  expect(wall.hp).toBeGreaterThan(0);
  expect(archers.every(e => e.mountedOnWallId === undefined && e.hp > 0)).toBe(true);

  const trace = sim.exportReplay();
  const orders = trace.commandLog.flatMap(b => b.commands);
  expect(orders.flatMap(cmd => cmd.type === 'garrison' && cmd.buildingId === wall.id ? cmd.entityIds : [])
    .sort((a, b) => a - b)).toEqual(archerIds);
  expect(orders.filter(cmd => cmd.type === 'ungarrison' && cmd.buildingId === wall.id)).toHaveLength(1);
  const replay = field().sim;
  const commands = new Map(trace.commandLog.map(b => [b.tick, b.commands]));
  while (replay.tick < sim.tick) replay.step(commands.get(replay.tick));
  expect(replay.exportReplay().checksums).toEqual(trace.checksums);
  expect(replay.computeStateHash()).toBe(sim.computeStateHash());
});

it('recalls a pre-existing wall garrison for an assault after the enemy leaves the sector', () => {
  const { sim, wall, archers, ram } = field();
  sim.step([
    { type: 'set_stance', playerId: 1, entityIds: [ram.id], stance: 'no_attack' },
    { type: 'garrison', playerId: 0, entityIds: archers.map(a => a.id), buildingId: wall.id },
  ]);
  until(sim, () => archers.every(a => a.mountedOnWallId === wall.id), 40);
  sim.step([
    { type: 'debug_kill_entities', playerId: 1, entityIds: [ram.id] },
    { type: 'debug_set_age', playerId: 0, age: 'castle' },
    { type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'scout_cavalry', tileX: 28, tileY: 23 },
  ]);
  // A sighted enemy capital gives the Castle-age AI a siege objective across the map.
  until(sim, () => sim.getPlayerView(0).visibleEnemies.some(e => e.defId === 'town_center'), 5);
  expect(sim.getPlayerView(0).visibleEnemies.every(e => (e.x - wall.x) ** 2 + (e.y - wall.y) ** 2 > 16_000 ** 2))
    .toBe(true);
  sim.setAIController(0, brain());
  until(sim, () => archers.every(a => a.mountedOnWallId === undefined), 180);
  expect(wall.hp).toBe(wall.maxHp);
  expect(sim.exportReplay().commandLog.flatMap(b => b.commands)).toContainEqual({
    type: 'ungarrison', playerId: 0, buildingId: wall.id,
  });
});

it('ignores unseen threats, incomplete walls and archers or walls at the reinforcement cutoff', () => {
  const { sim, wall, archers } = field();
  const view = sim.getPlayerView(0);
  const boards = (input: PlayerView) => brain().decide(input).some(c => c.type === 'garrison' && c.buildingId === wall.id);
  expect(boards(view)).toBe(true);
  expect(boards({ ...view, visibleEnemies: [] })).toBe(false);
  for (const change of [{ hp: wall.maxHp * 35 / 100 }, { constructionProgress: 0.99 }]) {
    expect(boards({ ...view, ownEntities: view.ownEntities.map(e => e.id === wall.id ? { ...e, ...change } : e) }))
      .toBe(false);
  }
  const foot = archers.map(e => e.id);
  expect(boards({ ...view, ownEntities: view.ownEntities.map(e => foot.includes(e.id)
    ? { ...e, hp: Math.floor(e.maxHp * 35 / 100) } : e) })).toBe(false);
});

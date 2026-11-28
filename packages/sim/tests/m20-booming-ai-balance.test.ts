import { expect, it } from 'vitest';
import type { MapEntityPlacement, PlayerView, VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { AssaultWaves } from '../src/ai/assault-waves.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const place = (defId: string, tileX: number, tileY: number, ownerId = 0): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });

function castleTown() {
  const width = 64;
  return new SimEngine(registry, {
    seed: 190, startingAge: 'castle', startingResourcesMode: 'deathmatch', maxPopulationCap: 200, victoryMode: 'conquest',
    players: [0, 1].map(id => ({ playerId: id, name: String(id), civId: 'aegis_kingdom', team: id, colorIndex: id, isAI: false })),
    map: { formatVersion: 1, id: 'boom', name: 'Castle settlement', templateId: 'open_plains', seed: 190,
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
      playerStarts: [], triggers: [], placements: [
        place('town_center', 14, 15), place('town_center', 27, 17), place('town_center', 54, 54, 1),
        place('castle', 16, 6), place('siege_workshop', 23, 6), place('barracks', 8, 17), place('archery_range', 9, 24),
        ...Array.from({ length: 12 }, (_, i) => place('house', 5 + 3 * i, 30)),
        ...Array.from({ length: 30 }, (_, i) => place('villager', 10 + i % 10, 21 + Math.floor(i / 10))),
        ...Array.from({ length: 12 }, (_, i) => place('oak_tree', 31 + i % 4, 21 + Math.floor(i / 4), -1)),
        place('gold_mine', 17, 25, -1), place('stone_mine', 20, 25, -1), place('berry_bush', 24, 21, -1),
      ] },
  });
}

it('turns a funded Castle economy into extra completed TCs, simultaneous military queues and a siege army; paid orders replay identically', () => {
  const sim = castleTown();
  sim.setAIController(0, new HierarchicalAIController('hard', registry));
  const openingGold = sim.players.get(0)!.resources.gold;
  // Allow both expansions and the second workshop their solo construction time.
  const expansionWork = 2 * registry.getEntity('town_center').buildTicks + registry.getEntity('siege_workshop').buildTicks;
  const expansionDeadline = Math.ceil(expansionWork / registry.getEntity('villager').gatherer!.buildPowerPerTick);
  let centers = 0, workshops = 0;
  let parallel = 0;
  while (sim.tick < expansionDeadline && (centers < 4 || workshops < 2)) {
    sim.step();
    if (sim.tick % 20 === 0) {
      const buildings = sim.entities.roster.liveBuildings.filter(e => e.ownerId === 0 && e.isComplete);
      centers = buildings.filter(e => registry.getEntity(e.defId).production?.canAdvanceAge).length;
      workshops = buildings.filter(e => registry.getEntity(e.defId).tags.includes('siege_production')).length;
      const active = buildings.filter(e =>
        e.productionQueue.some(q => q.kind === 'unit' && registry.getEntity(q.id).tags.includes('military')));
      parallel = Math.max(parallel, active.length);
    }
  }
  const units = sim.entities.roster.units.filter(e => e.ownerId === 0);
  expect(centers).toBe(4);
  expect(workshops).toBeGreaterThanOrEqual(2);
  expect(parallel).toBeGreaterThanOrEqual(3);
  expect(units.filter(e => registry.getEntity(e.defId).tags.includes('military')).length).toBeGreaterThanOrEqual(6);
  expect(units.some(e => registry.getEntity(e.defId).tags.includes('siege'))).toBe(true);
  expect(sim.players.get(0)!.resources.gold).toBeLessThan(openingGold * .8);
  const replay = castleTown(), recording = sim.exportReplay();
  const orders = new Map(recording.commandLog.map(b => [b.tick, b.commands]));
  while (replay.tick < sim.tick) replay.step(orders.get(replay.tick));
  expect(replay.computeStateHash()).toBe(sim.computeStateHash());
  expect(recording.checksums.at(-1)?.tick).toBe(Math.floor((sim.tick - 1) / 100) * 100);
  expect(replay.exportReplay().checksums).toEqual(recording.checksums);
  // The full expansion now outlasts the Imperial advance. Cut the orders at payment
  // to verify that the existing workers finish it without another AI decision.
  const payment = recording.commandLog.find(b => b.commands.some(c => c.type === 'advance_age' && c.targetAge === 'imperial'));
  expect(payment).toBeDefined();
  const paid = castleTown();
  while (paid.tick <= payment!.tick) paid.step(orders.get(paid.tick));
  expect(paid.players.get(0)!.age).toBe('castle');
  while (paid.tick < payment!.tick + 3000 && paid.players.get(0)!.age === 'castle') paid.step();
  expect(paid.players.get(0)!.age).toBe('imperial');
}, 30_000);

it('continues funding villagers above the old cap but leaves military population at 200 supply', () => {
  const sim = castleTown(), base = sim.getPlayerView(0);
  const worker = base.ownEntities.find(e => e.defId === 'villager')!;
  function recruits(workers: number) {
    const own = base.ownEntities.filter(e => e.defId !== 'villager');
    const army = Array.from({ length: 110 }, (_, i) => ({ ...worker, id: 2000 + i, defId: 'spearman' }));
    const view: PlayerView = { ...base, tick: 18000, age: 'imperial', populationCap: 200, population: workers + army.length,
      resources: { food: 6000, wood: 3000, gold: 3000, stone: 1500 },
      ownEntities: [...own, ...Array.from({ length: workers }, (_, i) => ({ ...worker, id: 1000 + i })), ...army] };
    const ai = new HierarchicalAIController('hard', registry);
    const commands = [];
    for (let t = 0; t < 80; t += 16) commands.push(...ai.decide({ ...view, tick: view.tick + t }));
    return commands.filter(c => c.type === 'train' && registry.getEntity(c.unitDefId).tags.includes('villager'));
  }
  expect(recruits(64).length).toBeGreaterThan(0);
  expect(recruits(86)).toHaveLength(0);
});

it('deploys a siege column and releases a second column after its muster window', () => {
  const base = castleTown().getPlayerView(0);
  const workers = base.ownEntities.filter(e => e.defId === 'villager');
  const home = base.ownEntities.find(e => e.defId === 'town_center')!;
  const objective = { ...home, id: 900, ownerId: 1, x: home.x + 32_000 };
  const column = (firstId: number, size: number) => Array.from({ length: size }, (_, i) => ({
    ...workers[0]!, id: firstId + i, defId: i ? 'spearman' : 'mangonel', x: home.x + 6_000 + (i % 8) * 240,
    y: home.y + Math.floor(i / 8) * 240,
  }));
  const first = column(1000, 64), relief = column(2000, 72);
  const memory = new ScoutMemory(), waves = new AssaultWaves(), rules = DIFFICULTIES.hard;
  function deployed(army: VisibleEntityView[], tick: number) {
    const view: PlayerView = { ...base, tick, age: 'imperial', populationCap: 200,
      population: workers.length + army.length, visibleEnemies: [objective], ownEntities: [home, ...workers, ...army] };
    memory.observe(view, registry.entities);
    const frame: AIFrame = { view, rules, own: view.ownEntities, workers, army, home,
      defs: registry.entities, enemyDefs: registry.entities, buildings: [], techs: [], disabled: new Set(),
      uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(), researched: new Set(),
      safeLeg: (a, b) => memory.safeLeg(a, b), budget: new OrderBudget(view, rules, []) };
    return waves.muster(frame, memory, army, home, { move: () => true, focus: () => {} }, () => 0, () => false);
  }
  expect(deployed(first, 18_000)).toHaveLength(64);
  const advancing = first.map(u => ({ ...u, x: u.x + 12_000 }));
  expect(deployed([...advancing, ...relief], 18_100)).toHaveLength(64);
  const sent = deployed([...advancing, ...relief], 19_000);
  expect(sent.filter(e => e.id >= 2000)).toHaveLength(72);
  expect(sent.filter(e => e.defId === 'mangonel')).toHaveLength(2);
});

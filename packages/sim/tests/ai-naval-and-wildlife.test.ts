import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, MILLI_TILE, type AgeId, type MapDocument, type MapEntityPlacement, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile } from '@empire/math';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

// Exercise the base pack's real hulls, footprints, wildlife, costs and weapons.
// Shorter queues and construction times keep the feedback loop under a few seconds.
const pack = structuredClone(BASE_CONTENT_PACK);
for (const def of pack.entities) {
  if (def.tags.includes('ship')) def.trainTicks = Math.min(def.trainTicks, 60);
  if (['dock', 'castle', 'wonder', 'harbor_fort'].some(tag => def.tags.includes(tag))) def.buildTicks = Math.min(def.buildTicks, 300);
}
const registry = new ContentRegistry([pack]);
const gaia = GAIA_PLAYER_ID;
const at = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const crew = (n: number, x: number, y: number, defId = 'villager') =>
  Array.from({ length: n }, (_, i) => at(defId, 0, x + i % 2, y + Math.floor(i / 2)));
const ai = () => new HierarchicalAIController('grandmaster', registry);
const commands = (sim: SimEngine) => sim.exportReplay().commandLog.flatMap(f => f.commands);
const sample = (sim: SimEngine, defId: string) => [...sim.entities.values()].find(e => e.defId === defId)!;

function field(extra: MapEntityPlacement[], sea = false, age: AgeId = 'feudal') {
  const width = 64, height = 48;
  const map: MapDocument = { formatVersion: 1, id: 'expedition', name: 'Expedition', seed: 109,
    templateId: 'open_plains', width, height, terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width;
      if (!sea || x < 21 || x >= 40) return 'grass';
      return x < 24 || x >= 37 ? 'shallow_water' : 'deep_water';
    }), elevation: Array(width * height).fill(0), playerStarts: [], triggers: [],
    placements: [at('town_center', 0, 10, 19), at('house', 0, 10, 14), at('house', 0, 6, 13),
      at('town_center', 1, 54, 17), ...extra] };
  const civs = [...registry.civilizations.keys()];
  const sim = new SimEngine(registry, { seed: 109, map, players: [0, 1].map(i =>
    ({ playerId: i, team: i, colorIndex: i, name: String(i), civId: civs[i]!, isAI: false })) });
  const p = sim.players.get(0)!;
  p.age = age;
  p.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  return sim;
}

function coast() {
  const sim = field([...crew(5, 17, 20), at('shore_fish', gaia, 22, 20), at('deep_fish', gaia, 26, 24)], true);
  sim.players.get(0)!.resources = { food: 0, wood: 1800, gold: 550, stone: 0 };
  return sim;
}

it('discovers an unmarked coast from scouting while an initially indistinguishable inland town keeps its wood', () => {
  const make = (sea: boolean) => {
    const sim = field([...crew(6, 16, 20), at('berry_bush', gaia, 13, 24), at('oak_tree', gaia, 12, 23),
      at('scout_cavalry', 0, 20, 24)], sea);
    sim.players.get(0)!.resources = { food: 300, wood: 3000, gold: 0, stone: 0 };
    sim.setAIController(0, ai());
    return sim;
  };
  const island = make(true), inland = make(false);
  expect(island.getPlayerView(0)).toEqual(inland.getPlayerView(0));
  while (island.tick < 400 && !sample(island, 'dock')) { island.step(); inland.step(); }
  const dock = sample(island, 'dock');
  expect(dock).toBeDefined();
  // Discovery has its own deadline. The selected villager still has to cross the settlement and build.
  const villager = registry.getEntity('villager');
  const crossMapTicks = Math.ceil(island.map.width * MILLI_TILE / villager.locomotion!.speedMilliPerTick);
  const workTicks = Math.ceil(dock.constructionWorkTotal / villager.gatherer!.buildPowerPerTick);
  const completionDeadline = island.tick + crossMapTicks + workTicks;
  while (island.tick < completionDeadline && !dock.isComplete) { island.step(); inland.step(); }
  expect(dock.isComplete).toBe(true);
  expect(commands(inland).some(c => c.type === 'build' && c.buildingDefId === 'dock')).toBe(false);
});

it('builds on the coast, delivers a real fishing-boat load and launches a Feudal warship', () => {
  const sim = coast();
  expect(sim.getPlayerView(0).visibleResources.some(e => registry.getEntity(e.defId).tags.includes('fish'))).toBe(true);
  sim.setAIController(0, ai());
  let fishermen = 0, landedFish = 0, warship = false;
  const carried = new Map<number, number>();
  while (sim.tick < 2600 && !(fishermen >= 3 && landedFish > 0 && warship)) {
    sim.step();
    fishermen = 0;
    for (const unit of sim.entities.roster.units) {
      if (unit.ownerId !== 0 || unit.hp <= 0) continue;
      if (unit.defId === 'war_galley') warship = true;
      if (unit.defId !== 'fishing_boat') continue;
      fishermen++;
      const load = carried.get(unit.id) ?? 0;
      if (load && unit.carryType === 'food' && unit.carryAmount === 0) landedFish += load;
      carried.set(unit.id, unit.carryAmount);
    }
  }
  const dock = sample(sim, 'dock');
  expect(dock?.isComplete).toBe(true);
  expect(dock.tileX! + registry.getEntity('dock').footprint.tilesX!).toBeGreaterThanOrEqual(21);
  expect(dock.tileX).toBeLessThanOrEqual(21);
  expect(fishermen).toBeGreaterThanOrEqual(3);
  expect(landedFish).toBeGreaterThan(0);
  expect(warship).toBe(true);
  // Replaying commands with no AI verifies the same placement, vessel spawns and deposits.
  const replay = coast(), log = sim.exportReplay().commandLog;
  let cursor = 0;
  while (replay.tick < sim.tick) {
    const bundle = log[cursor];
    if (bundle?.tick === replay.tick) { replay.step(bundle.commands); cursor++; }
    else replay.step();
  }
  expect(replay.computeStateHash()).toBe(sim.computeStateHash());
});

it('loads four live soldiers on one trained transport, crosses the deep channel and attacks from the far island', () => {
  const sim = field([at('dock', 0, 19, 20), at('war_galley', 0, 37, 23), ...crew(6, 16, 21, 'militia'),
    ...crew(2, 14, 19), at('shore_fish', gaia, 22, 26), at('deep_fish', gaia, 31, 26),
    at('house', 1, 43, 23), at('villager', 1, 43, 26)], true);
  sim.players.get(0)!.resources = { food: 0, wood: 1800, gold: 550, stone: 0 };
  const start = sim.getPlayerView(0);
  const army = start.ownEntities.filter(e => e.defId === 'militia').map(e => e.id);
  expect(start.visibleEnemies.some(e => e.defId === 'house')).toBe(true);
  expect(army.every(id => milliToTile(sim.entities.get(id)!.x) < 21)).toBe(true);
  sim.setAIController(0, ai());
  let passengers: number[] = [], landed: number[] = [];
  let carrier = 0, peakLanded = 0, hurtFromShore = false;
  const defenders = [...sim.entities.values()].filter(e => e.ownerId === 1);
  while (sim.tick < 3400 && !hurtFromShore) {
    const cooldown = army.map(id => sim.entities.get(id)?.attackCooldownTicks ?? 0);
    const hp = new Map(defenders.map(e => [e.id, e.hp]));
    sim.step();
    for (const ship of sim.entities.roster.units) {
      if (ship.ownerId !== 0 || ship.defId !== 'transport_ship') continue;
      const boarded = ship.garrisonedIds.filter(id => army.includes(id));
      if (boarded.length > passengers.length) { passengers = [...boarded]; carrier = ship.id; }
    }
    if (passengers.length < 4) continue;
    landed = passengers.filter(id => {
      const u = sim.entities.get(id);
      return u && u.hp > 0 && u.garrisonedInId === undefined && milliToTile(u.x) >= 40;
    });
    peakLanded = Math.max(peakLanded, landed.length);
    for (const id of landed) {
      const unit = sim.entities.get(id)!, enemy = sim.entities.get(unit.targetEntityId ?? -1);
      // Militia strike in melee. A fresh weapon cooldown and the target losing HP
      // in that same step distinguish a landing attack from offshore galley fire.
      if (enemy && enemy.hp < (hp.get(enemy.id) ?? 0) && unit.attackCooldownTicks > cooldown[army.indexOf(id)]!) hurtFromShore = true;
    }
  }
  const orders = commands(sim);
  expect(orders.some(c => c.type === 'train' && c.unitDefId === 'transport_ship')).toBe(true);
  expect(passengers.length).toBeGreaterThanOrEqual(4);
  expect(orders.some(c => c.type === 'ungarrison' && c.buildingId === carrier && c.target && milliToTile(c.target.x) >= 37)).toBe(true);
  expect(peakLanded).toBeGreaterThanOrEqual(4);
  expect(hurtFromShore).toBe(true);
});

it.each([['war_galley', 'fire_ship'], ['fire_ship', 'demolition_raft']])(
  'trains %s counters and fortifies the working coast', (enemyShip, counter) => {
    const sim = field([at('dock', 0, 19, 20), at('fishing_boat', 0, 24, 22), ...crew(4, 15, 21),
      at(enemyShip, 1, 27, 21), at(enemyShip, 1, 27, 23)], true, 'castle');
    sim.players.get(0)!.resources = { food: 0, wood: 1100, gold: 650, stone: 450 };
    expect(sim.getPlayerView(0).visibleEnemies.filter(e => e.defId === enemyShip)).toHaveLength(2);
    sim.setAIController(0, ai());
    while (sim.tick < 900 && !(sample(sim, 'harbor_fort')?.isComplete && sample(sim, counter))) sim.step();
    expect(sample(sim, counter)?.ownerId).toBe(0);
    const fort = sample(sim, 'harbor_fort');
    expect(fort?.isComplete).toBe(true);
    expect(fort.tileX! + registry.getEntity('harbor_fort').footprint.tilesX!).toBeLessThanOrEqual(21);
  });

it('bombards a scouted hostile port with a newly produced Imperial galleon', () => {
  const sim = field([at('dock', 0, 19, 20), at('dock', 1, 38, 25), at('fishing_boat', 0, 35, 25),
    ...crew(3, 16, 21)], true, 'imperial');
  sim.players.get(0)!.resources = { food: 0, wood: 1600, gold: 650, stone: 0 };
  const target = sim.getPlayerView(0).visibleEnemies.find(e => e.defId === 'dock')!;
  expect(target).toBeDefined();
  sim.setAIController(0, ai());
  while (sim.tick < 1600 && sim.entities.get(target.id)!.hp === target.hp) sim.step();
  const gun = sample(sim, 'cannon_galleon');
  expect(gun?.ownerId).toBe(0);
  expect(commands(sim).some(c => c.type === 'attack_target' && c.targetEntityId === target.id && c.entityIds.includes(gun.id))).toBe(true);
  expect(sim.entities.get(target.id)!.hp).toBeLessThan(target.hp);
});

it.each(['gray_wolf', 'brown_bear'])('keeps an unescorted worker away from a mine guarded by %s, then clears it with troops', predator => {
  const make = (x: number, troops: boolean) => field([at('villager', 0, 15, 21),
    at('gold_mine', gaia, 19, 22), at(predator, gaia, x, 20),
    ...(troops ? [...crew(3, 16, 22, 'knight'), at('scout_cavalry', 0, 17, 21)] : [])]);
  const danger = make(20, false), hidden = make(49, false);
  const animal = sample(danger, predator), mine = sample(danger, 'gold_mine');
  const observed = danger.getPlayerView(0);
  expect([...observed.visibleEnemies, ...observed.visibleResources, ...(observed.visibleObjectives ?? [])].some(e => e.id === animal.id)).toBe(true);
  const concealed = hidden.getPlayerView(0);
  expect([...concealed.visibleEnemies, ...concealed.visibleResources, ...(concealed.visibleObjectives ?? [])].some(e => e.defId === predator)).toBe(false);
  const farther = make(52, false).getPlayerView(0);
  expect(farther).toEqual(concealed);
  expect(ai().decide(concealed)).toEqual(ai().decide(farther));
  hidden.setAIController(0, ai());
  const controller = ai(), unsafeAssignments: number[] = [];
  let guardedDecisions = 0;
  danger.setAIController(0, { id: controller.id, difficulty: controller.difficulty,
    shouldDecide: tick => controller.shouldDecide(tick),
    decide(view) {
      const orders = controller.decide(view);
      const guard = view.visibleEnemies.find(e => e.id === animal.id);
      if (guard && guard.hp > 0 && (guard.x - mine.x) ** 2 + (guard.y - mine.y) ** 2 <= 4500 ** 2) {
        guardedDecisions++;
        if (orders.some(c => c.type === 'gather' && c.resourceEntityId === mine.id)) unsafeAssignments.push(view.tick);
      }
      return orders;
    } });
  while (danger.tick < 80) { danger.step(); hidden.step(); }
  expect(guardedDecisions).toBeGreaterThan(0);
  expect(unsafeAssignments).toEqual([]);
  expect(commands(hidden).some(c => c.type === 'gather' && c.resourceEntityId === mine.id)).toBe(true);
  const armed = make(20, true), quarry = sample(armed, predator);
  armed.setAIController(0, ai());
  while (armed.tick < 650 && quarry.hp > 0) armed.step();
  const soldiers = new Set(armed.getPlayerView(0).ownEntities.filter(e => registry.getEntity(e.defId).tags.includes('military')).map(e => e.id));
  expect(commands(armed).some(c => c.type === 'attack_target' && c.targetEntityId === quarry.id && c.entityIds.some(id => soldiers.has(id)))).toBe(true);
  expect(quarry.hp).toBeLessThanOrEqual(0);
  expect(armed.players.get(0)!.resources.gold).toBeGreaterThanOrEqual(registry.getEntity(predator).wildlifeBehavior!.bountyGold);
});

it('sends a hunting party instead of a lone unupgraded worker, then gathers the slain boar', () => {
  const make = (n: number) => field([at('wild_boar', gaia, 16, 25), ...crew(n, 14, 22)]);
  const solo = make(1), hunt = make(4), prey = sample(hunt, 'wild_boar');
  const isHunt = (c: SimCommand, id: number) => (c.type === 'attack_target' && c.targetEntityId === id) ||
    (c.type === 'gather' && c.resourceEntityId === id);
  solo.setAIController(0, ai());
  while (solo.tick < 100) solo.step();
  expect(commands(solo).some(c => isHunt(c, sample(solo, 'wild_boar').id))).toBe(false);
  hunt.setAIController(0, ai());
  const initialMeat = prey.resourceRemaining!, workers = [...hunt.entities.roster.units].filter(e => e.defId === 'villager');
  while (hunt.tick < 1300 && !workers.some(e => e.carryType === 'food' && e.carryAmount > 0)) {
    hunt.step();
  }
  const firstHunt = hunt.exportReplay().commandLog.find(b => b.commands.some(c => isHunt(c, prey.id)))?.commands ?? [];
  const hunters = new Set(firstHunt.flatMap(c => isHunt(c, prey.id) && 'entityIds' in c ? c.entityIds : []));
  expect(hunters.size).toBeGreaterThanOrEqual(3);
  expect(prey.resourceFelled).toBe(true);
  expect(prey.resourceRemaining!).toBeLessThan(initialMeat);
  expect(workers.some(e => e.hp > 0 && e.carryType === 'food' && e.carryAmount > 0)).toBe(true);
});

it('lets an armored worker hunt with a nearby escort after Loom actually finishes', () => {
  const sim = field([at('villager', 0, 14, 22)], false, 'dark');
  const worker = sample(sim, 'villager'), tc = sample(sim, 'town_center'), player = sim.players.get(0)!;
  const loom = registry.getTech('loom');
  player.resources = { ...loom.cost };
  sim.step([{ type: 'research', playerId: 0, buildingId: tc.id, techId: loom.id }]);
  while (sim.tick <= loom.researchTicks + 1 && !player.researchedTechIds.has(loom.id)) sim.step();
  expect(player.researchedTechIds.has(loom.id)).toBe(true);
  const prey = sim.spawnEntityAtTile('wild_boar', gaia, 16, 25, true);
  const escort = sim.spawnEntityAtTile('knight', 0, 15, 23, true);
  sim.setAIController(0, ai());
  const deadline = sim.tick + 800;
  while (sim.tick < deadline && !(worker.carryType === 'food' && worker.carryAmount > 0)) sim.step();
  const parties = commands(sim).flatMap(c => c.type === 'attack_target' && c.targetEntityId === prey.id ? c.entityIds : []);
  expect(parties).toEqual(expect.arrayContaining([worker.id, escort.id]));
  expect(prey.resourceFelled).toBe(true);
  expect(worker.hp).toBeGreaterThan(0);
  expect(worker.carryAmount).toBeGreaterThan(0);
});

it.each([['castle', 'castle', 5], ['wonder', 'imperial', 7]] as const)(
  'completes a full-size %s on open ground from the ordinary controller', (defId, age, span) => {
    const sim = field([...crew(8, 16, 18), at('barracks', 0, 8, 26)], false, age);
    const def = registry.getEntity(defId);
    expect([def.footprint.tilesX, def.footprint.tilesY]).toEqual([span, span]);
    sim.players.get(0)!.resources = { food: 3000, wood: 4000, gold: 3500, stone: 3500 };
    sim.setAIController(0, ai());
    while (sim.tick < 1600 && !sample(sim, defId)?.isComplete) sim.step();
    const building = sample(sim, defId);
    expect(building?.isComplete).toBe(true);
    expect(commands(sim).some(c => c.type === 'build' && c.buildingDefId === defId &&
      c.tileX === building.tileX && c.tileY === building.tileY)).toBe(true);
  });

import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function field() {
  const size = 40;
  return new SimEngine(registry, {
    seed: 110,
    players: [0, 1].map(id => ({
      playerId: id, team: id, colorIndex: id, name: String(id), civId: 'aegis_kingdom', isAI: false,
    })),
    map: {
      id: 'queue_trial', name: 'Queue trial', seed: 110, formatVersion: 1, templateId: 'open_plains',
      width: size, height: size, elevation: Array(size * size).fill(1),
      terrain: Array.from({ length: size * size }, (_, i) => i >= 32 * size ? 'deep_water' : 'grass'),
      playerStarts: [], triggers: [],
      placements: [0, 1].map(ownerId => ({ defId: 'town_center', ownerId, tileX: ownerId ? 32 : 2, tileY: 24, facingMilliDeg: 0 })),
    },
  });
}

const point = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const near = (unit: SimEntity, p: Vec2i) => Math.abs(unit.x - p.x) < 400 && Math.abs(unit.y - p.y) < 400;
const move = (unit: SimEntity, target: Vec2i, queued = false): SimCommand =>
  ({ type: 'move', playerId: unit.ownerId, entityIds: [unit.id], target, queued });
const gather = (unit: SimEntity, node: SimEntity, queued = false): SimCommand =>
  ({ type: 'gather', playerId: unit.ownerId, entityIds: [unit.id], resourceEntityId: node.id, queued });
const attack = (unit: SimEntity, target: SimEntity, queued = false): SimCommand =>
  ({ type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id, queued });

function until(sim: SimEngine, reached: () => boolean, budget: number) {
  const end = sim.tick + budget;
  while (!reached() && sim.tick < end) sim.step();
  expect(reached(), `condition pending at tick ${sim.tick}`).toBe(true);
}

function replay(sim: SimEngine, fresh: SimEngine) {
  const log = sim.exportReplay();
  const commands = new Map(log.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  while (fresh.tick < sim.tick) fresh.step(commands.get(fresh.tick));
  expect(fresh.exportReplay().checksums).toEqual(log.checksums);
  expect(fresh.computeStateHash()).toBe(sim.computeStateHash());
}

function route(sim: SimEngine, unit: SimEntity, viewer = 0) {
  const seen = sim.getRenderSnapshot(viewer).entities.find(e => e.id === unit.id);
  expect(seen).toBeDefined();
  return seen!.queuedWaypoints;
}

describe('RTS order queue and telemetry', () => {
  it('visits the ordered corners, limits the owner preview to 12, and replaces the queue on a plain move', () => {
    function setup() {
      const sim = field();
      const unit = sim.spawnEntityAtTile('knight', 0, 5, 5, true);
      return { sim, unit };
    }
    const { sim, unit } = setup();
    const a = point(10, 5), b = point(10, 12), c = point(5, 12);
    sim.step([
      { type: 'debug_set_flags', playerId: 0, revealMode: 'visible' },
      move(unit, a, true),
      { type: 'attack_move', playerId: 0, entityIds: [unit.id], target: b, queued: true, formation: 'staggered' },
      move(unit, c, true),
    ]);
    expect(route(sim, unit)).toEqual([b, c]);
    expect(route(sim, unit, 1)).toBeUndefined();
    until(sim, () => near(unit, a), 170);
    until(sim, () => unit.formation === 'staggered', 20);
    for (const corner of [b, c]) until(sim, () => near(unit, corner), 170);
    until(sim, () => unit.action === 'idle', 20);

    const extra = Array.from({ length: 17 }, (_, i) => point(3 + i, 17));
    sim.step([move(unit, a), ...extra.map(p => move(unit, p, true))]);
    expect(unit.commandQueue).toHaveLength(16);
    expect(route(sim, unit)).toEqual(extra.slice(0, 12));
    sim.step([move(unit, b)]);
    expect(unit.commandQueue).toHaveLength(0);
    until(sim, () => near(unit, b), 190);
    replay(sim, setup().sim);
  });

  it('keeps formation slots when eight riders start their next leg on different ticks', () => {
    const sim = field();
    const riders = Array.from({ length: 8 }, (_, i) =>
      sim.spawnEntityAtTile('knight', 0, 5 + i % 4, 6 + Math.floor(i / 4), true));
    const entityIds = riders.map(e => e.id);
    const destination = point(6, 20);
    sim.step([point(16, 8), point(17, 20), destination].map((target, i) => ({
      type: 'move', playerId: 0, entityIds, target, formation: 'box', queued: i > 0,
    })));
    until(sim, () => riders.every(e => e.action === 'idle' && !e.commandQueue.length), 650);
    for (const rider of riders) {
      expect((rider.x - destination.x) ** 2 + (rider.y - destination.y) ** 2).toBeLessThan(4000 ** 2);
    }
  });

  it('pays for both Shift foundations immediately and finishes them in order before harvesting', () => {
    const sim = field();
    const worker = sim.spawnEntityAtTile('villager', 0, 5, 6, true);
    const berry = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 14, 6, true);
    const build = (x: number): SimCommand => ({
      type: 'build', playerId: 0, builderIds: [worker.id], buildingDefId: 'house', tileX: x, tileY: 6, queued: true,
    });
    const owner = sim.players.get(0)!, wood = owner.resources.wood;
    sim.step([{ type: 'debug_set_flags', playerId: 0, revealMode: 'visible' }, build(6), build(10), gather(worker, berry, true)]);
    const houses = [...sim.entities.values()].filter(e => e.defId === 'house');
    expect(houses).toHaveLength(2);
    const [first, second] = [houses[0]!, houses[1]!];
    expect(owner.resources.wood).toBe(wood - 2 * sim.getDefForEntity(first).cost!.wood);
    expect(worker.targetEntityId).toBe(first.id);
    expect(second.constructionWorkDone).toBe(0);
    expect(route(sim, worker)).toEqual([second, berry].map(({ x, y }) => ({ x, y })));
    until(sim, () => first.isComplete, 600);
    expect(second.isComplete).toBe(false);
    until(sim, () => second.isComplete && worker.gatherTargetId === berry.id && worker.carryAmount > 0, 700);
    expect(worker.carryType).toBe('food');
  });

  it('executes the queued destination when a node runs out despite an available tree next to it', () => {
    const sim = field();
    const worker = sim.spawnEntityAtTile('villager', 0, 5, 7, true);
    const old = sim.spawnEntityAtTile('bamboo_grove', GAIA_PLAYER_ID, 6, 7, true);
    const next = sim.spawnEntityAtTile('sakura_tree', GAIA_PLAYER_ID, 7, 7, true);
    old.resourceRemaining = 1;
    const destination = point(9, 12);
    sim.step([gather(worker, old), move(worker, destination, true)]);
    until(sim, () => old.resourceRemaining === 0, 110);
    until(sim, () => near(worker, destination), 160);
    expect(next.resourceRemaining).toBe(sim.getDefForEntity(next).resourceNode!.initialAmount);
  });

  it('executes a queued neutral attack and repair, skips a destroyed resource and moves on', () => {
    const sim = field();
    const worker = sim.spawnEntityAtTile('villager', 0, 3, 8, true);
    const target = sim.spawnEntityAtTile('house', 1, 8, 8, true);
    const home = sim.spawnEntityAtTile('house', 0, 12, 8, true);
    const tree = sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 15, 8, true);
    target.hp = 1;
    home.hp -= 18;
    const final = point(14, 13);
    sim.step([
      { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' },
      move(worker, point(6, 8)), attack(worker, target, true),
      { type: 'repair', playerId: 0, entityIds: [worker.id], targetEntityId: home.id, queued: true },
      gather(worker, tree, true), move(worker, final, true),
      { type: 'debug_kill_entities', playerId: 0, entityIds: [tree.id] },
    ]);
    until(sim, () => target.action === 'dead', 170);
    until(sim, () => home.hp === home.maxHp, 170);
    until(sim, () => near(worker, final), 170);
    expect(worker.commandQueue).toHaveLength(0);
  });

  it('counts working villagers and fishing boats by resource during travel, gathering and return', () => {
    const sim = field();
    const workers = [
      ['villager', 'berry_bush', 5, 6], ['villager', 'bamboo_grove', 11, 9],
      ['villager', 'gold_mine', 17, 9], ['villager', 'stone_mine', 22, 9],
      ['fishing_boat', 'deep_fish', 19, 34],
    ] as const;
    const pairs = workers.map(([job, node, x, y]) => {
      const unit = sim.spawnEntityAtTile(job, 0, x, y, true);
      const res = sim.spawnEntityAtTile(node, GAIA_PLAYER_ID, x + 2, y, true);
      return { unit, res };
    });
    sim.spawnEntityAtTile('villager', 0, 5, 20, true);
    sim.step(pairs.map(({ unit, res }) => gather(unit, res)));
    const counts = (viewer: number) => sim.getRenderSnapshot(viewer).players.find(p => p.playerId === viewer)!.gatherersByResource;
    const totals = { food: 2, wood: 1, gold: 1, stone: 1 };
    expect(counts(0)).toEqual(totals);
    expect(counts(1)).toEqual({ food: 0, wood: 0, gold: 0, stone: 0 });
    // A moving worker retains its resource assignment while travelling to the node.
    const miner = pairs[2]!.unit;
    expect(miner.waypoints.length).toBeGreaterThan(0);
    miner.action = 'moving';
    expect(counts(0)).toEqual(totals);
    miner.action = 'gathering';
    const wood = pairs[1]!.unit;
    until(sim, () => wood.carryAmount > 0, 120);
    const tc = sim.entities.roster.buildings.find(b => b.ownerId === 0)!;
    sim.step([gather(wood, tc), { type: 'stop', playerId: 0, entityIds: [miner.id] },
      { type: 'debug_kill_entities', playerId: 0, entityIds: [pairs[3]!.unit.id] }]);
    expect(wood.action).toBe('returning');
    expect(counts(0)).toEqual({ food: 2, wood: 1, gold: 0, stone: 0 });
  });

  it('throttles real damage per 12-tile region and opens the same region again at exactly tick 100', () => {
    function setup() {
      const sim = field();
      const pairs = [5, 9, 24].map(x => ({
        knight: sim.spawnEntityAtTile('knight', 1, x - 1, 8, true),
        house: sim.spawnEntityAtTile('house', 0, x, 8, true),
      }));
      return { sim, pairs };
    }
    const { sim, pairs } = setup();
    const ids = pairs.map(p => p.knight.id);
    const alarms = (s: SimEngine) => s.getRenderSnapshot(0).events.filter(e => e.type === 'under_attack' && e.playerId === 0);
    sim.step([{ type: 'set_stance', playerId: 1, entityIds: ids, stance: 'no_attack' },
      ...pairs.map(p => attack(p.knight, p.house))]);
    expect(sim.getRenderSnapshot(1).events.filter(e => e.type === 'under_attack' && e.playerId === 0)).toEqual([]);
    const opening = alarms(sim);
    const event = (entity: SimEntity, tick: number) => ({
      type: 'under_attack', tick, playerId: 0, entityId: entity.id, x: entity.x, y: entity.y,
    });
    expect(pairs.every(p => p.house.hp < p.house.maxHp)).toBe(true);
    expect(opening).toEqual([event(pairs[0]!.house, 0), event(pairs[2]!.house, 0)]);
    sim.step([{ type: 'stop', playerId: 1, entityIds: ids }]);
    while (sim.tick < 99) sim.step();
    const [a, b] = [pairs[0]!, pairs[1]!];
    const hp = a.house.hp;
    sim.step([attack(a.knight, a.house)]);
    expect(a.house.hp).toBeLessThan(hp);
    expect(alarms(sim)).toEqual([]);
    sim.step([attack(b.knight, b.house)]);
    const second = alarms(sim);
    expect(second).toEqual([event(b.house, 100)]);
    const fresh = setup().sim;
    replay(sim, fresh);
    expect(alarms(fresh)).toEqual([...opening, ...second]);
  });

  it('accepts affordable parts of a train batch, charges only accepted units and replays the full queue', () => {
    const sim = field(), owner = sim.players.get(0)!;
    const tc = sim.entities.roster.buildings.find(b => b.ownerId === 0)!;
    const price = owner.resolvedDefs.get('villager')!.cost!.food;
    const grant = (food: number): SimCommand => ({
      type: 'debug_grant_resources', playerId: 0, resources: { food, wood: 0, gold: 0, stone: 0 },
    });
    const train = (count: number): SimCommand => ({ type: 'train', playerId: 0, buildingId: tc.id, unitDefId: 'villager', count });
    const rejects = () => sim.getRenderSnapshot(0).events.filter(e => e.type === 'command_rejected');
    sim.step([grant(8 * price - owner.resources.food), train(5)]);
    expect(tc.productionQueue).toHaveLength(5);
    expect(owner.resources.food).toBe(3 * price);
    sim.step([train(5)]);
    expect(tc.productionQueue).toHaveLength(8);
    expect(owner.resources.food).toBe(0);
    expect(rejects()).toEqual([]);
    sim.step([train(5)]);
    expect(rejects()).toHaveLength(1);
    sim.step([grant(10 * price), train(10)]);
    expect(tc.productionQueue).toHaveLength(15);
    expect(owner.resources.food).toBe(3 * price);
    expect(rejects()).toEqual([]);
    sim.step([train(5)]);
    expect(rejects()).toHaveLength(1);
    expect(owner.resources.food).toBe(3 * price);
    replay(sim, field());
  });
});

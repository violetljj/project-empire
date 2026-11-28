import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const point = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const position = ({ x, y }: Vec2i): Vec2i => ({ x, y });

function settlement() {
  const width = 40;
  const sim = new SimEngine(registry, {
    seed: 185,
    map: {
      formatVersion: 1, id: 'rally', name: 'Coastal allies', templateId: 'twin_rivers', seed: 185,
      width, height: width, elevation: Array(width * width).fill(1),
      terrain: Array.from({ length: width * width }, (_, i) =>
        i % width === 24 ? 'shallow_water' : i % width > 24 ? 'deep_water' : 'grass'),
      placements: [], playerStarts: [], triggers: [],
    },
    players: [0, 1, 2].map(id => ({
      playerId: id, civId: 'aegis_kingdom', name: String(id), colorIndex: id, team: id === 2 ? 2 : 0, isAI: false,
    })),
  });
  sim.spawnEntityAtTile('town_center', 0, 1, 1, true);
  sim.spawnEntityAtTile('town_center', 1, 1, 31, true);
  sim.spawnEntityAtTile('town_center', 2, 17, 31, true);
  sim.step([
    { type: 'debug_set_flags', playerId: 0, instantBuild: true },
    { type: 'debug_set_age', playerId: 0, age: 'imperial' },
  ]);
  return sim;
}

function rally(host: SimEntity, target: SimEntity): SimCommand {
  return { type: 'set_rally', playerId: host.ownerId, buildingIds: [host.id],
    target: position(target), targetEntityId: target.id };
}

function train(sim: SimEngine, host: SimEntity, unitDefId: string) {
  const before = new Set(sim.entities.keys());
  sim.step([{ type: 'train', playerId: host.ownerId, buildingId: host.id, unitDefId, count: 1 }]);
  const recruit = [...sim.entities.values()].find(e => !before.has(e.id) && e.defId === unitDefId);
  if (!recruit) throw new Error(`No ${unitDefId} trained at ${host.defId}`);
  return recruit;
}

function until(sim: SimEngine, done: () => boolean, ticks = 160) {
  for (let n = 0; n < ticks && !done(); n++) sim.step();
  expect(done(), `condition pending at tick ${sim.tick}`).toBe(true);
}

const visible = (sim: SimEngine, target: Vec2i) =>
  sim.fog.isTileVisibleForPlayer(0, Math.floor(target.x / 1000), Math.floor(target.y / 1000));

it('sets a group rally across production types, excluding houses, units, foundations and foreign producers', () => {
  const sim = settlement();
  const ids = ['barracks', 'archery_range', 'stable', 'siege_workshop', 'castle', 'dock', 'market',
    'monastery', 'chapter_house', 'ovoo_pasture', 'steam_foundry', 'arsenal'];
  const producers = ids.map((id, i) => sim.spawnEntityAtTile(id, 0, 2 + 5 * (i % 4), 8 + 6 * Math.floor(i / 4), true));
  const others = [sim.spawnEntityAtTile('house', 0, 2, 27, true), sim.spawnEntityAtTile('militia', 0, 6, 28, true),
    sim.spawnEntityAtTile('barracks', 0, 8, 27, false), sim.spawnEntityAtTile('barracks', 1, 13, 27, true)];
  const target = point(21, 6);
  sim.step([{ type: 'set_rally', playerId: 0, buildingIds: [...producers, ...others].map(e => e.id), target }]);
  for (const host of producers) expect(host.rallyPoint, host.defId).toEqual(target);
  for (const other of others) expect(other.rallyPoint, other.defId).not.toEqual(target);
});

it('assigns a walkable exit rally when a producer finishes and preserves a later player override', () => {
  const sim = settlement();
  const builder = sim.spawnEntityAtTile('villager', 0, 8, 10, true);
  sim.step([{ type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: 'barracks', tileX: 8, tileY: 8 }]);
  const host = [...sim.entities.values()].find(e => e.defId === 'barracks')!;
  expect(host.isComplete).toBe(true);
  const exit = host.rallyPoint!;
  expect(exit).toBeDefined();
  const militia = registry.getEntity('militia');
  expect(sim.nav.isWalkable(Math.floor(exit.x / 1000), Math.floor(exit.y / 1000), militia.footprint.passabilityMask)).toBe(true);
  const target = point(17, 14);
  sim.step([{ type: 'set_rally', playerId: 0, buildingIds: [host.id], target }]);
  const recruit = train(sim, host, 'militia');
  until(sim, () => Math.hypot(recruit.x - target.x, recruit.y - target.y) < 500);
  expect(host.rallyPoint).toEqual(target);
});

it.each([
  ['town_center', 'villager', 'oak_tree', 8, 13],
  ['dock', 'fishing_boat', 'deep_fish', 23, 27],
] as const)('sends a new %s worker to its compatible resource', (hostId, unitId, resourceId, x, targetX) => {
  const sim = settlement();
  const host = sim.spawnEntityAtTile(hostId, 0, x, 10, true);
  const node = sim.spawnEntityAtTile(resourceId, GAIA_PLAYER_ID, targetX, 12, true);
  until(sim, () => visible(sim, node));
  sim.step([rally(host, node)]);
  const worker = train(sim, host, unitId);
  expect(worker.gatherTargetId).toBe(node.id);
});

it.each([
  ['house', false, 0, 'building'], ['house', true, 0, 'repairing'], ['battering_ram', true, 1, 'repairing'],
] as const)('rallies a villager to %s (complete=%s, owner=%i) for %s', (defId, complete, owner, action) => {
  const sim = settlement();
  const home = sim.spawnEntityAtTile('town_center', 0, 7, 9, true);
  const target = sim.spawnEntityAtTile(defId, owner, 14, 11, complete);
  if (complete) target.hp -= 50;
  const health = target.hp, work = target.constructionWorkDone;
  sim.step([rally(home, target)]);
  const worker = train(sim, home, 'villager');
  expect(worker).toMatchObject({ action, targetEntityId: target.id });
  until(sim, () => complete ? target.hp > health : target.constructionWorkDone > work);
});

it.each([['neutral_market', GAIA_PLAYER_ID], ['market', 1], ['caravanserai_palace', 0]] as const)(
  'starts a trade route from the training market to %s of owner %i', (defId, owner) => {
    const sim = settlement();
    const home = sim.spawnEntityAtTile('market', 0, 7, 9, true);
    const remote = sim.spawnEntityAtTile(defId, owner, 18, 10, true);
    sim.spawnEntityAtTile('villager', 0, 17, 14, true);
    until(sim, () => visible(sim, remote));
    sim.step([rally(home, remote)]);
    expect(train(sim, home, 'trade_cart')).toMatchObject({
      action: 'trading', tradeHomeMarketId: home.id, tradeRemoteMarketId: remote.id, tradeLeg: 'to_remote',
    });
  });

it.each([
  ['barracks', 'militia', 'battering_ram', 13],
  ['barracks', 'militia', 'transport_ship', 24],
  ['archery_range', 'archer', 'stone_wall', 13],
] as const)('rallies from %s and embarks a new %s on %s', (hostId, unitId, vehicle, x) => {
  const sim = settlement();
  const host = sim.spawnEntityAtTile(hostId, 0, x - 5, 10, true);
  const target = sim.spawnEntityAtTile(vehicle, 0, x, 14, true);
  sim.step([rally(host, target)]);
  const recruit = train(sim, host, unitId);
  until(sim, () => recruit.garrisonedInId === target.id);
  expect(target.garrisonedIds).toContain(recruit.id);
  if (vehicle === 'stone_wall') expect(recruit.mountedOnWallId).toBe(target.id);
});

it('attacks a visible enemy, then attack-moves to its last rally position after its death', () => {
  const sim = settlement();
  const home = sim.spawnEntityAtTile('barracks', 0, 7, 10, true);
  const foe = sim.spawnEntityAtTile('house', 2, 16, 11, true);
  sim.spawnEntityAtTile('villager', 0, 15, 13, true);
  until(sim, () => visible(sim, foe));
  sim.step([rally(home, foe)]);
  expect(train(sim, home, 'militia')).toMatchObject({ action: 'attacking', targetEntityId: foe.id });
  sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [foe.id] }]);
  const next = train(sim, home, 'militia');
  expect(next.attackMoveTarget).toEqual(position(foe));
  expect(next.targetEntityId).toBeUndefined();
});

it('keeps hidden enemy movement out of a recruit’s attack-move destination', () => {
  const sim = settlement();
  const host = sim.spawnEntityAtTile('barracks', 0, 3, 9, true);
  const foe = sim.spawnEntityAtTile('villager', 2, 16, 14, true);
  const eye = sim.spawnEntityAtTile('villager', 0, 14, 14, true);
  until(sim, () => visible(sim, foe));
  const lastSeen = position(foe);
  sim.step([rally(host, foe), { type: 'debug_kill_entities', playerId: 0, entityIds: [eye.id] },
    { type: 'move', playerId: 2, entityIds: [foe.id], target: point(20, 24) }]);
  until(sim, () => !visible(sim, foe) && foe.x > lastSeen.x + 1000);
  const recruit = train(sim, host, 'militia');
  expect(recruit.targetEntityId).toBeUndefined();
  expect(recruit.attackMoveTarget).toEqual(lastSeen);
  expect(recruit.attackMoveTarget).not.toEqual(position(foe));
});

it('accepts ground coordinates but ignores a guessed resource ID on an unexplored tile', () => {
  const sim = settlement();
  const home = sim.spawnEntityAtTile('town_center', 0, 4, 8, true);
  const unseen = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 21, 18, true);
  expect(sim.fog.getPlayerGrid(0)[sim.nav.index(21, 18)]).toBe(0);
  sim.step([rally(home, unseen)]);
  expect(home.rallyPoint).toEqual(position(unseen));
  expect(home.rallyTargetEntityId).toBeUndefined();
  const worker = train(sim, home, 'villager');
  expect(worker.gatherTargetId).toBeUndefined();
  expect(worker.action).toBe('moving');
});

it('rendezvous uses the ally’s position at birth and replays to the same hash', () => {
  function scenario() {
    const sim = settlement();
    const host = sim.spawnEntityAtTile('barracks', 0, 6, 9, true);
    const ally = sim.spawnEntityAtTile('villager', 1, 9, 14, true);
    return { sim, host, ally };
  }
  const { sim, host, ally } = scenario();
  const startTick = sim.tick;
  const initial = position(ally);
  sim.step([rally(host, ally), { type: 'move', playerId: 1, entityIds: [ally.id], target: point(17, 14) }]);
  until(sim, () => ally.action === 'idle');
  expect(ally.x - initial.x).toBeGreaterThan(6000);
  const recruit = train(sim, host, 'militia');
  until(sim, () => Math.hypot(ally.x - recruit.x, ally.y - recruit.y) < 1100, 280);
  const playback = scenario().sim;
  const recorded = new Map(sim.exportReplay().commandLog.map(b => [b.tick, b.commands]));
  for (let tick = startTick; tick < sim.tick; tick++) playback.step(recorded.get(tick));
  expect(playback.computeStateHash()).toBe(sim.computeStateHash());
});

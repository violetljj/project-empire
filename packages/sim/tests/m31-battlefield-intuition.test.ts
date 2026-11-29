import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { distMilli, tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 40;
const point = (x: number, y: number) => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const separation = (a: Vec2i, b: Vec2i) => distMilli(a.x, a.y, b.x, b.y);

function field(shallowColumn = -1) {
  const sim = new SimEngine(registry, {
    seed: 31, map: {
      formatVersion: 1, id: 'm31', name: 'Battlefield', templateId: 'open_plains', seed: 31,
      width: size, height: size, elevation: Array(size * size).fill(1),
      terrain: Array.from({ length: size * size }, (_, i) => i % size === shallowColumn ? 'shallow_water' : 'grass'),
      placements: [], triggers: [], playerStarts: [],
    },
    players: [0, 1, 0].map((team, playerId) => ({
      team, playerId, civId: 'aegis_kingdom', name: String(playerId), colorIndex: playerId, isAI: false,
    })),
  });
  sim.spawnEntityAtTile('town_center', 0, 1, 1, true);
  sim.spawnEntityAtTile('town_center', 1, 34, 34, true);
  sim.spawnEntityAtTile('town_center', 2, 1, 34, true);
  return sim;
}

function until(sim: SimEngine, predicate: () => boolean, ticks = 180) {
  for (let i = 0; i < ticks && !predicate(); i++) sim.step();
  expect(predicate(), `condition at tick ${sim.tick}`).toBe(true);
}

const attack = (unit: SimEntity, target: SimEntity): SimCommand => ({
  type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id,
});
const move = (unit: SimEntity, target: Vec2i): SimCommand => ({
  type: 'move', playerId: unit.ownerId, entityIds: [unit.id], target,
});
const guard = (unit: SimEntity, target: SimEntity): SimCommand => ({
  type: 'guard', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id,
});
const board = (units: SimEntity[], host: SimEntity): SimCommand => ({
  type: 'garrison', playerId: host.ownerId, entityIds: units.map(u => u.id), buildingId: host.id,
});

it('spreads consecutive orders over connected friendly walls and breaks equidistant ties by tile', () => {
  const sim = field();
  const host = sim.spawnEntityAtTile('stone_wall', 0, 15, 16, true);
  const east = sim.spawnEntityAtTile('stone_wall', 0, 16, 16, true);
  const north = sim.spawnEntityAtTile('stone_wall', 0, 15, 15, true);
  const isolated = sim.spawnEntityAtTile('stone_wall', 0, 12, 16, true);
  const bows = Array.from({ length: 6 }, (_, i) => sim.spawnEntityAtTile('archer', 0, 12 + i, 20, true));
  sim.step([board(bows.slice(0, 4), host), board(bows.slice(4), host)]);
  until(sim, () => bows.every(bow => bow.mountedOnWallId !== undefined));
  expect(bows.map(bow => bow.mountedOnWallId)).toEqual([host.id, host.id, north.id, north.id, east.id, east.id]);
  expect(isolated.garrisonedIds).toEqual([]);
});

it('reroutes an archer whose intended wall fills while he is still on the march', () => {
  const sim = field();
  const host = sim.spawnEntityAtTile('stone_wall', 0, 15, 16, true);
  const next = sim.spawnEntityAtTile('stone_wall', 0, 16, 16, true);
  const late = sim.spawnEntityAtTile('archer', 0, 15, 23, true);
  sim.step([board([late], host)]);
  expect(late.mountedOnWallId).toBeUndefined();
  // Fill the reserved host after dispatch and before arrival, isolating the in-flight recheck.
  for (let i = 0; i < 2; i++) {
    const occupied = sim.spawnEntityAtTile('archer', 0, 15, 16, true);
    occupied.garrisonedInId = occupied.mountedOnWallId = host.id;
    host.garrisonedIds.push(occupied.id);
  }
  until(sim, () => late.mountedOnWallId !== undefined);
  expect(late.mountedOnWallId).toBe(next.id);
  expect(host.garrisonedIds).toHaveLength(2);
});

it('reduces frontally screened arrows by 25%, throttles the shield callout, and leaves siege hits intact', () => {
  function shots(attacker: string, screen?: { x: number; y: number; owner: number }) {
    const sim = field();
    const bow = sim.spawnEntityAtTile(attacker, 1, 10, 16, true);
    const target = sim.spawnEntityAtTile('villager', 0, 15, 16, true, 180000);
    target.stance = 'no_attack';
    const shield = screen && sim.spawnEntityAtTile('spearman', screen.owner, screen.x, screen.y, true);
    if (shield) shield.stance = 'no_attack';
    sim.step([attack(bow, target)]);
    until(sim, () => target.hp < target.maxHp);
    const damage = target.maxHp - target.hp;
    if (attacker === 'archer') {
      bow.attackCooldownTicks = 0;
      until(sim, () => target.hp < target.maxHp - damage);
    }
    const callouts = sim.getRenderSnapshot(-1).events.filter(e => e.type === 'tactical_callout' && e.kind === 'shield_cover');
    if (callouts.length) expect(callouts[0]).toMatchObject({ x: shield!.x, y: shield!.y });
    return { damage, calls: callouts.length };
  }
  const baseline = shots('archer');
  expect(baseline.damage).toBeGreaterThan(1);
  for (const owner of [0, 2]) {
    const covered = shots('archer', { x: 13, y: 16, owner });
    expect(covered.damage).toBe(Math.max(1, Math.trunc(baseline.damage * 75 / 100)));
    expect(covered.calls).toBe(1);
  }
  for (const position of [{ x: 16, y: 16 }, { x: 15, y: 14 }, { x: 12, y: 16 }]) {
    expect(shots('archer', { ...position, owner: 0 })).toMatchObject({ damage: baseline.damage, calls: 0 });
  }
  expect(shots('mangonel', { x: 13, y: 16, owner: 2 })).toMatchObject({ damage: shots('mangonel').damage, calls: 0 });
});

it.each(['plain', 'forest', 'ford', 'gate'] as const)('checks cavalry momentum on entering %s', terrain => {
  const sim = field(terrain === 'ford' ? 15 : -1);
  const rider = sim.spawnEntityAtTile('knight', 0, 8, 16, true);
  if (terrain === 'forest') {
    sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 15, 15, true);
    sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 15, 17, true);
  }
  if (terrain === 'gate') sim.spawnEntityAtTile('stone_gate', 0, 15, 16, true);
  sim.step([move(rider, point(20, 16))]);
  until(sim, () => !!rider.chargeReady && rider.x < 14000);
  until(sim, () => Math.floor(rider.x / 1000) === 15 && Math.floor(rider.y / 1000) === 16);
  sim.step();
  expect([rider.chargeDistMilli, rider.chargeReady]).toEqual(terrain === 'plain' ? [2500, true] : [0, false]);
});

it('escorts a moving allied cart, intercepts nearby enemies, and rejoins after the fight', () => {
  function run() {
    const sim = field();
    const cart = sim.spawnEntityAtTile('trade_cart', 2, 18, 16, true);
    const escort = sim.spawnEntityAtTile('knight', 0, 12, 16, true);
    sim.step([guard(escort, cart), move(cart, point(22, 16))]);
    until(sim, () => cart.x >= 21800 && separation(escort, cart) <= 3000, 240);
    expect(escort.guardTargetId).toBe(cart.id);
    const foe = sim.spawnEntityAtTile('militia', 1, 27, 16, true);
    foe.stance = 'no_attack';
    foe.hp = 1;
    until(sim, () => escort.targetEntityId === foe.id);
    until(sim, () => foe.hp <= 0);
    until(sim, () => separation(escort, cart) <= 3000);
    expect(escort.guardTargetId).toBe(cart.id);
    const before = sim.computeStateHash();
    escort.guardTargetId = undefined;
    expect(sim.computeStateHash()).not.toBe(before);
    escort.guardTargetId = cart.id;
    return [sim.tick, sim.computeStateHash()];
  }
  expect(run()).toEqual(run());
});

it('clears escort on explicit orders or target loss and refuses hostile or civilian guards', () => {
  const sim = field();
  const cart = sim.spawnEntityAtTile('trade_cart', 0, 15, 16, true);
  const escort = sim.spawnEntityAtTile('militia', 0, 14, 16, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 12, 16, true);
  const foe = sim.spawnEntityAtTile('militia', 1, 19, 16, true);
  foe.stance = 'no_attack';
  sim.step([guard(escort, foe), guard(worker, cart)]);
  expect([escort.guardTargetId, worker.guardTargetId]).toEqual([undefined, undefined]);
  for (const order of [move(escort, point(12, 16)), attack(escort, foe),
    { type: 'stop', playerId: 0, entityIds: [escort.id] } satisfies SimCommand]) {
    sim.step([guard(escort, cart)]);
    expect(escort.guardTargetId).toBe(cart.id);
    sim.step([order]);
    expect(escort.guardTargetId).toBeUndefined();
  }
  sim.step([guard(escort, cart)]);
  cart.hp = 0;
  until(sim, () => escort.guardTargetId === undefined);
});

it('sends a fresh barracks recruit to the rally unit and publishes trade details only to friendly viewers', () => {
  const sim = field();
  const barracks = sim.spawnEntityAtTile('barracks', 0, 8, 20, true);
  const market = sim.spawnEntityAtTile('market', 0, 10, 12, true);
  const remote = sim.spawnEntityAtTile('neutral_market', GAIA_PLAYER_ID, 24, 12, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 0, 13, 12, true);
  const scout = sim.spawnEntityAtTile('scout_cavalry', 1, 24, 15, true);
  scout.stance = 'no_attack';
  sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true, revealMode: 'visible' },
    { type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'house', tileX: 8, tileY: 24 }]);
  sim.step([{ type: 'set_rally', playerId: 0, buildingIds: [barracks.id], targetEntityId: cart.id, target: { x: cart.x, y: cart.y } },
    { type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: remote.id },
    { type: 'train', playerId: 0, buildingId: barracks.id, unitDefId: 'militia', count: 1 }]);
  const recruit = sim.entities.roster.units.find(e => e.ownerId === 0 && e.defId === 'militia')!;
  expect(recruit.guardTargetId).toBe(cart.id);
  for (const viewer of [0, 2, -1]) {
    const snap = sim.getRenderSnapshot(viewer);
    expect(snap.entities.find(e => e.id === recruit.id)?.guardTargetId).toBe(cart.id);
    expect(snap.entities.find(e => e.id === cart.id)).toMatchObject({
      tradeHomeMarketId: market.id, tradeRemoteMarketId: remote.id,
    });
  }
  sim.getIncrementalRenderSnapshot(0);
  until(sim, () => (cart.tradeGoldCarried ?? 0) > 0, 400);
  const changed = sim.getIncrementalRenderSnapshot(0).snapshot.entities.find(e => e.id === cart.id);
  expect(changed).toMatchObject({ tradeGoldCarried: cart.tradeGoldCarried, tradeHomeMarketId: market.id, tradeRemoteMarketId: remote.id });
  const enemy = sim.getIncrementalRenderSnapshot(1).snapshot.entities.find(e => e.id === cart.id);
  expect(enemy).toBeDefined();
  expect([enemy?.tradeGoldCarried, enemy?.tradeHomeMarketId, enemy?.tradeRemoteMarketId]).toEqual([undefined, undefined, undefined]);
});

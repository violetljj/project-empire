import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { distMilli } from '@empire/math';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function settlement(aiSeat?: number) {
  const size = 32;
  const sim = new SimEngine(registry, {
    seed: 25,
    map: {
      formatVersion: 1, id: 'civic', name: 'Civic', templateId: 'open_plains', seed: 25,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
    players: ['aegis_kingdom', 'crescent_sultanate'].map((civId, id) => ({
      civId, playerId: id, team: id, colorIndex: id, name: civId, isAI: id === aiSeat,
    })),
  });
  sim.spawnEntityAtTile('town_center', 0, 1, 1, true);
  sim.spawnEntityAtTile('town_center', 1, 27, 27, true);
  return sim;
}

function until(sim: SimEngine, done: () => boolean, maxTicks: number) {
  for (let i = 0; i < maxTicks && !done(); i++) sim.step();
  expect(done(), `Condition unfulfilled at tick ${sim.tick}`).toBe(true);
}

it('raises the global price on purchases and applies each seller’s market fee', () => {
  const sim = settlement();
  sim.spawnEntityAtTile('market', 0, 6, 6, true);
  sim.spawnEntityAtTile('market', 1, 23, 24, true);
  const standard = sim.players.get(0)!.resources, crescent = sim.players.get(1)!.resources;
  standard.gold = crescent.gold = 1000;
  standard.wood = crescent.wood = 100;
  const trade = (playerId: number, action: 'buy' | 'sell') =>
    sim.step([{ type: 'market_trade', playerId, action, resource: 'wood', amount: 100 }]);
  trade(0, 'buy');
  expect([standard.wood, standard.gold]).toEqual([200, 900]);
  trade(0, 'buy');
  expect([standard.wood, standard.gold]).toEqual([300, 797]);
  trade(1, 'sell');
  expect([crescent.wood, crescent.gold]).toEqual([0, 1100]); // floor(106 × 95%)
  trade(0, 'sell');
  expect([standard.wood, standard.gold]).toEqual([200, 879]); // floor(103 × 80%)
});

it('carries gold from the neutral trade post and deposits it only on reaching the home market', () => {
  const sim = settlement();
  sim.spawnEntityAtTile('market', 0, 3, 16, true);
  const home = sim.spawnEntityAtTile('market', 0, 6, 7, true);
  const post = sim.spawnEntityAtTile('neutral_market', GAIA_PLAYER_ID, 18, 7, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 0, 9, 8, true);
  const wallet = sim.players.get(0)!.resources, before = wallet.gold;
  const payout = Math.floor(distMilli(home.x, home.y, post.x, post.y) * 24 / 10_000);
  sim.step([{ type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: post.id }]);
  expect(cart).toMatchObject({ action: 'trading', tradeHomeMarketId: home.id, tradeRemoteMarketId: post.id, tradeLeg: 'to_remote' });
  until(sim, () => cart.tradeLeg === 'to_home', 360);
  expect([cart.tradeGoldCarried, wallet.gold]).toEqual([payout, before]);
  expect(cart.x).toBeGreaterThan((home.x + post.x) / 2);
  until(sim, () => wallet.gold > before, 360);
  expect(wallet.gold).toBe(before + payout);
  expect(cart.tradeLeg).toBe('to_remote');
  expect(cart.x).toBeLessThan((home.x + post.x) / 2);
});

it('rejects adjacent domestic markets and trades with a home market exactly eight tiles away', () => {
  const sim = settlement();
  sim.spawnEntityAtTile('market', 1, 13, 12, true);
  const palace = sim.spawnEntityAtTile('caravanserai_palace', 1, 17, 12, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 16, 13, true);
  const wallet = sim.players.get(1)!.resources, before = { ...wallet };
  const trade: SimCommand = { type: 'trade', playerId: 1, entityIds: [cart.id], targetMarketId: palace.id };

  sim.step([trade]);
  for (let i = 0; i < 30; i++) sim.step();
  expect(cart.action).toBe('idle');
  expect(cart.tradeRemoteMarketId).toBeUndefined();
  expect(wallet).toEqual(before);

  const home = sim.spawnEntityAtTile('market', 1, 9, 12, true);
  expect(distMilli(home.x, home.y, palace.x, palace.y)).toBe(8 * MILLI_TILE);
  sim.step([trade]);
  expect(cart.tradeHomeMarketId).toBe(home.id);
  until(sim, () => cart.tradeLeg === 'to_home', 360);
  const shipment = cart.tradeGoldCarried!;
  expect(shipment).toBeGreaterThan(0);
  expect(wallet).toEqual(before);
  until(sim, () => wallet.gold > before.gold, 360);
  expect([wallet.gold, wallet.food]).toEqual([before.gold + shipment, before.food + 28]);
});

it('cancels an in-flight shipment when its route becomes shorter than eight tiles', () => {
  const sim = settlement();
  const home = sim.spawnEntityAtTile('market', 1, 9, 12, true);
  const palace = sim.spawnEntityAtTile('caravanserai_palace', 1, 17, 12, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 12, 13, true);
  const wallet = sim.players.get(1)!.resources, before = { ...wallet };
  sim.step([{ type: 'trade', playerId: 1, entityIds: [cart.id], targetMarketId: palace.id }]);
  until(sim, () => cart.tradeLeg === 'to_home', 360);
  expect(cart.tradeGoldCarried).toBeGreaterThan(0);

  home.x += 1;
  sim.step();
  expect(cart).toMatchObject({
    action: 'idle', tradeHomeMarketId: undefined, tradeRemoteMarketId: undefined,
    tradeLeg: undefined, tradeGoldCarried: 0, waypoints: [],
  });
  expect(wallet).toEqual(before);
});

it('walks to a damaged house, spends wood on repairs and stops at full health', () => {
  const sim = settlement();
  const house = sim.spawnEntityAtTile('house', 0, 13, 8, true);
  const villager = sim.spawnEntityAtTile('villager', 0, 8, 9, true);
  const resources = sim.players.get(0)!.resources;
  const wood = resources.wood;
  house.hp -= 50;
  const repair: SimCommand = { type: 'repair', playerId: 0, entityIds: [villager.id], targetEntityId: house.id };
  sim.step([repair]);
  expect(villager).toMatchObject({ action: 'repairing', targetEntityId: house.id });
  expect([house.hp, resources.wood]).toEqual([house.maxHp - 50, wood]);
  until(sim, () => house.hp === house.maxHp && villager.action === 'idle', 180);
  expect(resources.wood).toBeLessThan(wood);
  expect(resources.wood).toBeGreaterThanOrEqual(wood - 3);
  house.hp -= 25;
  resources.wood = 0;
  sim.step([repair]);
  until(sim, () => villager.action === 'idle', 40);
  expect(house.hp).toBe(house.maxHp - 25);
});

it('shelters nearby workers and restores the original gathering and building jobs on the all-clear', () => {
  const sim = settlement();
  const tc = sim.spawnEntityAtTile('town_center', 0, 10, 10, true);
  const picker = sim.spawnEntityAtTile('villager', 0, 16, 12, true);
  const bush = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 17, 12, true);
  const builder = sim.spawnEntityAtTile('villager', 0, 9, 10, true);
  const distant = sim.spawnEntityAtTile('villager', 0, 29, 9, true);
  sim.step([
    { type: 'gather', playerId: 0, entityIds: [picker.id], resourceEntityId: bush.id },
    { type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: 'house', tileX: 7, tileY: 10 },
  ]);
  const site = sim.entities.get(builder.targetEntityId!)!;
  const bell = (ring: boolean) => sim.step([{ type: 'town_bell', playerId: 0, buildingId: tc.id, ring }]);
  bell(true);
  expect(tc.townBellActive).toBe(true);
  until(sim, () => tc.garrisonedIds.length === 2, 160);
  expect([picker.garrisonedInId, builder.garrisonedInId, distant.garrisonedInId]).toEqual([tc.id, tc.id, undefined]);
  const work = site.constructionWorkDone, food = bush.resourceRemaining!;
  bell(false);
  expect(tc.townBellActive).toBe(false);
  expect(tc.garrisonedIds).toHaveLength(0);
  expect(picker).toMatchObject({ action: 'gathering', gatherTargetId: bush.id });
  expect(builder).toMatchObject({ action: 'building', targetEntityId: site.id });
  until(sim, () => site.constructionWorkDone > work && bush.resourceRemaining! < food, 220);
});

it('pays for two automatic AI reseeds with one market lot of wood on a treeless map', () => {
  const sim = settlement(0);
  sim.aiControllers.clear(); // Isolate settlement rules from the AI reassigning this farmer.
  const owner = sim.players.get(0)!;
  expect(owner.autoReseedFarms).toBe(true);
  expect(sim.players.get(1)!.autoReseedFarms ?? false).toBe(false);
  sim.spawnEntityAtTile('market', 0, 8, 2, true);
  const farm = sim.spawnEntityAtTile('farm', 0, 6, 8, true);
  const farmer = sim.spawnEntityAtTile('villager', 0, 7, 9, true);
  const crop = sim.getDefForEntity(farm);
  owner.resources.wood = 0;
  owner.resources.gold = 100;
  sim.step([
    { type: 'market_trade', playerId: 0, action: 'buy', resource: 'wood', amount: 100 },
    { type: 'gather', playerId: 0, entityIds: [farmer.id], resourceEntityId: farm.id },
  ]);
  expect([owner.resources.gold, owner.resources.wood]).toEqual([0, 100]);
  const startingFood = owner.resources.food;
  for (let harvest = 1; harvest <= 2; harvest++) {
    farm.resourceRemaining = 1;
    until(sim, () => farm.resourceRemaining === crop.resourceNode!.initialAmount, 100);
    expect(owner.resources.wood).toBe(100 - harvest * crop.cost!.wood);
    expect(farmer).toMatchObject({ action: 'returning', carryAmount: 1, gatherTargetId: farm.id });
    expect(owner.resources.food).toBe(startingFood + harvest - 1);
    until(sim, () => farmer.action === 'gathering' && distMilli(farmer.x, farmer.y, farm.x, farm.y) <= 1100, 300);
    expect(farmer).toMatchObject({ gatherTargetId: farm.id, carryAmount: 0 });
    expect(owner.resources.food).toBe(startingFood + harvest);
  }
});

it('reseeds the working farm for its wood cost and toggles actual team passage through a gate', () => {
  const sim = settlement();
  const farm = sim.spawnEntityAtTile('farm', 0, 9, 9, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 10, 10, true);
  const gate = sim.spawnEntityAtTile('palisade_gate', 0, 15, 10, true);
  sim.spawnEntityAtTile('villager', 0, 14, 10, true);
  const owner = sim.players.get(0)!, wood = owner.resources.wood, def = sim.getDefForEntity(farm);
  const reseedCost = def.cost!.wood;
  const pass = (team: number) => sim.nav.isWalkable(15, 10, PassabilityDomain.LAND, team);
  farm.resourceRemaining = 1;
  sim.step([
    { type: 'toggle_auto_reseed', playerId: 0, enabled: true },
    { type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: farm.id },
  ]);
  expect(owner.autoReseedFarms).toBe(true);
  expect([gate.gateOpen, pass(0), pass(1)]).toEqual([true, true, false]);
  sim.step([{ type: 'toggle_gate_lock', playerId: 0, buildingId: gate.id, locked: true }]);
  expect([gate.gateLocked, gate.gateOpen, pass(0), pass(1)]).toEqual([true, false, false, false]);
  until(sim, () => owner.resources.wood < wood, 100);
  expect(owner.resources.wood).toBe(wood - reseedCost);
  expect(farm.resourceRemaining).toBe(def.resourceNode!.initialAmount);
  expect(worker).toMatchObject({ action: 'returning', carryAmount: 1, gatherTargetId: farm.id });
  const foodBeforeDelivery = owner.resources.food;
  until(sim, () => worker.action === 'gathering' && distMilli(worker.x, worker.y, farm.x, farm.y) <= 1100, 360);
  expect(owner.resources.food).toBe(foodBeforeDelivery + 1);
  expect(worker).toMatchObject({ action: 'gathering', gatherTargetId: farm.id });
  farm.resourceRemaining = 1;
  sim.step([
    { type: 'toggle_auto_reseed', playerId: 0, enabled: false },
    { type: 'toggle_gate_lock', playerId: 0, buildingId: gate.id, locked: false },
  ]);
  expect([gate.gateLocked, gate.gateOpen, pass(0), pass(1)]).toEqual([false, true, true, false]);
  sim.step([
    { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'ally' },
    { type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'ally' },
  ]);
  expect([pass(0), pass(1)]).toEqual([true, true]);
  sim.step([{ type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' }]);
  expect(pass(1)).toBe(false);
  until(sim, () => farm.action === 'dead', 100);
  expect(owner.resources.wood).toBe(wood - reseedCost);
});

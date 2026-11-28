import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID as gaia, type ResourceType, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { distMilli } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

// Keep production rules and prices. Short fixture timers and a single arrow damage channel isolate each effect.
const pack = structuredClone(BASE_CONTENT_PACK);
const civ = pack.civilizations.find(c => c.id === 'aegis_kingdom')!;
civ.modifiers = [];
civ.hooks = [];
civ.startingResources = { food: 5000, wood: 5000, gold: 5000, stone: 5000 };
const def = (id: string) => pack.entities.find(d => d.id === id)!;
def('town_center').combat!.weapons[0]!.damageByClass = { pierce: 20 };
def('villager').trainTicks = 50;
def('villager').gatherer!.carryCapacity = 100;
def('villager').gatherer!.gatherPerTickMilli.stone = 1000;
def('landmark_feudal_eco').buildTicks = 12;
pack.ages.find(a => a.id === 'feudal')!.advanceTicks = 3;
pack.techs.find(t => t.id === 'spec_heavy_phalanx')!.researchTicks = 3;
const registry = new ContentRegistry([pack]);

function trial(teams = [0, 1]) {
  const width = 40;
  const starts = [[6, 6], [33, 33], [2, 33]];
  return new SimEngine(registry, {
    seed: 78, map: {
      formatVersion: 1, id: 'm10a', name: 'M10A', seed: 78, templateId: 'open_plains', width, height: width,
      terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1), playerStarts: [], triggers: [],
      placements: teams.map((_, i) => ({ defId: 'town_center', ownerId: i, tileX: starts[i]![0]!, tileY: starts[i]![1]!, facingMilliDeg: 0 })),
    },
    players: teams.map((team, playerId) => ({ playerId, team, civId: civ.id, name: String(playerId), colorIndex: playerId, isAI: false })),
  });
}

function advance(sim: SimEngine, n: number) { for (let i = 0; i < n; i++) sim.step(); }
function living(sim: SimEngine, id: string, ownerId = 0) {
  return [...sim.entities.values()].filter(e => e.defId === id && e.ownerId === ownerId && e.action !== 'dead');
}
const attack = (unit: SimEntity, target: SimEntity): SimCommand =>
  ({ type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id });
const policy = (policyId: string, playerId = 0): SimCommand => ({ type: 'set_economic_policy', playerId, policyId });
const doctrine = (doctrineId: string, playerId = 0): SimCommand => ({ type: 'adopt_doctrine', playerId, doctrineId });
const kill = (e: SimEntity): SimCommand => ({ type: 'debug_kill_entities', playerId: 0, entityIds: [e.id] });
const setCargo = (cart: SimEntity, resource: ResourceType): SimCommand =>
  ({ type: 'set_trade_cargo', playerId: cart.ownerId, entityIds: [cart.id], resource });

it('counts a completed building only once across overlapping town centers and pays the tier in tax, arrows and training', () => {
  const sim = trial(), p = sim.players.get(0)!;
  const tc = living(sim, 'town_center')[0]!, plain = living(sim, 'town_center', 1)[0]!;
  tc.stance = plain.stance = 'no_attack';
  sim.spawnEntityAtTile('town_center', 0, 12, 4, true).stance = 'no_attack';
  sim.spawnEntityAtTile('house', 0, 22, 26, true);
  sim.spawnEntityAtTile('house', 0, 6, 11, false);
  sim.spawnEntityAtTile('house', 1, 5, 4, true);
  for (const [x, y] of [[2, 5], [7, 3], [10, 3]] as const) sim.spawnEntityAtTile('house', 0, x, y, true);
  advance(sim, 20);
  expect(p).toMatchObject({ prosperityScore: 6, prosperityTier: 1 });
  sim.spawnEntityAtTile('market', 0, 2, 8, true);
  sim.spawnEntityAtTile('monastery', 0, 12, 9, true);
  advance(sim, 20);
  expect(p).toMatchObject({ prosperityScore: 14, prosperityTier: 2 });
  sim.spawnEntityAtTile('university', 0, 8, 11, true);
  sim.spawnEntityAtTile('university', 0, 16, 7, true);
  expect(p).toMatchObject({ prosperityScore: 24, prosperityTier: 2 }); // Four distinct types.
  const last = sim.spawnEntityAtTile('mill', 0, 18, 3, true);
  const gold = p.resources.gold;
  sim.step([policy('mercantile')]);
  advance(sim, 19);
  expect(p).toMatchObject({ prosperityScore: 26, prosperityTier: 3 });
  expect(p.resources.gold - gold).toBe(20); // floor(16 × 1.25)
  const near = sim.spawnEntityAtTile('house', 1, 10, 7, true), far = sim.spawnEntityAtTile('house', 0, 37, 34, true);
  const train = (t: SimEntity): SimCommand => ({ type: 'train', buildingId: t.id, playerId: t.ownerId, unitDefId: 'villager', count: 1 });
  sim.step([attack(tc, near), attack(plain, far), train(tc), train(plain)]);
  advance(sim, 19);
  expect(near.maxHp - near.hp).toBe(far.maxHp - far.hp + 7); // 35% on a 20-damage arrow
  expect(tc.productionQueue[0]!.progressTicks).toBeGreaterThan(plain.productionQueue[0]!.progressTicks);
  sim.step([kill(last)]);
  expect(p).toMatchObject({ prosperityScore: 24, prosperityTier: 2 });
});

it('limits twelve houses to eight points and tier-one tax, and counts only two copies of another building type', () => {
  const sim = trial(), p = sim.players.get(0)!;
  const gold = p.resources.gold;
  for (const y of [2, 4, 12]) for (const x of [2, 4, 6, 8]) sim.spawnEntityAtTile('house', 0, x, y, true);
  advance(sim, 60);
  expect(p).toMatchObject({ prosperityScore: 8, prosperityTier: 1 });
  expect(p.resources.gold - gold).toBe(4);
  for (const y of [3, 6, 9]) sim.spawnEntityAtTile('market', 0, 11, y, true);
  expect(p).toMatchObject({ prosperityScore: 16, prosperityTier: 1 }); // Two distinct types.
  sim.spawnEntityAtTile('mill', 0, 6, 10, true);
  expect(p).toMatchObject({ prosperityScore: 18, prosperityTier: 2 });
});

it('rejects locked policies and doctrines and applies their costs, HP, repairs and market rules', () => {
  const sim = trial(), p = sim.players.get(0)!, q = sim.players.get(1)!;
  const fort = sim.spawnEntityAtTile('watch_tower', 0, 20, 9, true);
  const oldHp = fort.maxHp;
  fort.hp -= 20;
  const oldCost = p.resolvedDefs.get('archer')!.cost!.wood;
  expect(p.economicPolicyId).toBe('agrarian');
  sim.step([policy('missing'), policy('war_economy'), policy('mercantile')]);
  expect(p.economicPolicyId).toBe('war_economy');
  expect(p.resolvedDefs.get('archer')!.cost!.wood).toBe(Math.round(oldCost * .9));
  expect(p.policyCooldownTicks).toBe(599);
  advance(sim, 598);
  sim.step([policy('mercantile')]);
  expect(p.economicPolicyId).toBe('war_economy');
  sim.step([policy('mercantile')]);
  expect(p.economicPolicyId).toBe('mercantile');
  p.prestige = 100;
  sim.step([doctrine('fortress_engineers')]);
  expect(p.doctrineId).toBeUndefined();
  p.age = q.age = 'castle';
  q.prestige = 59;
  sim.step([doctrine('grand_guild_league', 1)]);
  expect(q.doctrineId).toBeUndefined();
  q.prestige = 60;
  sim.step([doctrine('fortress_engineers'), doctrine('grand_guild_league'), doctrine('grand_guild_league', 1)]);
  expect(p).toMatchObject({ doctrineId: 'fortress_engineers', prestige: 40 });
  expect(q).toMatchObject({ doctrineId: 'grand_guild_league', prestige: 0 });
  expect(sim.getRenderSnapshot(0).players.find(hud => hud.playerId === 0)).toMatchObject({
    doctrineId: p.doctrineId, economicPolicyId: p.economicPolicyId, policyCooldownTicks: p.policyCooldownTicks,
    prosperityScore: p.prosperityScore, prosperityTier: p.prosperityTier,
  });
  expect(fort.maxHp).toBe(Math.round(oldHp * 1.25));
  fort.hp = fort.maxHp - 20;
  advance(sim, 40);
  expect(fort.hp).toBe(fort.maxHp - 14);
  sim.spawnEntityAtTile('market', 0, 19, 15, true);
  sim.spawnEntityAtTile('market', 1, 29, 21, true);
  const sale: SimCommand = { type: 'market_trade', playerId: 0, action: 'sell', resource: 'wood', amount: 100 };
  const gold = p.resources.gold;
  sim.step([sale]);
  expect(p.resources.gold - gold).toBe(90);
  const qGold = q.resources.gold;
  sim.step([{ ...sale, playerId: 1, action: 'buy' }, { ...sale, playerId: 1, action: 'buy' }]);
  expect(qGold - q.resources.gold).toBe(200); // Each purchase at base 100 despite earlier market drift.
});

it('charges one physical foundation, frees its lock on destruction and grants the branch once at completion', () => {
  const sim = trial(), p = sim.players.get(0)!, tc = living(sim, 'town_center')[0]!;
  const worker = sim.spawnEntityAtTile('villager', 0, 14, 10, true);
  const legacy = { type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge: 'feudal', branchId: 'feudal_eco_charter' } as const;
  const siteOrder = { ...legacy, landmarkTile: { x: 15, y: 10 }, builderIds: [worker.id] };
  const id = 'landmark_feudal_eco', { food, wood } = p.resources;
  sim.step([siteOrder]);
  expect(p.resources.food).toBe(food);
  sim.spawnEntityAtTile('house', 0, 10, 5, true);
  sim.spawnEntityAtTile('mill', 0, 11, 1, true);
  sim.step([{ ...siteOrder, landmarkTile: { x: 6, y: 6 } }]);
  expect(p.resources.food).toBe(food);
  sim.step([siteOrder, { ...siteOrder, landmarkTile: { x: 16, y: 14 } }, legacy]);
  const site = living(sim, id)[0]!;
  expect(site).toMatchObject({ isComplete: false, landmarkAgeTarget: 'feudal', landmarkBranchId: legacy.branchId });
  expect(sim.getRenderSnapshot(0).entities.find(e => e.id === site.id)).toMatchObject({
    landmarkAgeTarget: 'feudal', landmarkBranchId: legacy.branchId,
  });
  const pendingHash = sim.computeStateHash();
  site.landmarkBranchId = 'feudal_war_hall';
  expect(sim.computeStateHash()).not.toBe(pendingHash);
  site.landmarkBranchId = legacy.branchId;
  expect(living(sim, id)).toHaveLength(1);
  expect(worker.targetEntityId).toBe(site.id);
  expect(tc.productionQueue).toHaveLength(0);
  const fee = registry.getAge('feudal').advanceCost.food;
  expect([p.resources.food, p.age]).toEqual([food - fee, 'dark']);
  sim.step([kill(site), siteOrder]);
  const retry = living(sim, id)[0]!;
  expect(retry.id).not.toBe(site.id);
  expect(p.resources.food).toBe(food - 2 * fee);
  for (let i = 0; i < 70 && !retry.isComplete; i++) sim.step();
  expect(retry.isComplete).toBe(true);
  expect(p).toMatchObject({ age: 'feudal', chosenAgeBranches: { feudal: legacy.branchId } });
  expect([living(sim, 'villager').length, p.resources.wood]).toEqual([3, wood + 150]);
  expect(sim.getRenderSnapshot(0).events.filter(e => e.type === 'age_advanced')).toHaveLength(1);
  // Observe a landmark pulse between town-tax payments.
  const nextPulse = (Math.floor(sim.tick / 40) + 1) * 40;
  const untaxedPulse = nextPulse % 60 === 0 ? nextPulse + 40 : nextPulse;
  advance(sim, untaxedPulse - sim.tick - 1);
  const beforePulse = p.resources.gold;
  sim.step();
  expect(p.resources.gold - beforePulse).toBe(3);
  const other = living(sim, 'town_center', 1)[0]!;
  sim.step([{ ...legacy, playerId: 1, buildingId: other.id }]);
  expect(other.productionQueue[0]?.kind).toBe('age');
  advance(sim, 2);
  expect(sim.players.get(1)!.age).toBe('feudal');
});

it('reserves an exclusive research group across queues, then keeps the lock after completion', () => {
  const sim = trial(), p = sim.players.get(0)!;
  p.age = 'castle';
  const a = sim.spawnEntityAtTile('blacksmith', 0, 11, 3, true), b = sim.spawnEntityAtTile('blacksmith', 0, 17, 3, true);
  const order: SimCommand = { type: 'research', playerId: 0, buildingId: a.id, techId: 'spec_heavy_phalanx' };
  const conflict = { ...order, buildingId: b.id, techId: 'spec_swift_raiders' };
  const gold = p.resources.gold;
  sim.step([order, conflict]);
  expect(a.productionQueue[0]?.id).toBe(order.techId);
  expect(b.productionQueue).toHaveLength(0);
  advance(sim, 2);
  sim.step([conflict]);
  expect(p.researchedTechIds.has(order.techId)).toBe(true);
  expect(b.productionQueue).toHaveLength(0);
  expect(p.resources.gold).toBe(gold - registry.getTech(order.techId).cost.gold);
});

it('harvests the same stone 80% faster from the rich quarry', () => {
  const sim = trial();
  const miners = ['stone_mine', 'rich_stone_mine'].map((id, i) => {
    const x = 13+i*10, node = sim.spawnEntityAtTile(id, gaia, x, 18, true);
    const worker = sim.spawnEntityAtTile('villager', 0, x+1, 18, true);
    return { worker, order: { type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: node.id } as const };
  });
  sim.step(miners.map(({ order }) => ({ ...order, entityIds: [...order.entityIds] })));
  const carried = () => miners.map(({ worker }) => worker.carryAmount * 1000 + worker.gatherAccumMilli);
  const before = carried();
  advance(sim, 10);
  expect(carried().map((n,i) => n - before[i]!)).toEqual([10_000, 18_000]);
});

it('places mirrored rich deposits and trade waystations on neutral ground around the oasis', () => {
  const map = generateStarterMap({ templateId: 'silk_road_oasis', width: 80, height: 80, seed: 78, playerCount: 4 });
  for (const id of ['rich_gold_mine', 'rich_stone_mine', 'trade_waystation']) {
    const pair = map.placements.filter(p => p.defId === id);
    expect(pair).toHaveLength(2);
    const [a, b] = pair, footprint = registry.getEntity(id).footprint;
    expect(a!.ownerId).toBe(gaia);
    expect(b).toMatchObject({ ownerId: gaia, tileX: map.width - (footprint.tilesX ?? 1) - a!.tileX,
      tileY: map.height - (footprint.tilesY ?? 1) - a!.tileY });
  }
});

it('allows one allied coalition to capture a waystation, contests it and transfers its sight and toll', () => {
  const sim = trial([0, 0, 2]), p = sim.players.get(0)!;
  const station = sim.spawnEntityAtTile('trade_waystation', gaia, 19, 16, true);
  const guard = (owner: number, x: number) => {
    const unit = sim.spawnEntityAtTile('militia', owner, x, 17, true);
    unit.stance = 'no_attack'; return unit;
  };
  const first = guard(0, 18), ally = guard(1, 20), enemy = guard(2, 21);
  advance(sim, 6);
  expect(station.waystationCaptureProgress ?? 0).toBe(0);
  sim.step([kill(enemy)]);
  expect(sim.getRenderSnapshot(0).entities.find(e => e.id === station.id)?.waystationCaptureProgress).toBe(.02);
  advance(sim, 49);
  expect(station.waystationOwnerId).toBe(0);
  expect(sim.getRenderSnapshot(0).entities.find(e => e.id === station.id)?.waystationOwnerId).toBe(0);
  const gold = p.resources.gold;
  sim.step([kill(first), kill(ally)]);
  advance(sim, 3);
  expect(p.resources.gold - gold).toBe(5);
  expect(sim.fog.isTileVisibleForPlayer(0, 24, 17)).toBe(true);
  guard(2, 21);
  advance(sim, 8);
  const defender = guard(0, 18);
  advance(sim, 4);
  expect(station).toMatchObject({ waystationOwnerId: 0, waystationCapturingPlayerId: 2, waystationCaptureProgress: 16 });
  sim.step([kill(defender)]);
  advance(sim, 41);
  expect(station.waystationOwnerId).toBe(2);
  expect(sim.fog.isTileVisibleForPlayer(0, 24, 17)).toBe(false);
  guard(0, 18);
  sim.step();
  expect([station.waystationOwnerId, station.waystationCaptureProgress]).toEqual([2, 100]);
});

it('freezes the claimant and progress during a standoff and decays abandoned neutral progress by two each tick', () => {
  const sim = trial();
  const station = sim.spawnEntityAtTile('trade_waystation', gaia, 19, 16, true);
  const first = sim.spawnEntityAtTile('militia', 0, 18, 17, true);
  first.stance = 'no_attack';
  const claim = () => [station.waystationCapturingPlayerId, station.waystationCaptureProgress];
  advance(sim, 8);
  expect(claim()).toEqual([0, 16]);
  const enemy = sim.spawnEntityAtTile('militia', 1, 21, 17, true);
  enemy.stance = 'no_attack';
  advance(sim, 4);
  expect(claim()).toEqual([0, 16]);
  sim.step([kill(enemy)]);
  expect(claim()).toEqual([0, 18]);
  sim.step([kill(first)]);
  expect(claim()).toEqual([0, 16]);
  advance(sim, 7);
  expect(claim()).toEqual([0, 2]);
  sim.step();
  expect(claim()).toEqual([undefined, 0]);
});

it('combines policy, doctrine and at most two waystations, unloads selected cargo and loots a returning cart', () => {
  const sim = trial(), p = sim.players.get(0)!;
  p.age = 'castle'; p.prestige = 60;
  const home = sim.spawnEntityAtTile('market', 0, 5, 19, true);
  const station = sim.spawnEntityAtTile('trade_waystation', gaia, 20, 19, true);
  for (const node of [station, sim.spawnEntityAtTile('trade_waystation', gaia, 25, 7, true),
    sim.spawnEntityAtTile('trade_waystation', gaia, 30, 12, true)]) node.waystationOwnerId = 0;
  sim.step([policy('mercantile'), doctrine('grand_guild_league')]);
  const base = Math.floor(distMilli(home.x, home.y, station.x, station.y) * 24 / 10_000);
  const full = Math.floor(base * (100+30+35+50)/100);
  for (const resource of ['wood', 'food', 'stone', 'gold'] as const) {
    const cart = sim.spawnEntityAtTile('trade_cart', 0, 19, 19, true);
    sim.step([setCargo(cart, resource), { type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: station.id }]);
    expect(cart.tradeLeg).toBe('to_home');
    if (resource === 'gold') {
      const foe = sim.spawnEntityAtTile('militia', 1, 18, 19, true);
      foe.x = cart.x - 700;
      cart.hp = 1;
      const gold = sim.players.get(1)!.resources.gold;
      sim.step([attack(foe, cart)]);
      expect(cart.action).toBe('dead');
      expect(sim.players.get(1)!.resources.gold - gold).toBe(Math.floor(full / 2));
    } else {
      const before = p.resources[resource];
      // Skip only the drive back. The engine still has to detect arrival and credit the selected cargo once.
      cart.x = home.x - 1800; cart.y = home.y; cart.waypoints = [];
      sim.step();
      expect(p.resources[resource] - before).toBe(resource === 'stone' ? Math.floor(full * .75) : full);
      expect(cart.tradeGoldCarried).toBe(0);
      sim.step([kill(cart)]);
    }
  }
});

it('promotes on kills 2/5/10 and applies a single four-tile allied commander aura', () => {
  const sim = trial([0,0,2]), hero = sim.spawnEntityAtTile('militia', 0, 16, 17, true);
  let hp = hero.maxHp;
  for (let kills = 1; kills <= 10; kills++) {
    const victim = sim.spawnEntityAtTile('militia', 2, 17, 17, true);
    victim.x = hero.x + 650;
    victim.hp = 1; hero.attackCooldownTicks = 0;
    sim.step([attack(hero, victim)]);
    if ([2,5,10].includes(kills)) hp = Math.floor(hp * 115 / 100);
    expect([hero.killCount, hero.veteranRank ?? 0, hero.maxHp]).toEqual([kills, kills < 2 ? 0 : kills < 5 ? 1 : kills < 10 ? 2 : 3, hp]);
  }
  const target = sim.spawnEntityAtTile('militia', 2, 17, 17, true);
  target.x = hero.x + 650;
  target.stance = 'no_attack'; target.facingMilliDeg = 180_000;
  hero.attackCooldownTicks = 0;
  sim.step([attack(hero, target)]);
  const raw = sim.getDefForEntity(hero).combat!.weapons[0]!.damageByClass.melee!;
  expect(target.maxHp - target.hp).toBe(Math.round((raw+2)*1.15) - (sim.getDefForEntity(target).health!.armorByClass.melee ?? 0));
  const strike = (x: number) => {
    const unit = sim.spawnEntityAtTile('militia', 1, x, 17, true), enemy = sim.spawnEntityAtTile('militia', 2, x, 18, true);
    enemy.y = unit.y + 650;
    sim.step([attack(unit, enemy)]);
    return unit.attackCooldownTicks;
  };
  const base = sim.getDefForEntity(hero).combat!.weapons[0]!.reloadTicks;
  expect(strike(20)).toBe(Math.round(base * .92));
  sim.spawnEntityAtTile('militia', 0, 18, 16, true).veteranRank = 3;
  expect(strike(19)).toBe(Math.round(base * .92));
  expect(strike(25)).toBe(base);
});

it('replays M10A commands and hashes pending capture and selected cargo', () => {
  function replaySetup() {
    const sim = trial(), cart = sim.spawnEntityAtTile('trade_cart', 0, 13, 14, true);
    const station = sim.spawnEntityAtTile('trade_waystation', gaia, 16, 14, true);
    sim.spawnEntityAtTile('militia', 0, 16, 16, true);
    const p = sim.players.get(0)!; p.age = 'castle'; p.prestige = 60;
    return { sim, cart, station };
  }
  const live = replaySetup();
  live.sim.step([policy('mercantile'), doctrine('grand_guild_league'), setCargo(live.cart, 'wood')]);
  advance(live.sim, 12);
  expect(live.sim.getRenderSnapshot(0).entities.find(e => e.id === live.cart.id)?.tradeCargoResource).toBe('wood');
  const hash = live.sim.computeStateHash(), replay = replaySetup(), log = live.sim.exportReplay();
  for (let t = 0; t < live.sim.tick; t++) replay.sim.step(log.commandLog.find(frame => frame.tick === t)?.commands);
  expect(replay.sim.computeStateHash()).toBe(hash);
  replay.cart.tradeCargoResource = 'stone';
  expect(replay.sim.computeStateHash()).not.toBe(hash);
  replay.cart.tradeCargoResource = 'wood'; replay.station.waystationCapturingPlayerId = 1;
  expect(replay.sim.computeStateHash()).not.toBe(hash);
});

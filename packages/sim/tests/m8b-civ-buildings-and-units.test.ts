import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
import { StarterAIController } from '../src/ai/starter-ai.js';
import { SimEngine, computeArmorClassDamage, type SimEntity } from '../src/index.js';

const pack = structuredClone(BASE_CONTENT_PACK);
// Measure the building auras against the fixture's base gathering rates.
pack.economicPolicies = [];
const definition = (id: string) => pack.entities.find(d => d.id === id)!;
// Shorten work cycles, retaining the real command, docking, gathering and production phases.
definition('barracks').buildTicks = 96;
definition('house').buildTicks = 1800;
definition('militia').trainTicks = 100;
const gatherer = definition('villager').gatherer!;
Object.assign(gatherer.gatherPerTickMilli, { food: 1000, gold: 1000, stone: 1000 });
gatherer.carryCapacity = 100;
const demolisher = structuredClone(definition('petard'));
demolisher.id = 'test_demolisher';
// A nonlethal blast leaves both victims available for the second-tick assertion.
const blast = { melee: 18, building: 70, wall: 30 };
demolisher.combat!.weapons[0]!.damageByClass = blast;
pack.entities.push(demolisher);
pack.entities.push({ ...definition('archer'), id: 'test_sapper', canBuildTags: ['outpost'] });
pack.entities.push({ ...definition('house'), id: 'test_mint', buildingAura: {
  radiusTiles: 12, passiveGoldPer40Ticks: 2, goldPerNearbyHouse: 1, goldPerNearbyDistinctBuilding: 1,
}, tags: ['building'] });
// Isolate the cistern's network from its owner's separate civilization-wide healing hook.
pack.civilizations.find(c => c.id === 'aurelian_empire')!.hooks = [];
definition('ovoo_pasture').buildingAura!.spawnIntervalTicks = 20;
definition('ovoo_pasture').buildingAura!.spawnMaxNearby = 2;
const registry = new ContentRegistry([pack]);

function field(civs = ['aegis_kingdom'], teams = civs.map((_, i) => i)) {
  const size = 48;
  const sim = new SimEngine(registry, { seed: 51, map: {
    formatVersion: 1, id: 'm8b', name: 'M8B', templateId: 'open_plains', seed: 51,
    width: size, height: size, terrain: Array(size * size).fill('grass'),
    elevation: Array(size * size).fill(1), playerStarts: [], placements: [], triggers: [],
  }, players: civs.map((civId, i) => ({
    playerId: i, civId, name: civId, team: teams[i]!, colorIndex: i, isAI: false,
  })) });
  for (const p of sim.players.values()) {
    const tc = sim.spawnEntityAtTile('town_center', p.playerId, p.playerId === 1 ? 41 : 1,
      p.playerId === 0 ? 1 : 41, true);
    tc.stance = 'no_attack';
    p.populationCap = sim.getDefForEntity(tc).populationProvided;
    Object.assign(p.resources, { food: 3000, wood: 3000, gold: 3000, stone: 3000 });
  }
  return sim;
}

const entities = (sim: SimEngine, id: string) => [...sim.entities.values()].filter(e => e.defId === id && e.action !== 'dead');
const build = (unit: SimEntity, defId: string, x: number, y: number): SimCommand => ({
  type: 'build', playerId: unit.ownerId, builderIds: [unit.id], buildingDefId: defId, tileX: x, tileY: y,
});
const train = (host: SimEntity, unitDefId: string): SimCommand => ({
  type: 'train', playerId: host.ownerId, buildingId: host.id, unitDefId, count: 1,
});
const gather = (worker: SimEntity, target: SimEntity): SimCommand => ({
  type: 'gather', playerId: worker.ownerId, entityIds: [worker.id], resourceEntityId: target.id,
});
function step(sim: SimEngine, count: number) {
  for (let t = 0; t < count; t++) sim.step();
}

describe('M8B declarations through simulation commands', () => {
  it('reserves unique sites and extended units for their owner and restricts early training to a declared producer', () => {
    const sim = field(['ironforge_guild', 'solaris_dominion']);
    const smith = sim.spawnEntityAtTile('villager', 0, 12, 12, true);
    const runner = sim.spawnEntityAtTile('villager', 1, 30, 30, true);
    const barracks = [0, 1].map(i => sim.spawnEntityAtTile('barracks', i, 5 + 24 * i, 9, true));
    sim.step([0, 1].map(playerId => ({ type: 'debug_set_age', playerId, age: 'feudal' })));
    const balances = { ...sim.players.get(0)!.resources };
    sim.step([build(smith, 'sun_pyramid', 14, 12), train(barracks[0]!, 'eagle_scout')]);
    expect(sim.players.get(0)!.resources).toEqual(balances);
    expect(entities(sim, 'sun_pyramid')).toHaveLength(0);
    expect(barracks[0]!.productionQueue).toHaveLength(0);
    sim.step([build(runner, 'sun_pyramid', 32, 30), train(barracks[1]!, 'eagle_scout')]);
    expect(entities(sim, 'sun_pyramid').map(e => e.ownerId)).toEqual([1]);
    expect(barracks[1]!.productionQueue[0]?.id).toBe('eagle_scout');
    const foundry = sim.spawnEntityAtTile('steam_foundry', 0, 10, 20, true);
    const arsenal = sim.spawnEntityAtTile('arsenal', 0, 18, 20, true);
    sim.step([train(foundry, 'hand_cannoneer')]);
    expect(foundry.productionQueue).toHaveLength(0);
    sim.step([{ type: 'debug_set_age', playerId: 0, age: 'castle' },
      train(arsenal, 'hand_cannoneer'), train(foundry, 'hand_cannoneer')]);
    expect(arsenal.productionQueue).toHaveLength(0);
    expect(foundry.productionQueue[0]?.id).toBe('hand_cannoneer');
  });

  it('walks a field engineer to an allowed site, completes it, and honors per-unit build tags', () => {
    const sim = field(['frostwolf_jarldom', 'aegis_kingdom']);
    const engineer = sim.spawnEntityAtTile('militia', 0, 8, 16, true);
    const foreign = sim.spawnEntityAtTile('militia', 1, 31, 35, true);
    const specialist = sim.spawnEntityAtTile('test_sapper', 1, 30, 25, true);
    sim.step([build(engineer, 'house', 15, 12), build(foreign, 'barracks', 32, 32)]);
    expect(entities(sim, 'house')).toHaveLength(0);
    expect(entities(sim, 'barracks')).toHaveLength(0);
    sim.step([build(engineer, 'barracks', 16, 16), build(specialist, 'outpost', 32, 25)]);
    const site = entities(sim, 'barracks')[0]!;
    expect(site).toMatchObject({ ownerId: 0, constructionWorkDone: 0, isComplete: false });
    expect(specialist).toMatchObject({ action: 'building', targetEntityId: entities(sim, 'outpost')[0]?.id });
    for (let t = 0; t < 200 && !site.isComplete; t++) sim.step();
    expect(site.isComplete).toBe(true);
    expect(engineer.x).toBeGreaterThan(14_000);
  });

  it('detonates a renamed melee weapon once, applying each victim’s armor and sparing allies', () => {
    const sim = field(['aegis_kingdom', 'aegis_kingdom', 'aegis_kingdom'], [0, 1, 0]);
    const bomb = sim.spawnEntityAtTile('test_demolisher', 0, 19, 20, true);
    const wall = sim.spawnEntityAtTile('stone_wall', 1, 20, 20, true);
    bomb.x = wall.x - 900;
    const victim = sim.spawnEntityAtTile('militia', 1, 21, 20, true);
    const ally = sim.spawnEntityAtTile('villager', 2, 20, 21, true);
    const outside = sim.spawnEntityAtTile('villager', 1, 22, 20, true);
    for (const unit of [victim, ally, outside]) unit.stance = 'no_attack';
    const damage = (target: SimEntity) => computeArmorClassDamage(blast, sim.getDefForEntity(target).health!.armorByClass, 1, 1);
    const wallHit = damage(wall), infantryHit = damage(victim);
    expect(wallHit).toBeGreaterThan(infantryHit);
    sim.step([{ type: 'attack_target', playerId: 0, entityIds: [bomb.id], targetEntityId: wall.id }]);
    expect(bomb).toMatchObject({ hp: 0, action: 'dead' });
    expect([wall.maxHp - wall.hp, victim.maxHp - victim.hp]).toEqual([wallHit, infantryHit]);
    expect([ally.hp, outside.hp]).toEqual([ally.maxHp, outside.maxHp]);
    expect(sim.getRenderSnapshot(0).events.filter(e => e.type === 'entity_died' && e.entityId === bomb.id)).toHaveLength(1);
    step(sim, 3);
    expect([wall.maxHp - wall.hp, victim.maxHp - victim.hp]).toEqual([wallHit, infantryHit]);
  });

  it('takes a domestic shipment home and refuses an ordinary friendly market as its destination', () => {
    const sim = field(['crescent_sultanate']);
    const home = sim.spawnEntityAtTile('market', 0, 6, 18, true);
    const other = sim.spawnEntityAtTile('market', 0, 32, 18, true);
    const bazaar = sim.spawnEntityAtTile('caravanserai_palace', 0, 17, 18, true);
    const cart = sim.spawnEntityAtTile('trade_cart', 0, 9, 19, true);
    const send = (market: SimEntity) => sim.step([{ type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: market.id }]);
    send(other);
    expect(cart.tradeRemoteMarketId).toBeUndefined();
    send(bazaar);
    expect(cart).toMatchObject({ tradeHomeMarketId: home.id, tradeRemoteMarketId: bazaar.id });
    const gold = sim.players.get(0)!.resources.gold;
    for (let i = 0; i < 400 && cart.tradeLeg !== 'to_home'; i++) sim.step();
    const shipment = cart.tradeGoldCarried ?? 0;
    expect(shipment).toBeGreaterThan(0);
    for (let i = 0; i < 400 && cart.tradeLeg === 'to_home'; i++) sim.step();
    expect(sim.players.get(0)!.resources.gold).toBe(gold + shipment);
  });
});

describe('M8B building auras', () => {
  it('counts completed network copies across the map, caps at five, and applies healing only in range', () => {
    const sim = field(['aurelian_empire', 'aegis_kingdom']);
    const near = sim.spawnEntityAtTile('house', 0, 14, 12, true);
    const far = sim.spawnEntityAtTile('house', 0, 22, 12, true);
    const enemy = sim.spawnEntityAtTile('house', 1, 14, 15, true);
    for (const house of [near, far, enemy]) house.hp = 100;
    sim.spawnEntityAtTile('aqueduct_cistern', 0, 10, 12, true);
    sim.spawnEntityAtTile('aqueduct_cistern', 0, 28, 27, true);
    sim.spawnEntityAtTile('aqueduct_cistern', 0, 28, 30, false);
    sim.spawnEntityAtTile('aqueduct_cistern', 1, 28, 34, true);
    step(sim, 39);
    expect(near.hp).toBe(100);
    sim.step();
    expect([near.hp, far.hp, enemy.hp]).toEqual([110, 100, 100]);
    for (const x of [5, 9, 13, 17]) sim.spawnEntityAtTile('aqueduct_cistern', 0, x, 33, true);
    step(sim, 40);
    expect([near.hp, far.hp, enemy.hp]).toEqual([126, 100, 100]);
  });

  it('boosts actual farm harvests and pays a tithe only on food deposited from a covered farm', () => {
    const sim = field();
    const granary = sim.spawnEntityAtTile('granary', 0, 14, 12, true);
    sim.spawnEntityAtTile('chapter_house', 0, 15, 16, true);
    const farm = sim.spawnEntityAtTile('farm', 0, 10, 13, true);
    const other = sim.spawnEntityAtTile('farm', 0, 25, 14, true);
    const workers = [farm, other].map(f => sim.spawnEntityAtTile('villager', 0, f.tileX! + 1, f.tileY! + 1, true));
    sim.step([gather(workers[0]!, farm), gather(workers[1]!, other)]);
    step(sim, 14);
    const before = workers.map(w => w.carryAmount);
    step(sim, 40);
    const harvest = workers.map((w, i) => w.carryAmount - before[i]!);
    expect(harvest[0]).toBeGreaterThanOrEqual(45);
    expect(harvest[1]).toBe(36);
    const wallet = sim.players.get(0)!.resources, gold = wallet.gold;
    const mill = sim.spawnEntityAtTile('mill', 0, 22, 14, true);
    const bush = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 12, 19, true);
    // Redirect both partial loads before any work on the new node. Cargo keeps its harvest origin.
    const [near, far] = [workers[0]!, workers[1]!];
    const nearLoad = near.carryAmount, farLoad = far.carryAmount, food = wallet.food;
    sim.step([gather(near, bush), gather(near, granary),
      { type: 'stop', playerId: 0, entityIds: [far.id] }]);
    for (let t = 0; t < 140 && wallet.food === food; t++) sim.step();
    expect(wallet.food).toBe(food + nearLoad);
    expect(wallet.gold).toBe(gold + 3);
    sim.step([gather(far, farm), gather(far, mill)]);
    for (let t = 0; t < 140 && wallet.food === food + nearLoad; t++) sim.step();
    expect(wallet.food).toBe(food + nearLoad + farLoad);
    expect(wallet.gold).toBe(gold + 3);
  });

  it('speeds nearby mining, construction and military training at a foundry', () => {
    const sim = field(['ironforge_guild']);
    sim.spawnEntityAtTile('steam_foundry', 0, 14, 16, true);
    const mines = [19, 32].map(x => sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, x, 17, true));
    const miners = mines.map(m => sim.spawnEntityAtTile('villager', 0, m.tileX! - 1, 17, true));
    const producers = [12, 32].map(x => sim.spawnEntityAtTile('barracks', 0, x, 12, true));
    const builders = [17, 30].map(x => sim.spawnEntityAtTile('villager', 0, x, 20, true));
    sim.step([gather(miners[0]!, mines[0]!), gather(miners[1]!, mines[1]!),
      ...producers.map(b => train(b, 'militia')), ...builders.map(w => build(w, 'house', Math.floor(w.x / 1000), 21))]);
    step(sim, 38);
    const start = miners.map(w => w.carryAmount * 1000 + w.gatherAccumMilli);
    step(sim, 20);
    const mined = miners.map((w, i) => w.carryAmount * 1000 + w.gatherAccumMilli - start[i]!);
    expect(mined[0]!).toBeGreaterThan(mined[1]!);
    expect(mined[1]!).toBeGreaterThan(0);
    const houses = entities(sim, 'house');
    expect(houses[0]!.constructionWorkDone).toBeGreaterThan(houses[1]!.constructionWorkDone);
    expect(houses[1]!.constructionWorkDone).toBeGreaterThan(0);
    step(sim, 26);
    expect(producers[0]!.productionQueue).toHaveLength(0);
    expect(producers[1]!.productionQueue[0]?.id).toBe('militia');
  });

  it('uses periodic income caps and counts distinct completed building types once', () => {
    const sim = field();
    sim.spawnEntityAtTile('test_mint', 0, 20, 20, true);
    const wallet = sim.players.get(0)!.resources;
    const before = wallet.gold;
    step(sim, 39);
    expect(wallet.gold).toBe(before);
    sim.step();
    const passive = wallet.gold - before;
    expect(passive).toBeGreaterThanOrEqual(2);
    for (let i = 0; i < 12; i++) {
      sim.spawnEntityAtTile('house', 0, 16 + i % 4 * 3, 12 + Math.floor(i / 4) * 3, true);
    }
    sim.spawnEntityAtTile('barracks', 0, 13, 24, false);
    sim.spawnEntityAtTile('mill', 0, 43, 35, true);
    const prior = wallet.gold;
    step(sim, 40);
    expect(wallet.gold - prior).toBe(passive + 10 + 1);
  });

  it('heals only friendly infantry, buffs attacks in range and grants prestige on its own clock', () => {
    const sim = field(['aegis_kingdom', 'aegis_kingdom']);
    sim.spawnEntityAtTile('mead_hall', 0, 10, 12, true);
    sim.spawnEntityAtTile('sun_pyramid', 0, 32, 23, true);
    const soldier = sim.spawnEntityAtTile('knight', 0, 14, 14, true);
    const control = sim.spawnEntityAtTile('knight', 0, 24, 14, true);
    const enemies = [15, 25].map((x, i) => {
      const unit = sim.spawnEntityAtTile('militia', 1, x, 14, true);
      unit.x = (i === 0 ? soldier : control).x + 750;
      return unit;
    });
    const patient = sim.spawnEntityAtTile('militia', 0, 10, 17, true);
    for (const u of [patient, ...enemies, soldier, control]) u.stance = 'no_attack';
    const hits = (units: SimEntity[]) => units.map((u, i): SimCommand => ({
      type: 'attack_target', playerId: 0, entityIds: [u.id], targetEntityId: enemies[i]!.id,
    }));
    sim.step(hits([soldier, control]));
    expect(enemies[0]!.hp).toBeLessThan(enemies[1]!.hp);
    patient.hp = soldier.hp = 15;
    step(sim, 38);
    expect(patient.hp).toBe(15);
    sim.step();
    expect([patient.hp, soldier.hp]).toEqual([18, 15]);
    const owner = sim.players.get(0)!, prestige = owner.prestige ?? 0;
    step(sim, 19);
    expect(owner.prestige ?? 0).toBe(prestige);
    sim.step();
    expect(owner.prestige! - sim.players.get(1)!.prestige!).toBe(2);
  });

  it('spawns owned animals only on legal perimeter tiles, up to the nearby herd limit', () => {
    const sim = field(['steppe_khanate']);
    const pasture = sim.spawnEntityAtTile('ovoo_pasture', 0, 16, 16, true);
    step(sim, 19);
    expect(entities(sim, 'sheep')).toHaveLength(0);
    step(sim, 61);
    const herd = entities(sim, 'sheep');
    expect(herd).toHaveLength(2);
    for (const animal of herd) {
      expect(animal.ownerId).toBe(0);
      const tx = Math.floor(animal.x / 1000), ty = Math.floor(animal.y / 1000);
      expect(sim.nav.isWalkable(tx, ty, PassabilityDomain.LAND)).toBe(true);
      expect(Math.max(Math.abs(animal.x - pasture.x), Math.abs(animal.y - pasture.y))).toBeLessThanOrEqual(2500);
    }
  });
});

it('plans each civilization’s own signature building from its declared early roster', () => {
  // The funded opening can put all twelve villagers on ordinary buildings first.
  // Allow one opening yard its solo construction time, then two decisions to reassign its crew.
  const yardWork = Math.max(definition('stable').buildTicks, definition('archery_range').buildTicks);
  const budget = Math.ceil(yardWork / gatherer.buildPowerPerTick) + 2 * DIFFICULTIES.hard.cadence;
  for (const civ of registry.civilizations.values()) {
    const sim = field([civ.id]);
    const ai = new StarterAIController('hard', registry);
    sim.spawnEntityAtTile('house', 0, 5, 8, true);
    sim.spawnEntityAtTile('barracks', 0, 11, 2, true);
    for (let i = 0; i < 12; i++) sim.spawnEntityAtTile('villager', 0, 7 + i % 4, 9 + Math.floor(i / 4), true);
    sim.step([{ type: 'debug_set_age', playerId: 0, age: 'feudal' }]);
    const built = new Set<string>();
    for (let i = 0; i < budget && !built.has(civ.uniqueBuildingId!); i++) {
      const commands = sim.tick % DIFFICULTIES.hard.cadence === 0 ? ai.decide(sim.getPlayerView(0)) : [];
      for (const cmd of commands) {
        if (cmd.type === 'build') built.add(cmd.buildingDefId);
      }
      sim.step(commands);
    }
    expect(built.has(civ.uniqueBuildingId!), civ.id).toBe(true);
    expect(entities(sim, civ.uniqueBuildingId!).length, civ.id).toBeGreaterThan(0);
    expect([...built].filter(id => registry.getEntity(id).tags.includes('unique_building'))).toEqual([civ.uniqueBuildingId]);
  }
});

import { expect, it } from 'vitest';
import {
  GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, SIM_TPS, type MapDocument, type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import type { SimEntity, SimInitConfig } from '../src/types.js';
import { paidBuildCost } from '../src/systems/civ-hooks.js';

const width = 44;
const pack = structuredClone(BASE_CONTENT_PACK);
const civ = pack.civilizations.find(c => c.id === 'aegis_kingdom')!;
civ.modifiers = [];
civ.hooks = [
  { id: 'paid_landmark', event: 'onBuildingComplete', params: { refundPercent: 20 } },
  { id: 'infantry_spoils', event: 'onKill', params: { victimKind: 'unit', everyNKills: 2, gold: 13, attackBuffPct: 15, buffTicks: 80 } },
  { id: 'siege_spoils', event: 'onKill', params: { victimKind: 'building', excludeTags: ['wall', 'stakes'], wood: 7 } },
];
const archerDef = pack.entities.find(e => e.id === 'archer')!;
archerDef.combat!.aggroRangeMilli = 4000;
archerDef.combat!.weapons[0]!.usesBallistics = false;
pack.entities.find(e => e.id === 'landmark_feudal_eco')!.buildTicks = 20;
for (const id of ['ballistics', 'fletching']) pack.techs.find(t => t.id === id)!.researchTicks = 1;
const registry = new ContentRegistry([pack]);

function arena(teams = [0, 1], options: Partial<SimInitConfig> = {}, paint?: (map: MapDocument) => void) {
  const map: MapDocument = {
    formatVersion: 1, id: 'm24', templateId: 'open_plains', name: 'M24', seed: 208, width, height: width,
    terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(0),
    playerStarts: [], triggers: [], placements: [],
  };
  paint?.(map);
  const sim = new SimEngine(registry, { seed: 208, map,
    players: teams.map((team, playerId) => ({ playerId, team, name: String(playerId), civId: civ.id, colorIndex: playerId, isAI: false })),
    ...options });
  for (const p of sim.players.values()) {
    p.resources = { food: 4000, wood: 4000, gold: 4000, stone: 4000 };
    sim.spawnEntityAtTile('town_center', p.playerId, p.playerId === 0 ? 1 : 38, p.playerId === 1 ? 38 : 1, true).stance = 'no_attack';
  }
  return sim;
}
function step(sim: SimEngine, ticks: number) { for (let i = 0; i < ticks; i++) sim.step(); }
function until(sim: SimEngine, done: () => boolean, limit = 100) {
  for (let i = 0; i < limit && !done(); i++) sim.step();
  expect(done()).toBe(true);
}
const attack = (u: SimEntity, t: SimEntity): SimCommand =>
  ({ type: 'attack_target', playerId: u.ownerId, entityIds: [u.id], targetEntityId: t.id });
const move = (u: SimEntity, x: number, y: number): SimCommand =>
  ({ type: 'move', playerId: u.ownerId, entityIds: [u.id], target: { x: x * 1000 + 500, y: y * 1000 + 500 } });
const build = (u: SimEntity, id: string, x: number, y: number): SimCommand =>
  ({ type: 'build', playerId: u.ownerId, builderIds: [u.id], buildingDefId: id, tileX: x, tileY: y });
const shots = (sim: SimEngine, source: SimEntity) => sim.projectiles.filter(p => p.sourceEntityId === source.id);

it('distinguishes unaimed, researched and intrinsically led shots on a crossing rider', () => {
  function fire(mode: 'plain' | 'research' | 'weapon', moving: boolean) {
    const sim = arena(), p = sim.players.get(0)!;
    if (mode === 'research') p.researchedTechIds.add('ballistics');
    if (mode === 'weapon') {
      const equipped = structuredClone(p.resolvedDefs.get('archer')!);
      equipped.combat!.weapons[0]!.usesBallistics = true;
      p.resolvedDefs.set(equipped.id, equipped);
    }
    const archer = sim.spawnEntityAtTile('archer', 0, 12, 15, true);
    const rider = sim.spawnEntityAtTile('scout_cavalry', 1, 17, 15, true);
    rider.stance = archer.stance = 'no_attack';
    if (moving) { sim.step([move(rider, 17, 36)]); step(sim, 3); }
    sim.step([attack(archer, rider)]);
    const shot = shots(sim, archer)[0]!;
    expect(shot).toBeDefined();
    const lead = shot.targetY - rider.y;
    step(sim, shot.totalTicks);
    return { damage: rider.maxHp - rider.hp, lead };
  }
  expect(fire('plain', false).damage).toBeGreaterThan(0);
  expect(fire('plain', true).damage).toBe(0);
  for (const mode of ['research', 'weapon'] as const) {
    const result = fire(mode, true);
    expect(result.lead).toBeGreaterThan(0);
    expect(result.damage).toBeGreaterThan(0);
  }
});

it('applies 40 HP per simulation minute to injured berserkers and caps regeneration at maximum HP', () => {
  const sim = arena(), unit = sim.spawnEntityAtTile('frost_berserker', 0, 14, 15, true);
  unit.hp -= 4;
  const interval = SIM_TPS * 60 / 40;
  step(sim, interval * 3);
  expect(unit.hp).toBe(unit.maxHp - 1);
  step(sim, interval * 2);
  expect(unit.hp).toBe(unit.maxHp);
});

it('deploys a packed trebuchet before firing and holds its position while repacking for a march', () => {
  const sim = arena(), siege = sim.spawnEntityAtTile('trebuchet', 0, 12, 18, true);
  const target = sim.spawnEntityAtTile('house', 1, 22, 18, true);
  sim.step([attack(siege, target)]);
  step(sim, 3);
  expect(shots(sim, siege)).toHaveLength(0);
  until(sim, () => shots(sim, siege).length > 0, 24);
  const start = siege.x;
  sim.step([move(siege, 5, 18)]);
  step(sim, 2);
  expect(siege.x).toBe(start);
  until(sim, () => siege.x < start, 28);
});

it('automatically fires into the extra tile from fletching on a weapon whose base aggro is shorter', () => {
  const sim = arena(), p = sim.players.get(0)!;
  p.age = 'feudal';
  const smith = sim.spawnEntityAtTile('blacksmith', 0, 7, 6, true);
  const bow = sim.spawnEntityAtTile('archer', 0, 12, 20, true), enemy = sim.spawnEntityAtTile('militia', 1, 19, 20, true);
  bow.stance = 'stand_ground'; enemy.stance = 'no_attack';
  step(sim, 3);
  expect(shots(sim, bow)).toHaveLength(0);
  sim.step([{ type: 'research', playerId: 0, buildingId: smith.id, techId: 'fletching' }]);
  until(sim, () => p.researchedTechIds.has('fletching'), 4);
  until(sim, () => shots(sim, bow).some(s => s.targetEntityId === enemy.id), 8);
});

it('removes a defeated king’s towers, gate, garrison and shared sight and frees the original relic', () => {
  const sim = arena([0, 1, 1], { victoryMode: 'regicide' });
  const kings = [0, 1, 2].map((id) => sim.spawnEntityAtTile('king', id, 5 + 15 * id, 6, true));
  const tower = sim.spawnEntityAtTile('watch_tower', 1, 12, 30, true);
  const gate = sim.spawnEntityAtTile('stone_gate', 1, 14, 30, true);
  const home = sim.spawnEntityAtTile('monastery', 1, 10, 30, true);
  const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 10, 30, true);
  const garrison = sim.spawnEntityAtTile('archer', 1, 12, 30, true);
  garrison.garrisonedInId = tower.id; tower.garrisonedIds.push(garrison.id);
  relic.garrisonedInId = home.id; home.relicCount = 1;
  step(sim, 2);
  expect(sim.fog.isTileVisibleForPlayer(2, 13, 30)).toBe(true);
  sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [kings[1]!.id] }]);
  expect(sim.players.get(1)!.defeated).toBe(true);
  expect([tower, gate, home, garrison].map(e => e.action)).toEqual(Array(4).fill('dead'));
  expect(sim.nav.isWalkable(14, 30, PassabilityDomain.LAND, 0)).toBe(true);
  expect(relic.garrisonedInId).toBeUndefined();
  expect(sim.entities.roster.relics.filter(e => e.hp > 0).map(e => e.id)).toEqual([relic.id]);
  expect(sim.fog.isTileVisibleForPlayer(2, 13, 30)).toBe(false);
});

it('rejects conversion of a loaded enemy transport', () => {
  const sim = arena([0, 1], {}, map => {
    for (let y = 8; y <= 30; y++) for (let x = 15; x < 28; x++) map.terrain[y * width + x] = 'deep_water';
  });
  const monk = sim.spawnEntityAtTile('monk', 0, 14, 17, true);
  const ship = sim.spawnEntityAtTile('transport_ship', 1, 16, 17, true);
  const passenger = sim.spawnEntityAtTile('king', 1, 16, 17, true);
  passenger.garrisonedInId = ship.id; ship.garrisonedIds.push(passenger.id);
  sim.step([attack(monk, ship)]);
  expect(monk.convertTargetId).toBeUndefined();
  step(sim, 100);
  expect(ship.ownerId).toBe(1);
  expect(passenger.garrisonedInId).toBe(ship.id);
});

it.each(['farm', 'field_stakes'])('rejects overlapping %s foundations without charging twice', id => {
  const sim = arena(), player = sim.players.get(0)!;
  player.age = 'imperial';
  const builder = sim.spawnEntityAtTile(id === 'farm' ? 'villager' : 'militia', 0, 15, 12, true);
  const order = build(builder, id, 17, 12);
  sim.step([order]);
  expect(sim.entities.roster.buildings.filter(e => e.defId === id)).toHaveLength(1);
  const stock = { ...player.resources };
  sim.step([order]);
  expect(sim.entities.roster.buildings.filter(e => e.defId === id)).toHaveLength(1);
  expect(player.resources).toEqual(stock);
  expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'command_rejected', reason: 'invalid_placement' }));
});

it('refunds the outstanding age payment and feeds the paid age cost to completion hooks', () => {
  const sim = arena(), p = sim.players.get(0)!;
  const tc = sim.entities.roster.buildings.find(b => b.ownerId === 0)!;
  sim.spawnEntityAtTile('house', 0, 7, 3, true);
  sim.spawnEntityAtTile('mill', 0, 8, 8, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 14, 16, true);
  const order: SimCommand = { type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge: 'feudal',
    branchId: 'feudal_eco_charter', landmarkTile: { x: 15, y: 16 }, builderIds: [worker.id] };
  const cost = registry.getAge('feudal').advanceCost;
  const findSite = () => sim.entities.roster.buildings.find(b => b.landmarkAgeTarget === 'feudal')!;
  sim.step([order]);
  const first = findSite();
  expect(paidBuildCost(first)).toEqual(cost);
  first.constructionWorkDone = Math.floor(first.constructionWorkTotal / 2);
  const beforeCancel = p.resources.food;
  sim.step([{ type: 'delete_entity', playerId: 0, entityIds: [first.id] }]);
  expect(p.resources.food - beforeCancel).toBe(Math.floor(cost.food / 2));
  sim.step([order]);
  const second = findSite(), afterCharge = p.resources.food;
  until(sim, () => second.isComplete);
  expect(p.age).toBe('feudal');
  expect(p.resources.food - afterCharge).toBe(Math.floor(cost.food / 5));
});

it('pours boiling oil on the outside corner of a 5×5 castle and prioritizes an enemy ram with a cannon', () => {
  const sim = arena(), castle = sim.spawnEntityAtTile('castle', 0, 10, 10, true);
  castle.turretUpgrade = 'boiling_oil';
  const enemy = sim.spawnEntityAtTile('militia', 1, 15, 15, true);
  enemy.stance = 'no_attack';
  castle.attackCooldownTicks = 200;
  until(sim, () => shots(sim, castle).some(p => p.targetEntityId === enemy.id && (p.damageByClass.fire ?? 0) > 0), 4);
  until(sim, () => enemy.hp < enemy.maxHp, 30);
  const fort = sim.spawnEntityAtTile('watch_tower', 0, 28, 10, true);
  fort.turretUpgrade = 'cannon'; fort.attackCooldownTicks = 200;
  sim.spawnEntityAtTile('house', 1, 23, 10, true);
  const ram = sim.spawnEntityAtTile('battering_ram', 1, 33, 10, true);
  ram.stance = 'no_attack';
  until(sim, () => shots(sim, fort).length > 0, 4);
  expect(shots(sim, fort).map(s => s.targetEntityId)).toEqual([ram.id]);
});

it('counts only matching kills, ignores wall loot and keeps an active stronger army buff', () => {
  const sim = arena(), p = sim.players.get(0)!;
  const knight = sim.spawnEntityAtTile('knight', 0, 14, 18, true);
  function strike(id: string) {
    const victim = sim.spawnEntityAtTile(id, 1, 15, 18, true);
    victim.hp = 1; victim.stance = 'no_attack'; knight.attackCooldownTicks = 0;
    sim.step([attack(knight, victim)]);
    until(sim, () => victim.hp === 0, 15);
  }
  const { wood, gold } = p.resources;
  strike('militia'); strike('house'); strike('palisade_wall');
  expect(p.resources.wood - wood).toBe(7);
  expect(p.resources.gold).toBe(gold);
  p.civAttackBuffPct = 20; p.civAttackBuffTicks = 100;
  strike('militia');
  expect(p.resources.gold - gold).toBe(13);
  expect(p.civAttackBuffPct).toBe(20);
});

it('prevents profitable trading through an allied seller when public wood prices reach their cap', () => {
  const sim = arena([0, 0, 2]), guild = sim.players.get(0)!, ally = sim.players.get(1)!;
  sim.spawnEntityAtTile('market', 0, 6, 14, true);
  sim.spawnEntityAtTile('market', 1, 34, 26, true);
  guild.age = 'castle'; guild.prestige = 100;
  sim.step([{ type: 'adopt_doctrine', playerId: 0, doctrineId: 'grand_guild_league' }]);
  expect(guild.doctrineId).toBe('grand_guild_league');
  const trade = (playerId: number, action: 'buy' | 'sell', amount: number): SimCommand =>
    ({ type: 'market_trade', playerId, action, resource: 'wood', amount });
  ally.resources.gold = 60_000;
  sim.step([trade(1, 'buy', 7000)]);
  const gold = guild.resources.gold + ally.resources.gold;
  const wood = guild.resources.wood;
  sim.step([trade(0, 'buy', 1000)]);
  expect(guild.resources.wood).toBe(wood + 1000);
  const allyWood = ally.resources.wood;
  sim.step([{ type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'wood', amount: 1000 }]);
  const received = ally.resources.wood - allyWood;
  expect(received).toBeGreaterThanOrEqual(700);
  sim.step([trade(1, 'sell', Math.floor(received / 100) * 100)]);
  expect(guild.resources.gold + ally.resources.gold).toBeLessThanOrEqual(gold);
  guild.resources.gold = 4000;
  const buyStone = (amount: number): SimCommand => ({ type: 'market_trade', playerId: 0, resource: 'stone', action: 'buy', amount });
  sim.step([buyStone(100)]);
  const opening = 4000 - guild.resources.gold;
  sim.step([buyStone(1000)]);
  const beforeFinal = guild.resources.gold;
  sim.step([buyStone(100)]);
  expect(beforeFinal - guild.resources.gold).toBeGreaterThan(opening);
});

it('revokes a shared gate key on betrayal and applies the market policy to tribute down to the smallest lot', () => {
  const sim = arena([0, 0, 2]), owner = sim.players.get(0)!, ally = sim.players.get(1)!;
  sim.spawnEntityAtTile('stone_gate', 0, 12, 20, true);
  sim.spawnEntityAtTile('market', 0, 7, 5, true);
  const tribute = (amount: number): SimCommand => ({ type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'stone', amount });
  const original = ally.resources.stone;
  sim.step([tribute(100)]);
  expect(ally.resources.stone).toBe(original + 80);
  sim.step([{ type: 'set_economic_policy', playerId: 0, policyId: 'mercantile' }, tribute(100)]);
  expect(ally.resources.stone).toBe(original + 170);
  const before = owner.resources.stone;
  sim.step([tribute(1)]);
  expect(owner.resources.stone).toBe(before);
  expect(ally.resources.stone).toBe(original + 170);
  expect(sim.nav.isWalkable(12, 20, PassabilityDomain.LAND, ally.team)).toBe(true);
  sim.step([{ type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'enemy' }]);
  expect(sim.nav.isWalkable(12, 20, PassabilityDomain.LAND, ally.team)).toBe(false);
});

it.each(['stone_wall', 'wonder'])('repairs %s using the actual construction materials', id => {
  const sim = arena(), p = sim.players.get(0)!;
  const target = sim.spawnEntityAtTile(id, 0, 15, 15, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 14, 16, true);
  const wood = p.resources.wood = id === 'stone_wall' ? 0 : 20;
  p.resources.stone = 20;
  target.hp -= 100;
  sim.step([{ type: 'repair', playerId: 0, entityIds: [worker.id], targetEntityId: target.id }]);
  until(sim, () => target.hp === target.maxHp, 200);
  expect(20 - p.resources.stone).toBe(1);
  expect(wood - p.resources.wood).toBe(id === 'stone_wall' ? 0 : 4);
});

it('safely evacuates a wall archer when the owner replaces the wall with a gate', () => {
  const sim = arena(); sim.players.get(0)!.age = 'castle';
  const wall = sim.spawnEntityAtTile('stone_wall', 0, 16, 15, true);
  const archer = sim.spawnEntityAtTile('archer', 0, 15, 15, true);
  sim.step([{ type: 'garrison', playerId: 0, entityIds: [archer.id], buildingId: wall.id }]);
  until(sim, () => archer.garrisonedInId === wall.id);
  const worker = sim.spawnEntityAtTile('villager', 0, 17, 15, true), hp = archer.hp;
  sim.step([build(worker, 'stone_gate', 16, 15)]);
  expect(sim.entities.roster.buildings.some(b => b.defId === 'stone_gate')).toBe(true);
  expect(wall.action).toBe('dead');
  expect(archer.garrisonedInId).toBeUndefined();
  expect(archer.hp).toBe(hp);
});

it('moves a ship whose hull clips new ice and returns ground relics and units to land at thaw', () => {
  const sim = arena([0, 1], { seasonsEnabled: true }, map => {
    for (let y = 0; y < width; y++) {
      for (let x = 19; x <= 21; x++) map.terrain[y * width + x] = 'deep_water';
      for (let x = 28; x <= 34; x++) map.terrain[y * width + x] = x === 28 ? 'shallow_water' : 'deep_water';
    }
  });
  const boat = sim.spawnEntityAtTile('transport_ship', 0, 29, 22, true);
  const originalX = boat.x = 29 * MILLI_TILE + 10; // Only the hull crosses into the freezing shallows.
  const seasonTicks = 4 * 60 * SIM_TPS;
  sim.tick = 3 * seasonTicks + Math.floor(seasonTicks / 2);
  sim.step();
  expect(sim.nav.waterFrozen).toBe(true);
  expect(boat.x).toBeGreaterThan(originalX);
  expect(boat.frozenLocked).toBeUndefined();
  const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 20, 20, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 20, 22, true);
  sim.tick = 4 * seasonTicks;
  sim.step();
  expect(sim.nav.waterFrozen).toBe(false);
  for (const e of [relic, worker]) {
    expect(sim.nav.isWalkable(Math.floor(e.x / MILLI_TILE), Math.floor(e.y / MILLI_TILE), PassabilityDomain.LAND)).toBe(true);
  }
});

it.each(['disembark', 'wreck'])('lets infantry reach a narrow beach when the first transport passenger is wider than the beach (%s)', mode => {
  const sim = arena([0, 1], {}, map => {
    map.terrain.fill('deep_water');
    for (let y = 16; y <= 28; y++) map.terrain[y * width + 20] = 'grass';
  });
  const ship = sim.spawnEntityAtTile('transport_ship', 0, 19, 22, true);
  const artillery = sim.spawnEntityAtTile('trebuchet', 0, 19, 22, true);
  const infantry = sim.spawnEntityAtTile('militia', 0, 19, 22, true);
  for (const u of [artillery, infantry]) { u.garrisonedInId = ship.id; ship.garrisonedIds.push(u.id); }
  if (mode === 'wreck') sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [ship.id] }]);
  else sim.step([{ type: 'ungarrison', playerId: 0, buildingId: ship.id, target: { x: 20500, y: 22500 } }]);
  until(sim, () => infantry.garrisonedInId === undefined, 60);
  expect(infantry.hp).toBeGreaterThan(0);
  expect(Math.floor(infantry.x / MILLI_TILE)).toBe(20);
  if (mode === 'wreck') expect(artillery.hp).toBe(0);
  else expect(artillery.garrisonedInId).toBe(ship.id);
});

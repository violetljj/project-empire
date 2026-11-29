import { GAIA_PLAYER_ID, SIM_TPS, type AIDifficulty, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';
import type { SimEntity } from '../src/types.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const place = (defId: string, ownerId: number, tileX: number, tileY: number) => ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });

function field(extra: MapDocument['placements'] = [], aiSeat = false) {
  const size = 48;
  return new SimEngine(registry, { seed: 30, victoryMode: 'conquest',
    map: { formatVersion: 1, id: 'm30', name: 'M30', templateId: 'open_plains', seed: 30,
      width: size, height: size, elevation: Array(size * size).fill(0), terrain: Array(size * size).fill('grass'),
      playerStarts: [], placements: [
        place('town_center', 0, 9, 10), place('town_center', 1, 41, 40), ...extra,
      ], triggers: [] }, players: [0, 1].map(playerId => ({
      playerId, name: String(playerId), team: playerId, colorIndex: playerId, civId: 'aegis_kingdom', isAI: aiSeat && playerId === 0 })) });
}

function waitFor(sim: SimEngine, done: () => boolean, max: number) {
  for (let i = 0; !done() && i < max; i++) sim.step();
  expect(done(), 'condition at tick ' + sim.tick).toBe(true);
}

function shot(sim: SimEngine, from: SimEntity, to: SimEntity, damageByClass: Record<string, number>) {
  sim.projectiles.push({ id: sim.tick + 1, kind: 'arrow', ownerId: from.ownerId, sourceEntityId: from.id, targetEntityId: to.id,
    x: from.x, y: from.y, z: 0, startX: from.x, startY: from.y, startZ: 0, targetX: to.x, targetY: to.y, targetZ: 0,
    arcHeightMilli: 0, elapsedTicks: 0, totalTicks: 1, splashRadiusMilli: 0, friendlyFire: false, damageByClass, sourceElevation: 0 });
  sim.step();
}

function counters(sim: SimEngine) {
  return sim.drainRenderEvents(-1).filter(e => e.type === 'tactical_callout' && e.kind === 'counter');
}

it('leaves the default off, then shelters threatened workers and restores gathering and construction after 6 safe seconds', () => {
  const setup = () => {
    const sim = field(), home = sim.entities.roster.buildings.find(b => b.ownerId === 0)!;
    const guard = sim.spawnEntityAtTile('archer', 0, 8, 11, true);
    const gatherer = sim.spawnEntityAtTile('villager', 0, 17, 12, true);
    const builder = sim.spawnEntityAtTile('villager', 0, 17, 14, true);
    const berries = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 18, 12, true);
    const enemy = sim.spawnEntityAtTile('knight', 1, 20, 14, true);
    enemy.hp = enemy.maxHp = 5000;
    enemy.stance = 'no_attack';
    return { sim, home, guard, gatherer, builder, berries, enemy };
  };
  const { sim, home, guard, gatherer, builder, berries, enemy } = setup();
  sim.step([{ type: 'garrison', playerId: 0, entityIds: [guard.id], buildingId: home.id }]);
  waitFor(sim, () => guard.garrisonedInId === home.id, 100);
  sim.step([
    { type: 'gather', playerId: 0, entityIds: [gatherer.id], resourceEntityId: berries.id },
    { type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: 'house', tileX: 17, tileY: 15 },
  ]);
  const foundation = sim.entities.get(builder.targetEntityId!)!;
  for (let t = 0; t < 12; t++) sim.step();
  expect(sim.getRenderSnapshot(0).players[0]?.autoShelterVillagers ?? false).toBe(false);
  expect(gatherer.gatherTargetId).toBe(berries.id);
  expect(builder.targetEntityId).toBe(foundation.id);
  expect(home.garrisonedIds).toEqual([guard.id]);
  sim.step([{ type: 'toggle_auto_shelter', playerId: 0, enabled: true }]);
  expect(sim.getRenderSnapshot(0).players[0]?.autoShelterVillagers).toBe(true);
  expect(sim.getRenderSnapshot(-1).players[0]?.autoShelterVillagers).toBe(true);
  expect(sim.getRenderSnapshot(1).players[0]?.autoShelterVillagers).toBeUndefined();
  waitFor(sim, () => [gatherer, builder].every(u => u.garrisonedInId === home.id), 250);
  sim.step([{ type: 'delete_entity', playerId: 1, entityIds: [enemy.id] }]);
  for (let t = 0; t < 110; t++) sim.step();
  expect(home.garrisonedIds).toEqual(expect.arrayContaining([guard.id, gatherer.id, builder.id]));
  waitFor(sim, () => gatherer.garrisonedInId === undefined && builder.garrisonedInId === undefined, 30);
  expect(home.garrisonedIds).toEqual([guard.id]);
  expect(gatherer.gatherTargetId).toBe(berries.id);
  expect(builder.targetEntityId).toBe(foundation.id);
  const left = berries.resourceRemaining!, built = foundation.constructionWorkDone;
  waitFor(sim, () => berries.resourceRemaining! < left && foundation.constructionWorkDone > built, 250);
  const recorded = sim.exportReplay(), playback = setup().sim;
  const commands = new Map(recorded.commandLog.map(entry => [entry.tick, entry.commands]));
  while (playback.tick < sim.tick) playback.step(commands.get(playback.tick));
  expect(playback.exportReplay().checksums).toEqual(recorded.checksums);
  expect(playback.computeStateHash()).toBe(sim.computeStateHash());
});

it('responds to actual ranged damage outside five tiles without alarming a healthy neighbour', () => {
  const sim = field(), home = sim.entities.roster.buildings.find(b => b.ownerId === 0)!;
  const victim = sim.spawnEntityAtTile('villager', 0, 17, 12, true);
  const other = sim.spawnEntityAtTile('villager', 0, 16, 12, true);
  const enemy = sim.spawnEntityAtTile('archer', 1, 25, 12, true);
  enemy.stance = 'no_attack';
  sim.step([{ type: 'toggle_auto_shelter', playerId: 0, enabled: true }]);
  for (let t = 0; t < 12; t++) sim.step();
  shot(sim, enemy, victim, { pierce: 8 });
  expect(victim.hp).toBeLessThan(victim.maxHp);
  waitFor(sim, () => victim.garrisonedInId === home.id, 200);
  expect(other.garrisonedInId).toBeUndefined();
  expect(other.action).toBe('idle');
});

it('ignores a concealed soldier inside the five-tile alarm radius', () => {
  const sim = field([place('oak_tree', GAIA_PLAYER_ID, 21, 11), place('pine_tree', GAIA_PLAYER_ID, 21, 13),
    place('archer', 1, 21, 12)]);
  const worker = sim.spawnEntityAtTile('villager', 0, 17, 12, true);
  const enemy = sim.entities.roster.units.find(u => u.ownerId === 1)!;
  enemy.stance = 'no_attack';
  sim.step([{ type: 'toggle_auto_shelter', playerId: 0, enabled: true }]);
  for (let t = 0; t < 30; t++) sim.step();
  expect(enemy.stealthed).toBe(true);
  expect(sim.getPlayerView(0).visibleEnemies.some(u => u.id === enemy.id)).toBe(false);
  expect(worker).toMatchObject({ action: 'idle', hp: worker.maxHp });
  expect(worker.garrisonedInId).toBeUndefined();
});

it('emits the actual specialist bonus on a spear hit against cavalry', () => {
  const sim = field();
  const spear = sim.spawnEntityAtTile('spearman', 0, 24, 24, true);
  const horse = sim.spawnEntityAtTile('knight', 1, 25, 24, true);
  horse.stance = 'no_attack';
  sim.step([{ type: 'attack_target', playerId: 0, entityIds: [spear.id], targetEntityId: horse.id }]);
  waitFor(sim, () => horse.hp < horse.maxHp, 60);
  const weapon = sim.getDefForEntity(spear).combat!.weapons[0]!, armor = sim.getDefForEntity(horse).health!.armorByClass;
  const bonus = weapon.damageByClass.cavalry! - armor.cavalry!;
  expect(bonus).toBeGreaterThanOrEqual(6);
  expect(counters(sim)).toEqual([expect.objectContaining({ x: horse.x, y: horse.y, value: bonus })]);
});

it('counts only matched bonus classes on impact and throttles signals without suppressing damage', () => {
  const sim = field();
  const bow = sim.spawnEntityAtTile('archer', 0, 23, 23, true);
  bow.stance = 'no_attack';
  const house = sim.spawnEntityAtTile('house', 1, 27, 22, true);
  const weak = { cavalry: 50, building: 5 }, strong = { cavalry: 50, building: 8 };
  shot(sim, bow, house, weak);
  expect(counters(sim)).toEqual([]);
  const firstTick = sim.tick, before = house.hp;
  shot(sim, bow, house, strong);
  expect(counters(sim)).toEqual([expect.objectContaining({ x: house.x, y: house.y, value: 8 })]);
  expect(before - house.hp).toBe(8);
  while (sim.tick < firstTick + 3 * SIM_TPS - 1) sim.step();
  const last = house.hp;
  shot(sim, bow, house, strong);
  expect(counters(sim)).toEqual([]);
  expect(last - house.hp).toBe(8);
  shot(sim, bow, house, strong);
  expect(counters(sim)).toHaveLength(1);
});

it('limits the early casual raid at the controller entry point and releases the cap at ten minutes', () => {
  const sim = field([], true);
  sim.aiControllers.clear(); // Each difficulty sees the same unmoved army and economic target.
  const force = Array.from({ length: 16 }, (_, i) => {
    const soldier = sim.spawnEntityAtTile('spearman', 0, 14 + i % 4, 11 + Math.floor(i / 4), true);
    soldier.stance = 'no_attack';
    return soldier.id;
  });
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 25, 14, true);
  sim.spawnEntityAtTile('villager', 0, 24, 13, true);
  sim.players.get(0)!.resources = { food: 0, wood: 0, gold: 180, stone: 0 };
  sim.step();
  const view = sim.getPlayerView(0);
  expect(view.visibleEnemies.some(e => e.id === cart.id)).toBe(true);
  const dispatch = (difficulty: AIDifficulty, tick: number) => {
    const ai = new HierarchicalAIController(difficulty, registry);
    const sent = new Set<number>();
    for (let dt = 0; dt <= 180; dt++) {
      for (const command of ai.decide({ ...view, tick: tick + dt })) {
        if ((command.type === 'attack_target' && command.targetEntityId === cart.id ||
          (command.type === 'move' || command.type === 'attack_move') && command.target.x >= cart.x - 4000)) {
          for (const id of command.entityIds) if (force.includes(id)) sent.add(id);
        }
      }
    }
    return sent.size;
  };
  const early = dispatch('casual', 6000);
  expect(early).toBeGreaterThan(0);
  expect(early).toBeLessThanOrEqual(3);
  expect(dispatch('casual', 12000)).toBeGreaterThan(3);
  expect(dispatch('standard', 6000)).toBeGreaterThan(3);
});

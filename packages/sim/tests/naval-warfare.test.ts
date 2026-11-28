import { describe, expect, it } from 'vitest';
import {
  GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type MapEntityPlacement, type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import { createSandboxScenario, SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const water = PassabilityDomain.WATER | PassabilityDomain.SHALLOW;
const foot = PassabilityDomain.LAND | PassabilityDomain.SHALLOW;

function placement(defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement {
  return { defId, ownerId, tileX, tileY, facingMilliDeg: 0 };
}

function channel(placements: MapEntityPlacement[] = [], edit?: (map: MapDocument) => void): SimEngine {
  const width = 48, height = 48;
  const map: MapDocument = {
    formatVersion: 1, id: 'naval_test', name: 'Two coasts', seed: 105, templateId: 'twin_rivers',
    width, height, elevation: Array(width * height).fill(1),
    terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width;
      return x === 12 || x === 34 ? 'shallow_water' : x > 12 && x < 34 ? 'deep_water' : 'grass';
    }),
    playerStarts: [{ playerIndex: 0, tileX: 4, tileY: 4 }, { playerIndex: 1, tileX: 42, tileY: 4 }],
    placements, triggers: [],
  };
  edit?.(map);
  return new SimEngine(registry, {
    map, seed: map.seed,
    players: [0, 1].map(id => ({
      playerId: id, name: String(id), civId: 'aegis_kingdom', team: id, colorIndex: id, isAI: false,
    })),
  });
}

function entity(sim: SimEngine, defId: string, ownerId = 0, y?: number): SimEntity {
  const found = [...sim.entities.values()].find(e => e.defId === defId && e.ownerId === ownerId &&
    (y === undefined || milliToTile(e.y) === y));
  if (!found) throw new Error(`Missing ${defId} for seat ${ownerId} at tick ${sim.tick}`);
  return found;
}

function until(sim: SimEngine, ready: () => boolean, budget: number): void {
  const end = sim.tick + budget;
  while (!ready() && sim.tick < end) sim.step();
  expect(ready(), `condition pending at tick ${sim.tick}`).toBe(true);
}

function attack(unit: SimEntity, target: SimEntity): SimCommand {
  return { type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id };
}

function point(x: number, y: number) {
  return { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
}

function onDomain(sim: SimEngine, e: SimEntity, domain: number): boolean {
  return sim.nav.isWalkable(milliToTile(e.x), milliToTile(e.y), domain);
}

function expectReplay(sim: SimEngine, playback: SimEngine): void {
  const replay = sim.exportReplay();
  const recorded = new Map(replay.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  while (playback.tick < sim.tick) playback.step(recorded.get(playback.tick));
  expect(playback.exportReplay().checksums).toEqual(replay.checksums);
  expect(playback.computeStateHash()).toBe(sim.computeStateHash());
}

describe('coastal buildings and maritime economy', () => {
  it('enforces both shore rules at placement, builds and repairs a dock from land, and stamps both monuments', () => {
    const sim = channel([placement('villager', 0, 8, 18)], map => {
      map.elevation[22 * map.width + 12] = 2;
      for (let y = 10; y < 15; y++) for (let x = 12; x <= 16; x++) {
        map.terrain[y * map.width + x] = 'shallow_water';
      }
    });
    const worker = entity(sim, 'villager', 0, 18);
    const owner = sim.players.get(0)!;
    owner.age = 'imperial';
    owner.resources = { wood: 5000, food: 5000, stone: 5000, gold: 5000 };
    const build = (buildingDefId: string, tileX: number, tileY: number): SimCommand =>
      ({ type: 'build', playerId: 0, builderIds: [worker.id], buildingDefId, tileX, tileY });
    sim.step([
      build('dock', 5, 18), build('dock', 20, 18), build('dock', 11, 11), build('dock', 11, 21),
      build('harbor_fort', 5, 25), build('harbor_fort', 11, 25),
    ]);
    expect(owner.resources.wood).toBe(5000);
    sim.step([build('dock', 11, 17)]);
    const dock = entity(sim, 'dock');
    until(sim, () => dock.isComplete, dock.constructionWorkTotal + 200);
    expect(onDomain(sim, worker, PassabilityDomain.LAND)).toBe(true);
    dock.hp -= 30;
    sim.step([{ type: 'repair', playerId: 0, entityIds: [worker.id], targetEntityId: dock.id }]);
    until(sim, () => dock.hp === dock.maxHp, 200);
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true },
      build('harbor_fort', 9, 25), build('castle', 2, 29), build('wonder', 2, 36)]);
    expect(entity(sim, 'harbor_fort').isComplete).toBe(true);
    for (const [defId, y, size, hp] of [['castle', 29, 5, 5800], ['wonder', 36, 7, 6800]] as const) {
      const monument = entity(sim, defId);
      expect(monument.maxHp).toBe(hp);
      expect(sim.nav.isWalkable(2 + size - 1, y + size - 1, PassabilityDomain.LAND)).toBe(false);
      expect(sim.nav.isWalkable(2 + size, y + size - 1, PassabilityDomain.LAND)).toBe(true);
    }
  });

  it('launches on water, follows a fish rally, and delivers two full holds past a closer disconnected dock', () => {
    const sim = channel([
      placement('dock', 0, 11, 25), placement('dock', 0, 23, 17),
      placement('deep_fish', GAIA_PLAYER_ID, 24, 24), placement('shore_fish', GAIA_PLAYER_ID, 12, 32),
      placement('pine_tree', GAIA_PLAYER_ID, 9, 33),
    ], map => {
      // The second dock opens only into the northern basin; the land bar splits the channel.
      for (let y = 19; y <= 21; y++) for (let x = 12; x <= 34; x++) map.terrain[y * map.width + x] = 'sand';
    });
    const dock = entity(sim, 'dock', 0, 26), fish = entity(sim, 'deep_fish', GAIA_PLAYER_ID);
    const shoreFish = entity(sim, 'shore_fish', GAIA_PLAYER_ID), tree = entity(sim, 'pine_tree', GAIA_PLAYER_ID);
    const owner = sim.players.get(0)!;
    owner.resources.wood += 300;
    sim.spawnEntityAtTile('house', 0, 6, 26, true);
    sim.step([
      { type: 'debug_set_flags', playerId: 0, instantBuild: true },
      { type: 'set_rally', playerId: 0, buildingIds: [dock.id], target: point(24, 24), targetEntityId: fish.id },
      { type: 'train', playerId: 0, buildingId: dock.id, unitDefId: 'fishing_boat', count: 1 },
    ]);
    const boat = entity(sim, 'fishing_boat');
    expect(onDomain(sim, boat, water)).toBe(true);
    expect(boat.gatherTargetId).toBe(fish.id);
    const order = (e: SimEntity, node: SimEntity): SimCommand =>
      ({ type: 'gather', playerId: 0, entityIds: [e.id], resourceEntityId: node.id });
    const villager = sim.spawnEntityAtTile('villager', 0, 10, 32, true);
    sim.step([order(boat, tree), order(villager, fish)]);
    expect(boat.gatherTargetId).not.toBe(tree.id);
    expect(villager.gatherTargetId).not.toBe(fish.id);
    const shoreStock = shoreFish.resourceRemaining!, deepStock = fish.resourceRemaining!;
    sim.step([order(villager, shoreFish), order(boat, fish)]);
    until(sim, () => shoreFish.resourceRemaining! < shoreStock, 220);
    sim.step([{ type: 'stop', playerId: 0, entityIds: [villager.id] }]);
    const food = owner.resources.food;
    until(sim, () => boat.action === 'returning', 900);
    expect(boat.carryAmount).toBe(15);
    expect(boat.dropOffTargetId).toBe(dock.id);
    until(sim, () => owner.resources.food >= food + 30, 1600);
    expect(fish.resourceRemaining).toBeLessThanOrEqual(deepStock - 30);
    expect(onDomain(sim, boat, water)).toBe(true);
  });

  it('applies the three dock technologies and repairs only nearby friendly ships', () => {
    const sim = channel([placement('dock', 0, 11, 25), placement('transport_ship', 0, 15, 28),
      placement('transport_ship', 1, 16, 28), placement('transport_ship', 0, 24, 38)]);
    const dock = entity(sim, 'dock'), close = entity(sim, 'transport_ship', 0, 28);
    const enemy = entity(sim, 'transport_ship', 1), far = entity(sim, 'transport_ship', 0, 38);
    const owner = sim.players.get(0)!;
    owner.age = 'imperial';
    owner.resources = { wood: 5000, food: 5000, stone: 5000, gold: 5000 };
    const before = sim.getDefForEntity(close);
    for (const e of [close, enemy, far]) e.hp -= 30;
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true }]);
    for (const techId of ['careening', 'dry_dock', 'shipwright']) {
      sim.step([{ type: 'research', playerId: 0, buildingId: dock.id, techId }]);
      expect(owner.researchedTechIds.has(techId)).toBe(true);
    }
    while (sim.tick < 40) sim.step();
    expect(close.hp).toBe(close.maxHp - 20);
    expect(enemy.hp).toBe(enemy.maxHp - 30);
    expect(far.hp).toBe(far.maxHp - 30);
    const after = sim.getDefForEntity(close);
    expect(after.health?.armorByClass).toMatchObject({
      melee: (before.health!.armorByClass.melee ?? 0) + 1, pierce: (before.health!.armorByClass.pierce ?? 0) + 2,
    });
    expect(after.garrison?.capacity).toBe(22);
    expect(after.locomotion?.speedMilliPerTick).toBe(Math.round(before.locomotion!.speedMilliPerTick * 1.15));
    expect(after.cost?.wood).toBe(Math.round(before.cost!.wood * 0.8));
    expect(after.trainTicks).toBe(Math.round(before.trainTicks * 0.75));
  });
});

describe('naval warfare and troop transport', () => {
  it('resolves galley volleys, short fire streams, long-range cannonballs and demolition splash on replay', () => {
    const forces = [
      placement('war_galley', 0, 16, 5), placement('transport_ship', 1, 22, 5),
      placement('fire_ship', 0, 20, 17), placement('transport_ship', 1, 23, 17),
      placement('cannon_galleon', 0, 16, 31), placement('transport_ship', 1, 28, 31),
      placement('demolition_raft', 0, 26, 43), placement('transport_ship', 1, 27, 43),
      placement('transport_ship', 1, 28, 44), placement('transport_ship', 1, 31, 42),
    ];
    const sim = channel(forces);
    const galley = entity(sim, 'war_galley'), fire = entity(sim, 'fire_ship');
    const cannon = entity(sim, 'cannon_galleon'), raft = entity(sim, 'demolition_raft');
    const target = (y: number) => entity(sim, 'transport_ship', 1, y);
    const archery = target(5), burning = target(17), distant = target(31);
    const contact = target(43), nearby = target(44), outside = target(42);
    sim.step([attack(galley, archery), attack(fire, burning), attack(cannon, distant), attack(raft, contact)]);
    const missiles = (source: SimEntity) => sim.projectiles.filter(p => p.sourceEntityId === source.id).map(p => p.kind);
    expect(missiles(galley)).toEqual(['arrow', 'arrow']);
    expect(missiles(fire)).toEqual(['fire_stream']);
    expect(missiles(cannon)).toEqual(['cannonball']);
    until(sim, () => [archery, burning, distant, contact, nearby].every(e => e.hp < e.maxHp) && raft.hp === 0, 70);
    expect(outside.hp).toBe(outside.maxHp);
    expectReplay(sim, channel(forces));
  });

  it('opens naval_clash with a full cavalry transport, working fisheries and two fighting fleets', () => {
    const scenario = createSandboxScenario('naval_clash', registry, 105);
    const start = () => new SimEngine(registry, { map: scenario.map, players: scenario.players, seed: 105 });
    const sim = start();
    scenario.setup(sim);
    const ship = entity(sim, 'transport_ship');
    expect(ship.garrisonedIds).toHaveLength(12);
    for (const id of ship.garrisonedIds) {
      expect(sim.entities.get(id)).toMatchObject({ defId: 'knight', ownerId: ship.ownerId, garrisonedInId: ship.id });
    }
    expect(milliToTile(entity(sim, 'dock', 0).x)).toBeLessThan(sim.map.width / 2);
    expect(milliToTile(entity(sim, 'dock', 1).x)).toBeGreaterThan(sim.map.width / 2);
    const fisheries = [0, 1].map(id => sim.entities.get(entity(sim, 'fishing_boat', id).gatherTargetId!)!);
    for (const fish of fisheries) expect(fish.defId).toBe('deep_fish');
    const startingStocks = fisheries.map(fish => fish.resourceRemaining!);
    const fleetsThatFired = new Set<number>();
    until(sim, () => {
      for (const shot of sim.projectiles) {
        if (sim.getDefForEntity(sim.entities.get(shot.sourceEntityId)!).tags.includes('ship')) fleetsThatFired.add(shot.ownerId);
      }
      return fleetsThatFired.size === 2 && fisheries.every((fish, i) => fish.resourceRemaining! < startingStocks[i]!);
    }, 200);
    expectReplay(sim, start());
  });

  it('boards from land, crosses to the requested beach and loses passengers when sunk offshore', () => {
    const sim = channel([
      placement('knight', 0, 7, 29), placement('knight', 0, 8, 31), placement('transport_ship', 0, 17, 30),
    ]);
    const ship = entity(sim, 'transport_ship');
    const troops = [...sim.entities.values()].filter(e => e.defId === 'knight');
    const ids = troops.map(e => e.id);
    const board: SimCommand = { type: 'garrison', playerId: 0, buildingId: ship.id, entityIds: ids };
    sim.step([board]);
    until(sim, () => ship.garrisonedIds.length === ids.length, 300);
    for (const troop of troops) expect(troop.garrisonedInId).toBe(ship.id);
    expect(milliToTile(ship.x)).toBeLessThan(17);
    sim.step([{ type: 'ungarrison', playerId: 0, buildingId: ship.id, target: point(38, 30) }]);
    until(sim, () => ship.garrisonedIds.length === 0, 350);
    expect(onDomain(sim, ship, water)).toBe(true);
    for (const troop of troops) {
      expect(troop.garrisonedInId).toBeUndefined();
      expect(milliToTile(troop.x)).toBeGreaterThanOrEqual(34);
      expect(onDomain(sim, troop, foot)).toBe(true);
    }

    sim.step([board]);
    until(sim, () => ship.garrisonedIds.length === ids.length, 150);
    sim.step([{ type: 'move', playerId: 0, entityIds: [ship.id], target: point(23, 30) }]);
    until(sim, () => milliToTile(ship.x) === 23, 170);
    sim.step([{ type: 'ungarrison', playerId: 0, buildingId: ship.id }]);
    expect(ship.garrisonedIds).toHaveLength(ids.length);
    const enemy = sim.spawnEntityAtTile('demolition_raft', 1, 23, 31, true);
    sim.step([attack(enemy, ship)]);
    until(sim, () => ship.hp === 0, 40);
    for (const troop of troops) expect(troop.action).toBe('dead');
  });
});

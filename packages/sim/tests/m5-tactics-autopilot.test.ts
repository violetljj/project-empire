import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 40;

function scenario(): SimEngine {
  const elevation: number[] = Array(size * size).fill(1);
  elevation[14 * size + 14] = 2;
  elevation[16 * size + 16] = 3;
  return new SimEngine(registry, {
    seed: 31,
    map: {
      formatVersion: 1, id: 'm5_trial', name: 'M5 trial', templateId: 'open_plains', seed: 31,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation,
      playerStarts: [{ playerIndex: 0, tileX: 4, tileY: 4 }, { playerIndex: 1, tileX: 34, tileY: 33 }],
      placements: [{ defId: 'berry_bush', ownerId: GAIA_PLAYER_ID, tileX: 8, tileY: 7, facingMilliDeg: 0 }],
      triggers: [],
    },
    players: [0, 1].map(id => ({
      playerId: id, team: id, name: String(id), civId: 'aegis_kingdom', isAI: false, colorIndex: id,
    })),
  });
}

function attack(unit: SimEntity, target: SimEntity): SimCommand {
  return { type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id };
}

function until(sim: SimEngine, condition: () => boolean, budget: number): void {
  for (let i = 0; i < budget && !condition(); i++) sim.step();
  expect(condition(), `Condition unfulfilled at tick ${sim.tick}`).toBe(true);
}

describe('M5 autopilot, placement and battlefield orders', () => {
  it('hands off a human seat and replays its real AI decisions exactly once', () => {
    const sim = scenario();
    const hashes: number[] = [];
    const step = (commands: SimCommand[] = []) => {
      sim.step(commands);
      hashes.push(sim.computeStateHash());
    };
    const townCenter = [...sim.entities.values()].find(e => e.ownerId === 0 && e.defId === 'town_center')!;
    step([{ type: 'set_player_autopilot', playerId: 0, enabled: true }]);
    while (sim.tick < 10) step();
    expect(sim.getRenderSnapshot(0).players.find(p => p.playerId === 0)).toMatchObject({
      autopilotEnabled: true, autopilotDifficulty: 'grandmaster', autopilotStatus: expect.stringMatching(/[\u3400-\u9fff]/),
    });
    const queued = townCenter.productionQueue.map(q => q.id);
    expect(queued).toContain('villager');
    step([{ type: 'set_player_autopilot', playerId: 0, enabled: false }]);
    while (sim.tick < 21) step();
    expect(sim.aiControllers.has(0)).toBe(false);
    expect(townCenter.productionQueue.map(q => q.id)).toEqual(queued);
    const hud = sim.getRenderSnapshot(0).players.find(p => p.playerId === 0)!;
    expect(hud.autopilotEnabled).toBe(false);
    expect(hud.autopilotStatus).toBeUndefined();

    const log = sim.exportReplay().commandLog;
    const replay = scenario();
    for (const hash of hashes) {
      replay.step(log.find(bundle => bundle.tick === replay.tick)?.commands);
      expect(replay.computeStateHash()).toBe(hash);
    }
    expect(replay.entities.get(townCenter.id)?.productionQueue).toEqual(townCenter.productionQueue);
    expect(replay.exportReplay().commandLog).toEqual(log);
  });

  it('permits a flat or single-level site and rejects a two-level footprint before spending', () => {
    const sim = scenario();
    expect(sim.nav.canPlaceBuilding(12, 12, 2, 2)).toBe(true);
    expect(sim.nav.canPlaceBuilding(14, 14, 2, 2)).toBe(true);
    expect(sim.nav.canPlaceBuilding(15, 15, 2, 2)).toBe(false);
    const builder = [...sim.entities.values()].find(e => e.ownerId === 0 && e.defId === 'villager')!;
    const player = sim.players.get(0)!;
    const wood = player.resources.wood;
    const build = (tile: number): SimCommand => ({
      type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: 'house', tileX: tile, tileY: tile,
    });
    sim.step([build(15)]);
    expect(player.resources.wood).toBe(wood);
    expect([...sim.entities.values()].some(e => e.defId === 'house')).toBe(false);
    sim.step([build(14)]);
    expect(player.resources.wood).toBeLessThan(wood);
    expect([...sim.entities.values()].some(e => e.defId === 'house')).toBe(true);
  });

  it('channels a conversion for 90 ticks, transfers population and emits one conversion event', () => {
    const sim = scenario();
    sim.step([{ type: 'debug_spawn_entity', playerId: 0, ownerId: 1, defId: 'militia', tileX: 25, tileY: 20 }]);
    const target = [...sim.entities.values()].find(e => e.ownerId === 1 && e.defId === 'militia')!;
    target.stance = 'no_attack';
    const from = sim.players.get(1)!;
    const before = from.population;
    const monk = sim.spawnEntityAtTile('monk', 0, 20, 20, true);
    sim.step([attack(monk, target)]);
    expect(sim.getRenderSnapshot(0).entities.find(e => e.id === monk.id)?.convertingTargetId).toBe(target.id);
    for (let i = 1; i < 89; i++) sim.step();
    expect(target.ownerId).toBe(1);
    sim.step();
    expect(target).toMatchObject({ ownerId: 0, action: 'idle', waypoints: [] });
    expect(target.targetEntityId).toBeUndefined();
    expect(monk.convertCooldownTicks).toBe(240);
    expect(from.population).toBe(before - 1);
    expect(sim.getRenderSnapshot(0).events.filter(e => e.type === 'unit_converted')).toEqual([
      expect.objectContaining({ entityId: target.id, oldOwnerId: 1, newOwnerId: 0 }),
    ]);
  });

  it('resolves facing, veteran promotions and splash at an explicitly ordered empty coordinate', () => {
    const sim = scenario();
    const knight = sim.spawnEntityAtTile('knight', 0, 20, 20, true);
    knight.stance = 'no_attack';
    const victim = sim.spawnEntityAtTile('militia', 1, 21, 20, true);
    victim.x = knight.x + 750;
    victim.stance = 'no_attack';
    const hit = (facing: number) => {
      victim.hp = victim.maxHp;
      victim.facingMilliDeg = facing;
      knight.attackCooldownTicks = 0;
      sim.step([attack(knight, victim)]);
      return victim.maxHp - victim.hp;
    };
    const front = hit(180_000);
    expect(front).toBeGreaterThan(0);
    expect(hit(90_000)).toBe(Math.floor(front * 115 / 100));
    expect(hit(0)).toBe(Math.floor(front * 130 / 100));
    let hp = knight.maxHp;
    for (let kills = 1; kills <= 7; kills++) {
      const enemy = sim.spawnEntityAtTile('militia', 1, 21, 20, true);
      enemy.x = knight.x + 750;
      enemy.hp = 1;
      enemy.stance = 'no_attack';
      knight.attackCooldownTicks = 0;
      sim.step([attack(knight, enemy)]);
      expect(knight.killCount).toBe(kills);
      const rank = kills >= 5 ? 2 : kills >= 2 ? 1 : 0;
      expect(knight.veteranRank ?? 0).toBe(rank);
      if (kills === 2 || kills === 5) {
        hp = Math.floor(hp * 115 / 100);
        expect(knight.hp).toBe(hp);
        expect(knight.maxHp).toBe(hp);
        expect(hit(180_000)).toBe(front + rank);
        expect(sim.getRenderSnapshot(0).entities.find(e => e.id === knight.id)?.veteranRank).toBe(rank);
      }
    }

    const siege = sim.spawnEntityAtTile('mangonel', 0, 13, 8, true);
    siege.stance = 'no_attack';
    const start = siege.x;
    const target = { x: start + 8000, y: siege.y };
    sim.step([{ type: 'attack_ground', playerId: 0, entityIds: [siege.id], target }]);
    until(sim, () => sim.projectiles.some(p => p.sourceEntityId === siege.id), 80);
    expect(siege.x).toBeGreaterThan(start);
    expect(sim.projectiles.find(p => p.sourceEntityId === siege.id)).toMatchObject({
      kind: 'boulder', targetX: target.x, targetY: target.y,
    });
    const late = sim.spawnEntityAtTile('militia', 1, 21, 8, true);
    late.stance = 'no_attack';
    until(sim, () => late.hp < late.maxHp, 60);
  });

  it('consumes a real cavalry charge and only reflects a frontal impact against a stationary spear', () => {
    function clash(facing: number) {
      const sim = scenario();
      const horse = sim.spawnEntityAtTile('knight', 0, 14, 22, true);
      const spear = sim.spawnEntityAtTile('spearman', 1, 19, 22, true, facing);
      horse.stance = spear.stance = 'no_attack';
      sim.step([{ type: 'move', playerId: 0, entityIds: [horse.id], target: { x: spear.x, y: spear.y } }]);
      until(sim, () => Boolean(horse.chargeReady), 80);
      expect(sim.getRenderSnapshot(0).entities.find(e => e.id === horse.id)?.chargeReady).toBe(true);
      expect(sim.getRenderSnapshot(1).entities.find(e => e.id === spear.id)?.bracing).toBe(true);
      sim.step([attack(horse, spear)]);
      until(sim, () => spear.hp < spear.maxHp, 60);
      expect(horse.chargeReady).toBeFalsy();
      return { recoil: horse.maxHp - horse.hp, damage: spear.maxHp - spear.hp };
    }
    const front = clash(180_000);
    const rear = clash(0);
    expect(front.recoil).toBe(12);
    expect(rear.recoil).toBe(0);
    expect(rear.damage).toBeGreaterThan(Math.floor(front.damage * 130 / 100));
  });

  it('leaves contested sheep neutral, lets their sole escort move them and allows recapture', () => {
    const sim = scenario();
    const sheep = sim.spawnEntityAtTile('sheep', GAIA_PLAYER_ID, 20, 20, true);
    const first = sim.spawnEntityAtTile('scout_cavalry', 0, 18, 20, true);
    const second = sim.spawnEntityAtTile('scout_cavalry', 1, 22, 20, true);
    first.stance = second.stance = 'no_attack';
    sim.step();
    expect(sheep.ownerId).toBe(GAIA_PLAYER_ID);
    second.x += 6000;
    sim.step();
    expect(sheep.ownerId).toBe(0);
    const start = sheep.x;
    sim.step([{ type: 'move', playerId: 0, entityIds: [sheep.id], target: { x: start + 4000, y: sheep.y } }]);
    until(sim, () => sheep.x > start, 12);
    first.x -= 6000;
    second.x = sheep.x + 1800;
    sim.step();
    expect(sheep.ownerId).toBe(1);
  });
});

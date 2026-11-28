import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function field() {
  const size = 40;
  return new SimEngine(registry, { seed: 97, map: {
    id: 'territory', name: 'Territory', templateId: 'open_plains', formatVersion: 1, seed: 97,
    width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
    playerStarts: [], placements: [], triggers: [],
  }, players: [{ playerId: 0, civId: 'aegis_kingdom', name: 'Hunters', team: 0, colorIndex: 0, isAI: false }] });
}

function until(sim: SimEngine, reached: () => boolean, budget: number) {
  for (let i = 0; i < budget && !reached(); i++) sim.step();
  expect(reached(), `condition unfulfilled at tick ${sim.tick}`).toBe(true);
}

describe('territorial wildlife and hunting', () => {
  it.each([['gray_wolf', 10], ['brown_bear', 25], ['desert_lion', 20]] as const)(
    '%s pursues and bites a villager, then pays its bounty exactly once', (defId, bounty) => {
      const sim = field();
      const worker = sim.spawnEntityAtTile('villager', 0, 12, 12, true);
      const beast = sim.spawnEntityAtTile(defId, GAIA_PLAYER_ID, 16, 12, true);
      const startingGold = sim.players.get(0)!.resources.gold;
      const birthX = beast.x;
      sim.step();
      expect(beast.targetEntityId).toBe(worker.id);
      expect(sim.getRenderSnapshot(0).entities.find(e => e.id === beast.id)?.wildlifeEnraged).toBe(true);
      until(sim, () => worker.hp < worker.maxHp, 60);
      expect(beast.x).toBeLessThan(birthX);
      for (let i = 0; i < 6; i++) sim.spawnEntityAtTile('archer', 0, 10, 10 + i, true);
      until(sim, () => beast.action === 'dead', 160);
      for (let i = 0; i < 50; i++) sim.step();
      expect(sim.players.get(0)!.resources.gold - startingGold).toBe(bounty);
    });

  it('a hunted boar follows the villager into town-center arrow fire and leaves harvestable meat', () => {
    const sim = field();
    const tc = sim.spawnEntityAtTile('town_center', 0, 4, 12, true);
    const garrison = Array.from({ length: 8 }, (_, i) => sim.spawnEntityAtTile('archer', 0, 8, 12 + i % 4, true).id);
    const hunter = sim.spawnEntityAtTile('villager', 0, 13, 14, true);
    const boar = sim.spawnEntityAtTile('wild_boar', GAIA_PLAYER_ID, 14, 14, true);
    const stock = sim.getDefForEntity(boar).resourceNode!.initialAmount;
    sim.step([{ type: 'garrison', playerId: 0, entityIds: garrison, buildingId: tc.id }]);
    expect(boar.wildlifeEnraged).toBeFalsy();
    expect(boar.hp).toBe(75);
    const hunt: SimCommand = { type: 'gather', playerId: 0, entityIds: [hunter.id], resourceEntityId: boar.id };
    sim.step([hunt]);
    until(sim, () => !!boar.wildlifeEnraged, 40);
    expect(boar.hp).toBeLessThan(75);
    expect(boar.resourceRemaining).toBe(stock);
    expect(boar.targetEntityId).toBe(hunter.id);
    const start = boar.x;
    sim.step([{ type: 'move', playerId: 0, entityIds: [hunter.id], target: { x: 9000, y: hunter.y } }]);
    until(sim, () => sim.projectiles.some(p => p.sourceEntityId === tc.id && p.targetEntityId === boar.id), 90);
    expect(boar.x).toBeLessThan(start - 2000);
    until(sim, () => !!boar.resourceFelled, 120);
    expect(boar).toMatchObject({ hp: 0, resourceRemaining: stock, wildlifeEnraged: false });
    expect(hunter.hp).toBeGreaterThan(0);
    const { x, y } = boar;
    sim.step([hunt]);
    until(sim, () => hunter.carryAmount > 0, 120);
    expect(boar).toMatchObject({ x, y, resourceRemaining: stock - hunter.carryAmount });
  });

  it('returns home after the prey escapes the leash', () => {
    const sim = field();
    const scout = sim.spawnEntityAtTile('scout_cavalry', 0, 14, 12, true);
    const wolf = sim.spawnEntityAtTile('gray_wolf', GAIA_PLAYER_ID, 10, 12, true);
    const { x, y } = wolf;
    sim.step([{ type: 'move', playerId: 0, entityIds: [scout.id], target: { x: 30500, y } }]);
    expect(wolf.wildlifeEnraged).toBe(true);
    until(sim, () => !!wolf.wildlifeReturning, 160);
    expect(wolf.wildlifeEnraged).toBe(false);
    until(sim, () => wolf.x === x && wolf.y === y, 160);
    expect(wolf.targetEntityId).toBeUndefined();
  });

  it('a scout drives deer away and the recorded orders replay to identical hashes', () => {
    function setup() {
      const sim = field();
      const scout = sim.spawnEntityAtTile('scout_cavalry', 0, 10, 20, true);
      const deer = sim.spawnEntityAtTile('deer', GAIA_PLAYER_ID, 13, 20, true);
      return { sim, scout, deer };
    }
    const { sim, scout, deer } = setup();
    const birthX = deer.x;
    sim.step([{ type: 'move', playerId: 0, entityIds: [scout.id], target: { x: 22500, y: scout.y } }]);
    for (let i = 0; i < 100; i++) sim.step();
    expect(deer.x).toBeGreaterThan(birthX + 4200);
    const replay = setup().sim;
    const recording = sim.exportReplay();
    const commands = new Map(recording.commandLog.map(bundle => [bundle.tick, bundle.commands]));
    while (replay.tick < sim.tick) replay.step(commands.get(replay.tick));
    expect(replay.exportReplay().checksums).toEqual(recording.checksums);
    expect(replay.computeStateHash()).toBe(sim.computeStateHash());
  });
});

import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { distMilli } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';

function worksite() {
  const size = 32;
  const sim = new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), {
    seed: 19,
    players: [{ playerId: 0, civId: 'aegis_kingdom', name: 'Worker', colorIndex: 0, team: 0, isAI: false }],
    map: {
      formatVersion: 1, id: 'worksite', name: 'Worksite', templateId: 'open_plains', seed: 19,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
  });
  const worker = sim.spawnEntityAtTile('villager', 0, 11, 12, true);
  const gather = (target: SimEntity) => sim.step([{
    type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: target.id,
  }]);
  const view = (entity: SimEntity) => sim.getRenderSnapshot(0).entities.find(e => e.id === entity.id)!;
  return { sim, worker, gather, view };
}

function until(sim: SimEngine, reached: () => boolean, budget: number) {
  for (let i = 0; i < budget && !reached(); i++) sim.step();
  expect(reached(), `Condition unfulfilled at tick ${sim.tick}`).toBe(true);
}

describe('villager work at the resource', () => {
  it('fells a tree on the first stroke within 1.05 tiles and hashes its felled state', () => {
    const { sim, worker, gather, view } = worksite();
    const tree = sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 14, 12, true);
    const initial = tree.resourceRemaining!;
    gather(tree);
    expect(view(tree).resourceFelled).toBeUndefined();
    expect(view(worker)).toMatchObject({ villagerRole: 'lumberjack', interactTargetId: tree.id });

    until(sim, () => !!tree.resourceFelled || worker.gatherAccumMilli > 0, 100);
    expect(worker.gatherAccumMilli).toBeGreaterThan(0);
    expect(tree.resourceFelled).toBe(true);
    expect(distMilli(worker.x, worker.y, tree.x, tree.y)).toBeLessThan(1050);
    expect(view(tree)).toMatchObject({ resourceFelled: true, resourceInitial: initial, resourceRemaining: initial });
    expect(view(tree).villagerRole).toBeUndefined();
    const felledHash = sim.computeStateHash();
    tree.resourceFelled = false;
    expect(sim.computeStateHash()).not.toBe(felledHash);
    tree.resourceFelled = true;

    // Later arrivals also need free berths when their preferred side is already occupied.
    sim.spawnEntityAtTile('lumber_camp', 0, 4, 10, true);
    const joiners = [10, 11, 14].map(y => sim.spawnEntityAtTile('villager', 0, 11, y, true));
    sim.step([{ type: 'gather', playerId: 0, entityIds: joiners.map(e => e.id), resourceEntityId: tree.id }]);
    until(sim, () => joiners.every(e => e.gatherAccumMilli > 0), 140);
    const cutters = [worker, ...joiners];
    for (const [i, a] of cutters.entries()) {
      for (const b of cutters.slice(i + 1)) {
        expect(distMilli(a.x, a.y, b.x, b.y)).toBeGreaterThanOrEqual(2 * sim.getDefForEntity(a).footprint.radiusMilli!);
      }
    }
  });

  it('walks up to a sheep before the first cut', () => {
    const { sim, worker, gather, view } = worksite();
    const sheep = sim.spawnEntityAtTile('sheep', GAIA_PLAYER_ID, 14, 12, true);
    gather(sheep);
    expect(sheep.resourceFelled).toBeUndefined();
    until(sim, () => !!sheep.resourceFelled || worker.gatherAccumMilli > 0, 100);
    expect(worker.gatherAccumMilli).toBeGreaterThan(0);
    expect(distMilli(worker.x, worker.y, sheep.x, sheep.y)).toBeLessThan(900);
    expect(view(sheep).resourceFelled).toBe(true);
    expect(view(worker)).toMatchObject({ villagerRole: 'shepherd', interactTargetId: sheep.id });
  });

  it('switches from building a farm to working inside it', () => {
    const { sim, worker, gather, view } = worksite();
    const farm = sim.spawnEntityAtTile('farm', 0, 13, 11, false);
    gather(farm);
    expect(view(worker)).toMatchObject({ action: 'building', villagerRole: 'builder', interactTargetId: farm.id });
    const builder = sim.getDefForEntity(worker);
    const workTicks = Math.ceil(farm.constructionWorkTotal / builder.gatherer!.buildPowerPerTick);
    const travelTicks = Math.ceil(distMilli(worker.x, worker.y, farm.x, farm.y) / builder.locomotion!.speedMilliPerTick);
    until(sim, () => worker.gatherAccumMilli > 0, workTicks + travelTicks + 4);
    expect(farm.isComplete).toBe(true);
    expect(distMilli(worker.x, worker.y, farm.x, farm.y)).toBeLessThanOrEqual(1100);
    expect(view(worker)).toMatchObject({ action: 'gathering', villagerRole: 'farmer', interactTargetId: farm.id });
    expect(view(farm).resourceFelled).toBeUndefined();
  });

  it('harvests at a free corner with all four faces of the tree blocked', () => {
    const { sim, worker, gather } = worksite();
    const tree = sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 14, 12, true);
    for (const [dx, dy] of [[1, 0], [0, 1], [-1, 0], [0, -1]] as const) {
      sim.spawnEntityAtTile('palisade_wall', 0, 14 + dx, 12 + dy, true);
    }
    gather(tree);
    until(sim, () => worker.carryAmount > 0, 180);
    expect(tree.resourceFelled).toBe(true);
    const dx = Math.abs(worker.x - tree.x) - 500;
    const dy = Math.abs(worker.y - tree.y) - 500;
    const radius = sim.getDefForEntity(worker).footprint.radiusMilli!;
    expect(Math.min(dx, dy)).toBeGreaterThanOrEqual(radius);
    expect(dx * dx + dy * dy).toBeLessThanOrEqual((radius + 380) ** 2);
  });

  it('changes role with the order and retains the hunting role while returning food', () => {
    const { sim, worker, gather, view } = worksite();
    expect(view(worker).villagerRole).toBe('idle');
    const tc = sim.spawnEntityAtTile('town_center', 0, 5, 10, true);
    const assignments = [
      ['gold_mine', 'gold_miner'], ['stone_mine', 'stone_miner'], ['berry_bush', 'forager'],
    ] as const;
    for (const [i, [defId, role]] of assignments.entries()) {
      const node = sim.spawnEntityAtTile(defId, GAIA_PLAYER_ID, 13 + i, 15, true);
      gather(node);
      expect(view(worker)).toMatchObject({ villagerRole: role, interactTargetId: node.id });
    }
    const deer = sim.spawnEntityAtTile('deer', GAIA_PLAYER_ID, 14, 12, true);
    gather(deer);
    until(sim, () => worker.carryAmount > 0, 110);
    expect(view(worker)).toMatchObject({ villagerRole: 'hunter', interactTargetId: deer.id });
    expect(deer.resourceFelled).toBe(true);
    const food = sim.players.get(0)!.resources.food;
    gather(tc);
    expect(view(worker)).toMatchObject({ action: 'returning', villagerRole: 'hunter', interactTargetId: tc.id });
    until(sim, () => sim.players.get(0)!.resources.food > food, 120);
    expect(view(worker).interactTargetId).toBe(deer.id);
  });
});

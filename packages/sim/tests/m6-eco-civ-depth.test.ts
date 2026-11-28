import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimEntity } from '../src/index.js';

// An expansion civilization exercises the hooks independently of the eight base civilizations.
const pack = structuredClone(BASE_CONTENT_PACK);
// Keep the mill's 15% contribution measurable against the fixture's unmodified food rate.
pack.economicPolicies = [];
const civId = 'm6_test_civ';
pack.civilizations.push({
  ...pack.civilizations[0]!, id: civId, modifiers: [], startingResources: { food: 500, wood: 500, gold: 500, stone: 500 },
  hooks: [
    { id: 'test_rebate', event: 'onBuildingComplete', params: { refundPercent: 20 } },
    { id: 'test_loot', event: 'onKill', params: { victimKind: 'unit', wood: 3, gold: 11 } },
    { id: 'test_mend', event: 'periodicAura', params: { targetKind: 'unit', tagFilter: 'infantry',
      intervalTicks: 10, healAmount: 2, outOfCombatOnly: true } },
  ],
});
// One base food unit per tick makes the integer resource deltas directly comparable.
const gatherer = pack.entities.find(d => d.id === 'villager')!.gatherer!;
gatherer.gatherPerTickMilli.food = 1000;
gatherer.carryCapacity = 200;
pack.entities.find(d => d.id === 'militia')!.trainTicks = 60;
pack.entities.find(d => d.id === 'town_center')!.populationProvided = 40;
const registry = new ContentRegistry([pack]);

function scenario(teams = [0, 1]): SimEngine {
  const size = 40;
  return new SimEngine(registry, {
    seed: 35, victoryMode: 'standard',
    map: {
      formatVersion: 1, id: 'm6', name: 'M6', templateId: 'open_plains', seed: 35,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [[4, 4], [35, 34], [4, 34]].slice(0, teams.length).map(([x, y], i) =>
        ({ playerIndex: i, tileX: x!, tileY: y! })), placements: [], triggers: [],
    },
    players: teams.map((team, id) => ({ playerId: id, team, name: String(id), colorIndex: id, civId, isAI: false })),
  });
}

function advance(sim: SimEngine, ticks: number): void {
  for (let i = 0; i < ticks; i++) sim.step();
}

function gather(worker: SimEntity, node: SimEntity): SimCommand {
  return { type: 'gather', playerId: worker.ownerId, entityIds: [worker.id], resourceEntityId: node.id };
}

function train(building: SimEntity, unitDefId: string): SimCommand {
  return { type: 'train', playerId: building.ownerId, buildingId: building.id, unitDefId, count: 1 };
}

describe('M6 economy, civilization hooks and sacred sites', () => {
  it('keeps a returning farmer’s slot, diverts to the nearest free farm and idles the overflow', () => {
    const sim = scenario();
    const field = sim.spawnEntityAtTile('farm', 0, 14, 15, true);
    const spare = sim.spawnEntityAtTile('farm', 0, 19, 15, true);
    sim.spawnEntityAtTile('farm', 0, 25, 15, true);
    sim.spawnEntityAtTile('farm', 1, 14, 19, true);
    const first = sim.spawnEntityAtTile('villager', 0, 15, 16, true);
    first.carryType = 'food';
    first.carryAmount = gatherer.carryCapacity - 1;
    sim.step([gather(first, field)]);
    for (let i = 0; i < 15 && first.action !== 'returning'; i++) sim.step();
    expect(first.action).toBe('returning');

    const second = sim.spawnEntityAtTile('villager', 0, 12, 15, true);
    const third = sim.spawnEntityAtTile('villager', 0, 12, 16, true);
    sim.step([gather(second, field), gather(third, field)]);
    expect([first.gatherTargetId, second.gatherTargetId, third.gatherTargetId]).toEqual([field.id, spare.id, undefined]);
    expect(third.action).toBe('idle');
    const snapshot = sim.getRenderSnapshot(0);
    for (const plot of [field, spare]) {
      expect(snapshot.entities.find(e => e.id === plot.id)).toMatchObject({ activeGatherers: 1, maxGatherers: 1 });
    }
  });

  it('applies mill proximity to harvested food and blacksmith proximity to training time', () => {
    const sim = scenario();
    sim.spawnEntityAtTile('mill', 0, 14, 19, true);
    const near = sim.spawnEntityAtTile('farm', 0, 10, 19, true);
    const far = sim.spawnEntityAtTile('farm', 0, 22, 19, true);
    const first = sim.spawnEntityAtTile('villager', 0, 11, 20, true);
    const second = sim.spawnEntityAtTile('villager', 0, 23, 20, true);
    sim.spawnEntityAtTile('blacksmith', 0, 13, 10, true);
    const workshop = sim.spawnEntityAtTile('barracks', 0, 17, 10, true);
    const isolated = sim.spawnEntityAtTile('barracks', 0, 28, 10, true);
    sim.step([gather(first, near), gather(second, far), train(workshop, 'militia'), train(isolated, 'militia')]);
    const snapshot = sim.getRenderSnapshot(0);
    expect(snapshot.entities.find(e => e.id === near.id)?.influenceBonusPct).toBe(15);
    expect(snapshot.entities.find(e => e.id === workshop.id)?.influenceBonusPct).toBe(20);
    advance(sim, 9);
    const baseline = [first.carryAmount, second.carryAmount] as const;
    advance(sim, 40);
    expect(first.carryAmount - baseline[0]).toBeGreaterThanOrEqual(41);
    expect(second.carryAmount - baseline[1]).toBe(36);
    advance(sim, 2);
    expect(workshop.productionQueue).toHaveLength(0);
    expect(isolated.productionQueue[0]?.id).toBe('militia');
    advance(sim, 8);
    expect(isolated.productionQueue).toHaveLength(0);
  });

  it('executes declared completion refunds, hostile kill loot and periodic out-of-combat healing', () => {
    const sim = scenario();
    const player = sim.players.get(0)!;
    const builder = [...sim.entities.values()].find(e => e.ownerId === 0 && e.defId === 'villager')!;
    const startWood = player.resources.wood;
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true },
      { type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: 'house', tileX: 10, tileY: 10 }]);
    const cost = registry.getEntity('house').cost!.wood;
    expect(player.resources.wood).toBe(startWood - cost + Math.floor(cost * 20 / 100));
    sim.getRenderSnapshot(0);
    const soldier = sim.spawnEntityAtTile('militia', 0, 16, 16, true);
    const patient = sim.spawnEntityAtTile('militia', 0, 8, 25, true);
    const enemy = sim.spawnEntityAtTile('militia', 1, 17, 16, true);
    enemy.x = soldier.x + 650;
    soldier.hp = patient.hp = 20;
    enemy.hp = 1;
    enemy.stance = 'no_attack';
    const prior = { ...player.resources };
    sim.step([{ type: 'attack_target', playerId: 0, entityIds: [soldier.id], targetEntityId: enemy.id }]);
    expect(enemy.action).toBe('dead');
    expect(player.resources).toEqual({ ...prior, wood: prior.wood + 3, gold: prior.gold + 11 });
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'civ_bonus_triggered', playerId: 0 }));
    advance(sim, 10);
    expect(patient.hp).toBe(22);
    expect(soldier.hp).toBe(20);
  });

  it('blocks contested capture, pays each owner and cancels the shared sacred clock on alliance loss', () => {
    const sim = scenario([0, 0, 2]);
    const west = sim.spawnEntityAtTile('sacred_site', GAIA_PLAYER_ID, 15, 17, true);
    const east = sim.spawnEntityAtTile('sacred_site', GAIA_PLAYER_ID, 26, 17, true);
    sim.spawnEntityAtTile('monk', 0, 15, 18, true).stance = 'no_attack';
    sim.spawnEntityAtTile('monk', 1, 26, 18, true).stance = 'no_attack';
    const guard = sim.spawnEntityAtTile('militia', 2, 27, 17, true);
    guard.stance = 'no_attack';
    advance(sim, 20);
    expect(sim.getRenderSnapshot(0).entities.find(e => e.id === west.id)?.sacredCaptureProgress).toBe(0.2);
    advance(sim, 80);
    expect(west.sacredOwnerId).toBe(0);
    expect(east.sacredOwnerId).toBeUndefined();
    expect(sim.getRenderSnapshot(0).victoryCountdown).toBeUndefined();
    sim.step([{ type: 'debug_kill_entities', playerId: 2, entityIds: [guard.id] }]);
    advance(sim, 99);
    const snapshot = sim.getRenderSnapshot(1);
    expect(snapshot.events).toContainEqual(expect.objectContaining({ type: 'sacred_site_captured', entityId: east.id, ownerId: 1 }));
    expect(snapshot.victoryCountdown).toMatchObject({ kind: 'sacred_sites', totalTicks: 4800 });
    const owners = [sim.players.get(0)!, sim.players.get(1)!];
    const gold = owners.map(p => p.resources.gold);
    advance(sim, 40);
    expect(owners.map(p => p.resources.gold)).toEqual(gold.map(value => value + 2));
    expect(sim.getRenderSnapshot(0).victoryCountdown?.remainingTicks).toBe(snapshot.victoryCountdown!.remainingTicks - 40);
    sim.step([{ type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' }]);
    expect(sim.getRenderSnapshot(0).victoryCountdown).toBeUndefined();
  });

  it('filters advisory commands by role while preserving direct orders and military-only groups', () => {
    for (const mode of ['economy', 'military'] as const) {
      const sim = scenario();
      sim.step(); // Enable between decision ticks so both roles start from the same idle queue.
      sim.step([{ type: 'set_player_autopilot', playerId: 0, enabled: true, mode }]);
      const worker = sim.spawnEntityAtTile('villager', 0, 12, 10, true);
      const soldier = sim.spawnEntityAtTile('militia', 0, 12, 12, true);
      const berries = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 13, 10, true);
      const barracks = sim.spawnEntityAtTile('barracks', 0, 18, 13, true);
      const tc = [...sim.entities.values()].find(e => e.ownerId === 0 && e.defId === 'town_center')!;
      const march: SimCommand = { type: 'attack_move', playerId: 0, entityIds: [worker.id, soldier.id], target: { x: 21_500, y: 12_500 } };
      sim.setAIController(0, { id: 'mixed_orders', difficulty: 'standard',
        decide: () => [gather(worker, berries), march, train(tc, 'villager'), train(barracks, 'militia')] });
      sim.step();
      expect(sim.getRenderSnapshot(0).players[0]?.autopilotMode).toBe(mode);
      expect(worker.gatherTargetId).toBe(mode === 'economy' ? berries.id : undefined);
      expect(worker.attackMoveTarget).toBeUndefined();
      expect(Boolean(soldier.attackMoveTarget)).toBe(mode === 'military');
      expect(tc.productionQueue.map(q => q.id)).toEqual(mode === 'economy' ? ['villager'] : []);
      expect(barracks.productionQueue.map(q => q.id)).toEqual(mode === 'military' ? ['militia'] : []);
      if (mode === 'economy') {
        sim.step([{ ...march, entityIds: [soldier.id] }]);
        expect(soldier.attackMoveTarget).toBeDefined();
      }
    }
  });

  it('reconstructs a sacred-site capture and actual economy autopilot from the recorded inputs', () => {
    const make = () => {
      const sim = scenario();
      sim.spawnEntityAtTile('sacred_site', GAIA_PLAYER_ID, 16, 18, true);
      sim.spawnEntityAtTile('monk', 0, 16, 19, true);
      return sim;
    };
    const live = make();
    const hashes: number[] = [];
    for (let tick = 0; tick < 105; tick++) {
      const commands: SimCommand[] = tick === 0 ? [{ type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'economy' }] :
        tick === 30 ? [{ type: 'set_player_autopilot', playerId: 0, enabled: false }] : [];
      live.step(commands);
      hashes.push(live.computeStateHash());
    }
    expect([...live.entities.values()].find(e => e.defId === 'town_center')!.productionQueue.length).toBeGreaterThan(0);
    expect(live.getRenderSnapshot(0).victoryCountdown?.kind).toBe('sacred_sites');
    const recorded = live.exportReplay();
    const replay = make();
    for (const hash of hashes) {
      replay.step(recorded.commandLog.find(bundle => bundle.tick === replay.tick)?.commands);
      expect(replay.computeStateHash()).toBe(hash);
    }
    expect(replay.exportReplay().checksums).toEqual(recorded.checksums);
  });
});

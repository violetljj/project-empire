import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile } from '@empire/math';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function pasture() {
  const width = 32;
  const map: MapDocument = {
    formatVersion: 1, id: 'pasture', name: 'Pasture', templateId: 'open_plains', seed: 21, width, height: width,
    terrain: Array(width * width).fill('grass'), elevation: Array.from({ length: width * width }, (_, i) => i % width < 15 ? 1 : 2),
    placements: [], playerStarts: [], triggers: [],
  };
  for (let y = 7; y <= 13; y++) {
    map.terrain[y * width + 11] = 'deep_water';
    map.terrain[y * width + 13] = 'shallow_water';
  }
  const sim = new SimEngine(registry, { seed: map.seed, map, players: [
    { playerId: 0, name: 'Worker', civId: 'aegis_kingdom', team: 0, colorIndex: 0, isAI: false },
  ] });
  const sheep = sim.spawnEntityAtTile('sheep', GAIA_PLAYER_ID, 10, 10, true);
  const deer = sim.spawnEntityAtTile('deer', GAIA_PLAYER_ID, 14, 10, true);
  const worker = sim.spawnEntityAtTile('villager', 0, 3, 3, true);
  sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 14, 11, true);
  return { sim, sheep, deer, worker };
}

it('walks and grazes on dry, unblocked ground within 2.2 tiles of each birthplace', () => {
  const { sim, sheep, deer } = pasture();
  const animals = [sheep, deer].map(e => ({
    e, homeX: e.x, homeY: e.y, steps: 0, maxStepSq: 0, maxRadiusSq: 0, blockedSteps: 0, wrongElevation: 0,
  }));
  const rng = sim.rng.getState();
  for (let tick = 0; tick < 360; tick++) {
    const before = animals.map(({ e }) => ({ x: e.x, y: e.y }));
    sim.step();
    for (const [i, a] of animals.entries()) {
      const from = before[i]!, { e } = a;
      const stepSq = (from.x - e.x) ** 2 + (from.y - e.y) ** 2;
      if (stepSq) a.steps++;
      a.maxStepSq = Math.max(a.maxStepSq, stepSq);
      a.maxRadiusSq = Math.max(a.maxRadiusSq, (a.homeX - e.x) ** 2 + (a.homeY - e.y) ** 2);
      if (!sim.nav.canTravel(from, e, PassabilityDomain.LAND)) a.blockedSteps++;
      const elevation = sim.map.elevation[milliToTile(e.y) * sim.map.width + milliToTile(e.x)]!;
      if (e.z !== elevation * 750) a.wrongElevation++;
    }
  }
  for (const a of animals) {
    expect(a.maxStepSq).toBeLessThanOrEqual(22 ** 2);
    expect(a.maxRadiusSq).toBeLessThanOrEqual(2200 ** 2);
    expect(a.blockedSteps).toBe(0);
    expect(a.wrongElevation).toBe(0);
    expect(a.steps).toBeGreaterThan(40);
    expect(a.steps).toBeLessThan(360);
  }
  expect(sim.rng.getState()).toEqual(rng);
});

it('replays a recorded gather order with identical checkpoints and final stateHash', () => {
  const { sim: live, sheep, worker } = pasture();
  const order: SimCommand = { type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: sheep.id };
  while (live.tick < 210) live.step(live.tick === 45 ? [order] : []);
  const recording = live.exportReplay();
  const { sim: replay } = pasture();
  const orders = new Map(recording.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  while (replay.tick < live.tick) replay.step(orders.get(replay.tick));
  expect(replay.exportReplay().checksums).toEqual(recording.checksums);
  expect(replay.computeStateHash()).toBe(live.computeStateHash());
});

it('stops both a claimed animal and a felled animal on the same tick', () => {
  const { sim, sheep, deer, worker } = pasture();
  for (let i = 0; i < 16; i++) sim.step();
  expect([sheep.action, deer.action]).toEqual(['moving', 'moving']);
  const pose = () => [sheep, deer].map(e => [e.x, e.y, e.z, e.facingMilliDeg]);
  const before = pose();
  deer.resourceFelled = true;
  sim.step([{ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: sheep.id }]);
  expect(worker.gatherTargetId).toBe(sheep.id);
  expect(sheep.resourceFelled).toBeFalsy();
  expect(pose()).toEqual(before);
  expect([sheep.waypoints, deer.waypoints]).toEqual([[], []]);
  for (let i = 0; i < 145; i++) sim.step();
  expect(pose()).toEqual(before);
});

it('keeps sheep flocks cleanly separated when grazing and when herded to one point', () => {
  const width = 32;
  const map: MapDocument = {
    formatVersion: 1, id: 'flock', name: 'Flock', templateId: 'open_plains', seed: 42, width, height: width,
    terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
    placements: [], playerStarts: [], triggers: [],
  };
  const makeSim = () => {
    const sim = new SimEngine(registry, { seed: map.seed, map, players: [
      { playerId: 0, name: 'Shepherd', civId: 'aegis_kingdom', team: 0, colorIndex: 0, isAI: false },
    ] });
    const flock = [
      sim.spawnEntityAtTile('sheep', 0, 12, 12, true),
      sim.spawnEntityAtTile('sheep', 0, 12, 12, true),
      sim.spawnEntityAtTile('sheep', 0, 12, 13, true),
      sim.spawnEntityAtTile('sheep', 0, 13, 12, true),
    ];
    return { sim, flock };
  };
  const { sim, flock } = makeSim();
  const cmd: SimCommand = { type: 'move', playerId: 0, entityIds: flock.map(s => s.id), target: { x: 18500, y: 18500 } };
  for (let t = 0; t < 420; t++) sim.step(t === 2 ? [cmd] : []);
  let minDistSq = Infinity;
  for (let i = 0; i < flock.length; i++) {
    for (let j = i + 1; j < flock.length; j++) {
      const a = flock[i]!, b = flock[j]!;
      minDistSq = Math.min(minDistSq, (a.x - b.x) ** 2 + (a.y - b.y) ** 2);
    }
  }
  expect(minDistSq).toBeGreaterThanOrEqual(820 ** 2);

  // Confirm 100% deterministic replay with flock separation active.
  const { sim: replay } = makeSim();
  for (let t = 0; t < 420; t++) replay.step(t === 2 ? [cmd] : []);
  expect(replay.computeStateHash()).toBe(sim.computeStateHash());
});

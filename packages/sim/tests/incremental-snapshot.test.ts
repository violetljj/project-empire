import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type EntityRenderState, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import type { IncrementalRenderSnapshot } from '../src/engine/incremental-snapshot.js';
import { renderStateHash } from '../src/engine/snapshot-builder.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function field(size = 32, forest = 0) {
  return new SimEngine(registry, {
    seed: 591, seasonsEnabled: true,
    players: [
      { playerId: 0, civId: 'aegis_kingdom', name: 'West', colorIndex: 0, team: 0, isAI: false },
      { playerId: 1, civId: 'aegis_kingdom', name: 'East', colorIndex: 1, team: 1, isAI: false },
    ],
    map: {
      formatVersion: 1, id: 'incremental', name: 'Incremental', templateId: 'open_plains', seed: 591,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [], triggers: [],
      placements: Array.from({ length: forest }, (_, i) => ({
        defId: 'pine_tree', ownerId: GAIA_PLAYER_ID, tileX: i % size, tileY: Math.floor(i / size), facingMilliDeg: 0,
      })),
    },
  });
}

function apply(view: Map<number, EntityRenderState>, delta: IncrementalRenderSnapshot) {
  if (delta.full) view.clear();
  for (const id of delta.removed) view.delete(id);
  for (const entity of delta.snapshot.entities) view.set(entity.id, entity);
  return { ...delta.snapshot, entities: [...view.values()].sort((a, b) => a.id - b.id) };
}

it.each([0, -1])('matches independent full snapshots field by field and hashes for viewer %s through queued orders, fog and entity lifecycles', viewer => {
  function setup() {
    const sim = field();
    sim.spawnEntityAtTile('town_center', 0, 3, 3, true);
    sim.spawnEntityAtTile('town_center', 1, 24, 24, true);
    const worker = sim.spawnEntityAtTile('villager', 0, 10, 9, true);
    const tree = sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 13, 9, true);
    const reserve = sim.spawnEntityAtTile('berry_bush', GAIA_PLAYER_ID, 21, 19, true);
    return { sim, worker, tree, reserve };
  }
  const native = setup(), full = setup();
  const view = new Map<number, EntityRenderState>();
  function compare(tick: number) {
    const debug = tick >= 20 && tick < 45;
    const delta = native.sim.getIncrementalRenderSnapshot(viewer, debug);
    const reference = full.sim.getRenderSnapshot(viewer, debug);
    // The complete observer view is deliberately read-only. Explicitly consume once here.
    if (viewer === -1) expect(full.sim.drainRenderEvents(viewer)).toStrictEqual(reference.events);
    expect(apply(view, delta)).toStrictEqual(reference);
    expect(delta.snapshot.stateHash).toBe(native.sim.computeStateHash());
    return delta;
  }
  expect(compare(0).full).toBe(true);
  expect(compare(0).snapshot.entities).toHaveLength(0);
  for (let tick = 0; tick < 80; tick++) {
    for (const { sim, worker, tree, reserve } of [native, full]) {
      const commands: SimCommand[] = [];
      if (tick === 0) commands.push({ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: tree.id });
      if (tick === 8) commands.push({ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: reserve.id, queued: true });
      if (tick === 28) {
        tree.resourceRemaining = Math.max(1, tree.resourceRemaining! - 10);
        tree.facingMilliDeg += 1000;
        tree.tradeCargoResource = 'wood';
      }
      if (tick === 32) tree.tradeCargoResource = undefined;
      if (tick === 47) sim.entities.delete(tree.id);
      if (tick === 48) sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 12, 12, true);
      if (tick === 57) {
        worker.x = 22_500;
        worker.y = 19_500;
      }
      sim.step(commands);
    }
    // Four simulation ticks can collapse into a single native publication.
    if (tick % 4 === 3) compare(tick);
  }
  expect(native.sim.getIncrementalRenderSnapshot(viewer === 0 ? -1 : 0).full).toBe(true);
});

it('reuses unchanged records in a 4,716-entity forest and emits only mutated stocks', () => {
  const sim = field(96, 4716);
  let delta = sim.getIncrementalRenderSnapshot(-1);
  expect(delta.snapshot.entities).toHaveLength(4716);
  const stock = sim.entities.get(40)!;
  for (let i = 0; i < 6; i++) {
    stock.resourceRemaining = i + 1;
    delta = sim.getIncrementalRenderSnapshot(-1);
    const reference = sim.getRenderSnapshot(-1);
    expect(delta.snapshot.stateHash).toBe(reference.stateHash);
    expect(delta.snapshot.entities.map(e => e.id)).toEqual([40]);
    expect(delta.removed).toHaveLength(0);
  }
  const sample = (read: () => unknown) => {
    const times: number[] = [];
    for (let i = 0; i < 60; i++) {
      stock.resourceRemaining = i + 10;
      const start = performance.now();
      read();
      if (i >= 20) times.push(performance.now() - start);
    }
    return times;
  };
  const median = (times: number[]) => [...times].sort((a, b) => a - b)[Math.floor(times.length / 2)]!.toFixed(2);
  const full = sample(() => sim.getRenderSnapshot(-1));
  const build = sample(() => sim.getIncrementalRenderSnapshot(-1));
  const hash = sample(() => sim.computeStateHash());
  const fastHash = sample(() => renderStateHash(sim, sim['state']));
  console.info(`4,716 entities, one stock update, 40 samples (ms P50) · full ${median(full)} · native ${median(build)} · hash ${median(hash)} · native hash ${median(fastHash)}`);
});

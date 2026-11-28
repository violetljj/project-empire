import { FogState, type EntityRenderState, type SimEvent } from '@empire/contracts';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { SnapshotDeltaEncoder, type SnapshotEntityChanges } from '../src/worker/snapshot-delta.js';
import { SnapshotFrames } from '../src/worker/snapshot-frames.js';
import type { ClientToWorkerMsg, SnapshotEffects, SnapshotPacket, WorkerToClientMsg } from '../src/worker/sim.worker.js';

let paint: FrameRequestCallback | undefined;
let frameId = 0;
beforeEach(() => {
  paint = undefined;
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    expect(paint).toBeUndefined();
    paint = callback;
    return ++frameId;
  });
  vi.stubGlobal('cancelAnimationFrame', () => { paint = undefined; });
});
afterEach(() => vi.unstubAllGlobals());

function draw(): void {
  const callback = paint;
  expect(callback).toBeDefined();
  paint = undefined;
  callback!(0);
}

function actor(id: number, x = 500): EntityRenderState {
  return { id, x, y: 500, z: 0, hp: 30, maxHp: 30, facingMilliDeg: 0, ownerId: 0,
    defId: 'villager', kind: 'unit', archStyle: 'generic', age: 'dark', action: 'idle' };
}

function packet(tick: number, entities: EntityRenderState[], removed?: readonly number[],
                effects: SnapshotEffects = { events: [] }): SnapshotPacket {
  return {
    type: 'snapshot', nativeRemoved: removed, sequence: tick,
    snapshot: { tick, stateHash: tick, viewerPlayerId: 0, mapWidth: 1, mapHeight: 1, players: [],
      entities, projectiles: [], fogGrid: Uint8Array.of(FogState.VISIBLE), ...effects },
  };
}

function fx(tick: number, event: SimEvent): SnapshotEffects {
  return {
    events: [event],
    muzzleFlashes: [{ sourceId: 1, tick, x: 0, y: 0, z: 0, yaw: 0, kind: 'matchlock', rounds: 1 }],
    artilleryImpacts: [{ kind: 'cannonball', x: tick, y: 0, z: 0 }],
    detonatedIds: new Set([tick]),
  };
}

it('updates a 4,716-entity wire baseline in place and preserves the previous paint for audio', () => {
  const opening = Array.from({ length: 4716 }, (_, i) => actor(i + 1));
  const framesSeen: Array<{ packet: SnapshotPacket; changes?: SnapshotEntityChanges }> = [];
  const frames = new SnapshotFrames((msg, _rebuild, changes) => framesSeen.push({ packet: msg, changes }));
  frames.baseline = opening;
  const wire = frames.baseline;
  frames.receive(packet(1, [actor(1, 501)], [11]));
  frames.receive(packet(2, [actor(1, 502), actor(4717)], [12]));
  expect(paint).toBeUndefined();
  expect(frames.baseline).toBe(wire);
  expect(opening).toHaveLength(4716);
  expect(opening[0]!.x).toBe(500);
  expect(wire[10]).toBe(opening[4715]);
  expect(wire[11]).toBe(opening[4714]);
  expect(wire.at(-1)!.id).toBe(4717);
  frames.start();
  draw();
  const first = framesSeen[0]!.packet.snapshot.entities;
  expect(first).toEqual(wire);
  expect(first[20]).toBe(opening[20]);
  expect(framesSeen[0]!.changes).toEqual({ upserts: [actor(1, 502), actor(4717)], removed: [11, 12] });

  frames.receive(packet(3, [actor(1, 503), actor(11)], [4717, 4716]));
  expect(first[0]!.x).toBe(502);
  expect(first.at(-1)!.id).toBe(4717);
  draw();
  const second = framesSeen[1]!.packet.snapshot.entities;
  expect(second[0]!.x).toBe(503);
  expect(first[0]!.x).toBe(502);
  expect(second).toEqual(wire);
  expect(new Set(second.map(e => e.id)).size).toBe(second.length);
  frames.receive(packet(4, [actor(4718)], []));
  draw();
  expect(framesSeen[2]!.packet.snapshot.entities).toBe(first);
  expect(second.at(-1)!.id).toBe(11);
  expect(first).toEqual(wire);
});

it('coalesces entity changes, feedback and effects in source order across native packets', () => {
  const seen: SnapshotPacket[] = [], acks: number[] = [];
  const frames = new SnapshotFrames(msg => seen.push(msg), seq => acks.push(seq));
  frames.baseline = [actor(1), actor(2)];
  frames.start();
  frames.receive(packet(1, [actor(3)], [2], fx(1, { type: 'entity_died', tick: 1,
    entityId: 2, ownerId: 0, defId: 'villager', x: 500, y: 500 })));
  frames.receive({
    ...packet(4, [actor(2), actor(1, 505)], [3], fx(4, { type: 'command_rejected', tick: 4, playerId: 0, reason: 'invalid' })),
    priorEffects: [fx(2, { type: 'command_rejected', tick: 2, playerId: 0, reason: 'blocked' }),
      fx(3, { type: 'command_rejected', tick: 3, playerId: 0, reason: 'invalid' })],
  });
  draw();
  expect(acks).toEqual([4]);
  const snapshot = seen[0]!.snapshot;
  expect(snapshot.entities.map(e => e.id)).toEqual([1, 2]);
  expect(snapshot.events.map(e => e.tick)).toEqual([1, 2, 3, 4]);
  expect(snapshot.muzzleFlashes?.map(e => e.tick)).toEqual([1, 2, 3, 4]);
  expect(snapshot.artilleryImpacts?.map(e => e.x)).toEqual([1, 2, 3, 4]);
  expect([...snapshot.detonatedIds!]).toEqual([1, 2, 3, 4]);
  expect(snapshot.stateHash).toBe(4);
});

it('takes a fresh full baseline on a view change and still decodes legacy slot packets', () => {
  const seen: Array<{ snapshot: SnapshotPacket['snapshot']; rebuild: boolean; changes?: SnapshotEntityChanges }> = [];
  const frames = new SnapshotFrames((msg, rebuild, changes) => seen.push({ snapshot: msg.snapshot, rebuild, changes }));
  frames.baseline = [actor(1)];
  frames.start();
  frames.receive(packet(1, [actor(1, 200)], [], { events: [{ type: 'command_rejected', tick: 1, playerId: 0, reason: 'stale' }] }));
  const full = packet(2, [actor(2), actor(3)]);
  full.resetView = true;
  full.snapshot.viewerPlayerId = -1;
  frames.receive(full);
  const spectatorDelta = packet(3, [actor(4)], [3]);
  spectatorDelta.snapshot.viewerPlayerId = -1;
  frames.receive(spectatorDelta);
  draw();
  expect(seen[0]).toMatchObject({ snapshot: { events: [], entities: [actor(2), actor(4)] }, rebuild: true });
  expect(seen[0]!.changes).toBeUndefined();

  const encoder = new SnapshotDeltaEncoder();
  encoder.reset(frames.baseline);
  const legacy = packet(4, [actor(2), actor(4, 200)]);
  legacy.snapshot.viewerPlayerId = -1;
  encoder.encode(legacy);
  expect(legacy.entitySlots?.length).toBe(2);
  frames.receive(legacy);
  draw();
  expect(seen[1]!.snapshot.entities).toEqual([actor(2), actor(4, 200)]);
  expect(seen[1]!.changes).toEqual({ upserts: [actor(4, 200)], removed: [] });
});

it('lets the Worker advance eight 4× beats while paint is backlogged and publishes only the latest pending state', async () => {
  const outgoing: WorkerToClientMsg[] = [];
  let beat: (() => void) | undefined;
  const worker = {
    postMessage: (message: WorkerToClientMsg, transfer: Transferable[] = []) => {
      outgoing.push(structuredClone(message, { transfer }));
    },
    setInterval: (callback: () => void) => { beat = callback; return 1; },
    onmessage: undefined as ((message: { data: ClientToWorkerMsg }) => void) | undefined,
  };
  vi.stubGlobal('self', worker);
  await import('../src/worker/sim.worker.js');
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  send({ type: 'enable_frame_sync' });
  send({ type: 'init_scenario', scenarioId: 'siege_battle', seed: 193 });
  const ready = outgoing.find(msg => msg.type === 'ready');
  expect(ready).toBeDefined();
  expect(beat).toBeDefined();
  const presented: SnapshotPacket[] = [];
  const frames = new SnapshotFrames(msg => presented.push(msg), sequence => send({ type: 'snapshot_consumed', sequence }));
  frames.baseline = ready!.snapshot.entities;
  frames.start();
  send({ type: 'set_speed', speed: 4 });
  for (let i = 1; i <= 8; i++) {
    send({ type: 'command', command: { type: 'map_flare', playerId: 0, target: { x: 4000 + i, y: 4000 }, intent: 'ping' } });
    beat!();
  }
  const snapshots = () => outgoing.filter((msg): msg is SnapshotPacket => msg.type === 'snapshot');
  const sent = snapshots();
  const start = ready!.snapshot.tick;
  expect(sent.map(msg => msg.snapshot.tick - start)).toEqual([8, 16]);
  for (const msg of sent) {
    expect(msg.nativeRemoved).toBeDefined();
    expect(msg.entitySlots).toBeUndefined();
    frames.receive(msg);
  }
  draw();
  const latest = snapshots().at(-1)!;
  expect(latest.snapshot.tick - start).toBe(32);
  expect(latest.nativeRemoved).toBeDefined();
  frames.receive(latest);
  draw();
  const flares = presented.flatMap(msg => msg.snapshot.events.filter(e => e.type === 'map_flare'));
  expect(flares.map(e => e.x)).toEqual([4001, 4002, 4003, 4004, 4005, 4006, 4007, 4008]);
}, 15_000);

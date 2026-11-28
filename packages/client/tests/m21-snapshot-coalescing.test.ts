import { afterAll, beforeAll, expect, it, vi } from 'vitest';
import type { ClientBattleSnapshot, ClientToWorkerMsg, SnapshotEffects, SnapshotPacket, WorkerToClientMsg } from '../src/worker/sim.worker.js';
import { SnapshotFrames } from '../src/app/session-controller.js';

vi.mock('../src/app/game-state.js', () => ({ game: {}, registry: {} }));
vi.mock('../src/app/hud-controller.js', () => ({}));
vi.mock('../src/app/input-controller.js', () => ({}));
vi.mock('../src/ui/settings-menu.js', () => ({}));
vi.mock('../src/render/world-renderer.js', () => ({}));
vi.mock('../src/ui/home-screen.js', () => ({}));

const messages: WorkerToClientMsg[] = [];
const worker = {
  postMessage: (message: WorkerToClientMsg, transfer: Transferable[] = []) => messages.push(structuredClone(message, { transfer })),
  setInterval: () => 1,
  onmessage: undefined as ((e: { data: ClientToWorkerMsg }) => void) | undefined,
};
const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
let paint: FrameRequestCallback | undefined;
let nextId = 0;
beforeAll(async () => {
  vi.stubGlobal('self', worker);
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => { expect(paint).toBeUndefined(); paint = callback; return ++nextId; });
  vi.stubGlobal('cancelAnimationFrame', () => { paint = undefined; });
  await import('../src/worker/sim.worker.js');
}, 30_000);
afterAll(() => vi.unstubAllGlobals());
function draw(): void {
  const callback = paint!;
  paint = undefined;
  callback(0);
}
function effects(tick: number): SnapshotEffects {
  return { events: [{ type: 'resource_depleted', tick, tileX: 1, tileY: 1, entityId: tick }],
    artilleryImpacts: [{ kind: 'cannonball', x: tick, y: 0, z: 0 }],
    muzzleFlashes: [{ sourceId: 1, tick, x: tick, y: 0, z: 0, yaw: 0, kind: 'cannon', rounds: 1 }],
    detonatedIds: new Set([tick, 999]) };
}

it('presents only the newest state and retains all four event streams in order across both queues', () => {
  const applied: [SnapshotPacket, boolean][] = [];
  const frames = new SnapshotFrames((packet, rebuild) => applied.push([packet, rebuild]));
  const packet = (tick: number): SnapshotPacket => ({ type: 'snapshot', snapshot: { tick, entities: [], ...effects(tick) } as ClientBattleSnapshot });
  frames.receive(packet(1));
  frames.receive({ ...packet(4), priorEffects: [effects(2), effects(3)] });
  expect(paint).toBeUndefined();
  frames.start();
  frames.receive(packet(5));
  draw();
  const snap = applied[0]![0].snapshot;
  expect(applied).toHaveLength(1);
  expect(snap.tick).toBe(5);
  for (const ticks of [snap.events.map(e => e.tick), snap.artilleryImpacts!.map(e => e.x), snap.muzzleFlashes!.map(e => e.tick)])
    expect(ticks).toEqual([1, 2, 3, 4, 5]);
  expect([...snap.detonatedIds!].sort((a,b) => a-b)).toEqual([1, 2, 3, 4, 5, 999]);
  frames.receive(packet(6));
  frames.receive({ ...packet(30), discontinuity: true });
  frames.receive(packet(31));
  draw();
  expect(applied[1]![1]).toBe(true);
  expect(applied[1]![0].snapshot.events.map(e => e.tick)).toEqual([30, 31]);
  frames.receive(packet(32));
  frames.cancel();
  expect(paint).toBeUndefined();
});

it('limits real worker transfers to two until paint, restores stable static references and emits the newest authoritative tick', () => {
  const opening = { type: 'init_scenario', scenarioId: 'siege_battle', seed: 193 } as const;
  const advance = () => {
    for (let tick = 1; tick <= 8; tick++) {
      send({ type: 'command', command: { type: 'map_flare', playerId: 0, target: { x: 4000 + tick, y: 4000 }, intent: 'ping' } });
      send({ type: 'step_ticks', ticks: 1 });
    }
  };
  send(opening);
  advance();
  const reference = messages.at(-1);
  if (reference?.type !== 'snapshot') throw Error('Expected full frame');
  messages.length = 0;
  send({ type: 'enable_frame_sync' });
  send(opening);
  const ready = messages.at(-1);
  if (ready?.type !== 'ready') throw Error('Expected ready');
  const frames = new SnapshotFrames(msg => send({ type: 'snapshot_consumed', sequence: msg.sequence! }));
  frames.baseline = ready.snapshot.entities;
  frames.start();
  advance();
  const packets = messages.filter((m): m is SnapshotPacket => m.type === 'snapshot');
  expect(packets.map(p => p.snapshot.tick - ready.snapshot.tick)).toEqual([1, 2]);
  for (const p of packets) {
    const count = p.snapshot.entities.length;
    expect(p.nativeRemoved).toBeDefined();
    expect(count).toBeLessThan(ready.snapshot.entities.length);
    const unchanged = ready.snapshot.entities.find(
      e => !p.snapshot.entities.some(u => u.id === e.id) && !p.nativeRemoved!.includes(e.id),
    )!;
    frames.receive(p);
    expect(p.snapshot.entities.find(e => e.id === unchanged.id)).toBe(unchanged);
  }
  draw();
  const newest = messages.at(-1);
  if (newest?.type !== 'snapshot') throw Error('Expected deferred frame');
  expect(newest.snapshot.tick).toBe(ready.snapshot.tick + 8);
  frames.receive(newest);
  draw();
  const flares = newest.snapshot.events.filter(e => e.type === 'map_flare');
  expect(flares.map(e => e.x)).toEqual([4003, 4004, 4005, 4006, 4007, 4008]);
  expect(newest.snapshot.stateHash).toBe(reference.snapshot.stateHash);
  const byId = (list: typeof reference.snapshot.entities) => [...list].sort((a, b) => a.id - b.id);
  expect(byId(newest.snapshot.entities)).toEqual(byId(reference.snapshot.entities));
});

it('bounds rapid observer changes and delivers a complete baseline for the final viewer', () => {
  messages.length = 0;
  send({ type: 'enable_frame_sync' });
  send({ type: 'init_scenario', scenarioId: 'ai_watch', seed: 193 });
  for (const playerId of [-1, 1, 0, -1, 1]) send({ type: 'set_viewer', playerId });
  send({ type: 'step_ticks', ticks: 1 });
  const sent = messages.filter((m): m is SnapshotPacket => m.type === 'snapshot');
  expect(sent).toHaveLength(2);
  send({ type: 'snapshot_consumed', sequence: sent[1]!.sequence! });
  const latest = messages.at(-1);
  if (latest?.type !== 'snapshot') throw Error('Missing final observer view');
  expect(latest.resetView).toBe(true);
  expect(latest.entitySlots).toBeUndefined();
  expect(latest.nativeRemoved).toBeUndefined();
  expect(latest.snapshot.viewerPlayerId).toBe(1);
});

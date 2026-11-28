import { FogState, SIM_TPS, type EntityRenderState, type ReplayDocument } from '@empire/contracts';
import { SimEngine } from '@empire/sim';
import { afterEach, expect, it, vi } from 'vitest';
import { RollingAutosave } from '../src/app/rolling-autosave.js';
import { saveAutomaticMatch } from '../src/storage/match-archive.js';
import { SnapshotFrames } from '../src/worker/snapshot-frames.js';
import type { ClientToWorkerMsg, SnapshotPacket, WorkerToClientMsg } from '../src/worker/sim.worker.js';

vi.mock('../src/app/game-preferences.js', () => ({ getAutosaveMinutes: () => 3 }));
vi.mock('../src/storage/match-archive.js', () => ({ saveAutomaticMatch: vi.fn(async () => true) }));

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function actor(id: number): EntityRenderState {
  return { id, x: id, y: 0, z: 0, hp: 30, maxHp: 30, facingMilliDeg: 0, ownerId: 0,
    defId: 'villager', kind: 'unit', archStyle: 'generic', age: 'dark', action: 'idle' };
}

function packet(tick: number, entities: EntityRenderState[], nativeRemoved: number[]): SnapshotPacket {
  return { type: 'snapshot', sequence: tick, nativeRemoved,
    snapshot: { tick, stateHash: tick, viewerPlayerId: 0, mapWidth: 1, mapHeight: 1,
      entities, players: [], projectiles: [], events: [], fogGrid: Uint8Array.of(FogState.VISIBLE) } };
}

it.each(['paint', 'present'] as const)('acknowledges the snapshot when %s throws and reconciles the next frame', failure => {
  let paint: FrameRequestCallback | undefined;
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => { paint = callback; return 1; });
  const present = vi.fn();
  const consumed = vi.fn();
  const frames = new SnapshotFrames(present, consumed);
  frames.baseline = [actor(1)];
  const error = new Error(`injected ${failure} failure`);
  const throwOnce = () => { throw error; };
  if (failure === 'paint') {
    vi.spyOn(frames as unknown as { paintEntities(): EntityRenderState[] }, 'paintEntities').mockImplementationOnce(throwOnce);
  } else {
    present.mockImplementationOnce(throwOnce);
  }

  frames.start();
  frames.receive(packet(1, [actor(2)], [1]));
  expect(() => paint!(0)).toThrow(error);
  expect(consumed.mock.calls).toEqual([[1]]);

  const next = packet(2, [actor(3)], []);
  frames.receive(next);
  expect(() => paint!(1)).not.toThrow();
  expect(consumed.mock.calls).toEqual([[1], [2]]);
  expect(present).toHaveBeenLastCalledWith(next, false, undefined);
  expect(next.snapshot.entities).toEqual([actor(2), actor(3)]);
});

const saveInterval = 3 * 60 * SIM_TPS;
const replay: ReplayDocument = {
  formatVersion: 1, seed: 1, mapTemplateId: 'open_plains', mapSizeTiles: 48, players: [], packIds: [], commandLog: [],
};

it('blocks overlapping autosaves and accepts another write after rejection', async () => {
  const error = new Error('storage rejected the save');
  const write = vi.fn(async () => true).mockRejectedValueOnce(error);
  const autosave = new RollingAutosave(write);
  const capture = vi.fn(() => replay);

  const first = autosave.update(saveInterval, capture);
  expect(autosave.update(2 * saveInterval, capture)).toBeUndefined();
  expect(capture).toHaveBeenCalledTimes(1);
  await expect(first).rejects.toThrow(error);
  await expect(autosave.update(2 * saveInterval, capture)).resolves.toBe(true);
  expect(write).toHaveBeenCalledTimes(2);
});

it('keeps ticking after failed snapshot sends and retries autosave after a dropped context response', async () => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  const outgoing: WorkerToClientMsg[] = [];
  let failedSends = 2;
  let beat: (() => void) | undefined;
  let tick = 0;
  const worker = {
    postMessage: (message: WorkerToClientMsg, transfer: Transferable[] = []) => {
      if (message.type === 'snapshot' && failedSends-- > 0) throw new Error('snapshot send failed');
      outgoing.push(structuredClone(message, { transfer }));
    },
    setInterval: (callback: () => void) => { beat = callback; return 1; },
    onmessage: undefined as ((message: { data: ClientToWorkerMsg }) => void) | undefined,
  };
  vi.stubGlobal('self', worker);
  // Jump to the autosave boundary without simulating three minutes of an idle match.
  vi.spyOn(SimEngine.prototype, 'step').mockImplementation(function (this: SimEngine) { this.tick = tick; });
  const exportReplay = vi.spyOn(SimEngine.prototype, 'exportReplay');
  await import('../src/worker/sim.worker.js');
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  send({ type: 'enable_frame_sync' });
  send({ type: 'init', seed: 42, playerCivId: 'aegis_kingdom', enemyCivId: 'aegis_kingdom',
    aiDifficulty: 'normal', templateId: 'open_plains', mapSize: 48 });
  expect(beat).toBeDefined();

  tick = 1;
  expect(() => beat!()).not.toThrow();
  tick = 2;
  expect(() => beat!()).not.toThrow();
  tick = saveInterval;
  beat!();
  expect(outgoing.filter(msg => msg.type === 'error')).toHaveLength(2);
  const sent = outgoing.filter(msg => msg.type === 'snapshot');
  expect(sent).toHaveLength(1);
  expect(sent[0]).toMatchObject({ sequence: 1, resetView: true, snapshot: { tick: saveInterval } });
  expect(sent[0]!.nativeRemoved).toBeUndefined();
  expect(exportReplay).not.toHaveBeenCalled();
  send({ type: 'snapshot_consumed', sequence: 1 });

  const requests = () => outgoing.filter(msg => msg.type === 'capture_autosave');
  await vi.advanceTimersByTimeAsync(1);
  expect(requests()).toHaveLength(1);
  expect(exportReplay).toHaveBeenCalledTimes(1);

  await vi.advanceTimersByTimeAsync(4999);
  expect(saveAutomaticMatch).not.toHaveBeenCalled();
  tick = 2 * saveInterval;
  beat!();
  await vi.advanceTimersByTimeAsync(1);
  expect(requests()).toHaveLength(2);
  send({ type: 'autosave_context', requestId: requests()[0]!.requestId, meta: { population: 1 } });
  await vi.advanceTimersByTimeAsync(0);
  expect(saveAutomaticMatch).not.toHaveBeenCalled();
  send({ type: 'autosave_context', requestId: requests()[1]!.requestId, meta: { population: 3 } });
  await vi.advanceTimersByTimeAsync(0);
  expect(saveAutomaticMatch).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ finalTick: 2 * saveInterval }), { population: 3 });
});

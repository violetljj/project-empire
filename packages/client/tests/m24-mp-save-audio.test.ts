import { afterEach, expect, it, vi } from 'vitest';
import { REPLAY_SIMULATION_VERSION, type ReplayDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { FoleyVoices, MAX_FOLEY_SOURCES } from '../src/audio/foley-voices.js';
import { unitReply } from '../src/audio/sound-engine.js';
import { gateBattlefieldAudio } from '../src/render/battlefield-feedback.js';
import { decodeReplayRecord, encodeReplayRecord, readReplayFile, replayFile } from '../src/storage/replay-codec.js';
import { ReplayRuntime } from '../src/worker/replay-runtime.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';
import { restoreArchiveView, SaveLoadController } from '../src/app/save-load-controller.js';
import { MatchRecordings } from '../src/app/match-recordings.js';
import { AUTOSAVE_ID, matchArchive } from '../src/storage/match-archive.js';

const ui = vi.hoisted(() => ({
  game: { controlGroups: new Map<number, number[]>(), worker: {}, latestSnapshot: { tick: 20, players: [] }, currentMap: { templateId: 'open_plains' } },
  registry: { mapTemplates: new Map() }, showToast: vi.fn(),
}));
vi.mock('../src/app/game-state.js', () => ui);
vi.mock('../src/ui/archive-modal.js', () => ({ ArchiveModal: class {} }));

const opening: ReplayDocument = {
  formatVersion: 1, simulationVersion: REPLAY_SIMULATION_VERSION, seed: 211,
  packIds: [BASE_CONTENT_PACK.id], mapTemplateId: 'open_plains', mapSizeTiles: 48,
  players: [0, 1].map(id => ({ playerId: id, civId: 'aegis_kingdom', team: id,
    colorIndex: id, name: '席位' + id, isAI: false })),
  commandLog: [], checksums: [],
};

afterEach(() => vi.unstubAllGlobals());

it('resumes the original seat and its garrison, accepts local orders and preserves the seat on re-export', async () => {
  const sim = new ReplayRuntime(opening).engine;
  const owned = [...sim.entities.values()].filter(e => e.ownerId === 1);
  const tc = owned.find(e => e.defId === 'town_center')!;
  const villager = owned.find(e => e.defId === 'villager')!;
  sim.step([{ type: 'garrison', playerId: 1, entityIds: [villager.id], buildingId: tc.id }]);
  while (villager.garrisonedInId === undefined && sim.tick < 140) sim.step();
  expect(villager.garrisonedInId).toBe(tc.id);
  const replay = { ...sim.exportReplay(), viewerPlayerId: 1 };

  const events: WorkerToClientMsg[] = [];
  const worker = { postMessage: (msg: WorkerToClientMsg) => events.push(msg), setInterval: () => 1,
    onmessage: undefined as ((e: { data: ClientToWorkerMsg }) => void) | undefined };
  vi.stubGlobal('self', worker);
  await import('../src/worker/sim.worker.js');
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  send({ type: 'init_replay', replay, resume: true });
  const ready = events.find(e => e.type === 'ready');
  expect(ready).toMatchObject({ snapshot: { viewerPlayerId: 1 }, garrisonedUnitIds: [villager.id] });
  expect(ready!.snapshot.entities.some(e => e.id === villager.id)).toBe(false);
  restoreArchiveView({ controlGroups: { 2: [villager.id, 999_999, villager.id] } }, ready!.snapshot, ready!.garrisonedUnitIds);
  expect(ui.game.controlGroups.get(2)).toEqual([villager.id]);
  const order = { type: 'ungarrison' as const, playerId: 1, buildingId: tc.id };
  send({ type: 'command', command: order });
  send({ type: 'step_ticks', ticks: 2 });
  send({ type: 'export_replay' });
  const exported = events.find(e => e.type === 'replay')!;
  expect(exported.replay).toMatchObject({ simulationVersion: 'm24', viewerPlayerId: 1 });
  const orders = exported.replay.commandLog.flatMap(row => row.commands);
  expect(orders).toContainEqual(order);
  expect(orders).toContainEqual(expect.objectContaining({ type: 'set_player_autopilot', playerId: 0, enabled: true }));
});

it('finishes an F8 load from the last intact slot after the pending F5 capture fails', async () => {
  vi.stubGlobal('document', { getElementById: () => ({ textContent: '战场' }) });
  const recordings = new MatchRecordings(), launch = vi.fn();
  let reject!: (err: Error) => void;
  const promise = new Promise<ReplayDocument>((_resolve, fail) => { reject = fail; });
  vi.spyOn(recordings, 'capture').mockReturnValueOnce(promise);
  const good = await matchArchive.saveOrOverwrite(opening, 'save', { id: AUTOSAVE_ID, name: '最近的有效档' });
  try {
    const menu = new SaveLoadController(recordings, launch);
    menu.quickSave();
    const loading = menu.load();
    expect(launch).not.toHaveBeenCalled();
    reject(new Error('存储失败'));
    await loading;
    expect(ui.showToast).toHaveBeenCalledWith(expect.stringContaining('快速保存失败'), 'error');
    expect(launch).toHaveBeenCalledWith(good);
  } finally { await matchArchive.remove(AUTOSAVE_ID); }
});

it('preserves full-length recordings and view metadata through archive, gzip download and legacy JSON', async () => {
  const recording = { ...opening, viewerPlayerId: 1, finalTick: 72_000,
    commandLog: Array.from({ length: 720 }, (_, i) => ({ tick: i * 100,
      commands: [{ type: 'stop' as const, playerId: 1, entityIds: [21, 22, 23] }] })) };
  const compressed = await replayFile(recording);
  expect(compressed.type).toBe('application/gzip');
  expect(compressed.size).toBeLessThan(JSON.stringify(recording).length / 4);
  expect(JSON.parse(await readReplayFile(compressed))).toEqual(recording);
  expect(JSON.parse(await decodeReplayRecord(await encodeReplayRecord(recording)))).toEqual(recording);
  vi.stubGlobal('DecompressionStream', undefined);
  expect(JSON.parse(await readReplayFile(compressed))).toEqual(recording);
  expect(JSON.parse(await readReplayFile(await replayFile(opening)))).toEqual(opening);
});

it('reserves sound sources for UI feedback in a barrage, then frees every source on completion', () => {
  const param = { value: 1, setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {} };
  const ended: { onended?: () => void }[] = [];
  const node = { connect() {}, disconnect() {} };
  const context = {
    currentTime: 1, sampleRate: 8000, createBuffer: () => ({ getChannelData: () => new Float32Array(0) }),
    createPeriodicWave() {}, createStereoPanner: () => ({ ...node, pan: param }), createGain: () => ({ ...node, gain: param }),
    createOscillator() {
      const osc = { ...node, frequency: param, start() {}, stop() {}, onended: undefined as (() => void) | undefined };
      ended.push(osc);
      return osc;
    },
  };
  class Voices extends FoleyVoices {
    burst(key: string) { this.cue(key, 0, t => { for (let n = 0; n < 64; n++) this.tone(t, 200, .1, .2); }); }
  }
  const voices = new Voices(context as unknown as BaseAudioContext, node as AudioNode);
  for (let i = 0; i < 400; i++) voices.burst('hit-sword');
  const combat = voices.pressure;
  expect(combat).toBeGreaterThan(0);
  expect(combat).toBeLessThan(MAX_FOLEY_SOURCES);
  voices.burst('ui-confirm');
  expect(voices.pressure).toBe(MAX_FOLEY_SOURCES);
  expect(ended).toHaveLength(MAX_FOLEY_SOURCES);
  for (const source of ended) source.onended?.();
  expect(voices.pressure).toBe(0);
});

it('gates combat, powder, gathering and deposits together while preserving normal cues and healer replies', () => {
  let audible = false;
  const received = vi.fn();
  const field = gateBattlefieldAudio({ onCombatHitFeedback: received, onGunpowder: received,
    onDepositFeedback: received, onWorkTickFeedback: received }, () => audible);
  const play = () => {
    field.onGunpowder('matchlock');
    field.onCombatHitFeedback('sword');
    field.onWorkTickFeedback('mine');
    field.onDepositFeedback('gold', 10);
  };
  play();
  expect(received).not.toHaveBeenCalled();
  audible = true;
  play();
  expect(received).toHaveBeenCalledTimes(4);
  expect(unitReply(['infantry', 'field_medic'], 'select')).toBe('monk_select');
  expect(unitReply(['military', 'healer'], 'move')).toBe('monk_order');
});

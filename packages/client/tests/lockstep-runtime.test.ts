import { FogState, NetRoomConfigSchema, type LockstepTurnBundle, type NetRoomState, type SimCommand } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import type { RelayBundle } from '../src/net/relay-message.js';
import { ReplayRuntime } from '../src/worker/replay-runtime.js';
import { LockstepRuntime } from '../src/worker/lockstep-runtime.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

function room(turnTicks = 3): NetRoomState {
  return { roomCode: 'EMP234', hostClientId: 'host', phase: 'playing',
    config: NetRoomConfigSchema.parse({ seed: 135, mapSize: 64, spawnLayout: 'random', turnTicks }),
    seats: ['human', 'human', 'ai'].map((_, seatIndex) => ({
      seatIndex, name: `席位${seatIndex + 1}`, occupant: seatIndex < 2 ? 'human' : 'ai',
      team: seatIndex, civId: seatIndex === 2 ? 'random' : 'aegis_kingdom', aiDifficulty: 'hard',
      ready: true, connected: true,
    })),
  };
}

it('advances two seat-specific views from identical bundles, reporting exact tick hashes across turn boundaries', () => {
  const state = room(7);
  const host = new LockstepRuntime(state, 0);
  const guest = new LockstepRuntime({ ...state, seats: [...state.seats].reverse() }, 1);
  expect(host.engine.computeStateHash()).toBe(guest.engine.computeStateHash());
  const views = [host, guest].map(runtime => runtime.engine.getRenderSnapshot(runtime.localPlayerId));
  expect(views.map(snapshot => snapshot.viewerPlayerId)).toEqual([0, 1]);
  expect(views[0]!.fogGrid).not.toEqual(views[1]!.fogGrid);
  const townIds = views.map((view, i) => view.entities.find(e => e.defId === 'town_center' && e.ownerId === i)!.id);
  expect(host.engine.aiControllers.sortedIds).toEqual([2]);
  const reports = [new Map<number, number>(), new Map<number, number>()];
  for (let turn = 0; turn < 10; turn++) {
    const startTick = turn * 7;
    const commands: SimCommand[] = turn === 1 ? townIds.map((id, playerId) => ({
      type: 'set_rally', playerId, buildingIds: [id], target: { x: 20000 + playerId * 9000, y: 25000 },
    })) : [];
    if (turn === 4) {
      for (const runtime of [host, guest]) {
        runtime.replaceDisconnectedSeat(1);
        expect(runtime.engine.aiControllers.has(1)).toBe(false);
        expect(runtime.apply({ turn: 3, startTick: 21, commands: [] })).toBe(false);
      }
    }
    const bundle: LockstepTurnBundle = { turn, startTick, commands };
    for (const [index, runtime] of [host, guest].entries()) {
      expect(runtime.apply(bundle, undefined, (tick, hash) => reports[index]!.set(tick, hash))).toBe(true);
      expect(runtime.engine.tick).toBe(startTick + 7);
      runtime.engine.getRenderSnapshot(runtime.localPlayerId);
    }
    expect(host.engine.computeStateHash()).toBe(guest.engine.computeStateHash());
    if (turn === 1) expect(townIds.map(id => host.engine.entities.get(id)!.rallyPoint?.x)).toEqual([20000, 29000]);
  }
  expect(host.engine.players.get(1)).toMatchObject({ autopilotEnabled: true, autopilotDifficulty: 'hard' });
  expect(guest.engine.aiControllers.sortedIds).toEqual([1, 2]);
  expect(host.engine.exportReplay().commandLog.flatMap(entry => entry.commands).filter(cmd => cmd.type === 'set_player_autopilot'))
    .toMatchObject([{ playerId: 1, enabled: true }]);
  expect([...reports[0]!.keys()]).toEqual([30, 60]);
  expect(reports[0]).toEqual(reports[1]);
  expect(() => guest.apply({ turn: 11, startTick: 77, commands: [] })).toThrow('联机回合不连续');
  expect(guest.engine.tick).toBe(70);
});

it('applies military and economy deputies from authoritative seat inputs exactly once on both peers', () => {
  const state = room();
  state.config.allowAutopilot = true;
  state.config.autoShelterStart = true;
  const host = new LockstepRuntime(state, 0, state.seats);
  const guest = new LockstepRuntime(state, 1, state.seats);
  const shelter: SimCommand[] = [0, 1].map(playerId => ({ type: 'toggle_auto_shelter', playerId, enabled: true }));
  const deputies: SimCommand[] = [
    { type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'military' },
    { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'economy' },
  ];
  const history: RelayBundle[] = [];
  for (let turn = 0; turn < 10; turn++) {
    const bundle: RelayBundle = { turn, startTick: turn * 3, ticks: 3,
      systemCommandCount: turn === 0 ? shelter.length : 0,
      commands: turn === 0 ? shelter : turn === 2 ? deputies : [] };
    history.push(bundle);
    host.apply(bundle);
    guest.enqueue(bundle);
    while (guest.queuedTicks) guest.stepOneTick();
    expect(host.engine.computeStateHash()).toBe(guest.engine.computeStateHash());
  }
  const restored = new LockstepRuntime(state, 1, state.seats);
  restored.fastForward(history);
  for (const runtime of [host, guest, restored]) {
    expect(runtime.engine.aiControllers.sortedIds).toEqual([0, 1, 2]);
    for (const [playerId, mode] of ['military', 'economy'].entries()) {
      expect(runtime.engine.players.get(playerId)).toMatchObject({
        autopilotEnabled: true, autopilotMode: mode, autoShelterVillagers: true,
      });
    }
    const orders = runtime.engine.exportReplay().commandLog.flatMap(row =>
      row.commands.filter(cmd => cmd.type === 'set_player_autopilot').map(cmd => [row.tick, cmd]));
    expect(orders).toEqual(deputies.map(cmd => [6, cmd]));
    expect(runtime.engine.computeStateHash()).toBe(host.engine.computeStateHash());
  }
});

it('reconnects from the opening roster through AI takeover and seat reclamation with the same hash and command log', () => {
  const state = room();
  const host = new LockstepRuntime(state, 0, state.seats);
  const guest = new LockstepRuntime(state, 1, state.seats);
  const takeover: SimCommand = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'full', difficulty: 'hard' };
  const reclaim: SimCommand = { type: 'set_player_autopilot', playerId: 1, enabled: false };
  const history: LockstepTurnBundle[] = Array.from({ length: 12 }, (_, turn) => ({
    turn, startTick: turn * 3, commands: turn === 2 ? [takeover] : [],
  }));

  for (const bundle of history) {
    for (const runtime of [host, guest]) {
      if (bundle.turn === 2) runtime.replaceDisconnectedSeat(1);
      runtime.enqueue(bundle);
      for (let i = 0; i < 3; i++) runtime.stepOneTick();
    }
  }
  const currentRoom: NetRoomState = { ...state, seats: state.seats.map(seat => seat.seatIndex === 1
    ? { ...seat, occupant: 'ai', connected: false, aiReplaced: true } : seat) };
  const restored = new LockstepRuntime(currentRoom, 1, state.seats);
  expect(restored.engine.aiControllers.sortedIds).toEqual([2]);
  restored.fastForward(history);
  const players = [host, guest, restored];
  const takeoverHash = host.engine.computeStateHash();
  for (const runtime of players) {
    expect(runtime.engine.aiControllers.has(1)).toBe(true);
    expect(runtime.engine.computeStateHash()).toBe(takeoverHash);
    for (let turn = 12; turn < 20; turn++) {
      runtime.enqueue({ turn, startTick: turn * 3, commands: turn === 12 ? [reclaim] : [] });
      for (let i = 0; i < 3; i++) runtime.stepOneTick();
    }
    expect(runtime.engine.aiControllers.has(1)).toBe(false);
  }
  const expected = host.engine.exportReplay().commandLog;
  expect(expected.flatMap(row => row.commands).filter(c => c.type === 'set_player_autopilot')).toEqual([takeover, reclaim]);
  for (const runtime of [guest, restored]) {
    expect(runtime.engine.tick).toBe(60);
    expect(runtime.engine.computeStateHash()).toBe(host.engine.computeStateHash());
    expect(runtime.engine.exportReplay().commandLog).toEqual(expected);
  }
});

it('plays variable 2, 4 and default 3 tick bundles one tick at a time, injecting commands only on the first tick', () => {
  const state = room();
  const smooth = new LockstepRuntime(state, 1);
  const burst = new LockstepRuntime(state, 0);
  const reports = vi.fn();
  const tc = smooth.engine.getRenderSnapshot(1).entities.find(e => e.ownerId === 1 && e.defId === 'town_center')!;
  for (let turn = 0; turn < 12; turn++) {
    const ticks = [2, 4, undefined][turn % 3];
    const startTick = burst.engine.tick;
    const rally: SimCommand = { type: 'set_rally', playerId: 1, buildingIds: [tc.id], target: { x: 18000 + turn, y: 21000 } };
    const debug: SimCommand = { type: 'debug_grant_resources', playerId: 1, resources: { wood: 0, food: 9000, gold: 0, stone: 0 } };
    const bundle = { turn, startTick, ticks, commands: [debug, rally] };
    burst.apply(bundle, undefined, reports);
    expect(smooth.enqueue(bundle)).toBe(true);
    expect(smooth.engine.tick).toBe(0);
  }
  expect(smooth.queuedTicks).toBe(36);
  const checkpoints = vi.fn();
  for (let tick = 1; tick <= 36; tick++) {
    expect(smooth.stepOneTick(undefined, checkpoints)).toBe(true);
    expect(smooth.engine.tick).toBe(tick);
    expect(smooth.queuedTicks).toBe(36 - tick);
  }
  expect(smooth.stepOneTick()).toBe(false);
  const history = smooth.engine.exportReplay().commandLog;
  expect(history.filter(row => row.commands.some(c => c.type === 'set_rally' && c.playerId === 1)).map(row => row.tick))
    .toEqual([0, 2, 6, 9, 11, 15, 18, 20, 24, 27, 29, 33]);
  expect(history.flatMap(row => row.commands).some(cmd => cmd.type.startsWith('debug_'))).toBe(false);
  expect(reports.mock.calls.map(([tick]) => tick)).toEqual([30]);
  expect(checkpoints.mock.calls).toEqual(reports.mock.calls);
  expect(smooth.engine.computeStateHash()).toBe(burst.engine.computeStateHash());
});

it('ignores duplicate history and rejects gaps or incorrect start ticks without corrupting the accepted queue', () => {
  const runtime = new LockstepRuntime(room(), 0);
  const first = { turn: 0, startTick: 0, ticks: 2, commands: [] };
  const second = { turn: 1, startTick: 2, ticks: 4, commands: [] };
  runtime.fastForward([first, first]);
  expect(runtime.engine.tick).toBe(2);
  expect(() => runtime.fastForward([{ ...second, turn: 2 }])).toThrow();
  runtime.enqueue(second);
  runtime.stepOneTick();
  expect(runtime.enqueue(second)).toBe(false);
  expect(() => runtime.enqueue({ turn: 2, startTick: 3, commands: [] })).toThrow();
  expect(runtime.engine.tick).toBe(3);
  expect(runtime.queuedTicks).toBe(3);
  runtime.enqueue({ turn: 2, startTick: 6, ticks: 1, commands: [] });
  runtime.replaceDisconnectedSeat(1);
  runtime.apply({ turn: 3, startTick: 7, ticks: 1, commands: [] });
  expect(runtime.engine.tick).toBe(8);
  expect(runtime.queuedTicks).toBe(0);
  const handoffs = runtime.engine.exportReplay().commandLog.filter(row => row.commands.some(c => c.type === 'set_player_autopilot'));
  expect(handoffs.map(row => row.tick)).toEqual([7]);
});

it('paces authoritative snapshots, preserves queued ticks across pause, and catches up without historical renders or hashes', async () => {
  const messages: WorkerToClientMsg[] = [];
  vi.useFakeTimers();
  const worker = { postMessage: (message: WorkerToClientMsg) => messages.push(message),
    setTimeout, clearTimeout, setInterval, clearInterval,
    onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined };
  vi.stubGlobal('self', worker);
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  const messagesOf = <T extends WorkerToClientMsg['type']>(type: T) =>
    messages.filter((m): m is Extract<WorkerToClientMsg, { type: T }> => m.type === type);
  const snapshotTicks = () => messagesOf('snapshot').map(m => m.snapshot.tick);
  try {
    vi.resetModules();
    await import('../src/worker/sim.worker.js');
    const state = room();
    send({ type: 'init_lockstep', room: state, localPlayerId: 1 });
    const ready = messagesOf('ready')[0]!.snapshot;
    expect(ready.viewerPlayerId).toBe(1);
    expect(ready.fogGrid.includes(FogState.UNEXPLORED)).toBe(true);
    const tc = ready.entities.find(e => e.ownerId === 1 && e.defId === 'town_center')!;
    send({ type: 'set_viewer', playerId: -1 });
    send({ type: 'set_speed', speed: 16 });
    send({ type: 'step_ticks', ticks: 200 });
    send({ type: 'command', command: { type: 'set_rally', playerId: 1, buildingIds: [tc.id], target: { x: 19999, y: 11000 } } });
    send({ type: 'player_disconnected', seatIndex: 1, replacedByAI: false });
    send({ type: 'turn_bundle', bundle: { turn: 0, startTick: 0, commands: [] } });
    vi.advanceTimersByTime(49);
    expect(snapshotTicks()).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(snapshotTicks()).toEqual([1]);
    send({ type: 'match_control', paused: true, speed: 2 });
    vi.advanceTimersByTime(500);
    expect(snapshotTicks()).toEqual([1]);
    send({ type: 'match_control', paused: false, speed: 2 });
    vi.advanceTimersByTime(25);
    expect(snapshotTicks()).toEqual([1, 2]);
    vi.advanceTimersByTime(100);
    expect(snapshotTicks()).toEqual([1, 2, 3]);
    const last = messagesOf('snapshot').at(-1)!.snapshot;
    expect(last.viewerPlayerId).toBe(1);
    expect(last.entities.find(e => e.id === tc.id)?.rallyX).toBe(tc.rallyX);
    expect(last.players.find(p => p.playerId === 1)?.autopilotEnabled).toBeFalsy();

    send({ type: 'match_control', paused: true, speed: 1 });
    for (let turn = 1; turn < 6; turn++) send({ type: 'turn_bundle', bundle: { turn, startTick: turn * 3, commands: [] } });
    send({ type: 'match_control', paused: false, speed: 1 });
    vi.advanceTimersByTime(30);
    expect(snapshotTicks()).toEqual([1, 2, 3, 4]);

    // Start another session with a live timer outstanding. Reconnection replays only
    // authoritative input, regardless of the previous clock or the current seat roster.
    messages.length = 0;
    const takeover: SimCommand = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'full', difficulty: 'hard' };
    const history = Array.from({ length: 41 }, (_, turn) => ({
      turn, startTick: turn * 2, ticks: 2, commands: turn === 5 ? [takeover] : [],
    }));
    send({ type: 'init_lockstep', room: state, localPlayerId: 1, initialSeats: state.seats,
      catchUpBundles: history, paused: true, speed: 1 });
    expect(messagesOf('lockstep_catchup')).toContainEqual({ type: 'lockstep_catchup', done: 40, total: 41 });
    expect(messagesOf('lockstep_catchup').at(-1)).toEqual({ type: 'lockstep_catchup', done: 41, total: 41 });
    expect(messagesOf('hash_report')).toEqual([]);
    expect(messagesOf('ready').at(-1)?.snapshot.tick).toBe(82);
    expect(snapshotTicks()).toEqual([82]);
    send({ type: 'turn_bundle', bundle: { turn: 41, startTick: 82, ticks: 8, commands: [] } });
    vi.advanceTimersByTime(1000);
    expect(snapshotTicks()).toEqual([82]);
    send({ type: 'match_control', paused: false, speed: 1 });
    vi.advanceTimersByTime(1000);
    expect(snapshotTicks()).toEqual([82, 83, 84, 85, 86, 87, 88, 89, 90]);
    const finalHash = messagesOf('snapshot').at(-1)!.snapshot.stateHash;
    expect(messagesOf('hash_report')).toEqual([{ type: 'hash_report', tick: 90, stateHash: finalHash }]);
    send({ type: 'export_replay', requestId: 11 });
    const result = messagesOf('replay').at(-1)!;
    expect(result).toMatchObject({ requestId: 11, replay: { finalTick: 90, seed: state.config.seed, spawnLayout: 'random' } });
    expect(result.replay.commandLog.flatMap(row => row.commands).filter(cmd => cmd.type === 'set_player_autopilot')).toEqual([takeover]);
    const replay = new ReplayRuntime(result.replay);
    replay.seek(90);
    expect(replay.engine.computeStateHash()).toBe(finalHash);
    expect(messagesOf('error')).toEqual([]);
  } finally {
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});

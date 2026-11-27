import { FogState, NetRoomConfigSchema, type LockstepTurnBundle, type NetRoomState, type SimCommand } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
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

it('starts a guest worker on its own fog and rejects local stepping, local orders and spectator shortcuts', async () => {
  const messages: WorkerToClientMsg[] = [];
  const worker = { postMessage: (message: WorkerToClientMsg) => messages.push(message),
    setInterval: vi.fn(), onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined };
  vi.stubGlobal('self', worker);
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  try {
    await import('../src/worker/sim.worker.js');
    send({ type: 'init_lockstep', room: room(), localPlayerId: 1 });
    const ready = messages[0];
    if (ready?.type !== 'ready') throw new Error('Missing starting snapshot');
    expect(ready.snapshot.viewerPlayerId).toBe(1);
    expect(ready.snapshot.fogGrid.includes(FogState.UNEXPLORED)).toBe(true);
    const tc = ready.snapshot.entities.find(e => e.ownerId === 1 && e.defId === 'town_center')!;
    send({ type: 'set_viewer', playerId: -1 });
    send({ type: 'set_speed', speed: 16 });
    send({ type: 'step_ticks', ticks: 200 });
    send({ type: 'command', command: { type: 'set_rally', playerId: 1, buildingIds: [tc.id], target: { x: 19999, y: 11000 } } });
    expect(messages.length).toBe(1);
    for (let turn = 0; turn < 10; turn++) send({ type: 'turn_bundle', bundle: { turn, startTick: turn * 3, commands: [] } });
    const last = messages.at(-1);
    if (last?.type !== 'snapshot') throw new Error('Missing authoritative snapshot');
    expect(last.snapshot).toMatchObject({ tick: 30, viewerPlayerId: 1 });
    expect(last.snapshot.entities.find(e => e.id === tc.id)?.rallyX).toBe(tc.rallyX);
    expect(messages.filter(message => message.type === 'hash_report'))
      .toEqual([{ type: 'hash_report', tick: 30, stateHash: last.snapshot.stateHash }]);
    expect(worker.setInterval).not.toHaveBeenCalled();
  } finally {
    vi.unstubAllGlobals();
  }
});

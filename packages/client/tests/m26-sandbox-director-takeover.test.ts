import { FogState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterAll, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { applySandboxPreset, restoreSkirmishConfig } from '../src/ui/lobby-roster.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const messages: WorkerToClientMsg[] = [];
const worker = {
  onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined,
  postMessage: (message: WorkerToClientMsg) => { messages.push(message); },
  // Leave the live clock stopped so each assertion observes the exact delivered tick.
  setInterval: () => -1,
  setTimeout,
  clearTimeout,
};
const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
const last = <T extends WorkerToClientMsg['type']>(type: T) => {
  const message = messages.findLast((m): m is Extract<WorkerToClientMsg, { type: T }> => m.type === type);
  if (!message) throw Error(`Worker did not send ${type}: ${JSON.stringify(messages.find(m => m.type === 'error'))}`);
  return message;
};

beforeAll(async () => {
  vi.stubGlobal('self', worker);
  await import('../src/worker/sim.worker.js');
}, 30_000);
beforeEach(() => { messages.length = 0; });
afterAll(() => vi.unstubAllGlobals());

it('applies the four launch presets and clears director flags when returning to a duel', () => {
  const custom = { ...restoreSkirmishConfig(registry), seed: 415, treatyMinutes: 10, seasonsEnabled: false };
  const six = applySandboxPreset(custom, 'six_kingdoms');
  expect(six).toMatchObject({ matchFormat: 'ffa6', diplomacyLocked: false, seasonsEnabled: true,
    templateId: 'open_plains', mapSize: 80 });
  expect(six.seats.map(s => s.team)).toEqual(Array(6).fill('solo'));
  const midgame = applySandboxPreset(six, 'midgame');
  expect(midgame).toMatchObject({ matchFormat: 'ffa6', fastForwardTicks: 4800, observerStart: false });
  const observers = applySandboxPreset(midgame, 'observers');
  expect(observers).toMatchObject({ matchFormat: 'ffa6', fastForwardTicks: 0, observerStart: true });
  const duel = applySandboxPreset(observers, 'duel');
  expect(duel).toMatchObject({ matchFormat: '1v1', templateId: 'open_plains', fastForwardTicks: 0, observerStart: false });
  expect(duel.seats).toHaveLength(2);
  expect(duel.seats[0]!.team).not.toBe(duel.seats[1]!.team);
  expect(custom).toMatchObject({ seed: 415, treatyMinutes: 10, seasonsEnabled: false, matchFormat: '1v1' });
});

it('runs four minutes on the worker clock before publishing its first frame and hands the developed seat back', async () => {
  const config = applySandboxPreset(restoreSkirmishConfig(registry), 'midgame');
  // Two nations keep the fixture small while exercising the full 4,800-tick opening.
  send({ type: 'init', ...config, seats: config.seats.slice(0, 2), mapSize: 64, seed: 26 });
  await vi.waitFor(() => {
    const error = messages.find(m => m.type === 'error');
    if (error?.type === 'error') throw Error(error.message);
    expect(messages.some(m => m.type === 'ready')).toBe(true);
  }, { timeout: 15_000, interval: 20 });
  const ready = last('ready');
  expect(ready.snapshot).toMatchObject({ tick: 4800, viewerPlayerId: 0 });
  expect(ready.snapshot.players.find(p => p.playerId === 0)?.autopilotEnabled).toBe(false);
  expect(messages.filter(m => m.type === 'ready' || m.type === 'snapshot')).toEqual([ready]);
  const progress = messages.filter(m => m.type === 'fast_forward_progress');
  expect(progress.some(m => m.done > 0 && m.done < 4800 && m.total === 4800)).toBe(true);
  expect(progress.map(p => p.done)).toEqual(progress.map(p => p.done).sort((a, b) => a - b));
  send({ type: 'export_replay' });
  const handoffs = last('replay').replay.commandLog.flatMap(b => b.commands)
    .filter(c => c.type === 'set_player_autopilot' && c.playerId === 0);
  expect(handoffs).toMatchObject([{ enabled: true }, { enabled: false }]);
}, 20_000);

it('takes a living country from omniscient observation, restricts fog and accepts its orders while the former seat runs on AI', () => {
  const config = applySandboxPreset(restoreSkirmishConfig(registry), 'observers');
  send({ type: 'init', ...config, seed: 26 });
  const opening = last('ready').snapshot;
  expect(opening.viewerPlayerId).toBe(-1);
  expect(opening.players).toHaveLength(6);
  expect(opening.fogGrid.every(tile => tile === FogState.VISIBLE)).toBe(true);
  const fallenForces = opening.entities.filter(e => e.ownerId === 3).map(e => e.id);
  expect(fallenForces.length).toBeGreaterThan(0);
  send({ type: 'set_viewer', playerId: 1 });
  send({ type: 'takeover_seat', playerId: 1 });
  const first = last('snapshot');
  expect(first).toMatchObject({ discontinuity: true, takenOverSeat: 1, snapshot: { viewerPlayerId: 1 } });
  expect(first.snapshot.fogGrid.some(tile => tile !== FogState.VISIBLE)).toBe(true);
  expect(first.snapshot.players.find(p => p.playerId === 0)?.autopilotEnabled).toBe(true);
  expect(first.snapshot.players.find(p => p.playerId === 1)?.autopilotEnabled).toBe(false);

  const soldier = first.snapshot.entities.find(e => e.ownerId === 1 && e.kind === 'unit')!;
  send({ type: 'command', command: { type: 'set_stance', playerId: 1, entityIds: [soldier.id], stance: 'stand_ground' } });
  send({ type: 'command', command: { type: 'debug_kill_entities', playerId: 1, entityIds: fallenForces } });
  send({ type: 'step_ticks', ticks: 1 });
  const orders = last('snapshot').snapshot;
  expect(orders.entities.find(e => e.id === soldier.id)?.stance).toBe('stand_ground');
  expect(orders.players.find(p => p.playerId === 3)?.defeated).toBe(true);
  send({ type: 'takeover_seat', playerId: 3 });
  expect(last('snapshot').snapshot.viewerPlayerId).toBe(1);

  send({ type: 'takeover_seat', playerId: 2 });
  const second = last('snapshot');
  expect(second).toMatchObject({ takenOverSeat: 2, snapshot: { viewerPlayerId: 2 } });
  expect(second.snapshot.players.find(p => p.playerId === 1)?.autopilotEnabled).toBe(true);
  send({ type: 'export_replay' });
  expect(last('replay').replay.commandLog.at(-1)?.commands).toEqual(expect.arrayContaining([
    expect.objectContaining({ type: 'set_player_autopilot', playerId: 1, enabled: true }),
    expect.objectContaining({ type: 'set_player_autopilot', playerId: 2, enabled: false }),
  ]));
});

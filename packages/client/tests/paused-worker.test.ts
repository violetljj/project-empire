import type { CombatStance, SimCommand } from '@empire/contracts';
import { afterAll, beforeAll, expect, it, vi } from 'vitest';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

const messages: WorkerToClientMsg[] = [];
let frame: () => void;
const worker = {
  postMessage: (msg: WorkerToClientMsg) => messages.push(msg),
  setInterval: (callback: () => void) => { frame = callback; return 1; },
  onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined,
};
beforeAll(async () => {
  vi.stubGlobal('self', worker);
  await import('../src/worker/sim.worker.js');
}, 30_000);
afterAll(() => vi.unstubAllGlobals());

it('publishes only debug work while paused and preserves normal orders for stepping or resuming', () => {
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  const enqueue = (command: SimCommand) => send({ type: 'command', command });
  send({ type: 'init', seed: 124022, templateId: 'open_plains', mapSize: 64, playerCivId: 'aegis_kingdom',
    enemyCivId: 'steppe_khanate', aiDifficulty: 'standard' });
  const ready = messages[0];
  if (ready?.type !== 'ready') throw new Error('Missing starting snapshot');
  const unit = ready.snapshot.entities.find(e => e.ownerId === 0 && e.kind === 'unit')!;
  const stance = (value: CombatStance): SimCommand => ({
    type: 'set_stance', playerId: 0, entityIds: [unit.id], stance: value,
  });
  const grant: SimCommand = { type: 'debug_grant_resources', playerId: 0, resources: { food: 0, wood: 0, gold: 50, stone: 0 } };
  send({ type: 'set_speed', speed: 0 });
  enqueue(stance('stand_ground'));
  for (let i = 0; i < 20; i++) frame();
  expect(messages.length).toBe(1);

  enqueue(grant);
  enqueue(stance('defensive'));
  frame();
  expect(messages.at(-1)).toMatchObject({ type: 'snapshot', snapshot: { tick: 1 } });
  for (let i = 0; i < 20; i++) frame();
  expect(messages.length).toBe(2);

  send({ type: 'step_ticks', ticks: 1 });
  enqueue(stance('no_attack'));
  frame();
  expect(messages.length).toBe(3);
  send({ type: 'set_speed', speed: 1 });
  frame();
  expect(messages.at(-1)).toMatchObject({ type: 'snapshot', snapshot: { tick: 3 } });
  send({ type: 'export_replay' });
  const out = messages.at(-1);
  if (out?.type !== 'replay') throw new Error('Missing command log');
  expect(out.replay.commandLog.map(entry => entry.commands.filter(c => c.playerId === 0)))
    .toEqual([[grant], [stance('stand_ground'), stance('defensive')], [stance('no_attack')]]);
});

it('coalesces high-speed presentation, retains intervening events and flushes on pause', () => {
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  const opening = { type: 'init_scenario', scenarioId: 'siege_battle', seed: 193 } as const;
  const flare: SimCommand = { type: 'map_flare', playerId: 0, target: { x: 4001, y: 4000 }, intent: 'ping' };
  messages.length = 0;
  send(opening);
  send({ type: 'command', command: flare });
  send({ type: 'step_ticks', ticks: 12 });
  const reference = messages.at(-1);
  if (reference?.type !== 'snapshot') throw Error('Expected reference snapshot');

  messages.length = 0;
  send({ type: 'enable_frame_sync' });
  send(opening);
  const ready = messages.at(-1);
  if (ready?.type !== 'ready') throw Error('Expected ready');
  send({ type: 'set_speed', speed: 4 });
  send({ type: 'command', command: flare });
  frame();
  expect(messages).toHaveLength(1);
  frame();
  const first = messages.at(-1);
  if (first?.type !== 'snapshot') throw Error('Expected a coalesced snapshot');
  expect(first.snapshot.tick).toBe(ready.snapshot.tick + 8);
  expect(first.snapshot.events).toContainEqual(expect.objectContaining({ type: 'map_flare', x: 4001 }));
  send({ type: 'snapshot_consumed', sequence: first.sequence! });

  frame();
  expect(messages).toHaveLength(2);
  send({ type: 'set_speed', speed: 0 });
  expect(messages.at(-1)).toMatchObject({ type: 'snapshot', snapshot: {
    tick: ready.snapshot.tick + 12, stateHash: reference.snapshot.stateHash,
  } });
  frame();
  expect(messages).toHaveLength(3);
});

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

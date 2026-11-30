import { readFileSync } from 'node:fs';
import { ReplayDocumentSchema } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import fixtures from './fixtures/m20-replays.json';
import { openReplay } from '../src/worker/replay-runtime.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

// Checkpoints and continuation hashes were recorded by the released M20
// desktop Worker, before the bridge and construction changes.
it.each(fixtures)('replays and continues an original M20 skirmish ($replay.mapTemplateId)', async fixture => {
  const replay = ReplayDocumentSchema.parse(fixture.replay);
  const playback = await openReplay(replay, false);
  expect(playback.simulationVersion).toBe('m20');
  expect(playback.engine.map.bridges).toBeUndefined();
  playback.seek(200);
  expect(playback.engine.computeStateHash()).toBe(fixture.savedHash);
  playback.seek(50);
  playback.seek(200);
  expect(playback.engine.computeStateHash()).toBe(fixture.savedHash);

  const resumed = await openReplay(replay, true);
  expect(resumed.engine.computeStateHash()).toBe(fixture.savedHash);
  for (let i = 0; i < 200; i++) resumed.engine.step();
  expect(resumed.engine.computeStateHash()).toBe(fixture.continuedHash);
});

it('rejects a historical replay whose recorded state cannot be reproduced', async () => {
  const replay = ReplayDocumentSchema.parse(fixtures[0]!.replay);
  replay.checksums.at(-1)!.stateHash ^= 1;
  await expect(openReplay(replay, false)).rejects.toThrow('无法还原档案');
});

it('finds the original Blackwood build when the m24 opening hash agrees but the next checksum diverges', async () => {
  const source = new URL('../../../empire-native/bench/fixtures/forest-t7180.replay.json', import.meta.url);
  const archive = ReplayDocumentSchema.parse(JSON.parse(readFileSync(source, 'utf8')));
  const finalTick = 101;
  const replay = { ...archive, finalTick,
    commandLog: archive.commandLog.filter(row => row.tick < finalTick),
    checksums: archive.checksums.filter(row => row.tick < finalTick),
  };
  const playback = await openReplay(replay, false);
  expect(playback.simulationVersion).toBe('m24-7ff0871');
  expect(playback.engine.tick).toBe(0);
  playback.seek(finalTick);
  playback.verifyChecksums();

  const resumed = await openReplay(replay, true);
  expect(resumed.simulationVersion).toBe(playback.simulationVersion);
  expect(resumed.engine.computeStateHash()).toBe(playback.engine.computeStateHash());
});

it('publishes historical content and keeps the version when continuing and re-saving through the Worker', async () => {
  const messages: WorkerToClientMsg[] = [];
  const worker = { postMessage: (m: WorkerToClientMsg) => messages.push(m), setInterval: () => 1,
    onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined };
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  vi.stubGlobal('self', worker);
  try {
    await import('../src/worker/sim.worker.js');
    const replay = ReplayDocumentSchema.parse(fixtures[0]!.replay);
    send({ type: 'init_replay', replay, resume: true });
    await vi.waitFor(() => expect(messages.at(-1)?.type).toBe('ready'));
    expect(messages.at(-1)).toMatchObject({ snapshot: { tick: 200, stateHash: fixtures[0]!.savedHash },
      legacyContentPack: { id: 'base' } });
    send({ type: 'step_ticks', ticks: 200 });
    send({ type: 'export_replay' });
    const saved = messages.at(-1);
    if (saved?.type !== 'replay') throw new Error('Expected a continued archive');
    const tagged = ReplayDocumentSchema.parse(saved.replay);
    expect(tagged).toMatchObject({ simulationVersion: 'm20', finalTick: 400 });
    expect((await openReplay(tagged, true)).engine.computeStateHash()).toBe(fixtures[0]!.continuedHash);
  } finally {
    vi.unstubAllGlobals();
  }
});

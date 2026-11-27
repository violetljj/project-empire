import { FogState, ReplayDocumentSchema } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, generateStarterMap } from '@empire/sim';
import { expect, it, vi } from 'vitest';
import { ReplayRuntime, replayDuration } from '../src/worker/replay-runtime.js';
import { assignPlayerStarts, createRoster } from '../src/worker/roster-builder.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

const opening = {
  seed: 124022, templateId: 'open_plains', mapSize: 64, playerCivId: 'aegis_kingdom',
  enemyCivId: 'steppe_khanate', aiDifficulty: 'standard', spawnLayout: 'random',
} as const;

it('seeks both directions and resumes the same state and AI decision history', () => {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const players = createRoster(registry, opening);
  const generated = generateStarterMap({
    templateId: opening.templateId, width: opening.mapSize, height: opening.mapSize, seed: opening.seed, playerCount: players.length,
  });
  const map = assignPlayerStarts(generated, players, opening.spawnLayout);
  const original = new SimEngine(registry, { seed: opening.seed, players, map });
  original.step([{ type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'full', difficulty: 'hard' }]);
  const saveTick = 140;
  const hashes = new Map<number, number>();
  for (const tick of [35, 80, saveTick]) {
    while (original.tick < tick) {
      original.step();
      if (original.tick % 10 === 0) original.getRenderSnapshot(0);
    }
    hashes.set(tick, original.computeStateHash());
  }

  const doc = ReplayDocumentSchema.parse(JSON.parse(JSON.stringify({
    ...original.exportReplay(), finalTick: saveTick, spawnLayout: opening.spawnLayout,
  })));
  const playback = new ReplayRuntime(doc);
  expect(playback.engine.aiControllers.size).toBe(0);
  for (const target of [80, 35, 1000, 0]) {
    playback.seek(target);
    const tick = Math.min(target, saveTick);
    expect(playback.engine.tick).toBe(tick);
    if (tick > 0) expect(playback.engine.computeStateHash()).toBe(hashes.get(tick));
  }
  expect(replayDuration({ ...doc, finalTick: undefined, checksums: [{ tick: 250, stateHash: 0 }] })).toBe(251);

  const restored = new ReplayRuntime(doc, true).restore();
  expect(restored.computeStateHash()).toBe(hashes.get(saveTick));
  expect(restored.exportReplay().commandLog).toEqual(doc.commandLog);
  for (let i = 0; i < 180; i++) {
    original.step();
    restored.step();
  }
  expect(restored.computeStateHash()).toBe(original.computeStateHash());
  expect(restored.exportReplay().commandLog).toEqual(original.exportReplay().commandLog);
}, 15_000);

it('preserves rules and tick bounds over the worker protocol, with display-only viewer changes', async () => {
  const messages: WorkerToClientMsg[] = [];
  let frame: (() => void) | undefined;
  const worker = {
    postMessage: (message: WorkerToClientMsg) => messages.push(message),
    setInterval: (callback: () => void) => { frame = callback; return 1; },
    onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined,
  };
  const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
  const latest = <T extends WorkerToClientMsg['type']>(type: T) => {
    const result = messages.at(-1);
    expect(result?.type).toBe(type);
    return result as Extract<WorkerToClientMsg, { type: T }>;
  };
  vi.stubGlobal('self', worker);
  try {
    await import('../src/worker/sim.worker.js');
    send({ ...opening, type: 'init', maxPopulationCap: 150, diplomacyLocked: true,
      startingAge: 'feudal', startingResourcesMode: 'high', revealMode: 'normal', treatyMinutes: 5, seasonsEnabled: true });
    send({ type: 'command', command: { type: 'debug_spawn_entity', playerId: 0, ownerId: 0,
      defId: 'house', tileX: 32, tileY: 32, complete: true } });
    send({ type: 'step_ticks', ticks: 12 });
    const original = latest('snapshot').snapshot;
    send({ type: 'export_replay', requestId: 5 });
    const { replay, requestId } = latest('replay');
    expect(requestId).toBe(5);
    expect(replay).toMatchObject({
      finalTick: 12, spawnLayout: 'random', maxPopulationCap: 150, diplomacyLocked: true,
      startingAge: 'feudal', startingResourcesMode: 'high', revealMode: 'normal', treatyMinutes: 5, seasonsEnabled: true,
    });
    send({ type: 'init_replay', replay });
    expect(latest('ready').snapshot).toMatchObject({ tick: 0, viewerPlayerId: -1 });
    expect(latest('ready').snapshot.fogGrid.every(cell => cell === FogState.VISIBLE)).toBe(true);
    send({ type: 'set_viewer', playerId: 1 });
    expect(latest('snapshot')).toMatchObject({ discontinuity: true, snapshot: { tick: 0, viewerPlayerId: 1 } });
    expect(latest('snapshot').snapshot.fogGrid.some(cell => cell === FogState.UNEXPLORED)).toBe(true);
    send({ type: 'set_viewer', playerId: -1 });
    send({ type: 'set_speed', speed: 0.5 });
    frame!();
    expect(latest('snapshot').snapshot.tick).toBe(0);
    frame!();
    expect(latest('snapshot').snapshot.tick).toBe(1);
    expect(latest('snapshot').snapshot.events.some(event => event.type === 'entity_spawned' && event.defId === 'house')).toBe(true);
    frame!();
    frame!();
    expect(latest('snapshot').snapshot.events.some(event => event.type === 'entity_spawned' && event.defId === 'house')).toBe(false);
    send({ type: 'command', command: { type: 'debug_grant_resources', playerId: 0, resources: { food: 9000, gold: 0, wood: 0, stone: 0 } } });
    send({ type: 'seek_replay', tick: 1_000 });
    expect(latest('snapshot')).toMatchObject({ discontinuity: true, snapshot: { tick: 12, stateHash: original.stateHash } });
    send({ type: 'get_analytics' });
    expect(latest('analytics').analytics.finalTick).toBe(12);
    send({ type: 'init_replay', replay, resume: true });
    expect(latest('ready').snapshot).toMatchObject({ tick: 12, stateHash: original.stateHash, viewerPlayerId: 0, events: [] });

    for (const scenarioId of ['ai_watch', 'slope_march', 'age_evolution'] as const) {
      send({ type: 'init_scenario', scenarioId, seed: opening.seed });
      expect(latest('ready').scenarioId).toBe(scenarioId);
      send({ type: 'step_ticks', ticks: 12 });
      const saved = latest('snapshot').snapshot;
      send({ type: 'export_replay' });
      const scenarioReplay = latest('replay').replay;
      expect(scenarioReplay.mapTemplateId).toBe(scenarioId);
      send({ type: 'step_ticks', ticks: 24 });
      const expectedFuture = latest('snapshot').snapshot.stateHash;
      send({ type: 'init_replay', replay: scenarioReplay });
      send({ type: 'seek_replay', tick: saved.tick });
      expect(latest('snapshot').snapshot.stateHash, scenarioId).toBe(saved.stateHash);
      send({ type: 'init_replay', replay: scenarioReplay, resume: true });
      expect(latest('ready').snapshot.stateHash, scenarioId).toBe(saved.stateHash);
      send({ type: 'step_ticks', ticks: 24 });
      expect(latest('snapshot').snapshot.stateHash, scenarioId).toBe(expectedFuture);
    }
  } finally {
    vi.unstubAllGlobals();
  }
}, 15_000);

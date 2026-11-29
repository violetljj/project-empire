import { MILLI_TILE, NetRoomConfigSchema, SIM_TPS } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { applyLobbyPreset, restoreSkirmishConfig, SKIRMISH_STORAGE_KEY } from '../src/ui/lobby-roster.js';
import { openingAutopilot } from '../src/worker/roster-builder.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

vi.mock('../src/assets/asset-manager.js', () => ({ AssetManager: class {} }));
vi.mock('../src/audio/sound-engine.js', () => ({ SoundEngine: class {} }));
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const messages: WorkerToClientMsg[] = [];
let beat: () => void;
const endpoint = {
  onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined,
  postMessage: (message: WorkerToClientMsg) => messages.push(message),
  setInterval: (callback: () => void) => { beat = callback; return -1; },
};
function send(data: ClientToWorkerMsg) {
  endpoint.onmessage!({ data });
  const latest = messages.at(-1);
  if (latest?.type === 'error') throw Error(latest.message);
}
function last<T extends WorkerToClientMsg['type']>(type: T) {
  const message = messages.findLast((m): m is Extract<WorkerToClientMsg, { type: T }> => m.type === type);
  if (!message) throw Error(`Missing ${type}: ${JSON.stringify(messages.find(m => m.type === 'error'))}`);
  return message;
}
const duel = () => applyLobbyPreset(restoreSkirmishConfig(registry), 'duel');
function startDuel() {
  send({ type: 'init', ...duel(), seed: 30, revealMode: 'visible', victoryMode: 'regicide' });
  return last('ready');
}
function endDuel(eliminatedSeat: number) {
  const king = last('ready').snapshot.entities.find(e => e.defId === 'king' && e.ownerId === eliminatedSeat)!;
  send({ type: 'command', command: { type: 'debug_kill_entities', playerId: 0, entityIds: [king.id] } });
  send({ type: 'step_ticks', ticks: 1 });
  const snapshot = last('snapshot').snapshot;
  expect(snapshot.events).toContainEqual(expect.objectContaining({ type: 'game_over', reason: 'regicide' }));
  return snapshot;
}
beforeAll(async () => {
  vi.stubGlobal('self', endpoint);
  await import('../src/worker/sim.worker.js');
}, 30_000);
beforeEach(() => { vi.stubGlobal('self', endpoint); messages.length = 0; });
afterEach(() => vi.unstubAllGlobals());

it('restores a casual eight-minute opening and clears its assistance when returning to a duel', () => {
  const friendly = applyLobbyPreset(duel(), 'friendly_city');
  expect(friendly).toMatchObject({ lobbyMode: 'sandbox', treatyMinutes: 8, autoShelterStart: true,
    aiDifficulty: 'casual', observerStart: false });
  expect(friendly.seats.every(seat => seat.difficulty === 'casual')).toBe(true);
  const restoredSeat = { ...friendly.seats[0]!, autopilot: true, autopilotMode: 'economy' as const };
  const saved = { ...friendly, seats: [restoredSeat, ...friendly.seats.slice(1)] };
  vi.stubGlobal('localStorage', { getItem: (key: string) => key === SKIRMISH_STORAGE_KEY ? JSON.stringify(saved) : null });
  const restored = restoreSkirmishConfig(registry);
  expect(restored).toMatchObject({ treatyMinutes: 8, autoShelterStart: true });
  expect(openingAutopilot(restored.seats[0])).toMatchObject({ mode: 'economy', enabled: true });
  const classic = applyLobbyPreset(restored, 'duel');
  expect(classic.treatyMinutes).toBe(0);
  expect(classic.autoShelterStart).toBeFalsy();
});

it('records shelter and the chosen deputy on the first tick, leaving manual seats under player control', () => {
  const config = applyLobbyPreset(duel(), 'friendly_city');
  for (const mode of ['military', 'economy', undefined] as const) {
    const seats = [{ ...config.seats[0]!, autopilot: !!mode, autopilotMode: mode }, config.seats[1]!];
    send({ type: 'init', ...config, seats, seed: 30, mapSize: 48 });
    const snapshot = last('ready').snapshot;
    expect(snapshot.viewerPlayerId).toBe(0);
    expect(snapshot.treatyRemainingTicks).toBe(8 * 60 * SIM_TPS - snapshot.tick);
    const local = snapshot.players.find(p => p.playerId === 0)!;
    expect(local.autoShelterVillagers).toBe(true);
    expect(!!local.autopilotEnabled).toBe(!!mode);
    if (mode) expect(local.autopilotMode).toBe(mode);
    send({ type: 'export_replay' });
    const log = last('replay').replay.commandLog;
    expect(log.find(b => b.tick === 0)?.commands).toContainEqual({ type: 'toggle_auto_shelter', playerId: 0, enabled: true });
    expect(log.flatMap(b => b.commands).filter(c => c.type === 'toggle_auto_shelter')).toHaveLength(1);
  }
  startDuel();
  send({ type: 'export_replay' });
  expect(last('replay').replay.commandLog.flatMap(b => b.commands).some(c => c.type === 'toggle_auto_shelter')).toBe(false);
});

it('restores the winning seat, advances one tick per beat and accepts a real house foundation', async () => {
  vi.stubGlobal('document', { getElementById: () => ({ getContext: () => ({}) }) });
  const { game, sendCommand, canPlaceBuildingPreview } = await import('../src/app/game-state.js');
  const { map } = startDuel();
  const result = endDuel(1);
  game.currentMap = map;
  game.latestSnapshot = result;
  game.matchEnded = true;
  game.sandboxContinued = false;
  game.readOnly = true;
  expect(game.canContinueSandbox()).toBe(false);
  game.readOnly = false;
  expect(game.canContinueSandbox()).toBe(true);
  const postMessage = vi.fn(send);
  game.worker = { postMessage } as unknown as Worker;
  const villager = result.entities.find(e => e.ownerId === 0 && e.defId === 'villager')!;
  const cx = Math.floor(villager.x / MILLI_TILE), cy = Math.floor(villager.y / MILLI_TILE);
  const house = registry.getEntity('house').footprint;
  let site: { tileX: number; tileY: number } | undefined;
  for (let dy = -4; dy <= 4 && !site; dy++) for (let dx = -4; dx <= 4; dx++) {
    if (canPlaceBuildingPreview(cx + dx, cy + dy, house.tilesX!, house.tilesY!, house.placementRule, 'house')) {
      site = { tileX: cx + dx, tileY: cy + dy }; break;
    }
  }
  expect(site).toBeDefined();
  const command = { type: 'build' as const, playerId: 0, buildingDefId: 'house', builderIds: [villager.id], ...site! };
  sendCommand(command);
  expect(postMessage).not.toHaveBeenCalled();
  send({ type: 'set_speed', speed: 0 });
  send({ type: 'set_viewer', playerId: -1 });
  send({ type: 'continue_sandbox' });
  const confirmation = last('snapshot');
  expect(confirmation).toMatchObject({ sandboxContinued: true, discontinuity: true, snapshot: { tick: result.tick, viewerPlayerId: 0 } });
  game.latestSnapshot = confirmation.snapshot;
  game.continueSandbox();
  expect(game.matchEnded).toBe(false);
  expect(game.sandboxContinued).toBe(true);
  sendCommand(command);
  expect(postMessage).toHaveBeenCalledWith({ type: 'command', command });
  beat();
  const resumed = last('snapshot').snapshot;
  expect(resumed.tick).toBe(result.tick + 1);
  expect(resumed.events.some(e => e.type === 'game_over')).toBe(false);
  const prior = new Set(result.entities.map(e => e.id));
  expect(resumed.entities.some(e => e.defId === 'house' && e.ownerId === 0 && !prior.has(e.id))).toBe(true);
  game.worker = null;
});

it('rejects continuation before victory, for a defeated local ruler, and at the end of a replay', () => {
  startDuel();
  const reject = () => {
    const count = messages.length;
    send({ type: 'continue_sandbox' });
    expect(messages).toHaveLength(count);
  };
  reject();
  endDuel(0);
  reject();
  startDuel();
  endDuel(1);
  send({ type: 'export_replay' });
  const replay = last('replay').replay;
  send({ type: 'init_replay', replay });
  send({ type: 'seek_replay', tick: replay.finalTick! });
  expect(last('snapshot').snapshot.viewerPlayerId).toBe(-1);
  reject();
});

it('keeps the winning network seat on the relay clock', () => {
  send({ type: 'init_lockstep', localPlayerId: 0, room: {
    roomCode: 'M30END', hostClientId: 'host', phase: 'playing',
    config: NetRoomConfigSchema.parse({ seed: 30, mapSize: 64 }),
    seats: [0, 1].map(seatIndex => ({ seatIndex, name: String(seatIndex), occupant: 'human',
      ready: true, connected: true, team: 0, civId: 'aegis_kingdom', aiDifficulty: 'casual' })),
  }, catchUpBundles: [{ turn: 0, startTick: 0, commands: [] }] });
  expect(last('ready').snapshot.events.some(e => e.type === 'game_over')).toBe(true);
  const before = messages.length;
  send({ type: 'continue_sandbox' });
  send({ type: 'step_ticks', ticks: 1 });
  expect(messages).toHaveLength(before);
});

import { FogState, type DiplomaticStance, type MatchAnalytics, type PlayerHudState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterAll, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { bindAnalyticsEvents } from '../src/app/session-controller.js';
import { canIssueDiplomacy, diplomacyPersonalityOf, diplomacyRelations } from '../src/ui/diplomacy-modal.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

const controls = vi.hoisted(() => ({ localPlayerId: 0, readOnly: false, matchEnded: false }));
vi.mock('../src/app/game-state.js', () => ({ game: controls, registry: {} }));
vi.mock('../src/app/hud-controller.js', () => ({}));
vi.mock('../src/app/input-controller.js', () => ({}));
vi.mock('../src/ui/settings-menu.js', () => ({}));
vi.mock('../src/render/world-renderer.js', () => ({}));
vi.mock('../src/ui/home-screen.js', () => ({}));

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const messages: WorkerToClientMsg[] = [];
const worker = {
  postMessage: (message: WorkerToClientMsg) => messages.push(message),
  setInterval: () => 1,
  onmessage: undefined as ((event: { data: ClientToWorkerMsg }) => void) | undefined,
};
const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
const start = (options: { fastForwardTicks?: number; observerStart?: boolean } = {}) =>
  send({ type: 'init', seed: 27, templateId: 'open_plains', mapSize: 64, aiDifficulty: 'standard',
    playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate', ...options });
function last<T extends WorkerToClientMsg['type']>(type: T) {
  const message = messages.findLast((m): m is Extract<WorkerToClientMsg, { type: T }> => m.type === type);
  if (!message) throw Error(`Missing ${type} response: ${JSON.stringify(messages.find(m => m.type === 'error'))}`);
  return message;
}

beforeAll(async () => {
  vi.stubGlobal('self', worker);
  await import('../src/worker/sim.worker.js');
}, 30_000);
beforeEach(() => {
  messages.length = 0;
  Object.assign(controls, { localPlayerId: 0, readOnly: false, matchEnded: false });
});
afterAll(() => vi.unstubAllGlobals());

it('prefers declared personalities and uses the AI seat hash for unregistered civilizations', () => {
  const merchant = { civId: 'crescent_sultanate', playerId: 1 };
  expect(diplomacyPersonalityOf(merchant, registry)).toBe('mercantile');
  const profile = registry.getCivilization(merchant.civId).aiProfile!;
  expect(diplomacyPersonalityOf(merchant, {
    civilizations: registry.civilizations,
    civAIProfiles: new Map([[merchant.civId, { ...profile, diplomacyPersonality: 'ambitious' }]]),
  })).toBe('ambitious');
  expect(diplomacyPersonalityOf({ civId: 'unregistered_civ', playerId: 1 }, registry)).toBe('opportunist');
  expect(diplomacyPersonalityOf({ civId: 'unregistered_civ', playerId: 2 }, registry)).toBe('guardian');
});

it('counts mutual allies and wars from either direction, excluding neutral and defeated seats', () => {
  start();
  const baseline = last('ready').snapshot.players[0]!;
  const country = (playerId: number, diplomacy: Record<number, DiplomaticStance>, defeated = false): PlayerHudState =>
    ({ ...baseline, playerId, team: playerId, diplomacy, defeated });
  const own = country(0, { 1: 'ally', 2: 'ally', 3: 'neutral', 4: 'enemy', 5: 'enemy' });
  const seats = [own, country(1, { 0: 'ally' }), country(2, { 0: 'neutral' }), country(3, { 0: 'enemy' }),
    country(4, { 0: 'neutral' }), country(5, { 0: 'enemy' }, true)];
  const relations = diplomacyRelations(own, seats);
  expect(relations.allies.map(p => p.playerId)).toEqual([1]);
  expect(relations.enemies.map(p => p.playerId)).toEqual([3, 4]);
  expect(diplomacyRelations(seats[5]!, seats)).toEqual({ allies: [], enemies: [] });
});

it('makes global and national observer perspectives read-only and restores diplomacy on local command', () => {
  start();
  const snapshot = last('ready').snapshot;
  expect(canIssueDiplomacy(snapshot)).toBe(true);
  expect(canIssueDiplomacy({ ...snapshot, viewerPlayerId: -1 })).toBe(false);
  expect(canIssueDiplomacy({ ...snapshot, viewerPlayerId: 1 })).toBe(false);
  controls.readOnly = true;
  expect(canIssueDiplomacy(snapshot)).toBe(false);
  controls.readOnly = false;
  controls.localPlayerId = 1;
  expect(canIssueDiplomacy({ ...snapshot, viewerPlayerId: 1 })).toBe(true);
  controls.matchEnded = true;
  expect(canIssueDiplomacy({ ...snapshot, viewerPlayerId: 1 })).toBe(false);
});

it('publishes headless opening progress in 160-tick batches, including the final partial batch', async () => {
  start({ fastForwardTicks: 321 });
  await vi.waitFor(() => expect(messages.some(m => m.type === 'ready')).toBe(true), { timeout: 5000, interval: 10 });
  expect(messages.filter(m => m.type === 'fast_forward_progress').map(m => m.done)).toEqual([0, 160, 320, 321]);
  expect(last('ready').snapshot.tick).toBe(321);
});

it('releases a paused seat under frame backpressure, rejects observer orders and permits a new takeover', () => {
  send({ type: 'enable_frame_sync' });
  start({ observerStart: true });
  send({ type: 'set_speed', speed: 0 });
  send({ type: 'set_viewer', playerId: 1 });
  send({ type: 'takeover_seat', playerId: 1 });
  const commanded = last('snapshot');
  expect(commanded.takenOverSeat).toBe(1);
  expect(commanded.snapshot.fogGrid.some(tile => tile !== FogState.VISIBLE)).toBe(true);
  // Neither the view change nor takeover has been acknowledged.
  send({ type: 'release_to_observer' });
  const observed = last('snapshot');
  expect(observed).toMatchObject({ releasedToObserver: true, discontinuity: true, snapshot: { viewerPlayerId: -1 } });
  expect(observed.nativeRemoved).toBeUndefined();
  expect(observed.snapshot.fogGrid.every(tile => tile === FogState.VISIBLE)).toBe(true);
  expect(observed.snapshot.players.find(p => p.playerId === 1)).toMatchObject({ autopilotEnabled: true, autopilotMode: 'full' });
  send({ type: 'release_to_observer' });
  expect(last('snapshot')).toBe(observed);
  send({ type: 'command', command: { type: 'debug_grant_resources', playerId: 1, resources: { food: 123456, wood: 0, gold: 0, stone: 0 } } });
  send({ type: 'takeover_seat', playerId: 0 });
  expect(last('snapshot')).toMatchObject({ takenOverSeat: 0, snapshot: { viewerPlayerId: 0 } });
  send({ type: 'export_replay' });
  const commands = last('replay').replay.commandLog.flatMap(entry => entry.commands);
  expect(commands.filter(c => c.type === 'set_player_autopilot').map(c => [c.playerId, c.enabled]))
    .toEqual([[0, true], [1, false], [1, true], [0, false]]);
  expect(commands.some(c => c.type === 'debug_grant_resources')).toBe(false);
});

it('delivers the same live Worker report to the postmatch consumer and chronicle event subscriber', () => {
  start();
  send({ type: 'step_ticks', ticks: 2 });
  const docWindow = new EventTarget();
  vi.stubGlobal('window', docWindow);
  const deliver = vi.fn<(report: MatchAnalytics) => void>();
  const consumed = vi.fn<(report: MatchAnalytics) => void>();
  docWindow.addEventListener('empire:analytics', event => consumed((event as CustomEvent<MatchAnalytics>).detail));
  const emit = bindAnalyticsEvents(() => send({ type: 'get_analytics' }), deliver);
  docWindow.dispatchEvent(new Event('empire:request-analytics'));
  const report = last('analytics').analytics;
  expect(report.finalTick).toBe(2);
  emit(report);
  expect(deliver.mock.calls[0]?.[0]).toBe(report);
  expect(consumed.mock.calls[0]?.[0]).toBe(report);
});

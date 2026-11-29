import {
  LOCKSTEP_PROTOCOL_VERSION, NetRoomConfigSchema, REPLAY_SIMULATION_VERSION, SIM_TICK_MS,
  type ClientNetMessage, type LockstepTurnBundle, type NetRoomState, type ServerNetMessage,
} from '@empire/contracts';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { LockstepClient } from '../src/net/lockstep-client.js';
import { parseRelayMessage, type RelayBundle } from '../src/net/relay-message.js';
import { LockstepRuntime } from '../src/worker/lockstep-runtime.js';

class Socket {
  static OPEN = 1;
  static CLOSING = 2;
  static current: Socket;
  readyState = Socket.OPEN;
  sent: ClientNetMessage[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;

  constructor() { Socket.current = this; }
  send(data: string) { this.sent.push(JSON.parse(data)); }
  close() { this.readyState = 3; }
  deliver(message: ServerNetMessage) { this.onmessage?.({ data: JSON.stringify(message) }); }
  turns() { return this.sent.filter(message => message.type === 'turn_commands'); }
}

const room: NetRoomState = {
  roomCode: 'ABCDEF', hostClientId: 'host', phase: 'playing', config: NetRoomConfigSchema.parse({ seed: 2 }),
  seats: [0, 1].map(seatIndex => ({ seatIndex, occupant: 'human', name: String(seatIndex), civId: 'aegis_kingdom',
    team: seatIndex, aiDifficulty: 'standard', ready: true, connected: true })),
};
const stepMs = room.config.turnTicks * SIM_TICK_MS;
const move = { type: 'move' as const, playerId: 1, entityIds: [11], target: { x: 11000, y: 18500 } };
const stop = { type: 'stop' as const, playerId: 1, entityIds: [11] };

const events = { onMessage: vi.fn(), onLatency: vi.fn(), onDisconnect: vi.fn() };
let client: LockstepClient;
let socket: Socket;
function start(fields: Partial<NetRoomState> = {}) {
  socket.deliver({ type: 'match_started', room: { ...room, ...fields }, yourSeatIndex: 1 });
}
function bundle(turn: number, ticks = room.config.turnTicks) {
  socket.deliver({ type: 'turn_bundle', bundle: { turn, startTick: turn * room.config.turnTicks, ticks, commands: [] } });
}

beforeEach(async () => {
  vi.clearAllMocks();
  vi.stubGlobal('WebSocket', Socket);
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'performance'] });
  client = new LockstepClient(events);
  const opening = client.connect('ws://localhost:8787');
  socket = Socket.current;
  socket.onopen!();
  await opening;
});

afterEach(() => {
  client.close();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('fills the two available turns in order, drains input once, and waits for further bundles', () => {
  start(); // v2 relays seed turns 0 and 1 back-to-back, including when depth is omitted.
  bundle(0);
  bundle(1);
  expect(client.queueCommand({ ...move, playerId: 0 })).toBe(false);
  expect(client.queueCommand(move)).toBe(true);
  vi.advanceTimersByTime(stepMs);
  expect(socket.turns()).toEqual([{ type: 'turn_commands', turn: 2, commands: [move] }]);
  expect(client.queueCommand(stop)).toBe(true);
  bundle(1); // A duplicate must neither schedule a new slot nor re-enter the Worker.
  vi.advanceTimersByTime(3 * stepMs);
  expect(socket.turns().slice(1)).toEqual([{ type: 'turn_commands', turn: 3, commands: [stop] }]);
  expect(events.onMessage.mock.calls.filter(([msg]) => msg.type === 'turn_bundle')).toHaveLength(2);
  expect(client.sendTurnCommands(3, [])).toBe(false);
  bundle(2);
  vi.advanceTimersByTime(stepMs);
  expect(socket.turns().at(-1)).toEqual({ type: 'turn_commands', turn: 4, commands: [] });
});

it('honours a negotiated depth of one', () => {
  start({ pipelineDepth: 1 });
  bundle(0);
  vi.advanceTimersByTime(stepMs * 3);
  expect(socket.turns()).toEqual([{ type: 'turn_commands', turn: 1, commands: [] }]);
});

it('sends deputy orders only for the local seat in an opted-in match, including after reconnect', () => {
  const deputy = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'economy' } as const;
  const otherSeat = { ...deputy, playerId: 0 };
  start();
  bundle(0);
  expect(client.queueCommand(deputy)).toBe(false);
  expect(client.sendTurnCommands(2, [deputy])).toBe(false);

  const config = { ...room.config, allowAutopilot: true };
  start({ config });
  bundle(0);
  expect(client.queueCommand(otherSeat)).toBe(false);
  expect(client.sendTurnCommands(2, [otherSeat])).toBe(false);
  expect(client.queueCommand(deputy)).toBe(true);
  vi.advanceTimersByTime(stepMs);
  expect(socket.turns()).toEqual([{ type: 'turn_commands', turn: 2, commands: [deputy] }]);

  socket.deliver({ type: 'reconnect_snapshot', room: { ...room, config }, yourSeatIndex: 1, initialSeats: room.seats,
    reconnectToken: 'saved-token', currentTurn: 2, bundles: [0, 1].map(turn => ({
      turn, startTick: turn * config.turnTicks, ticks: config.turnTicks, commands: [],
    })) });
  client.openingReady();
  const reclaim = { ...deputy, enabled: false };
  expect(client.sendTurnCommands(2, [reclaim])).toBe(true);
  expect(socket.turns().at(-1)).toEqual({ type: 'turn_commands', turn: 2, commands: [reclaim] });
  start();
  expect(client.queueCommand(deputy)).toBe(false);
});

it('freezes pending input on pause and resumes at the server speed with adaptive tick counts', () => {
  start({ pipelineDepth: 1 });
  bundle(0, 4);
  client.queueCommand(move);
  socket.deliver({ type: 'match_control', paused: true, pauseReason: 'host', speed: 1 });
  vi.advanceTimersByTime(2000);
  expect(socket.turns()).toEqual([]);
  socket.deliver({ type: 'match_control', paused: false, speed: 2 });
  const fastStep = 4 * SIM_TICK_MS / 2;
  vi.advanceTimersByTime(fastStep - 1);
  expect(socket.turns()).toEqual([]);
  vi.advanceTimersByTime(1);
  expect(socket.turns()).toEqual([{ type: 'turn_commands', turn: 1, commands: [move] }]);
  bundle(1, 2);
  vi.advanceTimersByTime(2 * SIM_TICK_MS / 2);
  expect(socket.turns().map(m => m.turn)).toEqual([1, 2]);
});

it('refills from the snapshot cursor without replaying old turns or waiting for a new bundle', () => {
  const history: LockstepTurnBundle[] = Array.from({ length: 6 }, (_, turn) => ({
    turn, startTick: 3 * turn, ticks: 3, commands: [],
  }));
  socket.deliver({ type: 'reconnect_snapshot', room: { ...room, paused: true, speed: 2 }, yourSeatIndex: 1,
    initialSeats: room.seats, reconnectToken: 'secret-token', currentTurn: 6, bundles: history });
  expect(client.localPlayerId).toBe(1);
  vi.advanceTimersByTime(stepMs * 2);
  expect(socket.turns()).toEqual([]);
  socket.deliver({ type: 'match_control', paused: false, speed: 2 });
  vi.advanceTimersByTime(stepMs * 2);
  expect(socket.turns()).toEqual([]);
  client.openingReady();
  vi.advanceTimersByTime(stepMs * 2);
  expect(socket.turns().map(message => message.turn)).toEqual([6, 7]);
  bundle(6);
  vi.advanceTimersByTime(stepMs / 2);
  expect(socket.turns().at(-1)?.turn).toBe(8);
});

it('stamps the client build on all three admission requests and reports measured RTT on heartbeat', () => {
  const join = { type: 'join_room' as const, roomCode: room.roomCode, playerName: '乙' };
  const requests = [
    { type: 'create_room', playerName: '甲', seatCount: 2 }, join,
    { type: 'reconnect_room', roomCode: room.roomCode, reconnectToken: 'saved-token' },
  ] satisfies ClientNetMessage[];
  for (const message of requests) {
    client.send(message);
    expect(socket.sent.at(-1)).toEqual({ ...message, protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
      simulationBuild: REPLAY_SIMULATION_VERSION, ...(message.type === 'reconnect_room' && { waitForOpening: true }) });
  }
  client.send({ ...join, protocolVersion: 'other', simulationBuild: 'other' });
  expect(socket.sent.at(-1)).toMatchObject({ protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: REPLAY_SIMULATION_VERSION });

  const firstPing = socket.sent.find(msg => msg.type === 'ping')!;
  vi.advanceTimersByTime(175);
  socket.deliver({ type: 'pong', sentAt: firstPing.sentAt });
  expect(events.onLatency).toHaveBeenLastCalledWith(175);
  vi.advanceTimersByTime(3000);
  expect(socket.sent.at(-1)).toMatchObject({ type: 'ping', rttMs: 175 });
});

it('holds live bundles until the restored view starts and cancels all submissions on settlement', () => {
  socket.deliver({ type: 'reconnect_snapshot', room, initialSeats: room.seats, yourSeatIndex: 1,
    reconnectToken: 'secret-token', currentTurn: 1, bundles: [{ turn: 0, startTick: 0, commands: [] }] });
  bundle(1);
  socket.deliver({ type: 'player_disconnected', seatIndex: 0, replacedByAI: true });
  socket.deliver({ type: 'player_reconnected', seatIndex: 0, name: '甲' });
  vi.advanceTimersByTime(4 * stepMs);
  expect(events.onMessage.mock.calls.filter(([message]) => message.type === 'turn_bundle')).toHaveLength(0);
  expect(socket.turns()).toHaveLength(0);
  client.openingReady();
  expect(events.onMessage.mock.calls.filter(([message]) => message.type === 'turn_bundle')).toHaveLength(1);
  expect(events.onMessage.mock.calls.slice(-3).map(([message]) => message.type))
    .toEqual(['turn_bundle', 'player_disconnected', 'player_reconnected']);
  client.finishMatch();
  bundle(2);
  vi.advanceTimersByTime(4 * stepMs);
  expect(socket.sent.at(-1)).toMatchObject({ type: 'match_finished' });
  expect(socket.turns()).toHaveLength(0);
});

it('applies administrative seat changes only from the relay prefix and preserves it across catch-up', () => {
  const runtime = new LockstepRuntime(room, 1, room.seats);
  const control = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'full', difficulty: 'standard' } as const;
  const ordinary: RelayBundle = { turn: 0, startTick: 0, ticks: 1, commands: [control], systemCommandCount: 0 };
  const administrative = { ...ordinary, turn: 1, startTick: 1, systemCommandCount: 1 };
  const snapshot = parseRelayMessage({ type: 'reconnect_snapshot', room, initialSeats: room.seats, yourSeatIndex: 1,
    reconnectToken: 'saved-token', currentTurn: 2, bundles: [ordinary, administrative] });
  if (snapshot.type !== 'reconnect_snapshot') throw new Error('missing reconnect history');
  runtime.apply(snapshot.bundles[0]!);
  expect(runtime.engine.aiControllers.has(1)).toBe(false);
  runtime.apply(snapshot.bundles[1]!);
  expect(runtime.engine.aiControllers.has(1)).toBe(true);
  const recovered = new LockstepRuntime(room, 1, room.seats);
  recovered.fastForward(snapshot.bundles);
  expect(recovered.engine.computeStateHash()).toBe(runtime.engine.computeStateHash());
});

it('distinguishes an absent legacy prefix from an explicit empty administrative channel', () => {
  const control = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'full', difficulty: 'standard' } as const;
  function fromWire(turn: number, systemCommandCount?: number): RelayBundle {
    const decoded = parseRelayMessage({ type: 'turn_bundle',
      bundle: { turn, startTick: turn, ticks: 1, commands: [control],
        ...(systemCommandCount !== undefined && { systemCommandCount }) } });
    if (decoded.type !== 'turn_bundle') throw new Error('missing live turn');
    return decoded.bundle;
  }
  const runtime = new LockstepRuntime(room, 1, room.seats);
  expect(fromWire(0)).not.toHaveProperty('systemCommandCount');
  runtime.apply(fromWire(0));
  expect(runtime.engine.aiControllers.has(1)).toBe(false);
  runtime.replaceDisconnectedSeat(1);
  runtime.apply(fromWire(1, 0));
  expect(runtime.engine.aiControllers.has(1)).toBe(false);
  runtime.replaceDisconnectedSeat(1);
  runtime.apply(fromWire(2));
  expect(runtime.engine.aiControllers.has(1)).toBe(true);
});

it('closes a connection to a relay that cannot enforce build matching', () => {
  socket.deliver({ type: 'welcome', clientId: 'old', serverVersion: '2', protocolVersion: '2' });
  expect(events.onDisconnect).toHaveBeenCalledWith(expect.stringContaining('版本'), false);
  expect(client.send({ type: 'join_room', roomCode: room.roomCode, playerName: '乙' })).toBe(false);
});

it('sends authoritative control requests without freezing or advancing local time independently', () => {
  start();
  client.setMatchPause(true);
  client.setMatchSpeed(1.5);
  client.forceAiTakeover(1);
  expect(socket.sent.slice(-3)).toEqual([
    { type: 'set_match_pause', paused: true }, { type: 'set_match_speed', speed: 1.5 },
    { type: 'force_ai_takeover', seatIndex: 1 },
  ]);
});

it('cancels timers and ignores stale socket messages after an intentional close', () => {
  start();
  bundle(0);
  const sent = socket.sent.length;
  client.close();
  bundle(1);
  vi.advanceTimersByTime(8000);
  expect(socket.sent).toHaveLength(sent);
  expect(client.queueCommand(move)).toBe(false);
  expect(events.onDisconnect).not.toHaveBeenCalled();
});

it.each([
  { type: 'kicked', reason: '已被移出房间' },
  { type: 'error', code: 'turn_timeout', message: '回合提交超时' },
  { type: 'error', code: 'version_mismatch', message: '联机协议不兼容' },
] satisfies ServerNetMessage[])('cancels submissions and forbids reconnect after $type ($code)', message => {
  start();
  bundle(0);
  socket.deliver(message);
  vi.advanceTimersByTime(stepMs * 3);
  expect(events.onMessage).toHaveBeenLastCalledWith(message);
  expect(events.onDisconnect).toHaveBeenCalledExactlyOnceWith(message.type === 'kicked' ? message.reason : message.message, false);
  expect(socket.turns()).toEqual([]);
});

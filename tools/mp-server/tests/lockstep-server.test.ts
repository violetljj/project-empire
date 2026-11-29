import { on } from 'node:events';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { expect, it, onTestFinished, vi } from 'vitest';
import {
  LOCKSTEP_PROTOCOL_VERSION, LOCKSTEP_TURN_TICKS, ServerNetMessageSchema, type ClientNetMessage, type LockstepTurnBundle,
  type NetRoomConfig, type NetRoomState, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/dist/index.js';
import { generateStarterMap, SimEngine } from '../../../packages/sim/dist/index.js';
import { RoomManager } from '../src/room-manager.js';
import { createMpServer } from '../src/server.js';

const simulationBuild = 'fixture-build';
function entryMessage(message: ClientNetMessage): ClientNetMessage {
  if (message.type === 'create_room' || message.type === 'join_room' || message.type === 'reconnect_room') {
    return { protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild, ...message };
  }
  return message;
}

class Client {
  readonly socket: WebSocket;
  private readonly messages;

  constructor(port: number) {
    this.socket = new WebSocket(`ws://127.0.0.1:${port}`);
    // Subscribe before the handshake completes so even adjacent start/turn frames are retained.
    this.messages = on(this.socket, 'message', { close: ['close'] });
  }

  send(message: ClientNetMessage) {
    this.socket.send(JSON.stringify(entryMessage(message)));
  }

  async next<T extends ServerNetMessage['type']>(type: T) {
    const result = await this.messages.next();
    if (result.done) throw new Error(`Socket closed while waiting for ${type}`);
    const message = ServerNetMessageSchema.parse(JSON.parse(result.value[0].data));
    expect(message.type, JSON.stringify(message)).toBe(type);
    return message as Extract<ServerNetMessage, { type: T }>;
  }
}

function engineFromRoom({ seats, config }: NetRoomState) {
  const map = generateStarterMap({ seed: config.seed, templateId: config.templateId,
    width: config.mapSize, height: config.mapSize, playerCount: seats.length });
  return new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), {
    ...config, map, players: seats.map(s => ({ playerId: s.seatIndex, team: s.team,
      name: s.name, colorIndex: s.seatIndex, civId: s.civId, isAI: s.occupant === 'ai',
      aiDifficulty: s.aiDifficulty })),
  });
}

function advance(engine: SimEngine, bundle: LockstepTurnBundle) {
  expect(engine.tick).toBe(bundle.startTick);
  engine.step(bundle.commands);
  for (let offset = 1; offset < bundle.ticks!; offset++) engine.step();
}

it('relays the two startup turns and ordered player commands to two live engines with identical per-turn hashes', async () => {
  const server = createMpServer();
  const port = await server.listen(0, '127.0.0.1');
  const host = new Client(port), guest = new Client(port);
  const both = <T extends ServerNetMessage['type']>(type: T) => Promise.all([host.next(type), guest.next(type)]);
  try {
    const [hello, peerHello] = await both('welcome');
    expect(hello.clientId).not.toBe(peerHello.clientId);
    expect(hello.protocolVersion).toBe(LOCKSTEP_PROTOCOL_VERSION);
    host.send({ type: 'create_room', seatCount: 3, playerName: '房主', config: { seed: 3134, mapSize: 64, adaptiveSync: false } });
    const { room } = await host.next('room_state');
    expect(room.roomCode).toMatch(/^[A-Z0-9]{6}$/);
    guest.send({ type: 'join_room', roomCode: room.roomCode, playerName: '盟友' });
    await both('room_state');
    guest.send({ type: 'update_seat', seatIndex: 1, civId: 'steppe_khanate', ready: true });
    await both('room_state');
    host.send({ type: 'start_match' });
    const [started, peerStarted] = await both('match_started');
    expect(started.room).toEqual(peerStarted.room);
    expect(started.room).toMatchObject({ phase: 'playing', pipelineDepth: 2 });
    expect(started.room.seats[2]?.occupant).toBe('ai');
    const engines = [engineFromRoom(started.room), engineFromRoom(peerStarted.room)] as const;
    const received: LockstepTurnBundle[] = [];
    for (let turn = 0; turn <= 10; turn++) {
      const commands: SimCommand[] = [];
      if (turn >= 2) {
        commands.push({ type: 'toggle_auto_reseed', playerId: 0, enabled: turn % 2 === 1 },
          { type: 'toggle_auto_reseed', playerId: 1, enabled: turn % 2 === 0 });
        if (turn === 2) {
          guest.send({ type: 'turn_commands', turn, commands });
          expect((await guest.next('error')).code).toBe('invalid_player_id');
        }
        guest.send({ type: 'turn_commands', turn, commands: [commands[1]!] });
        guest.send({ type: 'ping', sentAt: turn });
        expect((await guest.next('pong')).sentAt).toBe(turn);
        host.send({ type: 'turn_commands', turn, commands: [commands[0]!] });
      }
      const [local, remote] = await both('turn_bundle');
      expect(local.bundle).toEqual({ turn, startTick: turn * LOCKSTEP_TURN_TICKS, ticks: LOCKSTEP_TURN_TICKS, commands });
      expect(remote.bundle).toEqual(local.bundle);
      received.push(local.bundle);
      advance(engines[0], local.bundle);
      advance(engines[1], remote.bundle);
      const hash = engines[0].computeStateHash();
      expect(engines[1].computeStateHash()).toBe(hash);
      if (turn >= 2) {
        expect(engines[0].players.get(0)?.autoReseedFarms).toBe(turn % 2 === 1);
        expect(engines[1].players.get(1)?.autoReseedFarms).toBe(turn % 2 === 0);
      }
      host.send({ type: 'hash_report', tick: engines[0].tick, stateHash: hash });
      guest.send({ type: 'hash_report', tick: engines[1].tick, stateHash: turn === 10 ? hash + 1 : hash });
    }
    const [alarm, peerAlarm] = await both('desync_detected');
    const hash = engines[0].computeStateHash();
    expect(alarm).toEqual(peerAlarm);
    expect(alarm).toMatchObject({ tick: 33, hashes: { 0: hash, 1: hash + 1 } });
    guest.socket.close();
    expect(await host.next('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: false });
    const rejoined = new Client(port);
    try {
      await rejoined.next('welcome');
      rejoined.send({ type: 'reconnect_room', roomCode: room.roomCode, reconnectToken: peerStarted.reconnectToken! });
      const snapshot = await rejoined.next('reconnect_snapshot');
      expect(snapshot).toMatchObject({ yourSeatIndex: 1, currentTurn: 11, initialSeats: started.room.seats });
      expect(snapshot.bundles).toEqual(received);
    } finally { rejoined.socket.close(); }
    expect((await fetch(`http://127.0.0.1:${port}/`)).status).toBe(426);
  } finally {
    host.socket.close();
    guest.socket.close();
    await server.close();
  }
});

it('broadcasts lobby and match chat and taunts with a sliding limit per connection', async () => {
  const server = createMpServer();
  const port = await server.listen(0, '127.0.0.1');
  const host = new Client(port), guest = new Client(port);
  const both = <T extends ServerNetMessage['type']>(type: T) => Promise.all([host.next(type), guest.next(type)]);
  const now = vi.spyOn(performance, 'now').mockReturnValue(0);
  const chat = async (sender: Client, text: string) => {
    sender.send({ type: 'chat', text });
    const [first, second] = await both('chat');
    expect(first).toEqual({ type: 'chat', seatIndex: sender === host ? 0 : 1,
      senderName: sender === host ? '房主' : '客人', text: text.trim() });
    expect(second).toEqual(first);
  };
  try {
    await both('welcome');
    host.send({ type: 'create_room', seatCount: 2, playerName: '房主' });
    const { room } = await host.next('room_state');
    guest.send({ type: 'join_room', roomCode: room.roomCode, playerName: '客人' });
    await both('room_state');
    for (const text of ['   ', '长'.repeat(161)]) {
      host.send({ type: 'chat', text });
      expect((await host.next('error')).code).toBe('invalid_message');
    }
    await chat(host, '  准备开局  ');

    guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
    await both('room_state');
    host.send({ type: 'start_match' });
    await both('match_started');
    await both('turn_bundle');
    await both('turn_bundle');
    now.mockReturnValue(100);
    for (const text of ['11', '14', '21', '30']) await chat(host, text);
    now.mockReturnValue(1999);
    host.send({ type: 'chat', text: '超额' });
    expect((await host.next('error')).code).toBe('CHAT_RATE_LIMIT');
    await chat(guest, '  收到  ');
    now.mockReturnValue(2000);
    await chat(host, '窗口首条已过期');
    host.send({ type: 'chat', text: '其余四条仍在窗口内' });
    expect((await host.next('error')).code).toBe('CHAT_RATE_LIMIT');

    for (const peer of [host, guest]) peer.send({ type: 'turn_commands', turn: 2, commands: [] });
    for (const message of await both('turn_bundle')) expect(message.bundle.turn).toBe(2);
  } finally {
    now.mockRestore();
    host.socket.close();
    guest.socket.close();
    await server.close();
  }
});

function peer(manager: RoomManager) {
  const wire: ServerNetMessage[] = [];
  const session = manager.connect(message => wire.push(structuredClone(message)));
  const all = <T extends ServerNetMessage['type']>(type: T) =>
    wire.filter((message): message is Extract<ServerNetMessage, { type: T }> => message.type === type);
  const last = <T extends ServerNetMessage['type']>(type: T) => {
    const message = all(type).at(-1);
    if (!message) throw new Error(`No ${type} received in ${wire.map(m => m.type).join(', ')}`);
    return message;
  };
  return { wire, all, last, send: (m: ClientNetMessage) => session.receive(JSON.stringify(entryMessage(m))), ...session };
}

function lobby(config: Partial<NetRoomConfig> = {}, seatCount = 2) {
  const manager = new RoomManager(1_000);
  onTestFinished(() => manager.close());
  const host = peer(manager), guest = peer(manager);
  host.send({ type: 'create_room', seatCount, playerName: '房主', config: { seed: 3134, mapSize: 64, ...config } });
  const { roomCode } = host.last('room_state').room;
  guest.send({ type: 'join_room', playerName: '盟友', roomCode });
  return { host, guest, manager, roomCode, start() {
    guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
    host.send({ type: 'start_match' });
    return host.last('match_started');
  } };
}

function expectDenied(sender: ReturnType<typeof peer>, msg: ClientNetMessage, code = 'forbidden') {
  const count = sender.all('error').length;
  sender.send(msg);
  expect(sender.all('error')).toHaveLength(count + 1);
  expect(sender.last('error').code).toBe(code);
}

it('allows player-issued deputies only in opted-in rooms and only for the sending human seat', () => {
  const military: SimCommand = { type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'military' };
  const economy: SimCommand = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'economy' };
  const standard = lobby();
  standard.start();
  expectDenied(standard.guest, { type: 'turn_commands', turn: 2, commands: [economy] });

  const { host, guest, start } = lobby({ allowAutopilot: true });
  start();
  expectDenied(guest, { type: 'turn_commands', turn: 2, commands: [military] }, 'invalid_player_id');
  guest.send({ type: 'turn_commands', turn: 2, commands: [economy] });
  host.send({ type: 'turn_commands', turn: 2, commands: [military] });
  const { bundle } = host.last('turn_bundle');
  expect(bundle).toMatchObject({ turn: 2, systemCommandCount: 0, commands: [military, economy] });
  expect(guest.last('turn_bundle').bundle).toEqual(bundle);
});

it('injects automatic shelter once in turn zero for the human seats and skips the AI seat', () => {
  const { host, guest, start } = lobby({ autoShelterStart: true }, 3);
  const started = start();
  expect(started.room.seats[2]?.occupant).toBe('ai');
  const bundles = host.all('turn_bundle').map(message => message.bundle);
  expect(bundles).toMatchObject([
    { turn: 0, startTick: 0, systemCommandCount: 2, commands: [
      { type: 'toggle_auto_shelter', playerId: 0, enabled: true },
      { type: 'toggle_auto_shelter', playerId: 1, enabled: true },
    ] },
    { turn: 1, systemCommandCount: 0, commands: [] },
  ]);
  expect(guest.all('turn_bundle').map(message => message.bundle)).toEqual(bundles);
});

it('keeps a disconnected seat reclaimable until settlement, then stops all turn and handoff timers', () => {
  vi.useFakeTimers();
  try {
    const { host, guest, manager, roomCode, start } = lobby();
    start();
    const token = guest.last('match_started').reconnectToken!;
    guest.disconnect();
    host.receive(JSON.stringify({ type: 'match_finished' }));
    expect(host.last('room_state').room.phase).toBe('playing');
    const returned = peer(manager);
    returned.receive(JSON.stringify({ ...entryMessage({ type: 'reconnect_room', roomCode, reconnectToken: token }), waitForOpening: true }));
    expect(returned.last('reconnect_snapshot').room.phase).toBe('playing');
    vi.advanceTimersByTime(3_000);
    expect(returned.all('error')).toHaveLength(0);
    returned.receive(JSON.stringify({ type: 'match_opening_ready' }));
    returned.receive(JSON.stringify({ type: 'match_finished' }));
    expect(host.last('room_state').room.phase).toBe('ended');
    const turns = host.all('turn_bundle').length, handoffs = host.all('player_disconnected').length;
    returned.disconnect();
    vi.advanceTimersByTime(125_000);
    expect(host.all('turn_bundle')).toHaveLength(turns);
    expect(host.all('player_disconnected')).toHaveLength(handoffs);
    expect(host.all('error')).toHaveLength(0);
  } finally { vi.useRealTimers(); }
});

it('reports remaining grace independently to a returning seat and only publishes meaningful lobby latency changes', () => {
  vi.useFakeTimers();
  try {
    const { host, guest, manager, roomCode, start } = lobby({}, 3);
    const third = peer(manager);
    third.send({ type: 'join_room', playerName: '  三号  ', roomCode });
    expect(third.last('room_state').room.seats[2]?.name).toBe('三号');
    third.send({ type: 'ping', sentAt: 0, rttMs: 57 });
    const states = host.all('room_state').length;
    third.send({ type: 'ping', sentAt: 2, rttMs: 56 });
    expect(host.all('room_state')).toHaveLength(states);
    third.send({ type: 'update_seat', seatIndex: 2, ready: true });
    start();
    const token = third.last('match_started').reconnectToken!;
    guest.disconnect();
    vi.advanceTimersByTime(8000);
    third.disconnect();
    const back = peer(manager);
    back.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
    expect(back.last('player_disconnected')).toMatchObject({ seatIndex: 1, graceRemainingMs: 22_000 });
  } finally { vi.useRealTimers(); }
});

it('enforces host-only lobby settings, team locking, ready resets, seat resizing, host transfer and kicking', () => {
  const { host, guest, manager, roomCode } = lobby({}, 3);
  const oldToken = guest.last('room_state').reconnectToken!;
  for (const message of [
    { type: 'update_room_config', config: { lockTeams: false } }, { type: 'resize_room', seatCount: 4 },
    { type: 'kick_seat', seatIndex: 0 }, { type: 'transfer_host', seatIndex: 1 }, { type: 'start_match' },
    { type: 'update_seat', seatIndex: 1, team: 0 }, { type: 'update_seat', seatIndex: 2, occupant: 'ai' },
    { type: 'update_seat', seatIndex: 2, aiDifficulty: 'casual' },
    { type: 'update_seat', seatIndex: 2, civId: 'steppe_khanate' }, { type: 'update_seat', seatIndex: 0, team: 1 },
  ] satisfies ClientNetMessage[]) expectDenied(guest, message);
  host.send({ type: 'update_seat', seatIndex: 2, occupant: 'ai', aiDifficulty: 'casual', team: 1 });
  expect(guest.last('room_state').room.seats[2]).toMatchObject({ occupant: 'ai', aiDifficulty: 'casual', team: 1 });
  host.send({ type: 'update_seat', seatIndex: 2, occupant: 'open' });
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true, civId: 'steppe_khanate' });
  expect(host.last('room_state').room.seats[1]).toMatchObject({ ready: true, civId: 'steppe_khanate' });
  host.send({ type: 'update_seat', seatIndex: 1, team: 0 });
  expect(guest.last('room_state').room.seats[1]).toMatchObject({ ready: false, team: 0 });
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
  host.send({ type: 'update_room_config', config: { seed: 100, lockTeams: false } });
  expect(guest.last('room_state').room.seats[1]?.ready).toBe(false);
  host.send({ type: 'start_match' });
  expect(host.all('match_started')).toHaveLength(0);
  guest.send({ type: 'update_seat', seatIndex: 1, team: 1 });
  expect(host.last('room_state').room.seats[1]?.team).toBe(1);
  host.send({ type: 'resize_room', seatCount: 2 });
  expect(guest.last('room_state').room.seats).toHaveLength(2);
  const third = peer(manager);
  expectDenied(third, { type: 'join_room', playerName: '三号', roomCode }, 'room_full');
  host.send({ type: 'resize_room', seatCount: 8 });
  third.send({ type: 'join_room', playerName: '三号', roomCode });
  host.send({ type: 'resize_room', seatCount: 2 });
  expect(host.last('error').message).toMatch(/[\u4e00-\u9fff]/);
  expect(third.last('room_state').room.seats).toHaveLength(8);
  host.send({ type: 'transfer_host', seatIndex: 2 });
  expect(guest.last('room_state').room.hostClientId).toBe(third.last('welcome').clientId);
  expectDenied(host, { type: 'kick_seat', seatIndex: 1 });
  third.send({ type: 'kick_seat', seatIndex: 1 });
  expect(guest.last('kicked').reason).toBe('你已被房主请出房间。');
  expect(third.last('room_state').room.seats[1]?.occupant).toBe('open');
  expectDenied(guest, { type: 'chat', text: '已离开' }, 'not_in_room');
  guest.send({ type: 'join_room', roomCode, playerName: '新席位' });
  expect(guest.last('room_state').reconnectToken).not.toBe(oldToken);
});

it('checks the protocol and simulation at admission and before reclaiming a seat', () => {
  const { host, guest, manager, roomCode, start } = lobby();
  const stranger = peer(manager);
  stranger.receive(JSON.stringify({ type: 'create_room', playerName: 'X', seatCount: 9 }));
  expect(stranger.last('error').code).toBe('invalid_message');
  const token = guest.last('room_state').reconnectToken!;
  const hostToken = host.last('room_state').reconnectToken!;
  expect(token).toMatch(/^[0-9a-f-]{36}$/);
  expect(hostToken).not.toBe(token);
  for (const message of [
    { type: 'create_room', seatCount: 2, playerName: '旧版' },
    { type: 'join_room', roomCode, playerName: '旧版' },
    { type: 'reconnect_room', roomCode, reconnectToken: token },
  ] as const) expectDenied(stranger, { ...message, protocolVersion: '1' }, 'version_mismatch');
  expectDenied(stranger, { type: 'create_room', playerName: '无构建号', seatCount: 2,
    simulationBuild: undefined }, 'version_mismatch');
  expectDenied(stranger, { type: 'join_room', roomCode, playerName: '另一构建',
    simulationBuild: 'other-build' }, 'version_mismatch');
  start();
  expect(JSON.stringify(host.wire)).not.toContain(token);
  expect(JSON.stringify(guest.wire)).not.toContain(hostToken);
  expect(JSON.stringify(guest.last('match_started').initialSeats)).not.toContain('reconnectToken');
  expect(guest.last('match_started').reconnectToken).toBe(token);
  expectDenied(stranger, { type: 'reconnect_room', roomCode, reconnectToken: token,
    simulationBuild: 'other-build' }, 'version_mismatch');
  expect(stranger.all('reconnect_snapshot')).toHaveLength(0);
  expect(guest.all('kicked')).toHaveLength(0);
  stranger.send({ type: 'reconnect_room', roomCode, reconnectToken: 'unknown-token' });
  expect(stranger.all('reconnect_snapshot')).toHaveLength(0);
  expect(stranger.last('error').code).toBeTruthy();
  stranger.send({ type: 'reconnect_room', roomCode, reconnectToken: token, protocolVersion: LOCKSTEP_PROTOCOL_VERSION });
  expect(stranger.last('reconnect_snapshot').yourSeatIndex).toBe(1);
  expectDenied(guest, { type: 'turn_commands', turn: 2, commands: [] }, 'not_in_room');
  guest.disconnect();
  expect(host.all('player_disconnected')).toHaveLength(0);
});

it('buffers inputs for the following turn and accumulates ticks with a ten-turn RTT cooldown', () => {
  const { host, guest, start } = lobby();
  start();
  const orders = (turn: number) => ({ type: 'turn_commands' as const, turn, commands: [] });
  host.send({ type: 'ping', sentAt: 1, rttMs: 15 });
  guest.send({ type: 'ping', sentAt: 2, rttMs: 400 });
  for (const p of [guest, host]) p.send(orders(3));
  expect(host.all('turn_bundle').map(m => m.bundle.turn)).toEqual([0, 1]);
  for (const p of [guest, host]) p.send(orders(2));
  expect(host.last('turn_bundle').bundle.turn).toBe(3);
  let next = 4;
  const submit = () => { for (const p of [guest, host]) p.send(orders(next)); next++; };
  while (host.last('turn_bundle').bundle.ticks !== 5 && next < 20) submit();
  const high = host.all('turn_bundle').find(m => m.bundle.ticks === 5)!.bundle.turn;
  guest.send({ type: 'ping', sentAt: 3, rttMs: 15 });
  while (next <= high + 9) submit();
  expect(host.all('turn_bundle').slice(high).every(m => m.bundle.ticks === 5)).toBe(true);
  while (next < high + 24 && host.last('turn_bundle').bundle.ticks !== 2) submit();
  expect(host.last('turn_bundle').bundle.ticks).toBe(2);
  let tick = 0;
  for (const [turn, { bundle }] of host.all('turn_bundle').entries()) {
    expect(bundle).toMatchObject({ turn, startTick: tick });
    expect(bundle.ticks).toBeGreaterThanOrEqual(2);
    expect(bundle.ticks).toBeLessThanOrEqual(5);
    tick += bundle.ticks!;
  }
});

it.each(['expiry', 'host'] as const)('replays AI takeover and restored human control at the same ticks after %s', trigger => {
  vi.useFakeTimers();
  try {
    const { manager, host, guest, roomCode, start } = lobby({ adaptiveSync: false });
    const started = start();
    const online = engineFromRoom(started.room);
    for (const { bundle } of host.all('turn_bundle')) advance(online, bundle);
    const token = guest.last('match_started').reconnectToken!;
    const held: SimCommand = { type: 'toggle_auto_reseed', playerId: 0, enabled: true };
    host.send({ type: 'turn_commands', turn: 2, commands: [held] });
    guest.disconnect();
    expect(host.last('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: false, graceRemainingMs: 30_000 });
    expect(host.last('match_control')).toMatchObject({ paused: true, pauseReason: 'reconnect' });
    expect(host.last('room_state').room.seats[1]?.connected).toBe(false);
    vi.advanceTimersByTime(29_999);
    expect(host.all('turn_bundle')).toHaveLength(2);
    expect(host.all('player_disconnected')).toHaveLength(1);
    if (trigger === 'expiry') vi.advanceTimersByTime(1);
    else host.send({ type: 'force_ai_takeover', seatIndex: 1 });
    expect(host.last('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: true });
    expect(host.last('match_control').paused).toBe(false);
    expect(host.last('room_state').room.seats[1]?.aiReplaced).toBe(true);
    const { bundle } = host.last('turn_bundle');
    const pilot: SimCommand = { type: 'set_player_autopilot', playerId: 1, enabled: true, mode: 'full',
      difficulty: started.room.seats[1]!.aiDifficulty };
    expect(bundle.commands).toHaveLength(2);
    expect(bundle.commands).toEqual(expect.arrayContaining([held, pilot]));
    advance(online, bundle);
    expect(online.aiControllers.has(1)).toBe(true);
    const returned = peer(manager);
    returned.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
    const snap = returned.last('reconnect_snapshot');
    expect(snap).toMatchObject({ yourSeatIndex: 1, reconnectToken: token, currentTurn: 3, initialSeats: started.room.seats });
    expect(snap.bundles).toEqual(host.all('turn_bundle').map(m => m.bundle));
    const recovered = engineFromRoom({ ...snap.room, seats: snap.initialSeats });
    for (const logged of snap.bundles) advance(recovered, logged);
    expect(recovered.computeStateHash()).toBe(online.computeStateHash());
    expect(host.last('player_reconnected')).toMatchObject({ seatIndex: 1, name: '盟友' });
    for (const client of [host, returned]) client.send({ type: 'turn_commands', turn: 3, commands: [] });
    const live = host.last('turn_bundle').bundle, replayed = returned.last('turn_bundle').bundle;
    expect(live.commands).toEqual([{ ...pilot, enabled: false }]);
    expect(replayed).toEqual(live);
    advance(online, live);
    advance(recovered, replayed);
    expect(recovered.computeStateHash()).toBe(online.computeStateHash());
    expect(online.aiControllers.has(1)).toBe(false);
  } finally { vi.useRealTimers(); }
});

it('keeps a manual pause across reconnect and restarts the turn timeout only after host resume', () => {
  vi.useFakeTimers();
  try {
    const { host, guest, manager, roomCode, start } = lobby();
    start();
    const token = guest.last('room_state').reconnectToken!;
    for (const message of [
      { type: 'set_match_pause', paused: true }, { type: 'set_match_speed', speed: 2 },
      { type: 'force_ai_takeover', seatIndex: 0 },
    ] satisfies ClientNetMessage[]) expectDenied(guest, message);
    host.send({ type: 'set_match_speed', speed: 1.5 });
    expect(guest.last('match_control')).toMatchObject({ speed: 1.5, paused: false });
    host.send({ type: 'set_match_pause', paused: true });
    expect(guest.last('match_control')).toMatchObject({ speed: 1.5, paused: true, pauseReason: 'host' });
    guest.disconnect();
    const back = peer(manager);
    back.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
    expect(host.last('room_state').room.paused).toBe(true);
    vi.advanceTimersByTime(30_000);
    expect(host.all('player_disconnected')).toHaveLength(1);
    expect(host.all('turn_bundle')).toHaveLength(2);
    host.send({ type: 'set_match_pause', paused: false });
    expect(back.last('match_control')).toMatchObject({ speed: 1.5, paused: false });
    host.send({ type: 'turn_commands', turn: 2, commands: [] });
    vi.advanceTimersByTime(1_001);
    expect(back.last('error').code).toBe('turn_timeout');
    vi.advanceTimersByTime(30_000);
    expect(host.last('turn_bundle').bundle).toMatchObject({ turn: 2, commands: [{ type: 'set_player_autopilot', enabled: true }] });
  } finally { vi.useRealTimers(); }
});

it('resumes directly when a peer returns during grace without injecting a spurious handoff', () => {
  const { host, guest, manager, roomCode, start } = lobby();
  start();
  const token = guest.last('match_started').reconnectToken!;
  guest.disconnect();
  const returned = peer(manager);
  returned.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
  expect(host.last('match_control').paused).toBe(false);
  expect(returned.last('reconnect_snapshot').currentTurn).toBe(2);
  for (const p of [host, returned]) p.send({ type: 'turn_commands', turn: 2, commands: [] });
  expect(returned.last('turn_bundle').bundle.commands).toEqual([]);
});

it('orders both control changes in the next bundle on an immediate takeover and return', () => {
  const { host, guest, manager, roomCode, start } = lobby({ reconnectGraceSec: 0 });
  start();
  const token = guest.last('match_started').reconnectToken!;
  guest.disconnect();
  expect(host.last('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: true });
  const returned = peer(manager);
  returned.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
  for (const p of [host, returned]) p.send({ type: 'turn_commands', turn: 2, commands: [] });
  const pilot = { type: 'set_player_autopilot', playerId: 1, mode: 'full', difficulty: 'standard' };
  expect(host.last('turn_bundle').bundle.commands).toEqual([{ ...pilot, enabled: true }, { ...pilot, enabled: false }]);
});

it('serves the static client and WebSocket protocol on one port', async () => {
  const staticDir = await mkdtemp(path.join(tmpdir(), 'empire-mp-static-'));
  const server = createMpServer({ staticDir });
  try {
    await writeFile(path.join(staticDir, 'index.html'), '<title>Empire</title>');
    await writeFile(path.join(staticDir, 'module.mjs'), 'export default 42;');
    const port = await server.listen(0, '127.0.0.1');
    const base = `http://127.0.0.1:${port}`;
    const page = await fetch(base);
    expect(page.headers.get('content-type')).toMatch(/text\/html/);
    expect(await page.text()).toBe('<title>Empire</title>');
    const module = await fetch(base + '/module.mjs?v=2');
    expect(module.headers.get('content-type')).toMatch(/javascript/);
    expect(module.headers.get('cache-control')).toBeTruthy();
    expect(await module.text()).toBe('export default 42;');
    expect((await fetch(base + '/missing.png')).status).toBe(404);
    const client = new Client(port);
    try {
      expect((await client.next('welcome')).protocolVersion).toBe(LOCKSTEP_PROTOCOL_VERSION);
      client.send({ type: 'ping', sentAt: 42 });
      expect((await client.next('pong')).sentAt).toBe(42);
    } finally { client.socket.close(); }
  } finally {
    await server.close();
    await rm(staticDir, { recursive: true });
  }
});

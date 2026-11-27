import { on } from 'node:events';
import { expect, it, vi } from 'vitest';
import {
  LOCKSTEP_TURN_TICKS, ServerNetMessageSchema, type ClientNetMessage, type LockstepTurnBundle,
  type NetRoomState, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/dist/index.js';
import { generateStarterMap, SimEngine } from '../../../packages/sim/dist/index.js';
import { createMpServer } from '../src/server.js';

class Client {
  readonly socket: WebSocket;
  private readonly messages;

  constructor(port: number) {
    this.socket = new WebSocket(`ws://127.0.0.1:${port}`);
    // Subscribe before the handshake completes so even adjacent start/turn frames are retained.
    this.messages = on(this.socket, 'message', { close: ['close'] });
  }

  send(message: ClientNetMessage) {
    this.socket.send(JSON.stringify(message));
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

function advance(engine: SimEngine, bundle: LockstepTurnBundle, turnTicks: number) {
  expect(engine.tick).toBe(bundle.startTick);
  engine.step(bundle.commands);
  for (let offset = 1; offset < turnTicks; offset++) engine.step();
}

it('relays ordered turns between live sockets with identical per-turn engine hashes and survives a peer leaving', async () => {
  const server = createMpServer();
  const port = await server.listen(0, '127.0.0.1');
  const host = new Client(port);
  const guest = new Client(port);
  const both = <T extends ServerNetMessage['type']>(type: T) => Promise.all([host.next(type), guest.next(type)]);
  try {
    const [hostHello, guestHello] = await both('welcome');
    expect(hostHello.clientId).not.toBe(guestHello.clientId);
    host.send({ type: 'create_room', seatCount: 3, playerName: '房主', config: { seed: 134, mapSize: 64 } });
    const lobby = await host.next('room_state');
    expect(lobby.yourSeatIndex).toBe(0);
    expect(lobby.room.roomCode).toMatch(/^[A-Z0-9]{6}$/);
    expect(lobby.room.hostClientId).toBe(hostHello.clientId);
    guest.send({ type: 'join_room', roomCode: lobby.room.roomCode, playerName: '盟友' });
    const [joined, seated] = await both('room_state');
    expect(seated.yourSeatIndex).toBe(1);
    expect(joined.room).toEqual(seated.room);
    guest.send({ type: 'update_seat', seatIndex: 1, civId: 'steppe_khanate', ready: true, team: 1 });
    expect((await both('room_state'))[0].room.seats[1]).toMatchObject({ civId: 'steppe_khanate', ready: true });
    guest.send({ type: 'update_room_config', config: { seed: 999 } });
    await guest.next('error');
    host.send({ type: 'update_room_config', config: { seed: 3134 } });
    expect((await both('room_state'))[1].room.seats[1]?.ready).toBe(false);
    host.send({ type: 'update_seat', seatIndex: 0, civId: 'aegis_kingdom', ready: true, team: 0 });
    await both('room_state');
    host.send({ type: 'update_seat', seatIndex: 2, occupant: 'ai', civId: 'aegis_kingdom', aiDifficulty: 'casual' });
    expect((await both('room_state'))[1].room.seats[2]).toMatchObject({ occupant: 'ai', aiDifficulty: 'casual' });
    host.send({ type: 'update_seat', seatIndex: 2, occupant: 'open' });
    expect((await both('room_state'))[0].room.seats[2]?.occupant).toBe('open');
    guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
    await both('room_state');
    guest.send({ type: 'chat', text: '准备就绪' });
    const [chat, echo] = await both('chat');
    expect(chat).toEqual(echo);
    expect(chat).toMatchObject({ seatIndex: 1, senderName: '盟友', text: '准备就绪' });
    host.send({ type: 'start_match' });
    const [started, peerStarted] = await both('match_started');
    expect([started.yourSeatIndex, peerStarted.yourSeatIndex]).toEqual([0, 1]);
    expect(started.room).toEqual(peerStarted.room);
    expect(started.room).toMatchObject({ phase: 'playing', config: { seed: 3134, turnTicks: LOCKSTEP_TURN_TICKS } });
    expect(started.room.seats[2]?.occupant).toBe('ai');
    const engines = [engineFromRoom(started.room), engineFromRoom(peerStarted.room)] as const;

    for (let turn = 0; turn <= 10; turn++) {
      const hostCommands: SimCommand[] = [];
      const guestCommands: SimCommand[] = [];
      if (turn > 0) {
        hostCommands.push({ type: 'toggle_auto_reseed', playerId: 0, enabled: turn % 2 === 1 });
        guestCommands.push({ type: 'toggle_auto_reseed', playerId: 1, enabled: turn % 2 === 0 });
        if (turn === 1) {
          guest.send({ type: 'turn_commands', turn, commands: [...guestCommands, ...hostCommands] });
          expect((await guest.next('error')).code).toBe('invalid_player_id');
        }
        // The pong proves seat 1's submission reached the relay before seat 0 sent its orders.
        guest.send({ type: 'turn_commands', turn, commands: guestCommands });
        guest.send({ type: 'ping', sentAt: turn });
        expect((await guest.next('pong')).sentAt).toBe(turn);
        host.send({ type: 'turn_commands', turn, commands: hostCommands });
      }
      const [fromHost, fromGuest] = await both('turn_bundle');
      expect(fromHost.bundle).toEqual({ turn, startTick: turn * LOCKSTEP_TURN_TICKS, commands: [...hostCommands, ...guestCommands] });
      expect(fromGuest.bundle).toEqual(fromHost.bundle);
      advance(engines[0], fromHost.bundle, started.room.config.turnTicks);
      advance(engines[1], fromGuest.bundle, peerStarted.room.config.turnTicks);
      expect(engines[0].computeStateHash()).toBe(engines[1].computeStateHash());
      if (turn > 0) {
        for (const engine of engines) {
          expect(engine.players.get(0)?.autoReseedFarms).toBe(turn % 2 === 1);
          expect(engine.players.get(1)?.autoReseedFarms).toBe(turn % 2 === 0);
        }
      }
      // Earlier matching reports must never raise a spurious desync.
      if (turn < 10) {
        host.send({ type: 'hash_report', tick: engines[0].tick, stateHash: engines[0].computeStateHash() });
        guest.send({ type: 'hash_report', tick: engines[1].tick, stateHash: engines[1].computeStateHash() });
      }
    }

    const tick = engines[0].tick;
    expect(tick).toBe(33);
    const hash = engines[0].computeStateHash();
    host.send({ type: 'hash_report', tick, stateHash: hash });
    guest.send({ type: 'hash_report', tick, stateHash: hash + 1 });
    const [alarm, peerAlarm] = await both('desync_detected');
    expect(alarm).toEqual(peerAlarm);
    expect(alarm).toMatchObject({ tick, hashes: { 0: hash, 1: hash + 1 } });

    host.send({ type: 'turn_commands', turn: 11, commands: [] });
    guest.socket.close();
    const handoff = await host.next('player_disconnected');
    expect(handoff).toMatchObject({ seatIndex: 1, replacedByAI: true });
    expect((await host.next('room_state')).room.seats[1]).toMatchObject({ occupant: 'ai', connected: false });
    const remaining = engines[0];
    for (const turn of [11, 12]) {
      if (turn === 12) host.send({ type: 'turn_commands', turn, commands: [] });
      const { bundle } = await host.next('turn_bundle');
      expect(bundle.turn).toBe(turn);
      if (turn === 11) bundle.commands.push({ type: 'set_player_autopilot', playerId: handoff.seatIndex,
        enabled: true, mode: 'full', difficulty: started.room.seats[handoff.seatIndex]!.aiDifficulty });
      advance(remaining, bundle, started.room.config.turnTicks);
    }
    expect(remaining.tick).toBe(39);
    expect(remaining.aiControllers.has(handoff.seatIndex)).toBe(true);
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

    host.send({ type: 'start_match' });
    await both('match_started');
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

    for (const peer of [host, guest]) peer.send({ type: 'turn_commands', turn: 1, commands: [] });
    for (const message of await both('turn_bundle')) expect(message.bundle.turn).toBe(1);
  } finally {
    now.mockRestore();
    host.socket.close();
    guest.socket.close();
    await server.close();
  }
});

it('validates lobby input, rejects a third human in a default room and releases a silent seat at the turn deadline', async () => {
  const server = createMpServer(300);
  const port = await server.listen(0, '127.0.0.1');
  const host = new Client(port);
  const silent = new Client(port);
  const visitor = new Client(port);
  try {
    await Promise.all([host.next('welcome'), silent.next('welcome'), visitor.next('welcome')]);
    host.socket.send(JSON.stringify({ type: 'create_room', playerName: 'Host', seatCount: 9 }));
    expect((await host.next('error')).code).toBe('invalid_message');
    host.socket.send(JSON.stringify({ type: 'create_room', playerName: 'Host' }));
    const { room } = await host.next('room_state');
    expect(room.seats.map(seat => seat.occupant)).toEqual(['human', 'open']);
    silent.send({ type: 'join_room', playerName: 'Silent', roomCode: room.roomCode });
    await Promise.all([host.next('room_state'), silent.next('room_state')]);
    visitor.send({ type: 'join_room', playerName: 'Third', roomCode: room.roomCode });
    expect((await visitor.next('error')).code).toBe('room_full');

    host.send({ type: 'start_match' });
    host.send({ type: 'turn_commands', turn: 1, commands: [] });
    await host.next('match_started');
    expect((await host.next('turn_bundle')).bundle.turn).toBe(0);
    expect(await host.next('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: true });
    expect((await host.next('room_state')).room.seats[1]?.connected).toBe(false);
    expect((await host.next('turn_bundle')).bundle).toMatchObject({ turn: 1, startTick: 3 });
  } finally {
    host.socket.close();
    silent.socket.close();
    visitor.socket.close();
    await server.close();
  }
});

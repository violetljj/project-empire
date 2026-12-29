import { afterEach, expect, test, vi } from 'vitest';
import {
  LOCKSTEP_PROTOCOL_VERSION, ServerNetMessageSchema, type ClientNetMessage, type ServerNetMessage,
} from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';

const revision = 'desktop-v1-desktop-26.r7-fedcba0012345678';
let manager: RoomManager;
afterEach(() => { manager.close(); vi.useRealTimers(); });

function peer(build = revision) {
  const inbox: ServerNetMessage[] = [];
  const link = manager.connect(message => inbox.push(ServerNetMessageSchema.parse(message)));
  const all = <K extends ServerNetMessage['type']>(type: K) =>
    inbox.filter((message): message is Extract<ServerNetMessage, { type: K }> => message.type === type);
  return {
    ...link, all,
    last: <K extends ServerNetMessage['type']>(type: K) => all(type).at(-1)!,
    send(message: ClientNetMessage) {
      link.receive(JSON.stringify({ protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: build, ...message }));
    },
    sendOrder(turn: number, playerId?: number, id = 41) {
      this.send({ type: 'turn_commands', turn,
        commands: playerId == null ? [] : [{ type: 'stop', playerId, entityIds: [id] }] });
    },
  };
}

function setup(diplomacyLocked = true, build = revision) {
  manager = new RoomManager();
  const host = peer(build);
  host.send({ type: 'create_room', playerName: '甲', seatCount: 4, config: {
    templateId: 'blackwood_pass', seed: 1000, allowCoRule: true, allowAutopilot: true, diplomacyLocked,
  } });
  const { roomCode } = host.last('room_state').room;
  const join = (playerName: string, seatIndex: number) => {
    const member = peer(build);
    member.send({ type: 'join_room', playerName, roomCode, seatIndex });
    return member;
  };
  const guest = join('乙', 0);
  const ally = join('丙', 1);
  const opponent = join('丁', 2);
  const start = () => {
    for (const member of [guest, ally, opponent]) {
      member.send({ type: 'update_seat', seatIndex: member.last('room_state').yourSeatIndex, ready: true });
    }
    host.send({ type: 'start_match' });
    expect(host.last('match_started').room.phase).toBe('playing');
  };
  return { host, guest, ally, opponent, roomCode, start };
}

test('distinguishes simulator and content revisions before a member takes a seat', () => {
  const { roomCode, host } = setup();
  expect(host.last('welcome').serverVersion).toBe(LOCKSTEP_PROTOCOL_VERSION + '+field8');
  expect(manager.lobbyRooms()[0]?.version).toEqual({
    protocol: LOCKSTEP_PROTOCOL_VERSION, simulation: 'desktop-26.r7', content: 'fedcba0012345678',
  });
  for (const [build, reason] of [
    [revision.replace('26.', '25.'), 'simulation_mismatch'],
    [revision.replace('.r7', ''), 'simulation_mismatch'],
    [revision.replace('.r7', '.r1'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r2'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r3'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r4'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r5'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r6'), 'simulation_mismatch'],
    [revision.replace('.r7', '.r8'), 'simulation_mismatch'],
    [revision.replace('5678', '5768'), 'content_mismatch'],
    ['browser', 'version_mismatch'],
  ] as const) {
    const joiner = peer(build);
    joiner.send({ type: 'join_room', playerName: '戊', roomCode, seatIndex: 3 });
    expect(joiner.last('error').code).toBe(reason);
    expect(joiner.all('room_state')).toHaveLength(0);
  }
  expect(manager.lobbyRooms()[0]?.occupied).toBe(3);
});

test.each([true, false])('serves private signals without touching the order tape; locked: %s', locked => {
  const { host, guest, ally, opponent, start } = setup(locked);
  guest.send({ type: 'chat', text: '@field1 wood' });
  expect(guest.last('error').code).toBe('signal_unavailable');
  start();
  guest.send({ type: 'chat', text: '@field1 convoy 30 25' });
  expect(host.last('chat')).toEqual({ type: 'chat', seatIndex: 0, senderName: '乙',
    text: '@field1 convoy 30 25 ' + guest.last('welcome').clientId });
  host.send({ type: 'chat', text: '@field1 ack' });
  expect(guest.last('chat').senderName).toBe('甲');
  for (const text of ['@field1 flag 120 0', '@field1 ack fake', '@field1 convoy -1 6']) {
    guest.send({ type: 'chat', text });
    expect(guest.last('error').code).toBe('signal_invalid');
  }
  expect(ally.all('chat')).toHaveLength(locked ? 2 : 0);
  expect(opponent.all('chat')).toHaveLength(0);
  expect(host.all('turn_bundle')).toHaveLength(2);
});

test('co-ruler reclaim replaces only its uncommitted input, never a committed action or a teammate', () => {
  const { host, guest, ally, opponent, roomCode, start } = setup();
  start();
  const token = guest.last('match_started').reconnectToken!;
  for (const client of [guest, host, ally, opponent]) client.sendOrder(2, client === guest ? 0 : undefined);
  guest.sendOrder(3, 0, 42);
  host.sendOrder(3, 0, 43);
  guest.disconnect();
  const returned = peer();
  returned.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
  expect(returned.last('reconnect_snapshot').bundles[2]!.commands).toHaveLength(1);
  returned.sendOrder(3, 0, 44);
  for (const client of [ally, opponent]) client.sendOrder(3);
  expect(returned.all('error')).toHaveLength(0);
  expect(host.last('turn_bundle').bundle.commands).toMatchObject([{ entityIds: [43] }, { entityIds: [44] }]);
});

test.each(['.r2', '.r3', '.r4', '.r5', '.r6', '.r7', '.r8'])('only the primary may resign in %s; room ownership is not required', rule => {
  const { host, guest, ally, opponent, start } = setup(true, revision.replace('.r7', rule));
  start();
  guest.send({ type: 'turn_commands', turn: 2, commands: [{ type: 'resign', playerId: 0 }] });
  expect(guest.last('error').code).toBe('forbidden');
  host.send({ type: 'turn_commands', turn: 2, commands: [{ type: 'resign', playerId: 1 }] });
  expect(host.last('error').code).toBe('invalid_player_id');
  for (const who of [host, guest, opponent]) who.sendOrder(2);
  ally.send({ type: 'turn_commands', turn: 2, commands: [{ type: 'resign', playerId: 1 }] });
  expect(ally.all('error')).toHaveLength(0);
  const actual = [{ type: 'resign', playerId: 1, clientId: ally.last('welcome').clientId }];
  for (const who of [host, guest, ally, opponent]) expect(who.last('turn_bundle').bundle.commands).toEqual(actual);
});

test.each(['.r1', '.r05', '.r06', '.r07', '.r08', '.r9', ''])('unsupported %s cannot resign or block a legitimate replacement turn', rule => {
  const { host, guest, ally, opponent, start } = setup(true, revision.replace('.r7', rule));
  start();
  host.send({ type: 'turn_commands', turn: 2, commands: [{ type: 'resign', playerId: 0 }] });
  expect(host.last('error').code).toBe('forbidden');
  for (const who of [host, guest, ally, opponent]) who.sendOrder(2);
  expect(host.last('turn_bundle').bundle.commands).toEqual([]);
});

test('only the primary can end sharing of its own seat; pending orders and stale credentials cannot survive', () => {
  const { host, guest, ally, opponent, roomCode, start } = setup();
  start();
  const token = guest.last('match_started').reconnectToken!;
  for (const [from, seatIndex] of [[host, 1], [guest, 0], [opponent, 0]] as const) {
    from.send({ type: 'kick_seat', seatIndex });
    expect(from.last('error').code).toBe('forbidden');
  }
  guest.sendOrder(2, 0, 50);
  host.sendOrder(2, 0, 51);
  host.send({ type: 'kick_seat', seatIndex: 0 });
  expect(guest.last('kicked').reason).toBe('本席已收回共管。');
  guest.sendOrder(3, 0, 52);
  expect(guest.last('error').code).toBe('not_in_room');
  guest.send({ type: 'reconnect_room', roomCode, reconnectToken: token });
  expect(guest.last('error').code).toBe('invalid_token');
  for (const peer of [ally, opponent]) peer.sendOrder(2);
  expect(host.last('turn_bundle').bundle.commands).toMatchObject([{ entityIds: [51] }]);
  expect(host.last('room_state').room.seats[0]!.coRulers).toHaveLength(1);
});

test('an explicit guest exit retires even a previously accepted in-flight order', () => {
  const { host, guest, ally, opponent, start } = setup();
  start();
  guest.sendOrder(2, 0, 50);
  guest.send({ type: 'leave_room' });
  for (const peer of [host, ally, opponent]) peer.sendOrder(2);
  expect(host.last('turn_bundle').bundle.commands).toHaveLength(0);
});

test.each([true, false])('only a voluntary owner exit generates a terminal notice: %s', explicit => {
  const { guest, start } = setup();
  start();
  manager.close(explicit);
  expect(guest.all('error').map(message => message.code)).toEqual(explicit ? ['owner_left'] : []);
});

function restore(roomCode: string, reconnectToken: string) {
  const back = peer();
  back.receive(JSON.stringify({ type: 'reconnect_room', protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
    simulationBuild: revision, roomCode, reconnectToken, waitForOpening: true }));
  return { ...back, ready: () => back.receive('{"type":"match_opening_ready"}') };
}

test('Grass Sea six-seat diplomacy reaches every independent player and survives a sixth-seat reconnect', () => {
  manager = new RoomManager();
  const host = peer();
  host.send({ type: 'create_room', playerName: '甲', seatCount: 6, config: { templateId: 'grass_sea', seed: 1000 } });
  const { roomCode } = host.last('room_state').room;
  const guests = Array.from({ length: 5 }, (_, i) => {
    const guest = peer();
    guest.send({ type: 'join_room', playerName: '客' + i, roomCode, seatIndex: i + 1 });
    return guest;
  });
  expect(manager.lobbyRooms()).toMatchObject([{ seats: 6, occupied: 6, allowCoRule: false }]);
  const extra = peer();
  extra.send({ type: 'join_room', playerName: '额外', roomCode });
  expect(extra.last('error').code).toBe('room_full');
  guests.forEach((guest, i) => guest.send({ type: 'update_seat', seatIndex: i + 1, ready: true }));
  host.send({ type: 'start_match' });
  const players = [host, ...guests];
  const { room } = host.last('match_started');
  expect(room.config).toMatchObject({ diplomacyLocked: false, mapSize: 160 });
  expect(room.seats.map(seat => seat.team)).toEqual([0, 1, 2, 3, 4, 5]);
  players.forEach((player, i) => {
    expect(player.last('match_started')).toMatchObject({ room, yourSeatIndex: i });
    player.send({ type: 'turn_commands', turn: 2, commands: [{
      type: 'set_diplomacy', playerId: i, targetPlayerId: 5 - i, stance: 'ally',
    }] });
  });
  const { bundle } = host.last('turn_bundle');
  expect(bundle.commands).toEqual(players.map((player, i) => ({
    type: 'set_diplomacy', playerId: i, targetPlayerId: 5 - i, stance: 'ally', clientId: player.last('welcome').clientId,
  })));
  for (const player of players) expect(player.last('turn_bundle').bundle).toEqual(bundle);
  const sixth = players.pop()!;
  sixth.disconnect();
  const returned = restore(roomCode, sixth.last('match_started').reconnectToken!);
  expect(returned.last('reconnect_snapshot')).toMatchObject({ yourSeatIndex: 5, initialSeats: room.seats });
  expect(returned.last('reconnect_snapshot').bundles[2]).toEqual(bundle);
  returned.ready();
  for (const player of players) player.sendOrder(3);
  returned.send({ type: 'turn_commands', turn: 3, commands: [{ type: 'set_diplomacy', playerId: 5, targetPlayerId: 0, stance: 'enemy' }] });
  expect(host.last('turn_bundle').bundle.commands).toEqual([{
    type: 'set_diplomacy', playerId: 5, targetPlayerId: 0, stance: 'enemy', clientId: sixth.last('welcome').clientId,
  }]);
});

test('Grass Sea resizing restores the authored teams, not stale edits; vacant seats receive independent AI', () => {
  manager = new RoomManager();
  const host = peer();
  const room = () => host.last('room_state').room;
  const teams = () => room().seats.map(seat => seat.team);
  host.send({ type: 'create_room', playerName: '甲', seatCount: 4, config: { templateId: 'grass_sea' } });
  host.send({ type: 'resize_room', seatCount: 6 });
  expect(teams()).toEqual([0, 1, 2, 3, 4, 5]);
  expect(room().config.diplomacyLocked).toBe(false);
  host.send({ type: 'update_seat', seatIndex: 5, team: 0 });
  host.send({ type: 'update_room_config', config: { diplomacyLocked: true, seed: 1001 } });
  expect(teams()).toEqual([0, 1, 2, 3, 4, 0]);
  expect(room().config.diplomacyLocked).toBe(true);
  host.send({ type: 'resize_room', seatCount: 4 });
  expect(teams()).toEqual([0, 0, 1, 1]);
  expect(room().config.mapSize).toBe(128);
  host.send({ type: 'update_room_config', config: { diplomacyLocked: false } });
  host.send({ type: 'resize_room', seatCount: 6 });
  host.send({ type: 'start_match' });
  const seats = host.last('match_started').room.seats;
  expect(seats.map(seat => seat.occupant)).toEqual(['human', 'ai', 'ai', 'ai', 'ai', 'ai']);
  expect(seats.map(seat => seat.team)).toEqual([0, 1, 2, 3, 4, 5]);
});

test('a desktop seat holds the pause through replay and a second cut, without consuming a turn timeout', () => {
  vi.useFakeTimers();
  const { host, ally, guest, opponent, start, roomCode } = setup();
  start();
  const token = ally.last('match_started').reconnectToken!;
  ally.disconnect();
  const a = restore(roomCode, token);
  expect(a.last('reconnect_snapshot').room).toMatchObject({ paused: true, pauseReason: 'reconnect' });
  expect(host.last('match_control').pauseRemainingMs).toBeUndefined();
  vi.advanceTimersByTime(18_000);
  a.disconnect();
  expect(host.last('match_control')).toMatchObject({ paused: true, pauseRemainingMs: 30_000 });
  const b = restore(roomCode, token);
  a.ready();
  expect(host.last('match_control').paused).toBe(true);
  expect(host.last('match_control').pauseRemainingMs).toBeUndefined();
  vi.advanceTimersByTime(119_999);
  b.ready();
  b.ready();
  for (const member of [host, guest, opponent, b]) {
    expect(member.all('error')).toHaveLength(0);
    expect(member.last('match_control').paused).toBe(false);
    member.sendOrder(2);
  }
  expect(host.last('turn_bundle').bundle.turn).toBe(2);
});

test('an opening that never completes times out into normal grace and then AI, not a permanent pause', () => {
  vi.useFakeTimers();
  const { host, ally, roomCode, start } = setup();
  start();
  const token = ally.last('match_started').reconnectToken!;
  ally.disconnect();
  const back = restore(roomCode, token);
  vi.advanceTimersByTime(120_000);
  expect(back.last('error').code).toBe('turn_timeout');
  expect(host.last('match_control')).toMatchObject({ paused: true, pauseRemainingMs: 30_000 });
  vi.advanceTimersByTime(30_000);
  expect(host.last('player_disconnected')).toMatchObject({ seatIndex: 1, replacedByAI: true });
  expect(host.last('match_control').paused).toBe(false);
});

test('a connected co-ruler keeps playing; if the other ruler leaves, wait for the restoring member', () => {
  const { host, guest, roomCode, start, ally, opponent } = setup();
  start();
  const token = guest.last('match_started').reconnectToken!;
  guest.disconnect();
  const back = restore(roomCode, token);
  expect(host.last('match_control').paused).toBe(false);
  for (const member of [host, ally, opponent]) member.sendOrder(2);
  expect(back.last('turn_bundle').bundle.turn).toBe(2);
  host.disconnect();
  expect(ally.last('match_control')).toMatchObject({ paused: true, pauseReason: 'reconnect' });
  back.sendOrder(3, 1);
  expect(back.last('error').code).toBe('invalid_player_id');
  expect(ally.last('match_control').paused).toBe(true);
  back.sendOrder(3, 0);
  expect(ally.last('match_control').paused).toBe(false);
});

test('a host pause and another missing seat both outlive an opening acknowledgement', () => {
  const { host, ally, opponent, start, roomCode } = setup();
  start();
  host.send({ type: 'set_match_pause', paused: true });
  ally.disconnect();
  opponent.disconnect();
  const a = restore(roomCode, ally.last('match_started').reconnectToken!);
  a.ready();
  expect(host.last('match_control')).toMatchObject({ paused: true, pauseReason: 'host' });
  host.send({ type: 'set_match_pause', paused: false });
  expect(host.last('match_control')).toMatchObject({ paused: true, pauseReason: 'reconnect' });
  const b = restore(roomCode, opponent.last('match_started').reconnectToken!);
  expect(host.last('match_control').paused).toBe(true);
  b.ready();
  expect(host.last('match_control').paused).toBe(false);
});

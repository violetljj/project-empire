import { afterEach, expect, test, vi } from 'vitest';
import {
  LOCKSTEP_PROTOCOL_VERSION, ServerNetMessageSchema,
  type ClientNetMessage, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';

const DESKTOP_BUILD = 'desktop-v1-test';
const managers: RoomManager[] = [];
afterEach(() => {
  for (const manager of managers.splice(0)) manager.close();
  vi.useRealTimers();
});

function peer(manager: RoomManager) {
  const messages: ServerNetMessage[] = [];
  const socket = manager.connect(message => messages.push(ServerNetMessageSchema.parse(message)));
  const all = <T extends ServerNetMessage['type']>(type: T) =>
    messages.filter((message): message is Extract<ServerNetMessage, { type: T }> => message.type === type);
  return {
    ...socket, all,
    last: <T extends ServerNetMessage['type']>(type: T) => all(type).at(-1)!,
    send: (message: ClientNetMessage) => socket.receive(JSON.stringify({
      ...message, protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: DESKTOP_BUILD,
    })),
    submit(turn: number, ...commands: SimCommand[]) { this.send({ type: 'turn_commands', turn, commands }); },
  };
}

function lobby(allowCoRule?: boolean, seats = 2, allowAutopilot = false) {
  const manager = new RoomManager();
  managers.push(manager);
  const host = peer(manager);
  host.send({ type: 'create_room', playerName: '房主', seatCount: seats,
    config: { templateId: 'blackwood_pass', seed: 1000, allowCoRule, allowAutopilot, reconnectGraceSec: 1 } });
  const { room } = host.last('room_state');
  const join = (name: string, seatIndex?: number) => {
    const client = peer(manager);
    client.send({ type: 'join_room', roomCode: room.roomCode, playerName: name, seatIndex });
    return client;
  };
  const reclaim = (token: string) => {
    const client = peer(manager);
    client.receive(JSON.stringify({ type: 'reconnect_room', roomCode: room.roomCode, reconnectToken: token,
      protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: DESKTOP_BUILD, waitForOpening: true }));
    return client;
  };
  return { manager, host, join, reclaim };
}

test('desktop rooms use the same Longwater seats as the host on creation and resize', () => {
  const manager = new RoomManager();
  managers.push(manager);
  const templateId = 'longwater_demesne';
  const create = (seatCount: number) => {
    const host = peer(manager);
    host.send({ type: 'create_room', playerName: '房主', seatCount, config: { templateId } });
    return host;
  };
  const host = create(2);
  expect(host.last('room_state').room.config.templateId).toBe(templateId);
  host.send({ type: 'resize_room', seatCount: 4 });
  expect(host.last('error').code).toBe('invalid_map');
  expect(create(4).last('error').code).toBe('invalid_map');
  host.send({ type: 'update_room_config', config: { templateId: 'blackwood_pass' } });
  host.send({ type: 'resize_room', seatCount: 4 });
  expect(host.last('room_state').room.seats.map(seat => seat.team)).toEqual([0, 0, 1, 1]);
  expect(host.last('room_state').room.config.mapSize).toBe(112);
  host.send({ type: 'resize_room', seatCount: 2 });
  expect(host.last('room_state').room.seats.map(seat => seat.team)).toEqual([0, 1]);
  expect(host.last('room_state').room.config.mapSize).toBe(88);
});

const move = (x: number): SimCommand => ({ type: 'move', playerId: 0, entityIds: [41], target: { x, y: 28000 } });

test('publishes only desktop lobby summaries and starts two allies opposite two computers', () => {
  const { manager, host, join } = lobby(false, 4);
  const browser = peer(manager);
  browser.receive(JSON.stringify({ type: 'create_room', playerName: '旧版房主', seatCount: 4,
    protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: 'browser' }));
  expect(browser.last('room_state').room.seats.map(seat => seat.team)).toEqual([0, 1, 2, 3]);
  const guest = join('盟友');
  expect(guest.last('room_state').yourSeatIndex).toBe(1);
  expect(manager.lobbyRooms()).toEqual([{ code: host.last('room_state').room.roomCode, hostName: '房主',
    seats: 4, occupied: 2, templateId: 'blackwood_pass', allowCoRule: false }]);
  guest.send({ type: 'update_seat', seatIndex: 1, civId: 'xuanyao_dynasty', ready: true });
  host.send({ type: 'update_seat', seatIndex: 2, occupant: 'ai', civId: 'steppe_khanate', aiDifficulty: 'hard' });
  expect(manager.lobbyRooms()[0]?.occupied).toBe(3);
  host.send({ type: 'start_match' });
  expect(host.last('error').code).toBe('not_ready');
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
  host.send({ type: 'start_match' });
  const { room, initialSeats } = host.last('match_started');
  expect(manager.lobbyRooms()).toEqual([]);
  expect(initialSeats).toEqual(room.seats);
  expect(initialSeats).toEqual(guest.last('match_started').initialSeats);
  expect(initialSeats).toMatchObject([
    { occupant: 'human', team: 0 }, { occupant: 'human', team: 0, civId: 'xuanyao_dynasty' },
    { occupant: 'ai', team: 1, civId: 'steppe_khanate', aiDifficulty: 'hard' }, { occupant: 'ai', team: 1 },
  ]);
});

test('desktop edits respect permissions and manual teams survive unrelated rule changes', () => {
  const { host, join } = lobby(false, 4);
  const guest = join('盟友', 1);
  guest.send({ type: 'update_seat', seatIndex: 1, team: 1 });
  expect(guest.last('error').code).toBe('forbidden');
  host.send({ type: 'update_seat', seatIndex: 1, civId: 'aegis_kingdom' });
  expect(host.last('error').code).toBe('forbidden');
  host.send({ type: 'update_seat', seatIndex: 2, team: 4, occupant: 'ai' });
  expect(host.last('error').code).toBe('invalid_team');
  host.send({ type: 'update_room_config', config: { lockTeams: false } });
  expect(host.last('room_state').room.seats[2]?.occupant).toBe('open');
  guest.send({ type: 'update_seat', seatIndex: 1, team: 1, ready: true });
  host.send({ type: 'update_room_config', config: { allowAutopilot: true, startingAge: 'feudal', treatyMinutes: 5 } });
  const { room } = guest.last('room_state');
  expect(room.config).toMatchObject({ allowAutopilot: true, startingAge: 'feudal', treatyMinutes: 5, lockTeams: false });
  expect(room.seats[1]).toMatchObject({ ready: false, team: 1 });
  host.send({ type: 'update_seat', seatIndex: 0, team: 1 });
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
  host.send({ type: 'start_match' });
  expect(host.last('error').code).toBe('invalid_team');
  expect(host.all('match_started')).toHaveLength(0);
});

test('automatic seat choice prefers an open seat then an explicitly shared host, never an AI', () => {
  const { host, join } = lobby();
  host.send({ type: 'update_seat', seatIndex: 1, occupant: 'ai' });
  expect(join('乙').last('error').code).toBe('room_full');
  host.send({ type: 'update_room_config', config: { allowCoRule: true } });
  expect(join('丙', 1).last('error').code).toBe('seat_occupied');
  expect(join('丁').last('room_state').yourSeatIndex).toBe(0);
  host.send({ type: 'update_room_config', config: { allowCoRule: false } });
  expect(host.last('error').code).toBe('seat_occupied');
});

test('independent desktop seats still attribute post-reconnect orders to the original opening author', () => {
  const { host, join, reclaim } = lobby();
  const guest = join('对手');
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
  host.send({ type: 'start_match' });
  const opening = guest.last('match_started');
  const author = opening.initialSeats![1]!.clientId;
  guest.disconnect();
  const returned = reclaim(opening.reconnectToken!);
  expect(returned.last('reconnect_snapshot').yourClientId).toBe(author);
  returned.receive('{"type":"match_opening_ready"}');
  returned.submit(2, { ...move(30_000), playerId: 1 });
  host.submit(2);
  expect(host.last('turn_bundle').bundle.commands[0]).toMatchObject({ clientId: author, playerId: 1 });
});

test('throttles live room latency and shows the slowest connected co-ruler', () => {
  vi.useFakeTimers();
  const { host, join } = lobby(true);
  const guest = join('副手', 0);
  guest.send({ type: 'update_seat', seatIndex: 0, ready: true });
  host.send({ type: 'start_match' });
  host.send({ type: 'ping', sentAt: 0, rttMs: 24 });
  const states = host.all('room_state').length;
  guest.send({ type: 'ping', sentAt: 0, rttMs: 127 });
  expect(host.all('room_state')).toHaveLength(states);
  vi.advanceTimersByTime(3_010);
  host.send({ type: 'ping', sentAt: 3010, rttMs: 18 });
  expect(host.all('room_state')).toHaveLength(states + 1);
  expect(host.last('room_state').room.seats[0]?.rttMs).toBe(127);
  guest.disconnect();
  expect(host.last('room_state').room.seats[0]?.rttMs).toBe(18);
});

test('shares a seat only by request and waits for each co-ruler to ready', () => {
  const legacy = lobby();
  expect(legacy.host.last('room_state').room.config.allowCoRule).toBe(false);
  expect(legacy.join('队员', 0).last('error').code).toBe('seat_occupied');

  const { host, join } = lobby(true);
  const guest = join('队员', 0);
  const hostId = host.last('welcome').clientId;
  const guestId = guest.last('welcome').clientId;
  expect(guest.last('room_state').room.seats[0]).toMatchObject({ clientId: hostId, coRulers: [hostId, guestId], ready: false });
  host.send({ type: 'start_match' });
  expect(host.last('error').code).toBe('not_ready');
  guest.send({ type: 'update_seat', seatIndex: 0, ready: true });
  host.send({ type: 'start_match' });
  expect(host.last('match_started').room.seats.map(seat => seat.occupant)).toEqual(['human', 'ai']);

  guest.submit(2, move(32000));
  guest.submit(2, move(34000));
  expect(guest.last('error').code).toBe('duplicate_turn');
  host.submit(2, move(28000));
  const { bundle } = host.last('turn_bundle');
  expect(bundle.commands).toEqual([
    { ...move(32000), clientId: guestId }, { ...move(28000), clientId: hostId },
  ]);
  expect(guest.last('turn_bundle').bundle).toEqual(bundle);
  host.send({ type: 'hash_report', tick: 9, stateHash: 1 });
  guest.send({ type: 'hash_report', tick: 9, stateHash: 2 });
  expect(host.last('desync_detected').hashes).toEqual({ [hostId]: 1, [guestId]: 2 });
});

test('a new opponent invalidates the deputy’s previous ready vote, not their seat', () => {
  const { host, join } = lobby(true);
  const deputy = join('副手', 0);
  const ready = { type: 'update_seat', seatIndex: 0, ready: true } as const;
  deputy.send(ready);
  expect(host.last('room_state').room.seats[0]?.ready).toBe(true);
  const updates = deputy.all('room_state').length;
  host.send({ type: 'update_room_config', config: { allowCoRule: true, seed: 1000 } });
  expect(deputy.all('room_state')).toHaveLength(updates + 1);
  expect(deputy.last('room_state').room.seats[0]?.ready).toBe(true);
  const opponent = join('对手', 1);
  opponent.send({ type: 'update_seat', seatIndex: 1, ready: true });
  const state = deputy.last('room_state');
  expect(state.yourSeatIndex).toBe(0);
  expect(state.room.seats.map(seat => seat.ready)).toEqual([false, true]);
  expect(state.room.seats[0]?.coRulers).toContain(deputy.last('welcome').clientId);
  host.send({ type: 'start_match' });
  expect(host.last('error').code).toBe('not_ready');
  expect(host.all('match_started')).toHaveLength(0);
  deputy.send(ready);
  host.send({ type: 'start_match' });
  expect(deputy.last('match_started').room.seats.map(seat => seat.occupant)).toEqual(['human', 'human']);
});

test('keeps the seat human when one member drops and catches up without stalling their co-ruler', () => {
  vi.useFakeTimers();
  const { host, join, reclaim } = lobby(true);
  const guest = join('队员', 0);
  const guestId = guest.last('welcome').clientId;
  const token = guest.last('room_state').reconnectToken!;
  guest.send({ type: 'update_seat', seatIndex: 0, ready: true });
  host.send({ type: 'start_match' });
  guest.submit(2, move(32000));
  guest.disconnect();
  vi.advanceTimersByTime(1_100);
  expect(host.all('player_disconnected')).toEqual([]);
  expect(host.last('room_state').room.seats[0]).toMatchObject({ occupant: 'human', connected: true });
  expect(host.last('room_state').room.seats[0]!.coRulerMembers?.[1]).toMatchObject({ clientId: guestId, online: false });
  host.submit(2, move(28000));
  expect(host.last('turn_bundle').bundle.commands[0]).toMatchObject({ clientId: guestId });

  const returned = reclaim(token);
  expect(returned.last('reconnect_snapshot')).toMatchObject({ yourClientId: guestId, currentTurn: 3 });
  host.submit(3);
  expect(returned.last('turn_bundle').bundle.turn).toBe(3);
  returned.receive('{"type":"match_opening_ready"}');
  host.submit(4);
  expect(host.last('turn_bundle').bundle.turn).toBe(3);
  returned.submit(4, move(32000));
  expect(host.last('turn_bundle').bundle.commands[0]).toMatchObject({ clientId: guestId });
});

test('waits for the last co-ruler before handing the seat to AI, then reclaims it', () => {
  vi.useFakeTimers();
  const { host, join, reclaim } = lobby(true, 4, true);
  const guest = join('共管者', 0);
  const opponent = join('另一席', 1);
  const token = guest.last('room_state').reconnectToken!;
  for (const [client, seatIndex] of [[guest, 0], [opponent, 1]] as const) {
    client.send({ type: 'update_seat', seatIndex, ready: true });
  }
  host.send({ type: 'start_match' });
  guest.submit(2, { type: 'set_delegation', playerId: 0, module: 'military', delegated: true });
  host.submit(2);
  opponent.submit(2);
  const military = { type: 'set_delegation', playerId: 0, module: 'military', delegated: true };
  expect(opponent.last('turn_bundle').bundle.commands).toEqual([{ ...military, clientId: guest.last('welcome').clientId }]);
  host.disconnect();
  expect(opponent.all('player_disconnected')).toEqual([]);
  guest.disconnect();
  expect(opponent.last('player_disconnected')).toMatchObject({ seatIndex: 0, replacedByAI: false });
  vi.advanceTimersByTime(1_001);
  expect(opponent.last('player_disconnected')).toMatchObject({ seatIndex: 0, replacedByAI: true });
  const system = (delegated: boolean) => [
    { ...military, module: 'economy', delegated }, military, { ...military, module: 'diplomacy', delegated },
  ];
  opponent.submit(3);
  expect(opponent.last('turn_bundle').bundle.commands).toEqual(system(true));
  const returned = reclaim(token);
  expect(returned.last('reconnect_snapshot').room.seats[0]).toMatchObject({ occupant: 'human', connected: true, aiReplaced: false });
  returned.receive('{"type":"match_opening_ready"}');
  returned.submit(4);
  opponent.submit(4);
  expect(opponent.last('turn_bundle').bundle.commands).toEqual(system(false));
});


test('audit_ii_p1_4_competitive_desktop_room_leaves_delegation_off', () => {
  const { host, join } = lobby();
  const guest = join('对手', 1);
  guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
  host.send({ type: 'start_match' });
  host.submit(2, { type: 'set_delegation', playerId: 0, module: 'military', delegated: true });
  expect(host.last('error').code).toBe('forbidden');
  host.submit(2, move(28000));
  guest.submit(2);
  expect(host.last('turn_bundle').bundle.commands).toMatchObject([move(28000)]);
});

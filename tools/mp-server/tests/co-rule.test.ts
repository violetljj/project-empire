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
  const join = (name: string, seatIndex: number) => {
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
  return { host, join, reclaim };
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
  expect(host.last('room_state').room.seats).toHaveLength(4);
});

const move = (x: number): SimCommand => ({ type: 'move', playerId: 0, entityIds: [41], target: { x, y: 28000 } });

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

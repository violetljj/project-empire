import { expect, it, onTestFinished } from 'vitest';
import {
  LOCKSTEP_PROTOCOL_VERSION, ServerNetMessageSchema, type ClientNetMessage, type ServerNetMessage,
} from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';

function match(adaptiveSync: boolean, rttMs: number) {
  const manager = new RoomManager();
  onTestFinished(() => manager.close());
  function peer() {
    const received: ServerNetMessage[] = [];
    const connection = manager.connect(message => received.push(ServerNetMessageSchema.parse(message)));
    function send(message: ClientNetMessage) {
      connection.receive(JSON.stringify({ ...message, protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
        simulationBuild: 'desktop-v1-clock' }));
    }
    function events<T extends ServerNetMessage['type']>(type: T) {
      return received.filter((m): m is Extract<ServerNetMessage, { type: T }> => m.type === type);
    }
    return { ...connection, send, events,
      turns: () => events('turn_bundle').map(({ bundle }) => bundle),
      last: <T extends ServerNetMessage['type']>(type: T) => events(type).at(-1)!,
      submit: (turn: number) => send({ type: 'turn_commands', turn, commands: [] }),
    };
  }
  const a = peer(), b = peer();
  a.send({ type: 'create_room', playerName: 'A', seatCount: 4,
    config: { templateId: 'blackwood_pass', seed: 1000, adaptiveSync } });
  const { roomCode } = a.last('room_state').room;
  b.send({ type: 'join_room', playerName: 'B', roomCode });
  a.send({ type: 'ping', sentAt: 0, rttMs: 1 });
  b.send({ type: 'ping', sentAt: 0, rttMs });
  b.send({ type: 'update_seat', seatIndex: 1, ready: true });
  a.send({ type: 'start_match' });
  return { a, b, peer, roomCode };
}

it.each([[1, 1], [150, 2], [300, 2], [1_600, 10], [2_700, 10]])(
  'paces desktop 2v2 at RTT %i ms while still requiring both players for every live turn', (rtt, ticks) => {
    const { a, b } = match(true, rtt);
    const initial = Math.min(ticks, 3);
    expect(a.turns().map(turn => turn.ticks)).toEqual([initial, initial]);
    expect(a.last('match_started').room.pipelineDepth).toBe(2);
    a.submit(4);
    expect(a.last('error').code).toBe('wrong_turn');
    for (const turn of [2, 3]) { a.submit(turn); b.submit(turn); }
    expect(a.last('room_state').room.pipelineDepth).toBe(4);
    expect(b.last('room_state').room.pipelineDepth).toBe(4);
    for (const turn of [4, 5, 6, 7]) a.submit(turn);
    a.submit(7);
    expect(a.last('error').code).toBe('duplicate_turn');
    a.submit(8);
    expect(a.last('error').code).toBe('wrong_turn');
    expect(a.turns()).toHaveLength(4);
    for (const turn of [7, 6, 5]) b.submit(turn);
    expect(b.turns()).toHaveLength(4);
    b.submit(4);
    expect(b.turns()).toEqual(a.turns());
    expect(a.turns()).toHaveLength(8);
    let startTick = 0;
    a.turns().forEach((bundle, turn) => {
      const span = turn < 2 ? initial : ticks;
      expect(bundle).toMatchObject({ turn, startTick, ticks: span });
      startTick += span;
    });
  },
);

it('keeps user-selected fixed mode at two live credits and exactly three ticks', () => {
  const { a, b } = match(false, 2_000);
  for (const turn of [2, 3, 4, 5]) { a.submit(turn); b.submit(turn); }
  a.submit(8);
  expect(a.last('error').code).toBe('wrong_turn');
  expect(a.turns().map(turn => turn.ticks)).toEqual([3, 3, 3, 3, 3, 3]);
});

it('reacts to a late slow-link sample immediately, then cools down before reducing ticks', () => {
  const { a, b } = match(true, 1);
  function commit(turn: number) {
    a.submit(turn);
    b.submit(turn);
    return a.last('turn_bundle').bundle.ticks;
  }
  expect(commit(2)).toBe(1);
  expect(commit(3)).toBe(1);
  b.send({ type: 'ping', sentAt: 1, rttMs: 2_700 });
  expect(commit(4)).toBe(10);
  b.send({ type: 'ping', sentAt: 2, rttMs: 150 });
  for (let turn = 5; turn < 14; turn++) expect(commit(turn)).toBe(10);
  expect(commit(14)).toBe(2);
  a.send({ type: 'set_match_speed', speed: 2 });
  expect(commit(15)).toBe(3);
  expect(b.turns()).toEqual(a.turns());
});

it('restores a widened window from committed history only, preserving a buffered human order', () => {
  const { a, b, peer, roomCode } = match(true, 150);
  for (const turn of [2, 3]) { a.submit(turn); b.submit(turn); }
  const reconnectToken = b.last('match_started').reconnectToken!;
  a.send({ type: 'turn_commands', turn: 4, commands: [{ type: 'stop', playerId: 0, entityIds: [41] }] });
  b.disconnect();
  const restored = peer();
  restored.send({ type: 'reconnect_room', roomCode, reconnectToken });
  const snapshot = restored.last('reconnect_snapshot');
  expect(snapshot.room.pipelineDepth).toBe(4);
  expect(snapshot.bundles).toEqual(a.turns());
  expect(snapshot.currentTurn).toBe(4);
  restored.submit(4);
  expect(restored.turns()).toEqual(a.turns().slice(4));
  expect(restored.turns()[0]).toMatchObject({ turn: 4, commands: [{ type: 'stop', playerId: 0 }] });
});

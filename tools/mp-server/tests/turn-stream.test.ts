import { expect, test } from 'vitest';
import {
  LOCKSTEP_PROTOCOL_VERSION, NetRoomStateSchema, ServerNetMessageSchema, type ServerNetMessage,
} from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';
import { decodeClient, plainReplay } from '../src/turn-codec.js';
import { expandSubmission, TurnTokens } from '../src/turn-tokens.js';
import extended from '../src/turn-tokens-v3.json' with { type: 'json' };
import { TurnStream } from '../src/turn-stream.js';
import { expandSelections, packSelections } from '../src/turn-selection.js';
import { TurnHistory } from '../src/turn-history.js';

const room = NetRoomStateSchema.parse({
  roomCode: 'ROOM44', hostClientId: 'host', phase: 'playing', config: { seed: 45 },
  seats: [
    { seatIndex: 0, occupant: 'human', clientId: 'host', name: '甲', civId: 'a', team: 0, rttMs: 20 },
    { seatIndex: 1, occupant: 'human', clientId: 'peer', name: '乙', civId: 'b', team: 1 },
  ],
});
const update = {
  type: 'room_state', room, yourSeatIndex: 1, yourClientId: 'peer', reconnectToken: 'test-token',
} satisfies ServerNetMessage;

test('stream offer is ignored by the legacy application schema and not a field revision', () => {
  const welcome = {
    type: 'welcome', clientId: 'p', protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
    serverVersion: LOCKSTEP_PROTOCOL_VERSION + '+field7',
  };
  expect(ServerNetMessageSchema.parse({ ...welcome, turnStream: 3 })).toEqual(welcome);
  expect(() => decodeClient('#', true)).toThrow();
});

test('V3 Rust counters round trip full u32s, sequence gaps and changed checkpoints', () => {
  const stream = new TurnStream();
  expect(() => stream.decode('1')).toThrow('previous checkpoint');
  expect(stream.decode('hf0000002a')).toEqual({ type: 'hash_report', tick: 15, stateHash: 42 });
  for (const [n, turn, report] of [
    [0, '!', '1'], [15, '0', '@'], [16, '!"', '1"'], [100, "%'", "5'"],
    [1024, '!!"', '1!"'], [0xffff_ffff, '0````0', '@````0'],
  ] as const) {
    expect(stream.decode(turn)).toEqual({ type: 'turn_commands', turn: n, commands: [] });
    expect(stream.decode(report)).toEqual({ type: 'hash_report', tick: n, stateHash: 42 });
  }
  stream.decode('h650000002b');
  expect(stream.decode("7'")).toEqual({ type: 'hash_report', tick: 102, stateHash: 43 });
  expect(stream.decode('p[9.5,null]')).toEqual({ type: 'ping', sentAt: 9.5 });
  expect(stream.encode({ type: 'pong', sentAt: 9.5 })).toBe('P9.5');
  for (const malformed of ['!!', '0````1', '1あ', '0a', '0\0', '0!!!!!!!']) {
    expect(() => stream.decode(malformed)).toThrow();
  }
  stream.encode({ ...update, type: 'match_started' });
  expect(() => stream.decode('1')).toThrow('previous checkpoint');
  expect(() => stream.decode('T' + '\x0e'.repeat(55_000))).toThrow('oversized');
});

test('an RTT update is only valid when every other field is identical to the last full roster', () => {
  const stream = new TurnStream();
  const seats = room.seats.map((s, i) => ({ ...s, rttMs: i ? 60 : undefined }));
  const sample = { ...update, room: { ...room, seats } };
  const opening = { ...update, type: 'match_started', initialSeats: room.seats } as const;
  expect(stream.encode(opening)).toEqual(JSON.stringify(opening));
  expect(stream.encode(sample)).toEqual('L["ROOM44",[null,60]]');
  for (const changed of [
    { ...update, room: { ...room, pipelineDepth: 4 } },
    { ...update, room: { ...room, paused: true, pauseRemainingMs: 500 } },
    { ...update, room: { ...room, seats: seats.map(s => ({ ...s, connected: false })) } },
    { ...update, yourSeatIndex: 0 }, { ...update, yourClientId: 'other' },
    { ...update, reconnectToken: 'other-token' },
  ]) {
    expect(stream.encode(changed)).toBe(JSON.stringify(changed));
    expect(stream.encode(update)).toBe(JSON.stringify(update));
  }
  const other = new TurnStream();
  expect(other.encode(sample)).toBe(JSON.stringify(sample));
});

test('idle and adaptive rows remain absolute on reconnect, mixed rows retain all command metadata', () => {
  const stream = new TurnStream();
  const bundles = [
    { turn: 0, startTick: 0, ticks: 3, commands: [] },
    { turn: 1, startTick: 3, ticks: 1, commands: [] },
    { turn: 2, startTick: 4, ticks: 1, systemCommandCount: 1, commands: [
      { type: 'toggle_auto_shelter' as const, playerId: 0, enabled: true },
      { type: 'toggle_auto_shelter' as const, playerId: 1, enabled: true, clientId: 'peer' },
    ] },
  ];
  const snapshot = { ...update, type: 'reconnect_snapshot', initialSeats: room.seats, currentTurn: 3, bundles } as const;
  const rows = stream.encode(snapshot).split('\n').slice(1);
  expect(rows.slice(0, 2)).toEqual(['C0', 'A1:3']);
  for (const [i, bundle] of bundles.entries()) {
    const live = { type: 'turn_bundle', bundle } as const;
    expect(stream.encode(live)).toBe(rows[i]);
    if (i === 2) expect(rows[i]).toBe('A2:4;1' + new TurnTokens(room.seats).pack(JSON.stringify(bundle.commands)));
  }
  expect(stream.encode({ type: 'turn_bundle', bundle: { turn: 1234, startTick: 3702, ticks: 3, commands: [] } })).toBe('Cya');
});

test('the sparse relay tape restores every turn after orders, idle runs and adaptive clock changes', () => {
  const tape = new TurnHistory();
  const rows = [];
  let startTick = 0;
  expect([...tape]).toEqual([]);
  for (let turn = 0; turn < 1100; turn++) {
    const ticks = (Math.floor(turn / 37) % 10) + 1;
    const systemCommandCount = turn % 301 === 0 ? 1 : 0;
    const commands = systemCommandCount || turn % 19 === 0
      ? [{ type: 'toggle_auto_shelter' as const, playerId: 1, enabled: true,
        ...(!systemCommandCount && { clientId: 'peer' }) }]
      : [];
    const row = { turn, startTick, ticks, commands, systemCommandCount };
    tape.push(row);
    rows.push(row);
    startTick += ticks;
    if (turn === 49) expect([...tape]).toEqual(rows);
  }
  const recovered = [...tape];
  expect(recovered).toEqual(rows);
  expect([...tape]).toEqual(rows);
  const snapshot = { ...update, type: 'reconnect_snapshot', initialSeats: room.seats,
    currentTurn: rows.length, bundles: rows } satisfies ServerNetMessage;
  const stream = new TurnStream();
  expect(stream.encode({ ...snapshot, bundles: recovered })).toBe(stream.encode(snapshot));
  expect(stream.encode({ ...snapshot, bundles: [] }, tape)).toBe(stream.encode(snapshot));
  // Legacy JSON clients still get a single complete object, including at
  // exact serialization page boundaries, without a full array of idle rows.
  for (const currentTurn of [0, 1, 255, 256, 257, 512, rows.length]) {
    const bundles = rows.slice(0, currentTurn);
    const legacy = { ...snapshot, currentTurn, bundles: [] };
    expect(plainReplay(legacy, currentTurn === rows.length ? tape : bundles))
      .toEqual(JSON.stringify({ ...legacy, bundles }));
  }
});

test('a history continuation can only mean idle at the same rate; repeated orders stay independent', () => {
  const live = new TurnStream();
  live.encode({ ...update, type:'match_started', initialSeats:room.seats });
  const commands = [{ type: 'toggle_auto_shelter' as const, playerId: 1, enabled: true, clientId: 'peer' }];
  const bundles = [
    { turn: 0, startTick: 0, ticks: 3, commands },
    { turn: 1, startTick: 3, ticks: 3, commands: [] },
    { turn: 2, startTick: 6, ticks: 3, commands },
    { turn: 3, startTick: 9, ticks: 3, commands },
    { turn: 4, startTick: 12, ticks: 1, commands: [] },
    { turn: 5, startTick: 13, ticks: 1, commands: [] },
    { turn: 6, startTick: 14, ticks: 1, commands: [] },
    { turn: 7, startTick: 20, ticks: 1, commands: [] },
  ];
  const lines = live.encode({ ...update, type: 'reconnect_snapshot', initialSeats: room.seats,
    currentTurn: bundles.length, bundles }).split('\n').slice(1);
  const encoded = bundles.map(bundle => live.encode({ type: 'turn_bundle', bundle }));
  expect(lines).toEqual([encoded[0] + '.', encoded[2], encoded[3], encoded[4] + '..', encoded[7]]);
});

test('shared public broadcasts cannot cross opening author tables or socket-private state', () => {
  const [a, b, other] = [new TurnStream(), new TurnStream(), new TurnStream()] as const;
  const start = { ...update, type: 'match_started', initialSeats: room.seats } as const;
  a.encode(start);
  b.encode({ ...start, yourSeatIndex: 0, yourClientId: 'host', reconnectToken: 'host-token' });
  other.encode({ ...start, initialSeats: [...room.seats].reverse() });
  const live = { type: 'turn_bundle', bundle: { turn: 2, startTick: 6, ticks: 3, commands: [
    { type: 'toggle_auto_shelter', playerId: 1, enabled: true, clientId: 'peer' },
  ] } } satisfies ServerNetMessage;
  const text = a.encode(live);
  expect(b.encode(live)).toBe(text);
  expect(other.encode(live)).not.toBe(text);
  expect(a.encode(update)).toBe('L["ROOM44",[20,null]]');
  expect(b.encode(update)).toBe(JSON.stringify(update));
  a.decode('hf0000002a');
  expect(() => b.decode('1')).toThrow('previous checkpoint');
  const next = { ...live, bundle: { ...live.bundle, commands: [] } };
  expect(b.encode(next)).toBe('C2');
  expect(a.encode(next)).toBe('C2');
});

test('a compressed envelope cannot bypass turn admission or seat authorization', () => {
  const manager = new RoomManager();
  const frames: string[] = [];
  const stream = new TurnStream();
  const player = manager.connect(message => frames.push(stream.encode(message)), text => stream.decode(text));
  const reject = (text: string, code: string) => {
    player.receive(text);
    expect(JSON.parse(frames.at(-1)!)).toMatchObject({ type: 'error', code });
  };
  try {
    player.receive(JSON.stringify({ type: 'create_room', playerName: '甲', seatCount: 2,
      protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: 'desktop-v1-check',
      config: { templateId: 'blackwood_pass', adaptiveSync: false } }));
    player.receive('{"type":"start_match"}');
    reject('p[30,60001]', 'invalid_message');
    reject('0````1', 'invalid_message');
    reject('!', 'wrong_turn');
    reject(new TurnTokens().pack('T[2,[{"type":"toggle_auto_shelter","playerId":1,"enabled":true}]]'),
      'invalid_player_id');
    const forged = 'T[2,[{"type":"attack_target","playerId":1,"entityIds":[41,42],"targetEntityId":77}]]';
    reject(packSelections(new TurnTokens().pack(forged, true)), 'invalid_player_id');
    player.receive('#');
    expect(frames.at(-1)).toBe('C2');
    reject('#', 'wrong_turn');
  } finally { manager.close(); }
});

test('a V3 literal is strictly reversible without touching unknown fields, V2 or validation limits', () => {
  const tokens = new TurnTokens();
  expect(extended.length).toBeLessThanOrEqual(94);
  for (const [i, text] of extended.entries()) {
    const code = '\0' + String.fromCharCode(33 + i);
    expect(tokens.pack(text, true)).toBe(code);
    expect(tokens.pack(text)).not.toContain('\0');
    expect(() => expandSubmission(code)).toThrow('invalid');
    expect(expandSubmission(code, true)).toBe(text);
  }
  const values = ['attack_target', { custom: '🌿\0"line"', formation: 'line' }];
  const row = JSON.stringify(values);
  const code = tokens.pack(row, true);
  expect(code).toContain('\0%');
  expect(code).toContain('\0$');
  expect(expandSubmission(code, true)).toBe(row);
  for (const bad of ['\0', '\0~', '\0河', '\0\0']) {
    expect(() => expandSubmission(bad, true)).toThrow('invalid');
  }
  expect(() => expandSubmission('\0$'.repeat(60_000), true)).toThrow('oversized');
});

test('selection deltas retain exact order, repetitions, u32 gaps, command metadata and V1 limits', () => {
  for (const [array, packed] of [
    ['[41,42]', 'S##'], ['[1010,1011,1014,1014,1,24]', 'E`"#\'!J`"O"'],
    ['[3228,2999,3777,2]', 'YJ\'J/UQ"^L('],
  ] as const) {
    const input = '文\x06' + array + '|\x06' + array + '🌿';
    const wire = packSelections(input);
    expect(wire).toBe('文\x06\t' + packed + '~|\x06\t' + packed + '~🌿');
    expect(expandSelections(wire)).toBe(input);
  }
  const entityIds = [0xffff_ffff, 1, 0xffff_ffff, 1, ...Array.from({ length: 1020 }, (_, i) => i + 1000)];
  const move = { type: 'move' as const, playerId: 1, entityIds, target: { x: 32000, y: 28000 }, queued: true };
  const stream = new TurnStream();
  const words = new TurnTokens();
  const uplink = words.pack('T' + JSON.stringify([2, [move]]));
  const packed = packSelections(uplink);
  expect(packed.length).toBeLessThan(uplink.length / 3);
  expect(stream.decode(packed)).toEqual({ type: 'turn_commands', turn: 2, commands: [move] });
  expect(() => decodeClient(packed, true)).toThrow('token');
  const down = { turn: 2, startTick: 6, ticks: 3, commands: [{ ...move, clientId: 'peer' }] };
  const snapshot = { ...update, type: 'reconnect_snapshot', initialSeats: room.seats, currentTurn: 1, bundles: [down] } satisfies ServerNetMessage;
  const row = stream.encode(snapshot).split('\n')[1]!;
  const reference = new TurnTokens(room.seats).pack(JSON.stringify(down.commands));
  expect(expandSelections(row)).toBe('C2' + reference);
  expect(stream.encode({ type: 'turn_bundle', bundle: down })).toBe(row);
  for (const bad of ['~', 'Q~', 'Q###', '!~', '河~', 'AAAAAAA!~', 'A!~', '#'.repeat(1025) + '~']) {
    expect(() => expandSelections('\x06\t' + bad)).toThrow();
  }
  expect(() => expandSelections(('\x06\t' + '#'.repeat(1024) + '~').repeat(512))).toThrow('oversized');
});

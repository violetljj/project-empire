import { expect, test } from 'vitest';
import { LOCKSTEP_PROTOCOL_VERSION, type ServerNetMessage } from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';
import { decodeClient, encodeServer } from '../src/turn-codec.js';
import { encodeFrame } from '../src/ws-frames.js';
import { TurnTokens, expandSubmission } from '../src/turn-tokens.js';

test.each([false, true])('shape, ranges, command schema and seat checks survive compression (V2=%s)', packed => {
  const manager = new RoomManager();
  const frames: string[] = [];
  const tokens = new TurnTokens();
  const client = manager.connect(message => frames.push(encodeServer(message)), text => decodeClient(text, packed));
  function send(text: string): ServerNetMessage {
    client.receive(packed && text.startsWith('T') ? tokens.pack(text) : text);
    return JSON.parse(frames.at(-1)!);
  }
  try {
    send(JSON.stringify({ type: 'create_room', playerName: '安', seatCount: 2, protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
      simulationBuild: 'desktop-v1-check', config: { templateId: 'blackwood_pass', autoShelterStart: true } }));
    client.receive('{"type":"start_match"}');
    expect(frames.at(-2)).toBe('T[0,0,3,1,[{"type":"toggle_auto_shelter","playerId":0,"enabled":true}]]');
    for (const text of ['T[2,[],0]', 'H[3]', 'H[3,4294967296]', 'T[-1,[]]', 'T[2,[{"type":"move","playerId":0}]]']) {
      expect(send(text)).toMatchObject({ type: 'error', code: 'invalid_message' });
    }
    expect(send('T[2,[{"type":"toggle_auto_shelter","playerId":1,"enabled":true}]]'))
      .toMatchObject({ type: 'error', code: 'invalid_player_id' });
    client.receive(packed ? tokens.pack('T[2,[]]') : 'T[2,[]]');
    expect(frames.at(-1)).toBe('T[2,6,3,0,[]]');
  } finally { manager.close(); }
});

test('direct UTF-8 framing matches the binary path across all header lengths', () => {
  for (const text of ['', '共管🌿', 'a'.repeat(125), 'b'.repeat(126), '河'.repeat(21_845), '汉'.repeat(21_846)]) {
    expect(encodeFrame(1, text).equals(encodeFrame(1, Buffer.from(text)))).toBe(true);
  }
});

test('V2 and Rust use the same lexical tokens, including literal escaped controls', () => {
  const tokens = new TurnTokens();
  const frame = 'T[2,[{"type":"move","playerId":1,"entityIds":[41,42],"target":{"x":32002,"y":28000}}]]';
  const packed = tokens.pack(frame);
  expect(packed).toBe('T[2,[\x03\x0b\x041\x06[41,42]\x0732002\x0828000}\x19');
  expect(decodeClient(packed, true)).toEqual(decodeClient(frame));
  const names = JSON.stringify(['\\', '\x01\n甲🌿', '{"type":"move"}', 'move', 3, 0, []]);
  expect(expandSubmission(tokens.pack(names))).toBe(names);
  expect(() => decodeClient(packed)).toThrow(); // no V2 negotiation
  expect(() => decodeClient('T[2,[\x01!]]', true)).toThrow('invalid turn token');
  expect(() => decodeClient('T' + '\x0e'.repeat(55_000), true)).toThrow('oversized');
  expect(decodeClient('h100000002', true)).toEqual({ type: 'hash_report', tick: 1, stateHash: 2 });
  expect(decodeClient('hffffffffffffffff', true)).toEqual({ type: 'hash_report', tick: 0xffff_ffff, stateHash: 0xffff_ffff });
  for (const malformed of ['h00000000', 'hfffffffgg', 'hfffffffffffffffff']) expect(decodeClient(malformed, true)).toBeNull();
});

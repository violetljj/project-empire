import { expect, test } from 'vitest';
import { LOCKSTEP_PROTOCOL_VERSION, type ServerNetMessage } from '../../../packages/contracts/dist/index.js';
import { RoomManager } from '../src/room-manager.js';
import { decodeClient, encodeServer } from '../src/turn-codec.js';
import { encodeFrame } from '../src/ws-frames.js';

test('compressed frames still check shape, scalar ranges, command schema and seat authority', () => {
  const manager = new RoomManager();
  const frames: string[] = [];
  const client = manager.connect(message => frames.push(encodeServer(message)), decodeClient);
  function send(text: string): ServerNetMessage {
    client.receive(text);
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
    client.receive('T[2,[]]');
    expect(frames.at(-1)).toBe('T[2,6,3,0,[]]');
  } finally { manager.close(); }
});

test('direct UTF-8 framing matches the binary path across all header lengths', () => {
  for (const text of ['', '共管🌿', 'a'.repeat(125), 'b'.repeat(126), '河'.repeat(21_845), '汉'.repeat(21_846)]) {
    expect(encodeFrame(1, text).equals(encodeFrame(1, Buffer.from(text)))).toBe(true);
  }
});

import { NetRoomConfigSchema, type ClientNetMessage, type NetRoomState, type ServerNetMessage } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { LockstepClient } from '../src/net/lockstep-client.js';

it('submits one batch on the next turn, retains later input and cancels timers on leave', async () => {
  const sent: ClientNetMessage[] = [];
  class Socket {
    static OPEN = 1;
    static CLOSING = 2;
    static current: Socket;
    readyState = Socket.OPEN;
    onopen?: () => void;
    onmessage?: (event: { data: string }) => void;
    constructor() { Socket.current = this; }
    send(text: string) { sent.push(JSON.parse(text)); }
    close() { this.readyState = 3; }
  }
  const room: NetRoomState = {
    roomCode: 'ABCDEF', hostClientId: 'host', phase: 'playing', config: NetRoomConfigSchema.parse({ seed: 2 }),
    seats: [0, 1].map(seatIndex => ({ seatIndex, occupant: 'human', name: String(seatIndex), civId: 'aegis_kingdom',
      team: seatIndex, aiDifficulty: 'standard', ready: true, connected: true })),
  };
  vi.stubGlobal('WebSocket', Socket);
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'performance'] });
  const client = new LockstepClient({ onMessage: vi.fn(), onLatency: vi.fn(), onDisconnect: vi.fn() });
  const deliver = (msg: ServerNetMessage) => Socket.current.onmessage!({ data: JSON.stringify(msg) });
  const bundle = (turn: number) => deliver({ type: 'turn_bundle', bundle: { turn, startTick: turn * 3, commands: [] } });
  try {
    const opening = client.connect('ws://localhost:8787');
    Socket.current.onopen!();
    await opening;
    deliver({ type: 'match_started', room, yourSeatIndex: 1 });
    bundle(0);
    const move = { type: 'move' as const, playerId: 1, entityIds: [11], target: { x: 11000, y: 18500 } };
    expect(client.queueCommand({ ...move, playerId: 0 })).toBe(false);
    expect(client.queueCommand(move)).toBe(true);
    vi.advanceTimersByTime(150);
    expect(sent.at(-1)).toEqual({ type: 'turn_commands', turn: 1, commands: [move] });
    expect(client.sendTurnCommands(1, [])).toBe(false);
    const stop = { type: 'stop' as const, playerId: 1, entityIds: [11] };
    expect(client.queueCommand(stop)).toBe(true);
    bundle(1);
    bundle(1);
    vi.advanceTimersByTime(150);
    expect(sent.at(-1)).toEqual({ type: 'turn_commands', turn: 2, commands: [stop] });
    bundle(2);
    vi.advanceTimersByTime(150);
    expect(sent.at(-1)).toEqual({ type: 'turn_commands', turn: 3, commands: [] });
    bundle(3);
    client.close();
    vi.advanceTimersByTime(5000);
    expect(client.queueCommand(move)).toBe(false);
    expect(sent.filter(msg => msg.type === 'turn_commands')).toHaveLength(3);
  } finally {
    client.close();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});

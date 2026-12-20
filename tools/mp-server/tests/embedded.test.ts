import { once } from 'node:events';
import { createSocket } from 'node:dgram';
import { describe, expect, test } from 'vitest';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { advertise } from '../src/lan-discovery.js';
import { guestLabel, localProxy, windowsProxy } from '../src/guest-tunnel.js';
import { quickLabel } from '../src/quick-tunnel.js';
import { createMpServer } from '../src/server.js';

describe('desktop-owned relay', () => {
  test('only the owner path creates a room; discovery returns the lobby, never tokens', async () => {
    const relay = createMpServer({ embedded: {
      ownerPath: '/owner/test', admit: req => req.url === '/owner/test' || req.url === '/guest',
    } });
    const port = await relay.listen(0, '127.0.0.1');
    const url = 'ws://127.0.0.1:' + port;
    const sockets: WebSocket[] = [];
    const signal = AbortSignal.timeout(3000);
    const read = async (socket: WebSocket) => JSON.parse((await once(socket, 'message', { signal }))[0].data);
    const create = async (path: string) => {
      const socket = new WebSocket(url + path);
      sockets.push(socket);
      expect((await read(socket)).type).toBe('welcome');
      socket.send(JSON.stringify({ type: 'create_room', playerName: '朋友', seatCount: 4,
        config: { templateId: 'blackwood_pass', seed: 1000 }, simulationBuild: 'desktop-v1-discovery',
        protocolVersion: LOCKSTEP_PROTOCOL_VERSION }));
      return read(socket);
    };
    const query = createSocket('udp4');
    const discovery = await advertise(port, relay.lobbyRooms, ip => ip === '127.0.0.1', true, 0);
    try {
      const rejected = new WebSocket(url + '/');
      sockets.push(rejected);
      await once(rejected, 'error', { signal });
      expect((await create('/guest')).type).toBe('error');
      expect(relay.lobbyRooms()).toEqual([]);
      const state = await create('/owner/test');
      expect(state.type).toBe('room_state');
      const nonce = '0123456789abcdef';
      const reply = once(query, 'message', { signal });
      query.send('Empire.LAN.1 ' + nonce, discovery!.address().port, '127.0.0.1');
      expect(JSON.parse((await reply)[0].toString())).toEqual({ nonce, port, room: {
        code: state.room.roomCode, hostName: '朋友', templateId: 'blackwood_pass',
        seats: 4, occupied: 1, allowCoRule: false,
      } });
      const host = sockets.at(-1)!;
      host.send('{"type":"start_match"}');
      expect((await read(host)).type).toBe('match_started');
      expect(relay.lobbyRooms()).toEqual([]);
    } finally {
      for (const socket of sockets) socket.close();
      discovery?.close();
      query.close();
      await relay.close();
    }
  });

  test('accept only supported public addresses and anonymous local HTTP proxy settings', () => {
    const event = (address: string) => JSON.stringify({ type: 'run.localhost.tunnel.registered', data: { address } });
    expect(guestLabel(event('friends.app.lhr.life'))).toBe('friends.app');
    expect(guestLabel(event('friends.app.lhr.life.example.org'))).toBeUndefined();
    expect(guestLabel(event('other.domain.lhr.life'))).toBeUndefined();
    expect(quickLabel('| https://one-two.trycloudflare.com    |')).toBe('one-two');
    expect(quickLabel('https://one.trycloudflare.com.test')).toBeUndefined();
    expect(localProxy('http://127.0.0.1:8888')?.port).toBe('8888');
    expect(windowsProxy('127.0.0.1:7890')?.port).toBe('7890');
    expect(windowsProxy('http=localhost:8080;https=localhost:8081')?.port).toBe('8080');
    expect(windowsProxy('user:password@localhost:8080')).toBeUndefined();
    expect(windowsProxy('socks=127.0.0.1:8080')).toBeUndefined();
    for (const unsupported of ['http://external.example', 'http://user:key@localhost/', 'file:///c:/', '']) {
      expect(localProxy(unsupported)).toBeUndefined();
    }
  });
});

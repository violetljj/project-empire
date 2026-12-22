// Run the embedded relay's real parent pipe, not a public tunnel. No raw
// endpoint, player credential, room code or child diagnostic enters stdout.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import test from 'node:test';
import { LOCKSTEP_PROTOCOL_VERSION as protocolVersion } from '../../packages/contracts/dist/index.js';

const cwd = fileURLToPath(new URL('../../', import.meta.url));
const simulationBuild = 'desktop-v1-desktop-26-1234567890abcdef';

function peer(url, sockets) {
  const ws = new WebSocket(url);
  sockets.push(ws);
  const inbox = [];
  ws.addEventListener('message', event => { inbox.push(JSON.parse(event.data)); });
  ws.addEventListener('error', () => {});
  return {
    async wait(type, match = () => true) {
      const deadline = performance.now() + 4_000;
      while (performance.now() < deadline) {
        const found = inbox.find(item => item.type === type && match(item));
        if (found) return found;
        await new Promise(resolve => setTimeout(resolve, 10));
      }
      throw Error('missing relay message: ' + type);
    },
    sent(code) { return inbox.some(item => item.type === 'error' && item.code === code); },
    send(message) { ws.send(JSON.stringify({ ...message, simulationBuild, protocolVersion })); },
    closed: once(ws, 'close'),
    close() { ws.close(); },
  };
}

for (const explicit of [true, false]) {
  test('embedded owner ' + (explicit ? 'sent a deliberate exit' : 'lost the parent pipe'), { timeout: 20_000 }, async () => {
    const relay = spawn(process.execPath, ['--import', 'tsx', 'tools/mp-server/src/embedded.ts', '--test-direct'], {
      cwd, windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'], timeout: 15_000,
      env: { ...process.env, EMPIRE_LAN_TEST_LOOPBACK: '1', EMPIRE_LAN_TEST_STUN: '' },
    });
    const done = once(relay, 'close');
    relay.stdin.on('error', () => {});
    const sockets = [];
    try {
      const [line] = await once(createInterface({ input: relay.stdout }), 'line');
      const { port, ownerPath, guestKey } = JSON.parse(line);
      const origin = 'ws://127.0.0.1:' + port;
      const host = peer(origin + ownerPath, sockets);
      const guest = peer(origin + '/' + guestKey, sockets);
      await Promise.all([host.wait('welcome'), guest.wait('welcome')]);
      host.send({ type: 'create_room', playerName: '甲', seatCount: 4,
        config: { templateId: 'blackwood_pass', seed: 1000 } });
      const { room: { roomCode } } = await host.wait('room_state');
      guest.send({ type: 'join_room', roomCode, playerName: '乙', seatIndex: 1 });
      await guest.wait('room_state');
      guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
      await host.wait('room_state', msg => msg.room.seats[1].ready);
      host.send({ type: 'start_match' });
      await guest.wait('match_started');
      host.close();
      await host.closed;
      assert.equal(guest.sent('owner_left'), false, 'a dropped socket is not a voluntary close');
      relay.stdin.end(explicit ? 'owner-left\n' : '');
      await guest.closed;
      assert.equal(guest.sent('owner_left'), explicit);
    } finally {
      relay.stdin.end();
      for (const socket of sockets) socket.close();
      const [code] = await done;
      assert.equal(code, 0);
    }
  });
}

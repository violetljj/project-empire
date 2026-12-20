// Both this check and the helper it spawns run with the portable Node binary,
// a clean PATH, an unrelated CWD and no access to a system-wide npm install.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';

const child = spawn(process.execPath, ['--no-global-search-paths', process.argv[2]], {
  env: { ...process.env, EMPIRE_LAN_TEST_LOOPBACK: '1' },
  stdio: ['pipe', 'pipe', 'inherit'], windowsHide: true,
});
const closed = once(child, 'close');
const deadline = setTimeout(() => child.kill(), 12000);
const signal = AbortSignal.timeout(9000);
const clients = [];

async function read(socket, type) {
  const reply = JSON.parse((await once(socket, 'message', { signal }))[0].data);
  assert.equal(reply.type, type);
  return reply;
}

async function enter(url, message) {
  const socket = new WebSocket(url);
  clients.push(socket);
  const welcome = await read(socket, 'welcome');
  socket.send(JSON.stringify({
    protocolVersion: welcome.protocolVersion, simulationBuild: 'desktop-v1-release-check', ...message,
  }));
  const reply = await read(socket, 'room_state');
  assert.equal(reply.yourSeatIndex, message.seatIndex);
  return { socket, room: reply.room };
}

try {
  const lines = createInterface({ input: child.stdout });
  const [line] = await once(lines, 'line', { signal });
  const { port, ownerPath } = JSON.parse(line);
  assert.ok(Number.isInteger(port) && port > 0 && port <= 65535 && ownerPath.startsWith('/owner/'));
  const url = 'ws://127.0.0.1:' + port;
  const host = await enter(url + ownerPath, {
    type: 'create_room', playerName: 'host', seatIndex: 0, seatCount: 4,
    config: { templateId: 'blackwood_pass', seed: 1000, mapSize: 112 },
  });
  const guest = await enter(url + '/', {
    type: 'join_room', playerName: 'guest', seatIndex: 1, roomCode: host.room.roomCode,
  });
  assert.equal(guest.room.roomCode, host.room.roomCode);
  guest.socket.send(JSON.stringify({ type: 'update_seat', seatIndex: 1, ready: true }));
  assert.equal((await read(guest.socket, 'room_state')).room.seats[1].ready, true);
  host.socket.send(JSON.stringify({ type: 'start_match' }));
  const { room } = await read(guest.socket, 'match_started');
  assert.deepEqual(room.seats.slice(0, 2).map(s => s.name), ['host', 'guest']);
  assert.deepEqual(room.seats.map(s => s.occupant), ['human', 'human', 'ai', 'ai']);
  assert.deepEqual(room.seats.map(s => s.team), [0, 0, 1, 1]);
} finally {
  for (const socket of clients) socket.close();
  child.stdin.end();
  const [code] = await closed;
  clearTimeout(deadline);
  assert.equal(code, 0, 'Portable relay failed to close cleanly on stdin EOF');
}
console.log('[release] Portable LAN relay: two local clients started a 2v2 vs AI, clean shutdown');

// Both this check and the helper it spawns run with the portable Node binary,
// a clean PATH, an unrelated CWD and no access to a system-wide npm install.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { on, once } from 'node:events';
import { createRequire } from 'node:module';
import { dirname, join, resolve, sep } from 'node:path';
import { createInterface } from 'node:readline';

// A misplaced or missing optional binding must not be masked by a module in
// an ancestor checkout. No gathering, signalling or external ICE servers.
const entry = resolve(process.argv[2]);
const fromRelay = createRequire(entry);
const wrapper = fromRelay.resolve('node-datachannel');
const fromWrapper = createRequire(wrapper);
const binding = fromWrapper.resolve('@node-datachannel/win32-x64-msvc');
for (const file of [wrapper, binding, fromWrapper.resolve('detect-libc')]) {
  assert.ok(file.startsWith(join(dirname(entry), 'node_modules') + sep), 'Module resolved outside portable relay');
}
const rtc = fromRelay('node-datachannel');
try {
  assert.ok(fromWrapper.cache[binding], 'The packaged Windows binary was not loaded');
  rtc.preload();
  const peer = new rtc.PeerConnection('release-smoke', { iceServers: [] });
  try { assert.equal(peer.state(), 'new'); }
  finally { peer.close(); }
  assert.equal(peer.state(), 'closed');
  console.log('[release] Portable P2P runtime: libdatachannel ' + rtc.getLibraryVersion() + ', peer opened and closed');
} finally {
  rtc.cleanup();
}

async function run(direct) {
  const children = [];
  const clients = [];
  const signal = AbortSignal.timeout(direct ? 22000 : 9000);

  async function launch(args, input) {
    const child = spawn(process.execPath, ['--no-global-search-paths', entry, ...args], {
      env: { ...process.env, EMPIRE_LAN_TEST_LOOPBACK: '1' },
      stdio: ['pipe', 'pipe', 'inherit'], windowsHide: true,
    });
    children.push({ child, closed: once(child, 'close') });
    const lines = createInterface({ input: child.stdout });
    const reply = once(lines, 'line', { signal });
    if (input) child.stdin.write(JSON.stringify(input) + '\n');
    const { port, ownerPath, guestKey, route, error } = JSON.parse((await reply)[0]);
    assert.equal(error, undefined, 'Portable relay rejected the requested transport');
    assert.ok(Number.isInteger(port) && port > 0 && port <= 65535 && ownerPath.startsWith('/owner/'));
    const url = 'ws://127.0.0.1:' + port;
    return { url, owner: url + ownerPath, guestKey, route };
  }

  async function enter(url, message) {
    const socket = new WebSocket(url);
    clients.push(socket);
    // Multiple bundles can arrive in one TCP read at match start. Keep them
    // queued rather than attaching a fresh listener for each expected packet.
    const messages = on(socket, 'message', { signal, close: ['close', 'error'] });
    const read = async (type, accept = () => true) => {
      for (;;) {
        const packet = await messages.next();
        assert.ok(!packet.done, 'Transport closed before ' + type);
        const reply = JSON.parse(packet.value[0].data);
        assert.notEqual(reply.type, 'error', 'Unexpected relay error: ' + reply.code);
        if (reply.type === type && accept(reply)) return reply;
      }
    };
    const welcome = await read('welcome');
    const send = data => socket.send(JSON.stringify(data));
    send({ protocolVersion: welcome.protocolVersion, simulationBuild: 'desktop-v1-release-check', ...message });
    const reply = await read('room_state');
    assert.equal(reply.yourSeatIndex, message.seatIndex);
    return { send, read, room: reply.room };
  }

  try {
    const relay = await launch(direct ? ['--test-direct', '--direct'] : []);
    const host = await enter(relay.owner, {
      type: 'create_room', playerName: 'host', seatIndex: 0, seatCount: 4,
      config: { templateId: 'blackwood_pass', seed: 1000, mapSize: 112 },
    });
    let guestUrl = relay.url + '/';
    if (direct) {
      const peer = await launch(['--test-direct', '--join-peer'], { url: guestUrl + relay.guestKey });
      assert.ok(peer.route?.local && peer.route.remote && peer.route.reflexive === false,
        'Expected local ICE without an external STUN server or relay fallback');
      guestUrl = peer.owner;
    }
    const guest = await enter(guestUrl, {
      type: 'join_room', playerName: 'guest', seatIndex: 1, roomCode: host.room.roomCode,
    });
    assert.equal(guest.room.roomCode, host.room.roomCode);
    guest.send({ type: 'update_seat', seatIndex: 1, ready: true });
    assert.equal((await guest.read('room_state')).room.seats[1].ready, true);
    host.send({ type: 'start_match' });
    const { room } = await guest.read('match_started');
    assert.deepEqual(room.seats.slice(0, 2).map(s => s.name), ['host', 'guest']);
    assert.deepEqual(room.seats.map(s => s.occupant), ['human', 'human', 'ai', 'ai']);
    assert.deepEqual(room.seats.map(s => s.team), [0, 0, 1, 1]);
    const turn = room.pipelineDepth;
    const move = { type: 'move', playerId: 1, entityIds: [41], target: { x: 23000, y: 28000 } };
    host.send({ type: 'turn_commands', turn, commands: [] });
    guest.send({ type: 'turn_commands', turn, commands: [move] });
    const [a, b] = await Promise.all([host, guest].map(client =>
      client.read('turn_bundle', msg => msg.bundle.turn === turn)));
    assert.deepEqual(a.bundle, b.bundle);
    const { clientId, ...order } = a.bundle.commands[0];
    assert.equal(clientId, room.seats[1].clientId);
    assert.deepEqual(order, move);
  } finally {
    for (const socket of clients.reverse()) socket.close();
    const exits = [];
    for (const { child, closed } of children.reverse()) {
      child.stdin.end();
      const deadline = setTimeout(() => child.kill(), 3500);
      try { exits.push((await closed)[0]); }
      finally { clearTimeout(deadline); }
    }
    assert.ok(exits.every(code => code === 0), 'Portable helper failed to exit cleanly');
  }
  console.log('[release] Portable ' + (direct ? 'RTC data channel' : 'LAN relay') +
    ': local 2v2 vs AI, same guest order at both ends, clean shutdown');
}

await run(false);
await run(true);

import assert from 'node:assert/strict';
import { on } from 'node:events';
import test from 'node:test';
import { tsImport } from 'tsx/esm/api';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../packages/contracts/dist/index.js';
import { compareWire } from './wire.mjs';

const { createMpServer } = await tsImport('../mp-server/src/server.ts', import.meta.url);

test('two live peers submit and validate mixed codecs; measured bytes include headers and masks', async () => {
  const relay = createMpServer();
  const address = 'ws://127.0.0.1:' + await relay.listen(0, '127.0.0.1') + '/';
  const sockets = [];
  let wire;
  try {
    let measuredPackets = 0;
    const nat = {
      stats: () => ({ hostToGuest: 10 + measuredPackets, guestToHost: measuredPackets,
        hostToGuestBytes: 650 + 69 * measuredPackets, guestToHostBytes: 201 * measuredPackets }),
      sizes: () => ({ hostToGuest: { 65: 10, ...(measuredPackets && { 69: measuredPackets }) },
        guestToHost: { larger: measuredPackets } }),
    };
    wire = await compareWire(address, address, 3, nat);
    async function peer(url, version) {
      const socket = new WebSocket(url);
      sockets.push(socket);
      const inbox = on(socket, 'message', { signal: AbortSignal.timeout(8000), close: ['close'] });
      async function next() {
        const { done, value } = await inbox.next();
        assert(!done);
        return value[0].data;
      }
      const offer = JSON.parse(await next());
      assert.equal(offer.turnStream, 3);
      socket.send('@turns:' + version);
      return { send(text) { socket.send(typeof text === 'string' ? text : JSON.stringify(text)); }, next };
    }
    const a = await peer(wire.owner, 2);
    const b = await peer(wire.guest, 3);
    const base = { protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: 'desktop-v1-wire' };
    a.send({ ...base, type: 'create_room', playerName: '甲', seatCount: 2,
      config: { templateId: 'blackwood_pass', adaptiveSync: false, turnTicks: 3 } });
    const { room } = JSON.parse(await a.next());
    const both = () => Promise.all([a.next(), b.next()]);
    b.send({ ...base, type: 'join_room', playerName: '乙', roomCode: room.roomCode });
    await both();
    b.send({ type: 'update_seat', seatIndex: 1, ready: true });
    await both();
    a.send({ type: 'start_match' });
    await both();
    for (const turn of [0, 1]) assert.equal((await both())[1], 'C' + turn);
    wire.capture(100);
    a.send('h30000002a');
    b.send('h30000002a');
    a.send('T[2\x1f');
    b.send('#');
    const [old, current] = await both();
    measuredPackets = 1;
    wire.capture(250);
    const measured = wire.summary();
    assert.equal(old, 'T[2,6\x1d');
    assert.equal(current, 'C2');
    assert.deepEqual([measured.v2.up, measured.v3.up], [26, 23]);
    assert.deepEqual([measured.v2.down, measured.v3.down], [8, 4]);
    assert.equal(measured.wallMs, 150);
    assert.deepEqual(measured.udp.sizes, { hostToGuest: { 69: 1 }, guestToHost: { larger: 1 } });
    assert.equal(measured.udp.total, 270);
    b.send('7'); // tick 6, still 42
    a.send('h60000002b'); // 43: detect mismatch on that same tick
    for (const text of await both()) {
      const issue = JSON.parse(text);
      assert.equal(issue.type, 'desync_detected');
      assert.equal(issue.tick, 6);
      assert.deepEqual(Object.values(issue.hashes).sort(), [42, 43]);
    }
    wire.capture(400);
    assert.equal(wire.summary().v3.repeated, 1);
  } finally {
    for (const socket of sockets) socket.close();
    await wire?.close();
    await relay.close();
  }
});

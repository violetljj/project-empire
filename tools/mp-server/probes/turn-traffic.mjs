// node --import tsx tools/mp-server/probes/turn-traffic.mjs [order-every-N-turns]
// Two live sockets in one desktop room receive exactly the same turns. Measure
// after warm-up on the wire (WebSocket headers + mask; no IP/TCP headers).
import assert from 'node:assert/strict';
import { on, once } from 'node:events';
import { connect, createServer } from 'node:net';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { createMpServer } from '../src/server.ts';
import { encodeFrame } from '../src/ws-frames.ts';

const turns = 1200;
const stride = Number(process.argv[2] ?? 5);
assert(Number.isSafeInteger(stride) && stride > 0, 'order interval must be a positive integer');
const relay = createMpServer();
const host = '127.0.0.1';
const port = await relay.listen(0, host);
const sockets = [];
const proxy = createServer(socket => {
  const upstream = connect({ host, port });
  sockets.push(socket);
  socket.setNoDelay(true);
  upstream.setNoDelay(true);
  socket.on('error', () => upstream.destroy());
  upstream.on('error', () => socket.destroy());
  socket.on('close', () => upstream.destroy());
  socket.pipe(upstream).pipe(socket);
});
const base = { protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: 'desktop-v1-traffic' };
const timeout = AbortSignal.timeout(25_000);

async function peer(compact) {
  const socket = new WebSocket('ws://' + host + ':' + proxy.address().port);
  const inbox = on(socket, 'message', { signal: timeout, close: ['close'] });
  async function next(type) {
    const { done, value } = await inbox.next();
    assert(!done, 'early disconnect waiting for ' + type);
    const text = value[0].data;
    if (compact && (type === 'turn_bundle' || type === 'reconnect_snapshot')) return text;
    const message = JSON.parse(text);
    assert.equal(message.type, type, text);
    return message;
  }
  await next('welcome');
  if (compact) socket.send('@turns:1');
  function send(value) { socket.send(typeof value === 'string' ? value : JSON.stringify(value)); }
  return { send, next };
}

const counters = () => sockets.map(s => ({ up: s.bytesRead, down: s.bytesWritten }));
function saving(plain, compact) { return { plain, compact, savedPercent: +(100 - 100 * compact / plain).toFixed(2) }; }
try {
  proxy.listen(0, host);
  await once(proxy, 'listening');
  const a = await peer(false);
  const b = await peer(true);
  a.send({ ...base, type: 'create_room', seatCount: 2, playerName: '甲',
    config: { seed: 1000, templateId: 'blackwood_pass', adaptiveSync: false, turnTicks: 3, autoShelterStart: true } });
  const { room: { roomCode } } = await a.next('room_state');
  b.send({ ...base, type: 'join_room', roomCode, playerName: '乙' });
  const both = type => Promise.all([a.next(type), b.next(type)]);
  await both('room_state');
  b.send({ type: 'update_seat', seatIndex: 1, ready: true });
  await both('room_state');
  a.send({ type: 'start_match' });
  const [, { reconnectToken }] = await both('match_started');
  const rows = [];
  const bundles = [];
  async function receive() {
    const [{ bundle }, text] = await both('turn_bundle');
    const row = JSON.stringify([bundle.turn, bundle.startTick, bundle.ticks, bundle.systemCommandCount, bundle.commands]);
    assert.equal(text, 'T' + row);
    rows.push(row);
    bundles.push(bundle);
  }
  await receive();
  await receive();
  const start = counters();
  for (let turn = 2; turn < turns + 2; ++turn) {
    const tick = (turn - 1) * 3;
    const stateHash = Math.imul(tick, 2654435761) >>> 0; // load fixture; not a simulation result
    const commands = playerId => turn % stride ? [] : [{ type: 'move', playerId, entityIds: [41, 42],
      target: { x: 32000 + turn, y: 28000 } }];
    a.send({ type: 'hash_report', tick, stateHash });
    b.send('H' + JSON.stringify([tick, stateHash]));
    a.send({ type: 'turn_commands', turn, commands: commands(0) });
    b.send('T' + JSON.stringify([turn, commands(1)]));
    await receive();
  }
  const [plain, compact] = counters().map(({ up, down }, i) => ({ up: up - start[i].up, down: down - start[i].down }));
  const c = await peer(true);
  c.send({ ...base, type: 'reconnect_room', roomCode, reconnectToken });
  const snapshot = await c.next('reconnect_snapshot');
  assert.equal(snapshot[0], 'R');
  const [header, ...history] = snapshot.slice(1).split('\n');
  assert.deepEqual(history, rows);
  const legacy = JSON.stringify({ ...JSON.parse(header), bundles });
  console.log(JSON.stringify({ turns, orderEvery: stride, up: saving(plain.up, compact.up),
    down: saving(plain.down, compact.down), live: saving(plain.up + plain.down, compact.up + compact.down),
    reconnectFrame: saving(encodeFrame(1, legacy).length, encodeFrame(1, snapshot).length) }));
} finally {
  proxy.close();
  for (const socket of sockets) socket.destroy();
  await relay.close();
}

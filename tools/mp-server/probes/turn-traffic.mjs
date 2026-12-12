// node --import tsx tools/mp-server/probes/turn-traffic.mjs [order-every-N-turns] [v1|plain]
// Two live sockets in one desktop room receive exactly the same turns. Measure
// after warm-up on the wire (WebSocket headers + mask; no IP/TCP headers).
import assert from 'node:assert/strict';
import { on, once } from 'node:events';
import { connect, createServer } from 'node:net';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { createMpServer } from '../src/server.ts';
import { encodeFrame } from '../src/ws-frames.ts';
import { TurnTokens } from '../src/turn-tokens.ts';
import tokens from '../src/turn-tokens-v2.json' with { type: 'json' };

const turns = 1200;
const stride = Number(process.argv[2] ?? 5);
const baseline = process.argv[3] ?? 'v1';
assert(['v1', 'plain'].includes(baseline), 'expected baseline v1 or plain');
const uplink = new TurnTokens();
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

async function peer(mode) {
  const socket = new WebSocket('ws://' + host + ':' + proxy.address().port);
  const inbox = on(socket, 'message', { signal: timeout, close: ['close'] });
  async function next(type) {
    const { done, value } = await inbox.next();
    assert(!done, 'early disconnect waiting for ' + type);
    const text = value[0].data;
    if (type === 'reconnect_snapshot' || (mode !== 'plain' && type === 'turn_bundle')) return text;
    const message = JSON.parse(text);
    assert.equal(message.type, type, text);
    return message;
  }
  await next('welcome');
  if (mode !== 'plain') socket.send(mode === 'v1' ? '@turns:1' : '@turns:2');
  function send(value) { socket.send(typeof value === 'string' ? value : JSON.stringify(value)); }
  return { send, next };
}

const counters = () => sockets.map(s => ({ up: s.bytesRead, down: s.bytesWritten }));
function saving(before, v2) { return { [baseline]: before, v2, savedPercent: +(100 - 100 * v2 / before).toFixed(2) }; }
try {
  proxy.listen(0, host);
  await once(proxy, 'listening');
  const a = await peer(baseline);
  const b = await peer('v2');
  a.send({ ...base, type: 'create_room', seatCount: 2, playerName: '甲',
    config: { seed: 1000, templateId: 'blackwood_pass', adaptiveSync: false, turnTicks: 3, autoShelterStart: true } });
  const { room: { roomCode } } = await a.next('room_state');
  b.send({ ...base, type: 'join_room', roomCode, playerName: '乙' });
  const both = type => Promise.all([a.next(type), b.next(type)]);
  await both('room_state');
  b.send({ type: 'update_seat', seatIndex: 1, ready: true });
  await both('room_state');
  a.send({ type: 'start_match' });
  const [, { reconnectToken, initialSeats }] = await both('match_started');
  const authors = initialSeats.flatMap(s => [...(s.clientId ? [s.clientId] : []), ...(s.coRulers ?? [])]);
  function unpack(text) {
    return text.replace(/\x01([!-~])|[\x00-\x1f]/g, (token, author) => author
      ? ',"clientId":' + JSON.stringify(authors[author.charCodeAt(0) - 33]) : tokens[token.charCodeAt(0)]);
  }
  const rows = [];
  const commands = (turn, playerId) => turn % stride ? [] : [{ type: 'move', playerId, entityIds: [41, 42],
    target: { x: 32000 + turn, y: 28000 } }];
  async function receive() {
    const [reference, text] = await both('turn_bundle');
    const { bundle } = reference;
    const row = baseline === 'plain'
      ? JSON.stringify([bundle.turn, bundle.startTick, bundle.ticks, bundle.systemCommandCount, bundle.commands])
      : reference.slice(1);
    assert.equal(unpack(text), 'T' + row);
    const [turn, startTick, ticks, system, received] = JSON.parse(row);
    assert.deepEqual([turn, startTick, ticks, system], [rows.length, 3 * rows.length, 3, rows.length === 0 ? 2 : 0]);
    if (turn >= 2) {
      const expected = [0, 1].flatMap(id => commands(turn, id).map(order => ({ ...order, clientId: authors[id] })));
      assert.deepEqual(received, expected);
    }
    rows.push(row);
  }
  await receive();
  await receive();
  const start = counters();
  for (let turn = 2; turn < turns + 2; ++turn) {
    const tick = (turn - 1) * 3;
    const stateHash = Math.imul(tick, 2654435761) >>> 0; // load fixture; not a simulation result
    a.send(baseline === 'plain' ? { type: 'hash_report', tick, stateHash } : 'H' + JSON.stringify([tick, stateHash]));
    b.send('h' + tick.toString(16) + stateHash.toString(16).padStart(8, '0'));
    a.send(baseline === 'plain' ? { type: 'turn_commands', turn, commands: commands(turn, 0) } : 'T' + JSON.stringify([turn, commands(turn, 0)]));
    b.send(uplink.pack('T' + JSON.stringify([turn, commands(turn, 1)])));
    await receive();
  }
  const [before, v2] = counters().map(({ up, down }, i) => ({ up: up - start[i].up, down: down - start[i].down }));
  const c = await peer('v2');
  c.send({ ...base, type: 'reconnect_room', roomCode, reconnectToken });
  const snapshot = await c.next('reconnect_snapshot');
  assert.equal(snapshot[0], 'R');
  const [header, ...history] = snapshot.slice(1).split('\n');
  assert.deepEqual(history.map(unpack), rows);
  assert.equal(JSON.parse(header).currentTurn, rows.length);
  // Reclaim the same seat again with the reference codec before any more turns.
  const d = await peer(baseline);
  d.send({ ...base, type: 'reconnect_room', roomCode, reconnectToken });
  const legacy = await d.next('reconnect_snapshot');
  const original = baseline === 'plain'
    ? JSON.parse(legacy).bundles.map(b => JSON.stringify([b.turn, b.startTick, b.ticks, b.systemCommandCount, b.commands]))
    : legacy.split('\n').slice(1);
  assert.deepEqual(original, rows);
  console.log(JSON.stringify({ turns, orderEvery: stride, up: saving(before.up, v2.up),
    down: saving(before.down, v2.down), live: saving(before.up + before.down, v2.up + v2.down),
    reconnectFrame: saving(encodeFrame(1, legacy).length, encodeFrame(1, snapshot).length) }));
} finally {
  proxy.close();
  for (const socket of sockets) socket.destroy();
  await relay.close();
}

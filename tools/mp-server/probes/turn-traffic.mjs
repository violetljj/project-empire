// node --import tsx tools/mp-server/probes/turn-traffic.mjs [order-every-N-turns] [v1|plain|v2] [group size] [fresh|checkpoint] [move|mixed]
// Two live sockets in one desktop room receive exactly the same turns. Measure
// after warm-up on the wire (WebSocket headers + mask; no IP/TCP headers).
import assert from 'node:assert/strict';
import { on, once } from 'node:events';
import { connect, createServer } from 'node:net';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { createMpServer } from '../src/server.ts';
import { encodeFrame } from '../src/ws-frames.ts';
import { TurnTokens } from '../src/turn-tokens.ts';
import { expandSelections, packSelections } from '../src/turn-selection.ts';
import tokens from '../src/turn-tokens-v2.json' with { type: 'json' };
import extended from '../src/turn-tokens-v3.json' with { type: 'json' };

const turns = 1200;
const stride = Number(process.argv[2] ?? 5);
const baseline = process.argv[3] ?? 'v1';
assert(['v1', 'plain', 'v2'].includes(baseline), 'expected baseline v1, v2 or plain');
const candidate = baseline === 'v2' ? 'v3' : 'v2';
const group = Number(process.argv[4] ?? 2);
const hashes = process.argv[5] ?? 'fresh';
const pattern = process.argv[6] ?? 'move';
assert(['move', 'mixed'].includes(pattern));
assert(Number.isSafeInteger(group) && group >= 1 && group <= 1024);
assert(['fresh', 'checkpoint'].includes(hashes));
const entityIds = group === 2 ? [41, 42] : Array.from({ length: group }, (_, i) => 4100 + 3 * i + Math.floor(i / 9) * 21);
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
  const welcome = await next('welcome');
  if (mode === 'v3') assert.equal(welcome.turnStream, 3);
  if (mode !== 'plain') socket.send('@turns:' + mode.slice(1));
  function send(value) { socket.send(typeof value === 'string' ? value : JSON.stringify(value)); }
  return { send, next };
}

const counters = () => sockets.map(s => ({ up: s.bytesRead, down: s.bytesWritten }));
function saving(before, after) {
  return { [baseline]: before, [candidate]: after, savedPercent: +(100 - 100 * after / before).toFixed(2) };
}
// Corresponds to the actual Rust sender, checked separately by lan-check/timing.mjs --wire.
function counter(tag, value) {
  let text = String.fromCharCode(tag + value % 16);
  for (value >>>= 4; value; value >>>= 6) text += String.fromCharCode(33 + value % 64);
  return text;
}
try {
  proxy.listen(0, host);
  await once(proxy, 'listening');
  const a = await peer(baseline);
  const b = await peer(candidate);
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
    const short = /^([A-J])([0-9a-z]+)(?::([0-9a-z]+))?(?:;([0-9a-z]+))?(\[.*)?$/.exec(text);
    if (short) {
      const n = parseInt(short[2], 36), ticks = short[1].charCodeAt(0) - 64;
      const start = short[3] === undefined ? n * ticks : parseInt(short[3], 36);
      text = '[' + [n, start, ticks, parseInt(short[4] ?? '0', 36)].join(',') + ',' + (short[5] ?? '[]') + ']';
    }
    return expandSelections(text).replace(/\x01([!-~])|\x00([!-~])|[\x00-\x1f]/g, (token, author, extra) => author
      ? ',"clientId":' + JSON.stringify(authors[author.charCodeAt(0) - 33])
      : extra ? extended[extra.charCodeAt(0) - 33] : tokens[token.charCodeAt(0)]);
  }
  const rows = [];
  const commands = (turn, playerId) => {
    if (turn % stride) return [];
    const target = { x: 32000 + turn, y: 28000 };
    // Lexical coverage with the actual relay validator. These are not
    // claims about unit ownership, combat results or a simulated economy.
    if (pattern === 'mixed') {
      switch ((turn / stride) % 8) {
        case 0: return [{ type: 'attack_target', playerId, entityIds, targetEntityId: 954 }];
        case 1: return [{ type: 'attack_move', playerId, entityIds, target, formation: 'flank', queued: true }];
        case 2: return [{ type: 'guard', playerId, entityIds, targetEntityId: 82 }];
        case 3: return [{ type: 'gather', playerId, entityIds, resourceEntityId: 390 }];
        case 4: return [{ type: 'set_formation', playerId, entityIds, formation: 'staggered' }];
        case 5: return [{ type: 'repair', playerId, entityIds, targetEntityId: 301 }];
        case 6: return [{ type: 'stop', playerId, entityIds }];
        default: return [{ type: 'move', playerId, entityIds, target, formation: 'line' }];
      }
    }
    return [{ type: 'move', playerId, entityIds, target }];
  };
  async function receive() {
    const [reference, text] = await both('turn_bundle');
    const { bundle } = reference;
    const row = baseline === 'plain'
      ? JSON.stringify([bundle.turn, bundle.startTick, bundle.ticks, bundle.systemCommandCount, bundle.commands])
      : unpack(reference.slice(1));
    assert.equal(unpack(candidate === 'v3' ? text : text.slice(1)), row);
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
  let previousHash;
  for (let turn = 2; turn < turns + 2; ++turn) {
    const tick = (turn - 1) * 3;
    const sample = hashes === 'fresh' ? tick : Math.floor((tick - 1) / 100);
    const stateHash = Math.imul(sample, 2654435761) >>> 0; // load fixture; not a simulation result
    const full = 'h' + tick.toString(16) + stateHash.toString(16).padStart(8, '0');
    a.send(baseline === 'plain' ? { type: 'hash_report', tick, stateHash }
      : baseline === 'v2' ? full : 'H' + JSON.stringify([tick, stateHash]));
    b.send(candidate === 'v3' && stateHash === previousHash ? counter(49, tick) : full);
    previousHash = stateHash;
    const left = 'T' + JSON.stringify([turn, commands(turn, 0)]);
    a.send(baseline === 'plain' ? { type: 'turn_commands', turn, commands: commands(turn, 0) }
      : baseline === 'v2' ? uplink.pack(left) : left);
    const right = uplink.pack('T' + JSON.stringify([turn, commands(turn, 1)]), candidate === 'v3');
    b.send(candidate === 'v3' ? (turn % stride ? counter(33, turn) : packSelections(right)) : right);
    await receive();
  }
  const [before, after] = counters().map(({ up, down }, i) => ({ up: up - start[i].up, down: down - start[i].down }));
  const c = await peer(candidate);
  c.send({ ...base, type: 'reconnect_room', roomCode, reconnectToken });
  const snapshot = await c.next('reconnect_snapshot');
  assert.equal(snapshot[0], 'R');
  const [header, ...history] = snapshot.slice(1).split('\n');
  const restored = [];
  for (const encoded of history) {
    const head = encoded.replace(/\.+$/, '');
    const row = unpack(head);
    restored.push(row);
    if (head === encoded) continue;
    const [turn, tick, span] = JSON.parse(row);
    for (let i = 1; i <= encoded.length - head.length; i++) {
      restored.push(JSON.stringify([turn + i, tick + i * span, span, 0, []]));
    }
  }
  assert.deepEqual(restored, rows);
  assert.equal(JSON.parse(header).currentTurn, rows.length);
  // Reclaim the same seat again with the reference codec before any more turns.
  const d = await peer(baseline);
  d.send({ ...base, type: 'reconnect_room', roomCode, reconnectToken });
  const legacy = await d.next('reconnect_snapshot');
  const original = baseline === 'plain'
    ? JSON.parse(legacy).bundles.map(b => JSON.stringify([b.turn, b.startTick, b.ticks, b.systemCommandCount, b.commands]))
    : legacy.split('\n').slice(1).map(unpack);
  assert.deepEqual(original, rows);
  console.log(JSON.stringify({ turns, orderEvery: stride, group, hashes, pattern, up: saving(before.up, after.up),
    down: saving(before.down, after.down), live: saving(before.up + before.down, after.up + after.down),
    reconnectFrame: saving(encodeFrame(1, legacy).length, encodeFrame(1, snapshot).length) }));
} finally {
  proxy.close();
  for (const socket of sockets) socket.destroy();
  await relay.close();
}

// node --expose-gc --import tsx tools/mp-server/probes/turn-history.mjs
// Relay-only V8 fixture. No match simulation, socket queue or client memory.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { encodeServer } from '../src/turn-codec.ts';
import { TurnHistory } from '../src/turn-history.ts';
import { TurnStream } from '../src/turn-stream.ts';
import { TurnTokens } from '../src/turn-tokens.ts';

assert(global.gc, 'Run with node --expose-gc');
const seats = ['host', 'peer'].map((clientId, seatIndex) => ({ seatIndex, clientId }));
const tokens = new TurnTokens(seats);

// Sample the encoding path roughly every 1024 turns without preventing
// collection of short-lived rows. The sampled peak is not a process maximum.
class SampledHistory extends TurnHistory {
  observe;
  forEachRun(emit) {
    if (!this.observe) return super.forEachRun(emit);
    let next = 0;
    super.forEachRun((anchor, idle) => {
      if (anchor.turn >= next) { this.observe(); next += 1024; }
      emit(anchor, idle);
    });
  }
}

function measure(sparse, stride, count) {
  const header = { type: 'reconnect_snapshot', room: { seats }, initialSeats: seats, currentTurn: count, bundles: [] };
  global.gc();
  const base = process.memoryUsage().heapUsed;
  const tape = sparse ? new SampledHistory() : [];
  let startTick = 0;
  for (let turn = 0; turn < count; ++turn) {
    const ticks = turn < 2 ? 3 : turn % 600 < 60 ? 2 : 1;
    const seat = (turn / stride) & 1;
    const commands = turn % stride ? [] : [{
      type: 'move', playerId: seat, entityIds: [41 + seat],
      target: { x: 32000 + turn % 2000, y: 28000 }, clientId: seats[seat].clientId,
    }];
    tape.push({ turn, startTick, ticks, commands, systemCommandCount: 0 });
    startTick += ticks;
  }
  global.gc();
  const retained = process.memoryUsage().heapUsed - base;
  let sampledPeak = retained;
  const sample = () => { sampledPeak = Math.max(sampledPeak, process.memoryUsage().heapUsed - base); };
  function* sampled(turns) {
    for (const row of turns) {
      if ((row.turn & 1023) === 0) sample();
      yield row;
    }
  }
  if (sparse) tape.observe = sample;
  const payload = encodeServer(header, tokens, sparse, sparse ? tape : sampled([...tape]));
  sample();
  if (sparse) tape.observe = undefined;
  const bytes = Buffer.byteLength(payload);
  // Reconstruct all fields and re-encode as V2 for an exact tape comparison.
  const reference = sparse ? encodeServer(header, tokens, false, tape) : payload;
  const digest = createHash('sha256').update(reference).digest('hex');
  const timings = [];
  for (let n = 0; n < 3; n++) {
    global.gc();
    const begin = performance.now();
    const text = sparse ? encodeServer(header, tokens, true, tape)
      : encodeServer({ ...header, bundles: [...tape] }, tokens);
    timings.push(+(performance.now() - begin).toFixed(2));
    assert.equal(text, payload);
  }
  return { mode: sparse ? 'sparse-v3' : 'array-v2', count, stride, retained, sampledPeak, bytes, timings, digest };
}

for (const sparse of [false, true]) measure(sparse, 20, 3000);
for (const stride of [20, 5, 1]) {
  for (const reverse of [false, true]) {
    const a = measure(reverse, stride, 72_000);
    const b = measure(!reverse, stride, 72_000);
    assert.equal(a.digest, b.digest, 'server tape diverged while restoring idle turns');
    console.log(JSON.stringify(a));
    console.log(JSON.stringify(b));
  }
}

// Same frozen opening and same public broadcast object as RoomLockstep.
// All measured live frames are ASCII, so string length is byte length.
for (const [peers, group, stride] of [[2, 1, 20], [8, 32, 5], [32, 32, 5]]) {
  const roster = Array.from({ length: Math.min(peers, 8) }, (_, i) => ({
    seatIndex: i, clientId: 'peer' + i,
    ...(peers === 32 && { coRulers: Array.from({ length: 4 }, (_, j) => j ? 'deputy' + i + '-' + j : 'peer' + i) }),
  }));
  const rows = Array.from({ length: 12_000 }, (_, turn) => ({ type: 'turn_bundle', bundle: {
    turn, startTick: turn, ticks: 1, commands: turn % stride ? [] : [{
      type: 'move', playerId: 0, entityIds: Array.from({ length: group }, (_, j) => 4100 + 3 * j),
      target: { x: 32000 + turn, y: 28000 }, ...(group > 1 && { formation: 'line' }), clientId: 'peer0',
    }],
  } }));
  const old = Array.from({ length: peers }, () => new TurnTokens(roster));
  const next = Array.from({ length: peers }, (_, i) => {
    const stream = new TurnStream();
    stream.encode({ type: 'match_started', initialSeats: roster, room: { seats: roster }, yourSeatIndex: i % 8 });
    return stream;
  });
  function run(version, repeats) {
    let bytes = 0;
    const cpu = process.cpuUsage(), begin = performance.now();
    for (let i = 0; i < repeats; i++) {
      if (version === 2) {
        for (const row of rows) for (const t of old) bytes += encodeServer(row, t).length;
      } else {
        for (const row of rows) for (const stream of next) bytes += stream.encode(row).length;
      }
    }
    const elapsedMs = +(performance.now() - begin).toFixed(2);
    const usage = process.cpuUsage(cpu);
    return { peers, group, stride, turns: rows.length * repeats, version, bytes, elapsedMs,
      cpuMs: (usage.user + usage.system) / 1000 };
  }
  run(2, 1);
  run(3, 1);
  for (const version of [2, 3, 3, 2]) console.log(JSON.stringify(run(version, peers === 2 ? 8 : 2)));
}

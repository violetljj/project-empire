// Windows: node --import tsx crates/empire-net/probes/reconnect-profile.mjs path/to/probe.exe [v1|plain|v2]
// Isolate history decoding with the same Rust echo host and WS limits. This
// fixture injects a synthetic reconnect at match start, not a full RTS game.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { promisify } from 'node:util';
import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { encodeServer, decodeClient } from '../../../tools/mp-server/src/turn-codec.ts';
import { TurnTokens } from '../../../tools/mp-server/src/turn-tokens.ts';
import { TurnStream } from '../../../tools/mp-server/src/turn-stream.ts';
import { createWebSocketServer } from '../../../tools/mp-server/src/ws-server.ts';

const probe = process.argv[2];
const baseline = process.argv[3] ?? 'v1';
assert(['v1', 'plain', 'v2'].includes(baseline));
const candidate = baseline === 'v2' ? 'v3' : 'v2';
if (!probe) throw new Error('Expected the path to the built empire-net probe.exe');
const run = promisify(execFile);
const room = {
  roomCode: 'TEST22', phase: 'playing', hostClientId: 'host', config: { seed: 225, turnTicks: 3 },
  seats: [0, 1].map(i => ({ seatIndex: i, occupant: 'human', clientId: i ? 'peer' : 'host',
    team: i, name: 'Guest' + i, civId: 'aegis_kingdom', ready: true, connected: true })),
};
const count = 36_000;
const bundles = Array.from({ length: count }, (_, turn) => ({
  turn, startTick: turn * 3, ticks: 3, systemCommandCount: 0,
  commands: turn % 5 === 0 ? [{ type: 'toggle_auto_shelter', playerId: 1, enabled: turn % 10 === 0, clientId: 'peer' }] : [],
}));
const snapshot = { type: 'reconnect_snapshot', room, initialSeats: room.seats, yourSeatIndex: 0,
  reconnectToken: 'host-token', bundles, currentTurn: count };
const formats = {
  plain: JSON.stringify(snapshot), v1: encodeServer(snapshot),
  v2: encodeServer(snapshot, new TurnTokens(snapshot.initialSeats)),
  v3: new TurnStream().encode(snapshot),
};
let payload, elapsed, checkpoint, mode;
const transport = createWebSocketServer(peer => {
  let started, enabled = false;
  const stream = mode === 'v3' ? new TurnStream() : undefined;
  const send = message => peer.send(JSON.stringify(message));
  send({ type: 'welcome', clientId: 'host', serverVersion: LOCKSTEP_PROTOCOL_VERSION, protocolVersion: LOCKSTEP_PROTOCOL_VERSION,
    ...(stream && { turnStream: 3 }) });
  return { onClose() {}, onText(text) {
    if (text === (stream ? '@turns:3' : '@turns:2')) { enabled = true; return; }
    const message = stream ? stream.decode(text) : decodeClient(text, enabled);
    if (message.type === 'create_room') send({ type: 'room_state', room, yourSeatIndex: 0, reconnectToken: 'host-token' });
    if (message.type === 'ping') send({ type: 'pong', sentAt: message.sentAt });
    if (message.type === 'start_match') {
      assert(enabled, 'rebuild the Rust probe with the turn codec');
      started = performance.now();
      peer.send(payload, { replaySnapshot: true });
    }
    if (message.type === 'match_opening_ready') {
      elapsed = +(performance.now() - started).toFixed(2);
      // A live turn after the snapshot makes the echo client report a hash
      // covering every replayed tick, not just the early interop checkpoint.
      send({ type: 'turn_bundle', bundle: { turn: count, startTick: 3 * count, ticks: 3, commands: [] } });
    }
    if (message.type === 'hash_report' && message.tick === 3 * (count + 1)) checkpoint = message.stateHash;
  } };
});
try {
  transport.httpServer.listen(0, '127.0.0.1');
  await once(transport.httpServer, 'listening');
  const url = 'ws://127.0.0.1:' + transport.httpServer.address().port;
  let reference;
  for (mode of [baseline, candidate, candidate, baseline, baseline, candidate]) {
    payload = formats[mode];
    elapsed = checkpoint = undefined;
    const { stdout } = await run('pwsh.exe', ['-NoProfile', '-File', resolve(import.meta.dirname, 'measure-echo.ps1'),
      resolve(probe), url], { windowsHide: true, timeout: 30_000 });
    assert(elapsed && Number.isInteger(checkpoint), 'missing replay completion or hash');
    reference ??= checkpoint;
    assert.equal(checkpoint, reference, 'post-reconnect hash divergence');
    console.log(JSON.stringify({ mode, bytes: Buffer.byteLength(payload), replayMs: elapsed, checkpoint, ...JSON.parse(stdout) }));
  }
} finally {
  await transport.close();
}

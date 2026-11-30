import type { SimCommand } from '../../../packages/contracts/dist/index.js';
import { LockstepClient } from '../../../packages/client/src/net/lockstep-client.js';

const encoder = new TextEncoder();

function orderedJson(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(orderedJson);
  if (value && typeof value === 'object') {
    const fields = Object.entries(value).sort(([left], [right]) => left < right ? -1 : left === right ? 0 : 1);
    return Object.fromEntries(fields.map(([key, child]) => [key, orderedJson(child)]));
  }
  return value;
}

function echo() {
  let hash = 2_166_136_261;
  const mix = (bytes: Uint8Array) => {
    for (const byte of bytes) hash = Math.imul(hash ^ byte, 16_777_619) >>> 0;
  };
  const word = (value: number) => {
    const bytes = new Uint8Array(4);
    new DataView(bytes.buffer).setUint32(0, value, true);
    mix(bytes);
  };
  return {
    reset(seed: number) {
      hash = 2_166_136_261;
      const bytes = new Uint8Array(8);
      new DataView(bytes.buffer).setBigInt64(0, BigInt(seed), true);
      mix(bytes);
    },
    tick(tick: number, commands: readonly SimCommand[]) {
      word(tick);
      word(commands.length);
      for (const command of commands) mix(encoder.encode(JSON.stringify(orderedJson(command))));
      return hash;
    },
  };
}

export function connectProbe(endpoint: string, roomCode: string): Promise<{ hash: string; tick: number; seats: number[] }> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => fail(new Error('browser did not reach tick 90')), 20_000);
    let tick = 0;
    let ready = false;
    let defaultTicks = 0;
    let agreedHash = 0;
    const seen = new Set<number>();
    const sim = echo();
    const fail = (error: Error) => {
      clearTimeout(timer);
      reject(error);
    };
    const client = new LockstepClient({
      onLatency() {},
      onDisconnect(reason) { fail(new Error(reason)); },
      onMessage(message) {
        switch (message.type) {
          case 'room_state':
            if (!ready && message.room.phase === 'lobby' && message.yourSeatIndex >= 0) {
              ready = client.send({ type: 'update_seat', seatIndex: message.yourSeatIndex, ready: true });
            }
            break;
          case 'match_started':
            sim.reset(message.room.config.seed);
            defaultTicks = message.room.config.turnTicks;
            if (!client.queueCommand({ type: 'toggle_auto_shelter', playerId: message.yourSeatIndex, enabled: true })) {
              fail(new Error('browser input queue rejected local seat command'));
            }
            break;
          case 'turn_bundle': {
            const { bundle } = message;
            if (bundle.startTick !== tick) {
              fail(new Error('browser received non-contiguous ticks'));
              break;
            }
            const ticks = bundle.ticks ?? defaultTicks;
            for (const command of bundle.commands) {
              if (command.type === 'toggle_auto_shelter') seen.add(command.playerId);
            }
            for (let next = 0; next < ticks; next++) {
              const stateHash = sim.tick(tick++, next === 0 ? bundle.commands : []);
              if (tick % 30 === 0) client.send({ type: 'hash_report', tick, stateHash });
              if (tick === 90) agreedHash = stateHash;
            }
            if (tick >= 90 && seen.has(0) && seen.has(1)) {
              clearTimeout(timer);
              resolve({ hash: agreedHash.toString(16).padStart(8, '0'), tick: 90, seats: [...seen].sort() });
            }
            break;
          }
          case 'desync_detected': fail(new Error(`relay flagged mismatch at tick ${message.tick}`)); break;
          case 'error': fail(new Error(`${message.code}: ${message.message}`)); break;
        }
      },
    });
    client.connect(endpoint).then(() => {
      if (!client.send({ type: 'join_room', roomCode, playerName: 'Chrome guest' })) {
        fail(new Error('browser could not send join_room'));
      }
    }).catch(fail);
  });
}

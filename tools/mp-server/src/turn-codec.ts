// X-Empire-Turns: 1 is optional and scoped to one socket. Keep every application
// field, including the relay-only prefix. Readers on both sides still validate
// the original commands; only repeated field names are removed on the wire.
import type { LockstepTurnBundle, ServerNetMessage } from '../../../packages/contracts/dist/index.js';

function row(bundle: LockstepTurnBundle & { systemCommandCount?: number }): string {
  return JSON.stringify([bundle.turn, bundle.startTick, bundle.ticks, bundle.systemCommandCount ?? 0, bundle.commands]);
}

export function encodeServer(message: ServerNetMessage): string {
  switch (message.type) {
    case 'turn_bundle': return 'T' + row(message.bundle);
    case 'reconnect_snapshot': {
      // One WebSocket message. JSON strings escape literal newlines, so the
      // receiver can decode each row directly without building a history DOM.
      const lines = ['R' + JSON.stringify({ ...message, bundles: [] })];
      for (const bundle of message.bundles) lines.push(row(bundle));
      return lines.join('\n');
    }
    default: return JSON.stringify(message);
  }
}

export function decodeClient(text: string): unknown {
  const tag = text[0];
  if (tag !== 'T' && tag !== 'H') return JSON.parse(text);
  const row: unknown = JSON.parse(text.slice(1));
  if (!Array.isArray(row) || row.length !== 2) return null;
  // RoomManager runs the SAME ClientNetMessageSchema and seat checks after this.
  return tag === 'T' ? { type: 'turn_commands', turn: row[0], commands: row[1] }
    : { type: 'hash_report', tick: row[0], stateHash: row[1] };
}

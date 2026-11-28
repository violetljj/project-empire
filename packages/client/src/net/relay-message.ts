import { ServerNetMessageSchema, type LockstepTurnBundle, type ServerNetMessage } from '@empire/contracts';

export type RelayBundle = LockstepTurnBundle & { systemCommandCount?: number };

// The relay alone prepends administrative commands; ordinary seat inputs never set this field.
// Read it alongside the stable shared message schema, including each bundle in reconnect history.
function sourcePrefix(bundle: RelayBundle, raw: unknown): void {
  if (!raw || typeof raw !== 'object' || !('systemCommandCount' in raw)) return;
  const count = raw.systemCommandCount;
  if (typeof count !== 'number' || !Number.isInteger(count) || count < 0 || count > bundle.commands.length) {
    throw new Error('无效的系统指令来源。');
  }
  bundle.systemCommandCount = count;
}

export function parseRelayMessage(json: unknown): ServerNetMessage {
  const message = ServerNetMessageSchema.parse(json);
  if (typeof json !== 'object' || !json) return message;
  if (message.type === 'turn_bundle' && 'bundle' in json) sourcePrefix(message.bundle, json.bundle);
  if (message.type === 'reconnect_snapshot' && 'bundles' in json && Array.isArray(json.bundles)) {
    for (let i = 0; i < message.bundles.length; i++) sourcePrefix(message.bundles[i]!, json.bundles[i]);
  }
  return message;
}

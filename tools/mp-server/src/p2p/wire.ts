// The data channel is ordered and reliable. One frame per short command;
// bound both reassembly and outgoing backlogs, including packed turn text.
import { isUtf8 } from 'node:buffer';
import type { DataChannel } from 'node-datachannel';
import type { WebSocketPeer } from '../ws-server.js';
import { MAX_MESSAGE_BYTES } from '../ws-frames.js';

const BYTES = 12 * 1024;
const BACKLOG = 16 * 1024 * 1024;

export function gameWire(dc: DataChannel, receive: (value: string) => void,
    stop: () => void, guest: boolean): WebSocketPeer {
  const fragments: Buffer[] = [];
  let length = 0;
  const bound = guest ? BACKLOG : MAX_MESSAGE_BYTES;
  dc.onClosed(stop);
  dc.onError(stop);
  dc.onMessage(chunk => {
    try {
      if (typeof chunk === 'string') return stop();
      const frame = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      if (frame.length < 2 || frame.length > BYTES + 1 || (frame[0] !== 1 && frame[0] !== 0)) return stop();
      length += frame.length - 1;
      if (length > bound || fragments.length > Math.ceil(bound / BYTES)) return stop();
      fragments.push(frame.subarray(1));
      if (frame[0] === 0) return;
      const body = fragments.length === 1 ? fragments[0]! : Buffer.concat(fragments, length);
      fragments.length = length = 0;
      if (!isUtf8(body)) return stop();
      receive(body.toString('utf8'));
    } catch { stop(); }
  });
  return {
    close: stop,
    send(message) {
      try {
        const body = Buffer.from(message);
        if (!dc.isOpen() || !body.length || dc.bufferedAmount() + body.length > BACKLOG) return stop();
        for (let i = 0; i < body.length; i += BYTES) {
          const n = Math.min(BYTES, body.length - i);
          const frame = Buffer.allocUnsafe(n + 1);
          frame[0] = i + n === body.length ? 1 : 0;
          body.copy(frame, 1, i, i + n);
          dc.sendMessageBinary(frame); // false means queued, not lost
        }
      } catch { stop(); }
    },
  };
}

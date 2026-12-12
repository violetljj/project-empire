import { RoomManager } from './room-manager.js';
import { createWebSocketServer } from './ws-server.js';
import { decodeClient, encodeServer } from './turn-codec.js';
import { TurnTokens } from './turn-tokens.js';

export function createMpServer(options: number | { turnTimeoutMs?: number; staticDir?: string } = {}) {
  const { turnTimeoutMs, staticDir } = typeof options === 'number' ? { turnTimeoutMs: options } : options;
  const rooms = new RoomManager(turnTimeoutMs);
  const transport = createWebSocketServer(peer => {
    let version = 0;
    let tokens: TurnTokens | undefined;
    const client = rooms.connect(message => {
      if (version === 2 && (message.type === 'match_started' || message.type === 'reconnect_snapshot')) {
        tokens = new TurnTokens(message.initialSeats ?? message.room.seats);
      }
      peer.send(version ? encodeServer(message, tokens) : JSON.stringify(message),
        { replaySnapshot: message.type === 'reconnect_snapshot' });
    }, text => version ? decodeClient(text, version === 2) : JSON.parse(text));
    return {
      onText(text) {
        if (!version && text === '@turns:1') version = 1;
        else if (!version && text === '@turns:2') version = 2;
        else client.receive(text);
      },
      onClose: client.disconnect,
    };
  }, { staticDir });
  return {
    listen(port = 8787, host = '0.0.0.0'): Promise<number> {
      const http = transport.httpServer;
      return new Promise((resolve, reject) => {
        http.once('error', reject);
        http.listen(port, host, () => {
          http.off('error', reject);
          const addr = http.address();
          if (addr && typeof addr !== 'string') resolve(addr.port);
          else reject(new Error('未能取得中继服监听端口'));
        });
      });
    },
    async close(): Promise<void> {
      rooms.close();
      await transport.close();
    },
  };
}

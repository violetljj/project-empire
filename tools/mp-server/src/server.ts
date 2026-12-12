import { RoomManager } from './room-manager.js';
import { createWebSocketServer } from './ws-server.js';
import { decodeClient, encodeServer } from './turn-codec.js';

export function createMpServer(options: number | { turnTimeoutMs?: number; staticDir?: string } = {}) {
  const { turnTimeoutMs, staticDir } = typeof options === 'number' ? { turnTimeoutMs: options } : options;
  const rooms = new RoomManager(turnTimeoutMs);
  const transport = createWebSocketServer(peer => {
    let compact = false;
    const client = rooms.connect(message => peer.send(compact ? encodeServer(message) : JSON.stringify(message),
      { replaySnapshot: message.type === 'reconnect_snapshot' }), text => compact ? decodeClient(text) : JSON.parse(text));
    return {
      onText(text) {
        if (!compact && text === '@turns:1') compact = true;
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

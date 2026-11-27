import { RoomManager } from './room-manager.js';
import { createWebSocketServer } from './ws-server.js';

export function createMpServer(turnTimeoutMs?: number) {
  const rooms = new RoomManager(turnTimeoutMs);
  const transport = createWebSocketServer(peer => {
    const client = rooms.connect(message => peer.send(JSON.stringify(message)));
    return { onText: client.receive, onClose: client.disconnect };
  });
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

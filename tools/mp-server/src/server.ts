import { RoomManager } from './room-manager.js';
import { createWebSocketServer, type PeerHandlers, type WebSocketPeer } from './ws-server.js';
import { decodeClient, encodeServer, plainReplay } from './turn-codec.js';
import { TurnTokens } from './turn-tokens.js';
import { TurnStream } from './turn-stream.js';
import type { IncomingMessage } from 'node:http';
import type { LockstepTurnBundle, ServerNetMessage } from '../../../packages/contracts/dist/index.js';

interface ServerOptions {
  turnTimeoutMs?: number;
  staticDir?: string;
  admit?: (req: IncomingMessage) => boolean;
  embedded?: {
    ownerPath: string;
    admit(req: IncomingMessage): boolean;
    signal?: {
      path: string;
      accept(signal: WebSocketPeer, attach: (peer: WebSocketPeer) => PeerHandlers): PeerHandlers;
    };
  };
}

export function createMpServer(options: number | ServerOptions = {}) {
  const { turnTimeoutMs, staticDir, embedded, admit } = typeof options === 'number' ? { turnTimeoutMs: options } : options;
  const rooms = new RoomManager(turnTimeoutMs);
  function attach(peer: WebSocketPeer, path: string): PeerHandlers {
    let version = 0;
    let tokens: TurnTokens | undefined;
    let stream: TurnStream | undefined;
    function send(message: ServerNetMessage, turns?: Iterable<LockstepTurnBundle>) {
      if (message.type === 'welcome') {
        // A guest's WebSocket upgrade can be answered by a newer local P2P
        // bridge. Advertise the offer end-to-end as transport metadata too.
        peer.send(JSON.stringify({ ...message, turnStream: 3 }));
        return;
      }
      if (version === 2 && (message.type === 'match_started' || message.type === 'reconnect_snapshot')) {
        tokens = new TurnTokens(message.initialSeats ?? message.room.seats);
      }
      const text = stream ? stream.encode(message, turns)
        : version ? encodeServer(message, tokens, false, turns)
        : turns && message.type === 'reconnect_snapshot' ? plainReplay(message, turns) : JSON.stringify(message);
      peer.send(text, { replaySnapshot: message.type === 'reconnect_snapshot' });
    }
    const client = rooms.connect(send, text => {
      const message: unknown = stream ? stream.decode(text) : version ? decodeClient(text, version === 2) : JSON.parse(text);
      if (embedded && path !== embedded.ownerPath && message && typeof message === 'object'
          && 'type' in message && message.type === 'create_room') {
        throw new Error('Only the local owner can create this room');
      }
      return message;
    }, (header, turns) => send({ ...header, bundles: [] }, turns));
    return {
      onText(text) {
        if (!version && text === '@turns:1') version = 1;
        else if (!version && text === '@turns:2') version = 2;
        else if (!version && text === '@turns:3') {
          version = 3;
          stream = new TurnStream();
        }
        else client.receive(text);
      },
      onClose: client.disconnect,
    };
  }
  const transport = createWebSocketServer((peer, path) => {
    if (embedded?.signal?.path === path) {
      return embedded.signal.accept(peer, direct => attach(direct, '/'));
    }
    return attach(peer, path);
  }, { staticDir, admit: embedded?.admit ?? admit });
  return {
    lobbyRooms: () => rooms.lobbyRooms(),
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
    async close(ownerLeft = false): Promise<void> {
      rooms.close(ownerLeft && !!embedded);
      await transport.close();
    },
  };
}

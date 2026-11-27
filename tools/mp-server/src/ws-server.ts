import { createHash } from 'node:crypto';
import { createServer, type IncomingMessage } from 'node:http';
import { type Duplex } from 'node:stream';
import { ClientFrameReader, encodeFrame, FrameError } from './ws-frames.js';

export interface WebSocketPeer {
  send(text: string): void;
  close(code?: number): void;
}

export interface PeerHandlers {
  onText(text: string): void;
  onClose(): void;
}

const WEBSOCKET_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11';
const MAX_QUEUED_BYTES = 16 * 1024 * 1024;

function acceptUpgrade(req: IncomingMessage, socket: Duplex): boolean {
  const { headers } = req;
  const key = headers['sec-websocket-key'];
  if (req.method !== 'GET' || req.httpVersion !== '1.1' || !headers.host ||
      headers.upgrade?.toLowerCase() !== 'websocket' ||
      !headers.connection?.toLowerCase().split(',').some(token => token.trim() === 'upgrade') ||
      typeof key !== 'string' || !/^[A-Za-z0-9+/]{22}==$/.test(key) ||
      Buffer.from(key, 'base64').toString('base64') !== key) {
    socket.end('HTTP/1.1 400 Bad Request\r\nConnection: close\r\nContent-Length: 0\r\n\r\n');
    return false;
  }
  if (headers['sec-websocket-version'] !== '13') {
    socket.end('HTTP/1.1 426 Upgrade Required\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nConnection: close\r\nContent-Length: 0\r\n\r\n');
    return false;
  }
  const accept = createHash('sha1').update(key + WEBSOCKET_GUID).digest('base64');
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
  return true;
}

export function createWebSocketServer(onConnection: (peer: WebSocketPeer) => PeerHandlers) {
  const peers = new Set<WebSocketPeer>();
  const httpServer = createServer((_req, res) => {
    res.writeHead(426, { Upgrade: 'websocket', 'Sec-WebSocket-Version': '13', Connection: 'close' });
    res.end('WebSocket upgrade required\n');
  });
  let shuttingDown: Promise<void> | undefined;
  let allPeersClosed: (() => void) | undefined;
  httpServer.on('upgrade', (req, socket, head) => {
    socket.on('error', () => socket.destroy());
    if (shuttingDown) return socket.destroy();
    if (!acceptUpgrade(req, socket)) return;

    let closing = false;
    let closeTimeout: NodeJS.Timeout | undefined;
    let handlers: PeerHandlers | undefined;
    function sendClose(body: Buffer, awaitReply: boolean): void {
      if (socket.destroyed) return;
      if (closing) { if (!awaitReply) socket.end(); return; }
      closing = true;
      if (awaitReply) socket.write(encodeFrame(8, body));
      else socket.end(encodeFrame(8, body));
      closeTimeout = setTimeout(() => socket.destroy(), 1000).unref();
    }
    function closeWithCode(code: number, awaitReply: boolean): void {
      const body = Buffer.allocUnsafe(2);
      body.writeUInt16BE(code);
      sendClose(body, awaitReply);
    }
    function sendFrame(opcode: number, body: Buffer): void {
      if (closing || socket.destroyed) return;
      if (socket.writableLength + body.length > MAX_QUEUED_BYTES) {
        peer.close(1008);
        return;
      }
      socket.write(encodeFrame(opcode, body));
    }
    const peer: WebSocketPeer = {
      send(text) { sendFrame(1, Buffer.from(text)); },
      close(code = 1000) { closeWithCode(code, true); },
    };
    peers.add(peer);
    socket.once('close', () => {
      clearTimeout(closeTimeout);
      peers.delete(peer);
      handlers?.onClose();
      if (peers.size === 0) allPeersClosed?.();
    });
    socket.once('end', () => socket.end());
    const reader = new ClientFrameReader(text => {
      if (!closing) handlers?.onText(text);
    }, body => sendFrame(10, body), body => sendClose(body, false));
    function receive(chunk: Buffer): void {
      if (socket.writableEnded) return;
      try { reader.receive(chunk); }
      catch (error) { closeWithCode(error instanceof FrameError ? error.closeCode : 1011, false); }
    }
    try { handlers = onConnection(peer); }
    catch { peer.close(1011); return; }
    socket.on('data', receive);
    if (head.length > 0) receive(head);
  });

  function close(): Promise<void> {
    if (shuttingDown) return shuttingDown;
    const serverClosed = new Promise<void>((resolve, reject) => {
      if (httpServer.listening) httpServer.close(error => error ? reject(error) : resolve());
      else resolve();
    });
    const peersClosed = new Promise<void>(resolve => {
      if (peers.size === 0) { resolve(); return; }
      allPeersClosed = resolve;
      for (const peer of peers) peer.close(1001);
    });
    httpServer.closeAllConnections();
    shuttingDown = Promise.all([serverClosed, peersClosed]).then(() => undefined);
    return shuttingDown;
  }
  return { httpServer, close };
}

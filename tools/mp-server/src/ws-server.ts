import { createHash } from 'node:crypto';
import { realpathSync } from 'node:fs';
import { open, realpath } from 'node:fs/promises';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import path from 'node:path';
import { type Duplex } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { ClientFrameReader, encodeFrame, FrameError } from './ws-frames.js';

export interface WebSocketPeer {
  send(text: string, options?: { replaySnapshot: boolean }): void;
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
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\nX-Empire-Turns: 1\r\nX-Empire-Tokens: 2\r\nX-Empire-Stream: 3\r\n\r\n`);
  return true;
}

const MIME_TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
  '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.mp3': 'audio/mpeg', '.wav': 'audio/wav',
  '.ogg': 'audio/ogg', '.woff2': 'font/woff2',
};

async function serveStatic(root: string, req: IncomingMessage, res: ServerResponse): Promise<void> {
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { Allow: 'GET, HEAD' }).end();
    return;
  }
  try {
    const pathname = decodeURIComponent((req.url ?? '/').split('?', 1)[0]!);
    if (!pathname.startsWith('/') || /[\\:\0]/.test(pathname) || pathname.split('/').includes('..')) {
      res.writeHead(403).end();
      return;
    }
    const file = await realpath(path.join(root, pathname === '/' ? 'index.html' : pathname));
    const relative = path.relative(root, file);
    if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
      res.writeHead(403).end();
      return;
    }
    const handle = await open(file, 'r');
    try {
      const stat = await handle.stat();
      if (!stat.isFile()) {
        res.writeHead(404).end();
        return;
      }
      const ext = path.extname(file).toLowerCase();
      res.writeHead(200, {
        'Content-Type': MIME_TYPES[ext] ?? 'application/octet-stream',
        'Content-Length': stat.size,
        'Cache-Control': ext === '.html' || ext === '.json' ? 'no-cache' : 'public, max-age=3600',
        'X-Content-Type-Options': 'nosniff',
      });
      if (req.method === 'HEAD') res.end();
      else await pipeline(handle.createReadStream(), res);
    } finally {
      await handle.close();
    }
  } catch (error) {
    if (res.headersSent || res.destroyed) return;
    const code = (error as NodeJS.ErrnoException).code;
    const status = error instanceof URIError ? 400 : code === 'EACCES' || code === 'EPERM' ? 403 :
      code === 'ENOENT' || code === 'ENOTDIR' || code === 'EISDIR' ? 404 : 500;
    res.writeHead(status).end();
  }
}

export function createWebSocketServer(onConnection: (peer: WebSocketPeer, path: string) => PeerHandlers,
  options: { staticDir?: string; heartbeatMs?: number; admit?: (req: IncomingMessage) => boolean } = {}) {
  const peers = new Set<WebSocketPeer>();
  const staticRoot = options.staticDir ? realpathSync(options.staticDir) : undefined;
  const httpServer = createServer((req, res) => {
    if (staticRoot) {
      void serveStatic(staticRoot, req, res);
      return;
    }
    res.writeHead(426, { Upgrade: 'websocket', 'Sec-WebSocket-Version': '13', Connection: 'close' });
    res.end('WebSocket upgrade required\n');
  });
  let shuttingDown: Promise<void> | undefined;
  let allPeersClosed: (() => void) | undefined;
  httpServer.on('upgrade', (req, socket, head) => {
    socket.on('error', () => socket.destroy());
    if (shuttingDown) return socket.destroy();
    if (options.admit && (peers.size >= 40 || !options.admit(req))) {
      socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n');
      return;
    }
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
    let queuedBytes = 0;
    let snapshotPending = false;
    function sendFrame(opcode: number, body: Buffer | string, replaySnapshot = false): void {
      if (closing || socket.destroyed) return;
      const frame = encodeFrame(opcode, body);
      const bytes = frame.length;
      // A full-match replay can itself exceed the backlog limit. Allow one in
      // flight and bound the live turns waiting behind it as usual.
      if (replaySnapshot ? snapshotPending : queuedBytes + bytes > MAX_QUEUED_BYTES) {
        peer.close(1008);
        return;
      }
      if (replaySnapshot) snapshotPending = true;
      else queuedBytes += bytes;
      socket.write(frame, () => {
        if (replaySnapshot) snapshotPending = false;
        else queuedBytes -= bytes;
      });
    }
    const peer: WebSocketPeer = {
      send(text, options) { sendFrame(1, text, options?.replaySnapshot); },
      close(code = 1000) { closeWithCode(code, true); },
    };
    let awaitingPong = false;
    const heartbeat = setInterval(() => {
      if (closing) return;
      if (awaitingPong) { socket.destroy(); return; }
      awaitingPong = true;
      sendFrame(9, Buffer.alloc(0));
    }, options.heartbeatMs ?? 30_000).unref();
    peers.add(peer);
    socket.once('close', () => {
      clearInterval(heartbeat);
      clearTimeout(closeTimeout);
      peers.delete(peer);
      handlers?.onClose();
      if (peers.size === 0) allPeersClosed?.();
    });
    socket.once('end', () => socket.end());
    const reader = new ClientFrameReader(text => {
      if (!closing) handlers?.onText(text);
    }, body => sendFrame(10, body), body => sendClose(body, false), () => { awaitingPong = false; });
    function receive(chunk: Buffer): void {
      if (socket.writableEnded) return;
      try { reader.receive(chunk); }
      catch (error) { closeWithCode(error instanceof FrameError ? error.closeCode : 1011, false); }
    }
    try { handlers = onConnection(peer, req.url ?? '/'); }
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

// Guest-side bridge. The game keeps its normal WS protocol, including author,
// room and replay validation. This listener is private, one-shot and loopback only.
import { randomBytes } from 'node:crypto';
import { createInterface } from 'node:readline';
import { createWebSocketServer, type WebSocketPeer } from '../ws-server.js';
import { connectPeer, releaseRtc, type Route, type Traversal } from './peer.js';
import { signalPath } from './signal.js';

const target = /^wss:\/\/(?:[a-z0-9-]{1,63}(?:\.app)?\.lhr\.life|[a-z0-9-]{1,63}\.trycloudflare\.com)\/([a-f0-9]{32})$/;
const loopback = /^ws:\/\/127\.0\.0\.1:\d+\/([a-f0-9]{32})$/;

export function joinPeer(stun: Traversal, testing: boolean) {
  const ownerPath = '/owner/' + randomBytes(24).toString('hex');
  const timer = setTimeout(stop, 16_000);
  let closing = false, ready = false, used = false;
  let signal: WebSocket | undefined, handshake: ReturnType<typeof connectPeer> | undefined;
  let game: WebSocketPeer | undefined, channel: WebSocketPeer | undefined;
  const local = createWebSocketServer(peer => {
    used = true;
    game = peer;
    channel!.send('join');
    return { onText(text) { channel?.send(text); }, onClose: stop };
  }, { admit: req => !used && !closing && !!channel && !req.headers.origin && req.url === ownerPath });

  function stop() {
    if (closing) return;
    closing = true;
    clearTimeout(timer);
    if (!ready) process.stdout.write('{"error":"fallback"}\n');
    process.stdin.destroy();
    signal?.close();
    handshake?.stop();
    void local.close().finally(releaseRtc);
  }
  function listen(wire: WebSocketPeer, route: Route) {
    channel = wire;
    local.httpServer.on('error', stop);
    local.httpServer.listen(0, '127.0.0.1', () => {
      if (closing) return void local.httpServer.close();
      const address = local.httpServer.address();
      if (!address || typeof address === 'string') return stop();
      ready = true;
      clearTimeout(timer);
      process.stdout.write(JSON.stringify({ port: address.port, ownerPath, route }) + '\n');
    });
  }
  function begin(url: string) {
    const key = (testing ? loopback : target).exec(url)?.[1];
    if (!key) return stop();
    const destination = new URL(url);
    destination.pathname = signalPath(key);
    const socket = signal = new WebSocket(destination);
    socket.onopen = () => {
      if (closing) return;
      handshake = connectPeer(key, true, {
        send(text) { socket.send(text); }, close() { socket.close(); },
      }, {
        ready: listen, lost: stop,
        receive(text) { if (game) game.send(text); else stop(); },
      }, stun);
    };
    socket.onmessage = e => {
      if (typeof e.data === 'string') handshake?.onText(e.data);
    };
    socket.onclose = socket.onerror = () => {
      if (!handshake) stop();
      else handshake.onClose();
    };
  }
  const lines = createInterface({ input: process.stdin });
  lines.once('line', line => {
    try { begin(JSON.parse(line).url); } catch { stop(); }
  });
  lines.once('close', stop);
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  process.stdout.on('error', stop);
}

// Independent native-client relay behind a TLS reverse proxy. No static files,
// owner route, browser origin, LAN broadcast, external bind or sensitive logs.
import { createMpServer } from './server.js';

let connections = 0;
const reset = setInterval(() => { connections = 0; }, 10_000);
reset.unref();
const server = createMpServer({
  admit(request) {
    // Proxies may strip the mounted /mp prefix. The transport also caps active peers.
    return request.socket.remoteAddress === '127.0.0.1' && !request.headers.origin &&
      ['/', '/mp', '/mp/'].includes(request.url ?? '') && ++connections <= 60;
  },
});

server.listen(8787, '127.0.0.1').then(() => {
  const close = () => { void server.close(); };
  process.once('SIGTERM', close);
  process.once('SIGINT', close);
}).catch(() => {
  console.error('Unable to start Project Empire relay on the local loopback port.');
  process.exitCode = 1;
});

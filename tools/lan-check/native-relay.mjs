// Only the paired desktop harness should read this private pipe. Do not send
// the rendezvous to a terminal, a file, a saved player profile or test output.
import { once } from 'node:events';
import { connect } from 'node:net';
import { createInterface } from 'node:readline';
import { setTimeout as delay } from 'node:timers/promises';
import { requireLease } from '../job-lock/queue.mjs';
import { openProxies } from './proxies.mjs';

async function main() {
  if (process.env.EMPIRE_PAIR_PIPE !== '1' || process.stdin.isTTY || process.stdout.isTTY) {
    throw Error('Only run from native.py');
  }
  await requireLease();
  const { createMpServer } = await import('../mp-server/src/server.ts');
  const shutdown = process.env.EMPIRE_PAIR_EXIT;
  if (shutdown && !['owner', 'abrupt'].includes(shutdown)) throw Error('Unknown exit profile');
  // Isolate terminal-state UI from the delay/cut proxies. Use the same
  // close paths as the embedded server, with no discovery or external route.
  const server = createMpServer(shutdown ? { embedded: {
    ownerPath: '/', admit: req => req.socket.remoteAddress === '127.0.0.1' && req.url === '/',
  } } : {});
  const send = value => process.stdout.write(JSON.stringify(value) + '\n');
  let proxies, closed = false;
  try {
    const port = await server.listen(0, '127.0.0.1');
    if (shutdown) send({ primary: port, guest: port });
    else {
      proxies = await openProxies(port);
      const { EMPIRE_257_CUT_PROXY, EMPIRE_257_JITTER_PROXY } = proxies.env;
      send({ primary: Number(new URL(EMPIRE_257_JITTER_PROXY).port), guest: Number(new URL(EMPIRE_257_CUT_PROXY).port) });
    }
    for await (const request of createInterface({ input: process.stdin })) {
      if (request === 'room' || request === 'escort') {
        // A third participant clears readiness, so the rescue exercise
        // seats its opponent before starting the native co-ruler.
        const occupied = request === 'escort' ? 2 : 1;
        for (let i = 0; i < 200 && server.lobbyRooms()[0]?.occupied !== occupied; i++) await delay(100);
        const rooms = server.lobbyRooms();
        if (rooms.length !== 1 || !rooms[0].allowCoRule || rooms[0].occupied !== occupied) {
          throw Error('No private lobby');
        }
        send({ room: rooms[0].code });
      } else if (request === 'shutdown' && shutdown && !closed) {
        await server.close(shutdown === 'owner');
        closed = true;
        send({ shutdown });
      } else if (request === 'cut' && proxies) {
        const socket = connect(Number(proxies.env.EMPIRE_257_CUT_CONTROL.split(':')[1]), '127.0.0.1');
        await once(socket, 'close');
        send({ cut: true });
      } else {
        throw Error('Unexpected control');
      }
    }
  } finally {
    await proxies?.close();
    if (!closed) await server.close();
  }
}

main().catch(() => {
  process.exitCode = 1;
  process.stderr.write('本机联机验收中继未完成。请通过 native.py 使用独立后台窗口。\n');
});

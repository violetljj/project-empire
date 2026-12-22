import { once } from 'node:events';
import { connect, createServer } from 'node:net';

const host = '127.0.0.1';

/** TCP only: preserve byte order and the relay's real framing and codec. */
export async function openProxies(upstream) {
  const listeners = [], circuits = new Set(), interruptible = new Set();
  let blockedUntil = 0;
  let admissions = 0;
  function interrupt() {
    const dropped = interruptible.size;
    blockedUntil = performance.now() + 2300;
    for (const stop of interruptible) stop();
    return dropped;
  }
  let seed = 257;
  function jitterMs() {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return 100 + seed % 201;
  }

  function forward(local, jitter) {
    if (!jitter && performance.now() < blockedUntil) return local.destroy();
    const remote = connect(upstream, host);
    const pending = new Set();
    function stop() {
      for (const timer of pending) clearTimeout(timer);
      circuits.delete(stop);
      interruptible.delete(stop);
      local.destroy();
      remote.destroy();
    }
    circuits.add(stop);
    if (!jitter) {
      admissions++;
      interruptible.add(stop);
    }
    for (const [from, to] of [[local, remote], [remote, local]]) {
      from.setNoDelay(true).on('error', stop).on('close', stop);
      // Simulated delays apply per direction. A later packet cannot
      // overtake an earlier packet in the same stream.
      const queue = [];
      let timer;
      function schedule() {
        timer = setTimeout(flush, Math.max(0, Math.ceil(queue[0].due - performance.now())));
        pending.add(timer);
      }
      function flush() {
        pending.delete(timer);
        const now = performance.now();
        while (queue.length && queue[0].due <= now) {
          const { bytes } = queue.shift();
          if (!to.destroyed) to.write(bytes);
        }
        if (queue.length) schedule();
      }
      from.on('data', bytes => {
        if (!jitter) return to.write(bytes);
        queue.push({ bytes, due: performance.now() + jitterMs() });
        if (queue.length === 1) schedule();
      });
    }
  }

  async function listen(handler) {
    const server = createServer(handler);
    listeners.push(server);
    server.listen(0, host);
    await once(server, 'listening');
    return host + ':' + server.address().port;
  }
  async function close() {
    const closing = listeners.map(server => new Promise(resolve => server.close(resolve)));
    for (const stop of circuits) stop();
    await Promise.all(closing);
  }
  try {
    const cut = await listen(socket => forward(socket, false));
    const jitter = await listen(socket => forward(socket, true));
    const control = await listen(socket => {
      interrupt();
      socket.destroy();
    });
    return {
      env: { EMPIRE_257_CUT_PROXY: 'ws://' + cut + '/', EMPIRE_257_JITTER_PROXY: 'ws://' + jitter + '/',
        EMPIRE_257_CUT_CONTROL: control },
      close, interrupt, admissions: () => admissions,
    };
  } catch (error) {
    await close();
    throw error;
  }
}

// Same match, two Rust hosts, one current connection and one falling back to
// V2. Meter the actual TCP payload in both directions, not re-encoded events.
// Only ever attach to the private loopback helpers from timing.mjs.
import { once } from 'node:events';
import { connect, createServer } from 'node:net';
import { Transform } from 'node:stream';
import { tsImport } from 'tsx/esm/api';

const { ClientFrameReader } = await tsImport('../mp-server/src/ws-frames.ts', import.meta.url);
const host = '127.0.0.1';

// Upgrade boundaries need not coincide with TCP reads. Only the offer for
// the V3 optimization is omitted on the V2 leg. Never change a WS frame.
function upgrade(onHeaders, onFrames) {
  let header = Buffer.alloc(0);
  return new Transform({
    transform(chunk, _, done) {
      if (header) {
        header = Buffer.concat([header, chunk]);
        const end = header.indexOf('\r\n\r\n');
        if (end > 16384 || (end < 0 && header.length > 16384)) return done(Error('Invalid test handshake'));
        if (end < 0) return done();
        this.push(onHeaders(header.subarray(0, end + 4).toString('latin1')), 'latin1');
        chunk = header.subarray(end + 4);
        header = undefined;
      }
      try { onFrames?.(chunk); } catch (error) { return done(error); }
      done(null, chunk);
    },
  });
}

async function meter(url, expected) {
  const endpoint = new URL(url);
  if (endpoint.protocol !== 'ws:' || endpoint.hostname !== host || !endpoint.port) {
    throw Error('Wire comparison requires a loopback helper');
  }
  const upstreamPort = Number(endpoint.port);
  const counts = { submissions: 0, hashes: 0, repeated: 0, heartbeat: 0, sameReadPairs: 0 };
  let socket, remote, selected;
  const listener = createServer(local => {
    if (socket) return local.destroy();
    socket = local;
    remote = connect({ host, port: upstreamPort });
    // Count messages without recording game commands, addresses or credentials.
    const reader = new ClientFrameReader(text => {
      if (selected === undefined) {
        selected = text === '@turns:2' ? 2 : text === '@turns:3' ? 3 : 0;
        return;
      }
      const tag = text.charCodeAt(0);
      if (text[0] === 'T' || (selected === 3 && tag >= 33 && tag <= 48)) counts.submissions++;
      if (text[0] === 'h') counts.hashes++;
      if (selected === 3 && tag >= 49 && tag <= 64) { counts.hashes++; counts.repeated++; }
      if (text[0] === 'p' || text.startsWith('{"type":"ping"')) counts.heartbeat++;
    }, () => {}, () => {});
    const request = upgrade(s => s, chunk => {
      const { hashes, submissions } = counts;
      reader.receive(chunk);
      // How many pairs could a bridge batch without waiting for another
      // socket read? Diagnostic only: do not hold or combine any frames.
      counts.sameReadPairs += Math.min(counts.hashes - hashes, counts.submissions - submissions);
    });
    const response = upgrade(s => expected === 2 ? s.replace(/X-Empire-Stream: 3\r\n/i, '') : s);
    for (const peer of [local, remote]) peer.setNoDelay(true).on('close', stop).on('error', stop);
    request.on('error', stop);
    response.on('error', stop);
    local.pipe(request).pipe(remote).pipe(response).pipe(local);
  });
  function stop() { socket?.destroy(); remote?.destroy(); }
  listener.listen(0, host);
  await once(listener, 'listening');
  endpoint.port = String(listener.address().port);
  return {
    url: endpoint.href,
    sample: () => ({
      selected, up: socket?.bytesRead ?? 0, down: socket?.bytesWritten ?? 0, ...counts,
    }),
    close() {
      stop();
      return new Promise(resolve => listener.close(resolve));
    },
  };
}

function delta(first, last) {
  return Object.fromEntries(Object.entries(last).map(([key, value]) => [key, value - (first[key] ?? 0)]));
}

export async function compareWire(owner, guest, guestVersion, nat) {
  const a = await meter(owner, 5 - guestVersion);
  const b = await meter(guest, guestVersion).catch(async error => { await a.close(); throw error; });
  const [v2, v3] = guestVersion === 3 ? [a, b] : [b, a];
  let start, end;
  return {
    owner: a.url, guest: b.url,
    close: () => Promise.all([a.close(), b.close()]),
    // Match the first and last guest publications used for game speed.
    capture(ms) {
      end = { ms, v2: v2.sample(), v3: v3.sample(), udp: nat?.stats(), sizes: nat?.sizes() };
      start ??= end;
    },
    summary() {
      const seat = version => {
        const key = 'v' + version;
        if (!start || !end || end.ms <= start.ms ||
            start[key].selected !== version || end[key].selected !== version) throw Error('Missing wire negotiation');
        const { selected, ...stats } = delta(start[key], end[key]);
        if (!stats.submissions || !stats.hashes || !stats.down) throw Error('Missing live traffic');
        return { ...stats, total: stats.up + stats.down };
      };
      const before = seat(2), after = seat(3);
      const udp = nat && delta(start.udp, end.udp);
      if (udp && !(udp.hostToGuestBytes && udp.guestToHostBytes)) throw Error('Missing RTC traffic');
      if (udp) {
        udp.sizes = {};
        for (const side of ['hostToGuest', 'guestToHost']) {
          const sizes = delta(start.sizes[side], end.sizes[side]);
          if (Object.values(sizes).reduce((a, b) => a + b, 0) !== udp[side]) throw Error('Incomplete UDP sample');
          udp.sizes[side] = Object.fromEntries(Object.entries(sizes).filter(([, n]) => n));
        }
      }
      return {
        guestVersion, wallMs: end.ms - start.ms, v2: before, v3: after,
        savedPercent: +(100 * (1 - after.total / before.total)).toFixed(2),
        ...(udp && { udp: { ...udp, total: udp.hostToGuestBytes + udp.guestToHostBytes } }),
      };
    },
  };
}

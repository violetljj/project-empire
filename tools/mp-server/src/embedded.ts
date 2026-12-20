// Desktop-owned, single-room relay. This process has no static file server.
// stdout is a private control pipe to the game; stdin EOF is the lifetime of the owning session.
import { joinPeer } from './p2p/guest.js';
import { peerHost, PUBLIC_STUN, releaseRtc } from './p2p/peer.js';
import { signalPath } from './p2p/signal.js';
import { randomBytes } from 'node:crypto';
import { advertise, localNetworks } from './lan-discovery.js';
import { quickTunnel } from './quick-tunnel.js';
import { guestTunnel } from './guest-tunnel.js';
import { createMpServer } from './server.js';

const ssh = process.argv.includes('--localhost-run');
const quick = process.argv.includes('--quick') || ssh;
const loopback = quick || process.env.EMPIRE_LAN_TEST_LOOPBACK === '1';
const testing = !quick && loopback && process.argv.includes('--test-direct');
const iceServer = testing ? process.env.EMPIRE_LAN_TEST_STUN : PUBLIC_STUN;
const stun = iceServer ? { server: iceServer, mappedOnly: testing } : undefined;

if (process.argv.includes('--join-peer')) joinPeer(stun, testing);
else host();

function host() {
  const ownerPath = '/owner/' + randomBytes(24).toString('hex');
  const guestKey = quick || testing ? randomBytes(16).toString('hex') : '';
  const networks = localNetworks();
  const direct = guestKey && process.argv.includes('--direct') ? peerHost(guestKey, stun) : undefined;
  const signal = direct && { path: signalPath(guestKey), accept: direct.accept };
  const server = createMpServer({
    embedded: {
      ownerPath, signal,
      admit(req) {
        const ip = req.socket.remoteAddress ?? '';
        if (req.headers.origin || !networks.includes(ip)) return false;
        return (signal && req.url === signal.path) || req.url === '/' + guestKey || (ip === '127.0.0.1' && req.url === ownerPath);
      },
    },
  });
  const cancel = new AbortController();
  let discovery: Awaited<ReturnType<typeof advertise>>;
  let step = 'relay';

  function send(message: object) {
    if (!cancel.signal.aborted) process.stdout.write(JSON.stringify(message) + '\n');
  }

  function shutdown(failed = false) {
    if (cancel.signal.aborted) return;
    if (failed) {
      send({ error: step });
      process.exitCode = 1;
    }
    cancel.abort();
    discovery?.close();
    process.stdin.destroy();
    direct?.close();
    void server.close().finally(releaseRtc);
  }

  function lostTunnel() {
    // Once ICE has connected, a signalling outage must not end direct matches.
    if (!direct?.connected()) shutdown(true);
  }

  async function start() {
    const port = await server.listen(0, loopback ? '127.0.0.1' : '0.0.0.0');
    if (cancel.signal.aborted) return void server.close();
    const addresses = (loopback ? [] : networks.addresses).map(ip => 'ws://' + ip + ':' + port + '/');
    let label: string | undefined;
    if (ssh) {
      step = 'ssh';
      send({ progress: step });
      label = await guestTunnel(port, cancel.signal, lostTunnel);
    } else if (quick) {
      step = 'tunnel';
      label = await quickTunnel(port, progress => {
        step = progress;
        send({ progress });
      }, cancel.signal, lostTunnel);
    } else if (!testing) {
      discovery = await advertise(port, server.lobbyRooms, networks.includes, loopback);
    }
    if (cancel.signal.aborted) return discovery?.close();
    send({ port, ownerPath, discoverable: !!discovery, addresses, label, guestKey, ssh });
  }

  process.stdin.on('end', () => shutdown()).on('error', () => shutdown()).resume();
  process.stdout.on('error', () => shutdown());
  process.once('SIGINT', () => shutdown());
  process.once('SIGTERM', () => shutdown());
  start().catch(() => shutdown(true));
}

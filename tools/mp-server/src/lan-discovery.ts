import { createSocket } from 'node:dgram';
import { networkInterfaces } from 'node:os';
import { isIPv4 } from 'node:net';
import type { createMpServer } from './server.js';

export const DISCOVERY_PORT = 37877;
type LobbyList = ReturnType<typeof createMpServer>['lobbyRooms'];

function bits(ip: string): number {
  return ip.split('.').reduce((sum, n) => (sum << 8) | Number(n), 0);
}

// The embedded LAN server should not accept connections routed in from the Internet.
// Take a fresh snapshot at launch, not on each datagram.
export function localNetworks() {
  const interfaces = Object.values(networkInterfaces()).flat().filter(
    nic => nic && nic.family === 'IPv4' && !nic.internal && nic.netmask !== '0.0.0.0');
  const ranges = interfaces.map(nic => ({ address: nic!.address, mask: bits(nic!.netmask) }));
  return {
    addresses: ranges.map(net => net.address),
    includes(ip: string) {
      return isIPv4(ip) && (ip.startsWith('127.') || ranges.some(
        net => ((bits(ip) ^ bits(net.address)) & net.mask) === 0));
    },
  };
}

export async function advertise(port: number, list: LobbyList, local: (ip: string) => boolean,
    loopback = false, bindPort = DISCOVERY_PORT) {
  const socket = createSocket({ type: 'udp4', reuseAddr: true });
  // No names, codes, tokens or addresses are broadcast by the host. Reply to a local query only.
  let count = 0;
  const budget = setInterval(() => { count = 0; }, 1000).unref();
  socket.once('close', () => clearInterval(budget));
  socket.on('message', (bytes, from) => {
    if (bytes.length !== 29 || !local(from.address)) return;
    const query = bytes.toString('utf8');
    if (!/^Empire\.LAN\.1 [a-f0-9]{16}$/.test(query) || ++count > 48) return;
    const room = list()[0];
    if (room) socket.send(JSON.stringify({ nonce: query.slice(13), port, room }), from.port, from.address);
  });
  const ok = await new Promise<boolean>(resolve => {
    socket.on('error', () => resolve(false));
    socket.bind(bindPort, loopback ? '127.0.0.1' : '0.0.0.0', () => resolve(true));
  });
  if (!ok) {
    socket.close();
    return undefined; // A blocked discovery channel must not prevent direct LAN play.
  }
  return socket;
}

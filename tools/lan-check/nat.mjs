// A closed, same-machine ICE fixture. Each side has its own local STUN service
// and a fixed external port. No address or destination is read from user input.
import { createSocket } from 'node:dgram';
import { once } from 'node:events';
import { networkInterfaces } from 'node:os';
import { crc32 } from 'node:zlib';

const cookie = 0x2112a442;

function privateAddress() {
  for (const nic of Object.values(networkInterfaces()).flat()) {
    if (!nic || nic.internal || nic.family !== 'IPv4') continue;
    const [a, b] = nic.address.split('.').map(Number);
    if (a === 10 || (a === 192 && b === 168) || (a === 172 && b >= 16 && b <= 31)) return nic.address;
  }
  throw new Error('Dual NAT check requires a local private IPv4 adapter');
}

function bindingReply(request, address, port) {
  const reply = Buffer.alloc(40);
  reply.writeUInt16BE(0x0101); // Binding success
  reply.writeUInt16BE(20, 2);
  request.copy(reply, 4, 4, 20); // Cookie and transaction ID
  reply.writeUInt16BE(0x0020, 20); // XOR-MAPPED-ADDRESS
  reply.writeUInt16BE(8, 22);
  reply[25] = 1;
  reply.writeUInt16BE(port ^ (cookie >>> 16), 26);
  address.split('.').forEach((octet, i) => { reply[28 + i] = Number(octet) ^ reply[4 + i]; });
  reply.writeUInt16BE(0x8028, 32); // FINGERPRINT
  reply.writeUInt16BE(4, 34);
  reply.writeUInt32BE((crc32(reply.subarray(0, 32)) ^ 0x5354554e) >>> 0, 36);
  return reply;
}

export async function openNat(oneWayMs = 25) {
  if (!Number.isFinite(oneWayMs) || oneWayMs < 0 || oneWayMs > 0x7fffffff) throw new RangeError('Invalid NAT delay');
  const ip = privateAddress();
  const sockets = [], pending = new Set();
  const counts = { hostBindings: 0, guestBindings: 0, hostToGuest: 0, guestToHost: 0,
    hostToGuestBytes: 0, guestToHostBytes: 0, blocked: 0, dropped: 0 };
  const sizes = { hostToGuest: {}, guestToHost: {} };
  let closing;
  function close() {
    if (closing) return closing;
    for (const timer of pending) clearTimeout(timer);
    pending.clear();
    closing = Promise.all(sockets.map(socket => new Promise(resolve => socket.close(resolve)))).then(() => {});
    return closing;
  }

  async function listen() {
    const socket = createSocket('udp4');
    socket.on('error', () => { counts.dropped++; });
    socket.bind(0, ip);
    await once(socket, 'listening');
    sockets.push(socket);
    return socket;
  }
  async function side() {
    return { stun: await listen(), external: await listen(), internalPort: null, punched: false };
  }

  function wire(local, peer, bindings, inbound) {
    local.stun.on('message', (request, from) => {
      if (closing || from.address !== ip || from.port < 1024 || from.port === peer.internalPort
          || sockets.some(s => s.address().port === from.port)
          || (local.internalPort !== null && from.port !== local.internalPort)
          || request.length < 20 || request.length % 4 || request.readUInt16BE() !== 1
          || request.readUInt16BE(2) !== request.length - 20 || request.readUInt32BE(4) !== cookie) {
        counts.dropped++;
        return;
      }
      local.internalPort = from.port;
      counts[bindings]++;
      local.stun.send(bindingReply(request, ip, local.external.address().port), local.internalPort, ip);
    });

    local.external.on('message', (packet, from) => {
      // The opposite PC has sent to our mapped address. Only that exact source
      // can open its pinhole, and only our own outbound traffic can open ours.
      if (closing || from.address !== ip || from.port !== peer.internalPort || local.internalPort === null) {
        counts.dropped++;
        return;
      }
      peer.punched = true;
      const timer = setTimeout(() => {
        pending.delete(timer);
        if (!local.punched) { counts.blocked++; return; }
        // Re-source from the peer's mapped socket, not the peer's private PC port.
        peer.external.send(packet, local.internalPort, ip, error => {
          if (error) counts.dropped++;
          else {
            counts[inbound]++;
            counts[inbound + 'Bytes'] += packet.length; // includes SCTP, DTLS and ICE; excludes UDP/IP headers
            // Length-only diagnostics for small datagrams. An encrypted
            // packet of a given size cannot be labelled as an ACK on sight.
            const key = packet.length <= 128 ? packet.length : 'larger';
            const bins = sizes[inbound];
            bins[key] = (bins[key] ?? 0) + 1;
          }
        });
      }, oneWayMs);
      pending.add(timer);
    });
  }

  try {
    const host = await side(), guest = await side();
    wire(host, guest, 'hostBindings', 'guestToHost');
    wire(guest, host, 'guestBindings', 'hostToGuest');
    const uri = side => `stun:${ip}:${side.stun.address().port}`;
    return { host: uri(host), guest: uri(guest), stats: () => ({ ...counts }), close,
      sizes: () => ({ hostToGuest: { ...sizes.hostToGuest }, guestToHost: { ...sizes.guestToHost } }) };
  } catch (error) {
    await close();
    throw error;
  }
}

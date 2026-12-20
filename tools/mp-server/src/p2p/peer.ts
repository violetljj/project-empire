// Trickle ICE over the invitation's WSS signalling connection. Once established,
// the ordered DTLS/SCTP channel is independent of that connection.
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import type { DataChannel, PeerConnection } from 'node-datachannel';
import type { PeerHandlers, WebSocketPeer } from '../ws-server.js';
import { candidateAllowed, signalling } from './signal.js';
import { gameWire } from './wire.js';

export const PUBLIC_STUN = 'stun:stun.cloudflare.com:3478';
export type Traversal = { server: string; mappedOnly: boolean } | undefined;
let native: typeof import('node-datachannel') | undefined;
function rtc() {
  // Optional at runtime: a missing addon must not prevent LAN or relayed games.
  const entry = typeof __filename === 'string' ? __filename : resolve(process.argv[1]!);
  return native ??= createRequire(entry)('node-datachannel') as typeof import('node-datachannel');
}

export function releaseRtc() {
  native?.cleanup();
}

export type Route = { local: string; remote: string; reflexive: boolean };
export interface Endpoint {
  ready(peer: WebSocketPeer, route: Route): void;
  receive(value: string): void;
  lost(): void;
}

export function connectPeer(key: string, guest: boolean, signal: WebSocketPeer,
    endpoint: Endpoint, stun: Traversal) {
  const secret = signalling(key, guest);
  const deadline = setTimeout(stop, 14_000);
  let pc: PeerConnection | undefined, channel: DataChannel | undefined;
  let closed = false, online = false, gotDescription = false, reflexive = false;
  let signals = 0;
  const pending: string[] = [];

  function stop() {
    if (closed) return;
    closed = true;
    clearTimeout(deadline);
    try { channel?.close(); } catch { /* native close in progress */ }
    try { pc?.close(); } catch { /* transport already gone */ }
    signal.close();
    endpoint.lost();
  }
  function send(value: object) {
    if (!online && !closed) {
      try { signal.send(secret.seal(value)); } catch { stop(); }
    }
  }
  function bind(dc: DataChannel) {
    if (closed || channel || dc.getLabel() !== 'empire/1') { dc.close(); return; }
    channel = dc;
    let wire: WebSocketPeer;
    // An application-level round trip also verifies both listeners are ready.
    // Use the channel itself, not the higher-latency signalling route, for this.
    wire = gameWire(dc, text => {
      if (closed) return;
      if (online) return endpoint.receive(text);
      if (text !== (guest ? 'ready' : 'hello')) return stop();
      const pair = pc!.getSelectedCandidatePair();
      online = true;
      clearTimeout(deadline);
      endpoint.ready(wire, {
        local: pair?.local.type ?? 'unknown', remote: pair?.remote.type ?? 'unknown', reflexive,
      });
      // The answer can outrun the final data-channel packet on very fast
      // signalling links. Only the guest knows the handshake is complete.
      if (!guest) wire.send('ready');
      else signal.close();
    }, stop, guest);
    if (guest) dc.onOpen(() => { if (!closed) wire.send('hello'); });
  }
  function start() {
    const { PeerConnection } = rtc();
    pc = new PeerConnection('empire', {
      iceServers: stun ? [stun.server] : [], enableIceTcp: false, maxMessageSize: 65536,
    });
    pc.onStateChange(state => {
      if (state === 'failed' || state === 'closed') stop();
    });
    pc.onLocalDescription((sdp, type) => {
      // Trickle candidates only; never pass an unvalidated in-band candidate.
      const description = sdp.split(/\r?\n/).filter(line => !/^a=(?:candidate:|end-of-candidates)/i.test(line)).join('\r\n');
      send({ sdp: description, type });
    });
    pc.onLocalCandidate(candidate => {
      if (!candidateAllowed(candidate)) return;
      if (candidate.includes(' typ srflx')) reflexive = true;
      // The isolated NAT fixture must not accidentally take a host shortcut.
      else if (stun?.mappedOnly) return;
      send({ candidate });
    });
    if (guest) bind(pc.createDataChannel('empire/1'));
    else pc.onDataChannel(dc => { try { bind(dc); } catch { stop(); } });
  }

  function onText(text: string) {
    if (online || closed) return;
    if (++signals > 40) return stop();
    try {
      const message = secret.open(text);
      if (!message || typeof message !== 'object') return stop();
      if ('candidate' in message && typeof message.candidate === 'string') {
        if (!candidateAllowed(message.candidate)) return;
        if (!gotDescription) pending.push(message.candidate);
        else pc!.addRemoteCandidate(message.candidate, '0');
        return;
      }
      if (gotDescription || !('sdp' in message) || !('type' in message)
          || message.type !== (guest ? 'answer' : 'offer') || typeof message.sdp !== 'string'
          || /candidate:|\0/i.test(message.sdp)
          || !/^m=application /m.test(message.sdp) || /^m=(?!application )/m.test(message.sdp)) return stop();
      if (!pc) start();
      pc!.setRemoteDescription(message.sdp, guest ? 'answer' : 'offer');
      gotDescription = true;
      for (const value of pending) pc!.addRemoteCandidate(value, '0');
      pending.length = 0;
    } catch { stop(); }
  }

  if (guest) {
    try { start(); } catch { stop(); }
  }
  return { onText, onClose() { if (!online) stop(); }, stop };
}

export type Attach = (peer: WebSocketPeer) => PeerHandlers;

export function peerHost(key: string, stun: Traversal) {
  const active = new Set<ReturnType<typeof connectPeer>>();
  let connected = 0;
  return {
    accept(signal: WebSocketPeer, attach: Attach): PeerHandlers {
      if (active.size >= 24) {
        signal.close(1013);
        return { onText() {}, onClose() {} };
      }
      let wire: WebSocketPeer | undefined, client: PeerHandlers | undefined;
      const peer = connectPeer(key, false, signal, {
        ready(value) { wire = value; connected++; },
        receive(text) {
          if (client) return client.onText(text);
          if (text !== 'join' || !wire) return peer.stop();
          // Same game session factory and ownership checks as a normal guest.
          client = attach(wire);
        },
        lost() {
          active.delete(peer);
          if (wire) connected--;
          client?.onClose();
        },
      }, stun);
      active.add(peer);
      return peer;
    },
    connected: () => connected > 0,
    close() { for (const peer of active) peer.stop(); },
  };
}

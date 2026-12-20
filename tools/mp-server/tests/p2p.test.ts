import type { DataChannel } from 'node-datachannel';
import { expect, test } from 'vitest';
import { candidateAllowed, signalling, signalPath } from '../src/p2p/signal.js';
import { gameWire } from '../src/p2p/wire.js';

test('signalling authenticates the peer role; invitations and addresses stay off the signalling URL', () => {
  const key = 'da2179ce'.repeat(4);
  const guest = signalling(key, true);
  const host = signalling(key, false);
  const value = { type: 'offer', sdp: 'test session' };
  const message = guest.seal(value);
  expect(signalPath(key)).not.toContain(key);
  expect(message).not.toContain(value.sdp);
  expect(host.open(message)).toEqual(value);
  expect(() => guest.open(message)).toThrow();
  expect(() => signalling('11'.repeat(16), false).open(message)).toThrow();
  expect(() => host.open('x'.repeat(24577))).toThrow();
});

test('only numeric unicast UDP candidates, with application ports, are admitted', () => {
  const candidate = (ip: string, port = 52011, transport = 'UDP') =>
    'candidate:1 1 ' + transport + ' 2122260223 ' + ip + ' ' + port + ' typ host';
  for (const ip of ['10.1.2.3', '192.168.0.1', '2001:db8::1', 'fd02::1']) {
    expect(candidateAllowed(candidate(ip))).toBe(true);
  }
  for (const ip of ['0.0.0.0', '127.0.0.1', '::1', '::ffff:127.0.0.1', '169.254.1.2',
    '239.1.2.3', '192.168.1.255', 'localhost', 'ff02::1']) {
    expect(candidateAllowed(candidate(ip))).toBe(false);
  }
  expect(candidateAllowed(candidate('10.1.2.3', 443))).toBe(false);
  expect(candidateAllowed(candidate('10.1.2.3', 9999, 'TCP'))).toBe(false);
  expect(candidateAllowed(candidate('10.1.2.3') + '\nm=audio')).toBe(false);
});

test('reassembles large packed orders in order, splitting even inside UTF-8', () => {
  let receive = (_message: Buffer) => {};
  let closed = false;
  const messages: string[] = [];
  const channel = {
    isOpen: () => true, bufferedAmount: () => 0,
    onError() {}, onClosed() {},
    onMessage(callback: typeof receive) { receive = callback; },
    sendMessageBinary(frame: Buffer) { receive(frame); return false; },
  } as unknown as DataChannel;
  const peer = gameWire(channel, text => messages.push(text), () => { closed = true; }, false);
  const order = '@' + '命令'.repeat(30000);
  peer.send(order);
  peer.send('next');
  expect(messages).toEqual([order, 'next']);
  expect(closed).toBe(false);
  receive(Buffer.from([1, 0xff]));
  expect(closed).toBe(true);
  expect(messages).toHaveLength(2);
});

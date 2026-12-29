import { generateKeyPairSync, randomUUID, sign, webcrypto } from 'node:crypto';
import { on, once } from 'node:events';
import { existsSync, mkdirSync, readFileSync, unlinkSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { expect, test, vi } from 'vitest';
import { Friends } from '../src/friends.js';
import { createHostedServer } from '../src/server.js';

const origin = 'https://hud.empire';
const invitation = 'EM2:ABC123:friends.app:' + '0123456789abcdef'.repeat(2);
const em1 = 'EM1:ABC123:river-port:' + 'fedcba9876543210'.repeat(2);
type Data = Record<string, unknown>;
type Person = { id: string; name: string };
type Frame = {
  type: string; nonce: string; self: Person; token: string; message: string;
  friends: (Person & { online: boolean })[]; incoming: Person[]; outgoing: Person[];
};

test('the native relay and both friends mount paths share a port, but only the HUD can enter friends', async () => {
  const server = createHostedServer(new Friends(':memory:'));
  const port = await server.listen(0, '127.0.0.1');
  const root = 'ws://127.0.0.1:' + port;
  const sockets: WebSocket[] = [];
  function open(path: string, source?: string) {
    const socket = new WebSocket(root + path, source ? { headers: { origin: source } } : undefined);
    sockets.push(socket);
    return socket;
  }
  async function connect(path: string, name: string) {
    const socket = open(path, origin);
    const frames = on(socket, 'message', { close: ['close'] });
    async function next(type: string) {
      const item = await frames.next();
      if (item.done) throw new Error('Unexpected close');
      const data = JSON.parse(item.value[0].data) as Frame;
      expect(data.type).toBe(type);
      return data;
    }
    const send = (data: Data) => socket.send(JSON.stringify(data));
    const { nonce } = await next('challenge');
    const pair = await webcrypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign', 'verify']);
    const raw = await webcrypto.subtle.exportKey('raw', pair.publicKey);
    const signature = await webcrypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, pair.privateKey,
      Buffer.from('empire-friends-v1:' + nonce));
    send({ type: 'auth', name, key: Buffer.from(raw).toString('base64url'),
      signature: Buffer.from(signature).toString('base64url') });
    const { self } = await next('state');
    return { socket, send, next, self };
  }
  try {
    for (const source of [undefined, 'https://hud.empire.invalid']) {
      await once(open('/mp/friends', source), 'error');
    }
    for (const path of ['/mp', '/mp/friends?name=unexpected', '/other'])
      await once(open(path, origin), 'error');
    const native = open('/mp');
    expect(JSON.parse((await once(native, 'message'))[0].data).type).toBe('welcome');
    const a = await connect('/mp/friends', '临江'), b = await connect('/friends', '长川');
    a.send({ type: 'add', id: b.self.id });
    expect((await a.next('state')).outgoing).toEqual([b.self]);
    expect((await b.next('state')).incoming).toEqual([a.self]);
    b.send({ type: 'approve', id: a.self.id });
    expect((await a.next('state')).friends).toEqual([{ ...b.self, online: true }]);
    expect((await b.next('state')).friends).toEqual([{ ...a.self, online: true }]);
    a.send({ type: 'invite', id: b.self.id, invite: invitation });
    const { token } = await b.next('knock');
    await a.next('notice');
    a.socket.close();
    expect(await b.next('revoke')).toEqual({ type: 'revoke', token });
    expect((await b.next('state')).friends).toEqual([{ ...a.self, online: false }]);
    b.send({ type: 'accept', token });
    await b.next('error');
  } finally {
    sockets.forEach(socket => socket.close());
    await server.close();
  }
});

// Direct peers let us advance challenge/invitation deadlines without waiting on wall time.
function identity() {
  const pair = generateKeyPairSync('ec', { namedCurve: 'prime256v1' });
  const { x, y } = pair.publicKey.export({ format: 'jwk' });
  const key = Buffer.concat([Buffer.from([4]), Buffer.from(x!, 'base64url'), Buffer.from(y!, 'base64url')]);
  return (nonce: string, name: string) => ({
    type: 'auth', name, key: key.toString('base64url'),
    signature: sign('sha256', Buffer.from('empire-friends-v1:' + nonce),
      { key: pair.privateKey, dsaEncoding: 'ieee-p1363' }).toString('base64url'),
  });
}

function peer(service: Friends) {
  const frames: Frame[] = [];
  const close = vi.fn();
  const handlers = service.connect({ send: raw => frames.push(JSON.parse(raw)), close });
  function next(type: string) {
    const frame = frames.shift();
    expect(frame?.type).toBe(type);
    return frame!;
  }
  const nonce = next('challenge').nonce;
  return { frames, close, nonce, next, leave: handlers.onClose,
    send(type: string, extra: Data = {}) { handlers.onText(JSON.stringify({ type, ...extra })); } };
}

function login(service: Friends, name: string, key = identity()) {
  const p = peer(service);
  p.send('auth', key(p.nonce, name));
  const initial = p.next('state');
  return { ...p, initial, ...initial.self };
}

function agree(a: ReturnType<typeof login>, b: ReturnType<typeof login>) {
  a.send('add', { id: b.id });
  a.next('state');
  b.next('state');
  b.send('approve', { id: a.id });
  a.next('state');
  b.next('state');
}

test('a proof cannot authenticate another socket; login, frame size and rate are bounded', () => {
  vi.useFakeTimers();
  const service = new Friends(':memory:');
  try {
    const first = peer(service), second = peer(service);
    const proof = identity()(first.nonce, '信使');
    second.send('auth', proof);
    expect(second.next('error').message).not.toContain(proof.signature);
    expect(second.close).toHaveBeenCalledWith(1008);
    vi.advanceTimersByTime(10_001);
    expect(first.close).toHaveBeenCalledWith(1008);
    first.send('auth', proof);
    expect(first.frames).toEqual([]);
    const large = peer(service);
    large.send('auth', { name: '甲'.repeat(400) });
    expect(large.close).toHaveBeenCalledWith(1009);
    const a = login(service, '甲');
    for (let i = 0; i < 30; i++) a.send('cancel');
    expect(a.close).toHaveBeenCalledWith(1008);
  } finally { service.close(); vi.useRealTimers(); }
});

test('the requester can withdraw, the recipient can decline, and a second session cannot impersonate either', () => {
  const service = new Friends(':memory:');
  try {
    const key = identity();
    const a = login(service, '甲', key), b = login(service, '乙');
    const duplicate = peer(service);
    duplicate.send('auth', key(duplicate.nonce, '重名'));
    duplicate.next('error');
    expect(duplicate.close).toHaveBeenCalledWith(1008);
    for (const action of ['withdraw', 'decline']) {
      a.send('add', { id: b.id });
      expect(a.next('state').outgoing).toHaveLength(1);
      expect(b.next('state').incoming).toHaveLength(1);
      b.send('add', { id: a.id });
      b.next('error');
      if (action === 'withdraw') a.send(action, { id: b.id });
      else b.send(action, { id: a.id });
      expect(a.next('state').outgoing).toEqual([]);
      expect(b.next('state').incoming).toEqual([]);
    }
    b.send('approve', { id: a.id });
    b.next('error');
    a.send('rename', { name: '甲'.repeat(25) });
    a.next('error');
    a.send('rename', { name: '甲'.repeat(24) });
    expect(a.next('state').self.name).toHaveLength(24);
    expect(b.frames).toEqual([]);
  } finally { service.close(); }
});

test('pending requests disclose no presence, cannot self-approve, and survive restart with stable IDs', () => {
  const dir = new URL('../../../tmp/', import.meta.url);
  mkdirSync(dir, { recursive: true });
  const path = fileURLToPath(new URL('friends-' + randomUUID() + '.sqlite', dir));
  let service = new Friends(path);
  try {
    const aKey = identity(), bKey = identity();
    const a = login(service, ' 江\n南\u202e ', aKey), b = login(service, '乙', bKey);
    expect(a.name).toBe('江南');
    expect(a.id).toMatch(/^\d{10}$/);
    a.send('add', { id: b.id });
    expect(a.next('state').outgoing).toEqual([{ name: '乙', id: b.id }]);
    expect(b.next('state').incoming).toEqual([{ name: '江南', id: a.id }]);
    a.send('approve', { id: b.id });
    a.next('error');
    b.send('withdraw', { id: a.id });
    b.next('error');
    a.send('invite', { id: b.id, invite: invitation });
    a.next('error');
    b.leave();
    expect(a.frames).toEqual([]);
    a.leave();
    service.close();
    service = new Friends(path);
    const c = login(service, '忽略', bKey);
    expect(c.id).toBe(b.id);
    expect(c.initial.incoming).toEqual([{ name: '江南', id: a.id }]);
    c.send('approve', { id: a.id });
    expect(c.next('state').friends).toEqual([{ id: a.id, name: '江南', online: false }]);
    const d = login(service, '甲', aKey);
    expect(d.id).toBe(a.id);
    expect(c.next('state').friends[0]?.online).toBe(true);
    d.send('rename', { name: '夜航' });
    expect(c.next('state').friends[0]?.name).toBe('夜航');
    d.send('invite', { id: c.id, invite: invitation });
    const { token } = c.next('knock');
    service.close();
    expect(readFileSync(path).includes(Buffer.from(invitation))).toBe(false);
    service = new Friends(path);
    const e = login(service, '新昵称', bKey);
    expect(e.initial.friends).toEqual([{ id: a.id, name: '夜航', online: false }]);
    e.send('accept', { token });
    e.next('error');
  } finally {
    service.close();
    if (existsSync(path)) unlinkSync(path);
  }
});

test('invitations require mutual consent and release a valid link to the addressed player exactly once', () => {
  vi.useFakeTimers();
  const service = new Friends(':memory:');
  try {
    const a = login(service, '甲'), b = login(service, '乙'), c = login(service, '丙');
    agree(a, b);
    for (const invite of ['ABC123', invitation.replace('.app', '.com'), em1 + '0']) {
      a.send('invite', { id: b.id, invite });
      a.next('error');
    }
    expect(b.frames).toEqual([]);
    function knock(invite = invitation) {
      a.send('invite', { id: b.id, invite });
      a.next('notice');
      const k = b.next('knock');
      expect(k).toEqual({ type: 'knock', token: expect.any(String), id: a.id, name: a.name });
      return k.token;
    }
    const token = knock();
    c.send('accept', { token });
    c.next('error');
    b.send('accept', { token });
    expect(b.next('join')).toEqual({ type: 'join', token, id: a.id, invite: invitation });
    a.next('notice');
    b.send('accept', { token });
    b.next('error');
    const dismissed = knock(em1);
    b.send('dismiss', { token: dismissed });
    a.next('notice');
    b.send('accept', { token: dismissed });
    b.next('error');
    const expired = knock();
    vi.advanceTimersByTime(89_999);
    expect(b.frames).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(b.next('revoke').token).toBe(expired);
    const canceled = knock();
    a.send('cancel');
    expect(b.next('revoke').token).toBe(canceled);
    const removed = knock();
    a.send('remove', { id: b.id });
    expect(b.next('revoke').token).toBe(removed);
    expect(a.next('state').friends).toEqual([]);
    expect(b.next('state').friends).toEqual([]);
    b.send('accept', { token: removed });
    b.next('error');
  } finally { service.close(); vi.useRealTimers(); }
});

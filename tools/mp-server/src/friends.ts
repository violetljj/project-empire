import { createHash, createPublicKey, randomBytes, verify } from 'node:crypto';
import type { IncomingMessage } from 'node:http';
import { FriendError, FriendsStore, type Profile } from './friends-store.js';
import type { PeerHandlers, WebSocketPeer } from './ws-server.js';

// Keep the wire format in sync with lobby-link.js and the native parse_invite.
const invitation = /^(?:EM1:[A-Z0-9]{6}:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?|EM2:[A-Z0-9]{6}:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.app)?):[0-9a-fA-F]{32}$/;
const expiryMs = 90_000;
type Message = Record<string, unknown>;
interface Session extends Profile { peer: WebSocketPeer }
interface Knock {
  from: Session; to: Session; invite: string; token: string; expires: number; timer: NodeJS.Timeout;
}

function send(peer: WebSocketPeer, data: Message) {
  peer.send(JSON.stringify(data));
}

function notice(player: Session, message: string) {
  send(player.peer, { type: 'notice', message });
}

function decode(text: string): Message {
  let msg: unknown;
  try { msg = JSON.parse(text); } catch { /* report without echoing input */ }
  if (!msg || typeof msg !== 'object' || !('type' in msg) || typeof msg.type !== 'string')
    throw new FriendError('无法识别该好友操作。');
  return msg;
}

function nickname(value: unknown) {
  const name = typeof value === 'string' ? value.normalize('NFC').replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/gu, '').trim() : '';
  if (!name || [...name].length > 24) throw new FriendError('昵称须为 1 到 24 个字符。');
  return name;
}

function friendId(value: unknown) {
  if (typeof value !== 'string' || !/^\d{10}$/.test(value)) throw new FriendError('请填写 10 位好友编号。');
  return value;
}

function authenticate(msg: Message, nonce: string) {
  const failed = new FriendError('好友身份验证未通过，请重新连接。');
  function bytes(text: unknown, length: number) {
    if (typeof text !== 'string') throw failed;
    const raw = Buffer.from(text, 'base64url');
    if (raw.length !== length || raw.toString('base64url') !== text) throw failed;
    return raw;
  }
  if (msg.type !== 'auth') throw failed;
  const key = bytes(msg.key, 65), signature = bytes(msg.signature, 64);
  if (key[0] !== 4) throw failed;
  try {
    const publicKey = createPublicKey({ format: 'jwk', key: {
      kty: 'EC', crv: 'P-256', x: key.subarray(1, 33).toString('base64url'), y: key.subarray(33).toString('base64url'),
    } });
    if (!verify('sha256', Buffer.from('empire-friends-v1:' + nonce),
      { key: publicKey, dsaEncoding: 'ieee-p1363' }, signature)) throw failed;
  } catch { throw failed; }
  return createHash('sha256').update(key).digest('hex');
}

// Only the dedicated loopback service opens a book. Room links never enter the
// database; invites are bound to the two live sessions, not just their IDs.
export class Friends {
  private readonly book: FriendsStore;
  private readonly online = new Map<string, Session>();
  private readonly pending = new Map<string, Knock>();
  private waiting = 0;

  constructor(path: string) { this.book = new FriendsStore(path); }

  handles(path: string) { return path === '/mp/friends' || path === '/friends'; }
  admit(req: IncomingMessage) {
    // Leave space for native game sockets under the shared 40-peer ceiling.
    return req.headers.origin === 'https://hud.empire' && this.waiting < 8 && this.waiting + this.online.size < 24;
  }

  close() {
    for (const knock of this.pending.values()) clearTimeout(knock.timer);
    this.pending.clear();
    this.book.close();
  }

  connect(peer: WebSocketPeer): PeerHandlers {
    const nonce = randomBytes(32).toString('base64url');
    let player: Session | undefined;
    let closed = false, start = performance.now(), messages = 0;
    this.waiting++;
    const deadline = setTimeout(() => stop(1008), 10_000).unref();
    send(peer, { type: 'challenge', nonce });
    const stop = (code?: number) => {
      if (closed) return;
      closed = true;
      clearTimeout(deadline);
      if (code) peer.close(code);
      if (!player) { this.waiting--; return; }
      this.online.delete(player.id);
      this.cancel(k => k.from === player || k.to === player);
      // onClose runs outside the transport's text handler. A storage error must
      // never take down an unrelated match on the same listener.
      try { this.notifyContacts(player, false); } catch { /* refresh on next request */ }
    };
    return {
      onClose: stop,
      onText: text => {
        if (closed) return;
        if (Buffer.byteLength(text) > 1024) return stop(1009);
        const now = performance.now();
        if (now - start >= 10_000) { start = now; messages = 0; }
        if (++messages > 24) return stop(1008);
        try {
          const msg = decode(text);
          if (player) return this.command(player, msg);
          const profile = this.book.identify(authenticate(msg, nonce), nickname(msg.name));
          if (this.online.has(profile.id)) throw new FriendError('该好友身份已在另一窗口登录。');
          clearTimeout(deadline);
          this.waiting--;
          player = { ...profile, peer };
          this.online.set(player.id, player);
          this.snapshot(player.id);
          this.notifyContacts(player, false);
        } catch (error) {
          send(peer, { type: 'error', message: error instanceof FriendError ? error.message : '好友服务暂时不可用，请稍后重试。' });
          if (!player) stop(1008);
        }
      },
    };
  }

  private snapshot(id: string) {
    const player = this.online.get(id);
    if (!player) return;
    const { friends, incoming, outgoing } = this.book.contacts(id);
    send(player.peer, {
      type: 'state', self: { id, name: player.name }, incoming, outgoing,
      friends: friends.map(f => ({ ...f, online: this.online.has(f.id) })),
    });
  }

  private notifyContacts(me: Session, includePending: boolean) {
    const { friends, incoming, outgoing } = this.book.contacts(me.id);
    for (const other of includePending ? friends.concat(incoming, outgoing) : friends)
      this.snapshot(other.id);
  }

  private command(me: Session, msg: Message) {
    switch (msg.type) {
      case 'rename': {
        const name = nickname(msg.name);
        this.book.rename(me.id, name);
        me.name = name;
        this.snapshot(me.id);
        this.notifyContacts(me, true);
        break;
      }
      case 'add': case 'approve': case 'decline': case 'remove': case 'withdraw': {
        const other = friendId(msg.id);
        this.book.edit(msg.type, me.id, other);
        if (msg.type === 'remove') this.cancel(k =>
          (k.from === me && k.to.id === other) || (k.to === me && k.from.id === other));
        this.snapshot(me.id);
        this.snapshot(other);
        break;
      }
      case 'invite': return this.knock(me, friendId(msg.id), msg.invite);
      case 'cancel': return this.cancel(k => k.from === me);
      case 'accept': case 'dismiss': return this.reply(me, msg.token, msg.type === 'accept');
      default: throw new FriendError('无法识别该好友操作。');
    }
  }

  private knock(from: Session, id: string, invite: unknown) {
    if (!this.book.friends(from.id, id)) throw new FriendError('只能邀请互相同意的好友。');
    const to = this.online.get(id);
    if (!to) throw new FriendError('好友当前不在线。');
    if (typeof invite !== 'string' || !invitation.test(invite)) throw new FriendError('需要有效的临时房间邀请。');
    this.cancel(k => k.from === from && k.to === to);
    const all = [...this.pending.values()];
    if (all.filter(k => k.from === from).length >= 8 || all.filter(k => k.to === to).length >= 8)
      throw new FriendError('待回应的房间邀请已满，请稍后重试。');
    const token = randomBytes(24).toString('base64url');
    const timer = setTimeout(() => this.revoke(token), expiryMs).unref();
    this.pending.set(token, { from, to, invite, token, expires: performance.now() + expiryMs, timer });
    send(to.peer, { type: 'knock', id: from.id, name: from.name, token });
    notice(from, '邀请已发出，90 秒内有效。');
  }

  private revoke(token: string) {
    const k = this.pending.get(token);
    if (!k) return;
    clearTimeout(k.timer);
    this.pending.delete(token);
    if (this.online.get(k.to.id) === k.to) send(k.to.peer, { type: 'revoke', token });
  }

  private cancel(match: (k: Knock) => boolean) {
    for (const k of this.pending.values()) if (match(k)) this.revoke(k.token);
  }

  private reply(to: Session, token: unknown, accept: boolean) {
    const k = typeof token === 'string' ? this.pending.get(token) : undefined;
    if (!k || k.to !== to) throw new FriendError('这份房间邀请已失效。');
    if (performance.now() >= k.expires || this.online.get(k.from.id) !== k.from || !this.book.friends(to.id, k.from.id)) {
      this.revoke(k.token);
      throw new FriendError('这份房间邀请已失效。');
    }
    clearTimeout(k.timer);
    this.pending.delete(k.token);
    if (accept) send(to.peer, { type: 'join', token, invite: k.invite, id: k.from.id });
    notice(k.from, accept ? '好友已接受邀请。' : '好友婉拒了邀请。');
  }
}

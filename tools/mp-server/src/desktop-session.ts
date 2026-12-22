import { LOCKSTEP_PROTOCOL_VERSION } from '../../../packages/contracts/dist/index.js';
import { onlinePlayers, refreshSeat, type Player, type Room } from './room-members.js';

// Advertise via the end-to-end welcome, not the HTTP upgrade: a direct guest's
// HTTP peer is a local bridge, not necessarily the server at the far end.
export const DESKTOP_RELAY_VERSION = LOCKSTEP_PROTOCOL_VERSION + '+field7';

type Failure = { code: string; message: string };
const build = /^desktop-v1-([a-zA-Z0-9._-]+)-([0-9a-f]{16})$/;
export function incompatibleBuild(expected: string, offered: string | undefined): Failure {
  const local = build.exec(expected), remote = build.exec(offered ?? '');
  if (local && remote) {
    return local[1] === remote[1]
      ? { code: 'content_mismatch', message: '游戏内容或地图版本不同，请使用同一份游戏包。' }
      : { code: 'simulation_mismatch', message: '模拟规则版本不同，请同步游戏版本。' };
  }
  return { code: 'version_mismatch', message: '你的模拟版本与房间不一致，请同步游戏版本。' };
}

// Only expose the compatibility tuple from a desktop build. Other build strings are
// supplied by clients and are not suitable for LAN discovery or diagnosis.
export function compatibility(buildId: string) {
  const parts = build.exec(buildId);
  return parts && /^desktop-\d{1,6}(?:\.r\d{1,5})?$/.test(parts[1]!)
    ? { protocol: LOCKSTEP_PROTOCOL_VERSION, simulation: parts[1], content: parts[2] }
    : undefined;
}

// Fixed phrases travel on the existing chat channel, outside the command tape.
// Never fall back to the global channel for malformed, expired or unaddressed markers.
export function teamSignal(room: Room, sender: Player, text: string): Failure | undefined {
  if (!room.desktop || room.state.phase !== 'playing' || !room.match || room.match.hasFinished(sender.seat.seatIndex)) {
    return { code: 'signal_unavailable', message: '当前不能发送队内信号。' };
  }
  const signal = /^@field1 (?:(?:wood|economy|ack)|(?:flag|convoy) (\d{1,3}) (\d{1,3}))$/.exec(text);
  if (!signal || signal.slice(1).some(n => n !== undefined && Number(n) >= room.state.config.mapSize)) {
    return { code: 'signal_invalid', message: '请在地图范围内标记。' };
  }
  // The relay knows opening teams, not live diplomacy. A mutable alliance must
  // not inadvertently receive a private marker after declaring war.
  const recipients = onlinePlayers(room).filter(({ seat }) => seat === sender.seat ||
    (room.state.config.diplomacyLocked && seat.team === sender.seat.team));
  if (recipients.length < 2) return { code: 'signal_alone', message: '没有可接收信号的在线队友。' };
  const message = { type: 'chat' as const, seatIndex: sender.seat.seatIndex,
    senderName: sender.name, text: text + ' ' + sender.id };
  for (const recipient of recipients) recipient.session?.send(message);
}

// During a match the only legal kick is the primary of a shared seat explicitly
// ending co-rule of that same seat. Invalidate every other credential, including
// offline ones, before admitting another turn. The immutable opening roster and
// committed history remain intact for deterministic replays.
export function reclaimControl(room: Room, caller: Player, target: number): Failure | undefined {
  const { seat } = caller;
  if (!room.desktop || !room.state.config.allowCoRule || !room.match || room.state.phase !== 'playing'
    || target !== seat.seatIndex || seat.clientId !== caller.id || room.match.hasFinished(target)) {
    return { code: 'forbidden', message: '仅本席首位玩家可收回共管。' };
  }
  const others = [...room.players.values()].filter(p => p.seat === seat && p !== caller);
  if (!others.length) return { code: 'invalid_seat', message: '没有其他共管者。' };
  for (const player of others) {
    if (player.session) {
      player.session.membership = undefined;
      player.session.send({ type: 'kicked', reason: '本席已收回共管。' });
    }
    if (room.state.hostClientId === player.id) room.state.hostClientId = caller.id;
    room.players.delete(player.token);
  }
  refreshSeat(room, seat);
  room.match.revoke(others.map(p => p.id));
}

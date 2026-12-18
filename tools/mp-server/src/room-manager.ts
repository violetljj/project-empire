import { randomInt, randomUUID } from 'node:crypto';
import {
  ClientNetMessageSchema, LOCKSTEP_PROTOCOL_VERSION, NetRoomConfigSchema,
  type ClientNetMessage, type NetSeatState,
} from '../../../packages/contracts/dist/index.js';
// This server runs from source via tsx. Match the desktop host's map
// catalog even when the browser bundle was last built for an older map set.
import { BASE_CONTENT_PACK } from '../../../packages/data/src/packs/base/index.js';
import { RoomLockstep } from './room-lockstep.js';
import {
  assignSeat, attach, broadcast, onlinePlayers, publishSeats, refreshSeat, resetGuestReadiness,
  type Player, type Room, type Send, type Session,
} from './room-members.js';

const CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const CHAT_WINDOW_MS = 2_000;
const CHAT_LIMIT = 5;
const EMPTY_CO_RULE_RETENTION_MS = 120_000;
const civIds = BASE_CONTENT_PACK.civilizations.map((civ) => civ.id);
const maps = new Set(BASE_CONTENT_PACK.mapTemplates.map((template) => template.id));
const skeletons = BASE_CONTENT_PACK.mapSkeletons ?? [];

function validMap(build: string, id: string, seats: number): boolean {
  return maps.has(id) || (build.startsWith('desktop-') && playableSkeleton(id, seats));
}

function playableSkeleton(id: string, seats: number): boolean {
  return skeletons.some(map => map.id === id && map.sizes.some(size => size.seats === seats));
}

function error(session: Session, code: string, message: string): void {
  session.send({ type: 'error', code, message });
}

function openSeat(seatIndex: number): NetSeatState {
  return { seatIndex, occupant: 'open', name: '空位', civId: civIds[seatIndex % civIds.length]!,
    team: seatIndex, aiDifficulty: 'standard', ready: false, connected: false };
}

function changeSeat(
  room: Room, member: Session, player: Player, message: Extract<ClientNetMessage, { type: 'update_seat' }>,
): void {
  const mine = player.seat;
  const target = room.state.seats[message.seatIndex];
  if (!target) return error(member, 'invalid_seat', '席位不存在。');
  const host = player.id === room.state.hostClientId;
  if (!host && message.team !== undefined && room.state.config.lockTeams) {
    return error(member, 'forbidden', '当前由房主统一分配队伍。');
  }
  if (!host && target !== mine) return error(member, 'forbidden', '无权调整这个席位。');
  if ((!host || target.occupant === 'human') && (message.occupant !== undefined || message.aiDifficulty !== undefined)) {
    return error(member, 'forbidden', '仅房主可设置空位或电脑席位。');
  }
  if ((message.ready !== undefined && target !== mine) ||
      (message.civId !== undefined && target !== mine && target.occupant === 'human')) {
    return error(member, 'forbidden', '真人只能自行选择文明与确认准备。');
  }
  if (message.civId !== undefined && !civIds.includes(message.civId)) {
    return error(member, 'invalid_civ', '文明不存在。');
  }
  if (message.civId !== undefined) target.civId = message.civId;
  if (message.team !== undefined && target.team !== message.team) {
    target.team = message.team;
    if (host && target !== mine && target.occupant === 'human') resetGuestReadiness(room);
  }
  if (message.aiDifficulty !== undefined) target.aiDifficulty = message.aiDifficulty;
  if (message.occupant !== undefined) {
    target.occupant = message.occupant;
    target.name = message.occupant === 'ai' ? '电脑' : '空位';
  }
  if (target.occupant === 'human' && message.ready !== undefined) player.ready = message.ready;
  publishSeats(room);
}

function reportHash(room: Room, player: Player, tick: number, hash: number): void {
  const author = room.state.config.allowCoRule ? player.id : String(player.seat.seatIndex);
  let report = room.hashes.get(tick);
  if (!report) {
    // Keep recent reports even after agreement so a later third seat can signal divergence.
    if (room.hashes.size >= 256) {
      const oldest = room.hashes.keys().next();
      if (!oldest.done) room.hashes.delete(oldest.value);
    }
    report = { values: new Map(), warned: false };
    room.hashes.set(tick, report);
  }
  if (report.values.has(author)) return;
  report.values.set(author, hash);
  if (!report.warned && [...report.values.values()].some((value) => value !== hash)) {
    report.warned = true;
    broadcast(room, { type: 'desync_detected', tick, hashes: Object.fromEntries(report.values) });
  }
}

export class RoomManager {
  private readonly rooms = new Map<string, Room>();

  constructor(private readonly turnTimeoutMs = 15_000) {}

  connect(send: Send, decode: (text: string) => unknown = JSON.parse) {
    const session: Session = { id: randomUUID(), send, chatTimes: [] };
    let connected = true;
    send({ type: 'welcome', clientId: session.id, serverVersion: LOCKSTEP_PROTOCOL_VERSION, protocolVersion: LOCKSTEP_PROTOCOL_VERSION });
    return {
      receive: (text: string): void => {
        if (!connected) return;
        let json: unknown;
        try { json = decode(text); } catch {
          return error(session, 'invalid_message', '消息不是有效 JSON。');
        }
        if (json && typeof json === 'object' && 'type' in json &&
            (json.type === 'match_finished' || json.type === 'match_opening_ready')) {
          const membership = session.membership;
          if (!membership?.room.match) return error(session, 'wrong_phase', '当前没有正在进行的对局。');
          if (json.type === 'match_finished') membership.room.match.acknowledgeEnd(membership.player);
          else membership.room.match.openingReady(membership.player.id);
          return;
        }
        const parsed = ClientNetMessageSchema.safeParse(json);
        if (!parsed.success) return error(session, 'invalid_message', '消息不符合联机协议。');
        this.handle(session, parsed.data, !!json && typeof json === 'object' &&
          'waitForOpening' in json && json.waitForOpening === true);
      },
      disconnect: (): void => {
        connected = false;
        this.leave(session);
      },
    };
  }

  close(): void {
    for (const room of this.rooms.values()) {
      room.match?.close();
      clearTimeout(room.emptyDeadline);
      for (const player of onlinePlayers(room)) if (player.session) player.session.membership = undefined;
      room.players.clear();
    }
    this.rooms.clear();
  }

  private create(member: Session, message: Extract<ClientNetMessage, { type: 'create_room' }>, simulationBuild: string): void {
    if (member.membership) return error(member, 'already_in_room', '请先离开当前房间。');
    const config = NetRoomConfigSchema.parse({ seed: randomInt(0x80000000), ...message.config });
    if (!validMap(simulationBuild, config.templateId, message.seatCount)) return error(member, 'invalid_map', '地图不支持所选席位数。');
    const seatIndex = message.seatIndex ?? 0;
    if (seatIndex >= message.seatCount) return error(member, 'invalid_seat', '席位不存在。');
    let roomCode: string;
    do {
      roomCode = Array.from({ length: 6 }, () => CODE_ALPHABET[randomInt(CODE_ALPHABET.length)]).join('');
    } while (this.rooms.has(roomCode));
    const seats = Array.from({ length: message.seatCount }, (_, index) => openSeat(index));
    const room: Room = {
      state: { roomCode, hostClientId: member.id, phase: 'lobby', seats, config },
      simulationBuild,
      players: new Map(), hashes: new Map(),
    };
    this.rooms.set(roomCode, room);
    assignSeat(room, seats[seatIndex]!, member, message.playerName);
    publishSeats(room);
  }

  private join(member: Session, message: Extract<ClientNetMessage, { type: 'join_room' }>): void {
    if (member.membership) return error(member, 'already_in_room', '请先离开当前房间。');
    const room = this.rooms.get(message.roomCode.toUpperCase());
    if (!room) return error(member, 'room_not_found', '房间不存在。');
    if (message.simulationBuild !== room.simulationBuild) return error(member, 'version_mismatch', '你的模拟版本与房间不一致，请同步游戏版本。');
    if (room.state.phase !== 'lobby') return error(member, 'wrong_phase', '对局已开始。');
    const seat = message.seatIndex === undefined ? room.state.seats.find(candidate => candidate.occupant === 'open')
      : room.state.seats[message.seatIndex];
    if (message.seatIndex !== undefined && !seat) return error(member, 'invalid_seat', '席位不存在。');
    if (!seat) return error(member, 'room_full', '房间已满。');
    if (seat.occupant !== 'open' && !(room.state.config.allowCoRule && seat.occupant === 'human')) {
      return error(member, 'seat_occupied', '该席位不可加入。');
    }
    assignSeat(room, seat, member, message.playerName);
    publishSeats(room);
  }

  private reconnect(member: Session, message: Extract<ClientNetMessage, { type: 'reconnect_room' }>, waitForOpening: boolean): void {
    if (member.membership) return error(member, 'already_in_room', '请先离开当前房间。');
    const room = this.rooms.get(message.roomCode.toUpperCase());
    if (!room) return error(member, 'room_not_found', '房间不存在。');
    if (message.simulationBuild !== room.simulationBuild) return error(member, 'version_mismatch', '你的模拟版本与房间不一致，请同步游戏版本。');
    const player = room.players.get(message.reconnectToken);
    if (!player) return error(member, 'invalid_token', '重连凭证无效或席位已释放。');
    const { seat } = player;
    if (room.state.phase === 'ended' || room.match?.hasFinished(seat.seatIndex)) {
      return error(member, 'match_ended', '这场对局已经结束。');
    }

    const previous = player.session;
    const wasConnected = seat.connected;
    if (previous) {
      previous.membership = undefined;
      previous.send({ type: 'kicked', reason: '此席位已在新连接恢复。' });
    }
    const takeHost = !onlinePlayers(room).length || player.id === room.state.hostClientId;
    const previousId = player.id;
    if (!room.state.config.allowCoRule) player.id = member.id;
    if (takeHost) room.state.hostClientId = player.id;
    clearTimeout(room.emptyDeadline);
    delete player.rttMs;
    attach(room, member, player);
    const match = room.match;
    if (match) {
      match.reclaim(player, previousId, wasConnected, waitForOpening);
      member.send({ type: 'reconnect_snapshot', room: structuredClone(room.state),
        initialSeats: match.initialSeats, yourSeatIndex: seat.seatIndex, reconnectToken: player.token,
        yourClientId: room.state.config.allowCoRule ? player.id : undefined,
        bundles: [...match.bundles], currentTurn: match.nextTurn });
      match.sendOutstandingGrace(member.send);
    }
    broadcast(room, { type: 'player_reconnected', seatIndex: seat.seatIndex, name: player.name });
    publishSeats(room);
    match?.syncAfterReconnect();
  }

  private removeRoom(room: Room): void {
    clearTimeout(room.emptyDeadline);
    room.match?.close();
    this.rooms.delete(room.state.roomCode);
  }

  private leave(member: Session, explicit = false): void {
    if (!member.membership) return;
    const { room, player } = member.membership;
    const { seat } = player;
    member.membership = undefined;
    delete player.session;
    delete player.rttMs;
    if (!room.match) room.players.delete(player.token);
    const connected = onlinePlayers(room);
    if (room.state.hostClientId === player.id && connected[0]) room.state.hostClientId = connected[0].id;
    refreshSeat(room, seat);
    if (!connected.length) {
      const graceMs = Math.max(room.match?.remainingGraceMs ?? 0,
        explicit || room.match?.hasFinished(seat.seatIndex) ? 0 : room.state.config.reconnectGraceSec * 1000);
      const retention = room.state.config.allowCoRule && !explicit ? Math.max(graceMs, EMPTY_CO_RULE_RETENTION_MS) : graceMs;
      if (!room.match || room.state.phase === 'ended' || !retention) return this.removeRoom(room);
      // Keep a briefly empty match reclaimable without running an AI-only simulation forever.
      room.emptyDeadline = setTimeout(() => this.removeRoom(room), retention).unref();
    }
    if (room.match) {
      room.match.disconnect(player, !explicit);
    } else {
      if (!seat.connected) {
        seat.occupant = 'open';
        seat.name = '空位';
      }
      publishSeats(room);
    }
  }

  private start(room: Room, member: Session): void {
    if (onlinePlayers(room).some(player => player.id !== room.state.hostClientId && !player.ready)) {
      return error(member, 'not_ready', '请等待所有队员重新确认准备。');
    }
    for (const seat of room.state.seats) {
      if (seat.occupant === 'open') {
        seat.occupant = 'ai';
        seat.name = '电脑';
      }
    }
    const match = new RoomLockstep(room.state, () => onlinePlayers(room), msg => broadcast(room, msg), player => {
      const silent = player.session;
      if (silent) {
        error(silent, 'turn_timeout', '回合超时，请重新连接房间。');
        this.leave(silent);
      }
    }, () => publishSeats(room), this.turnTimeoutMs,
    room.simulationBuild.startsWith('desktop-v1-') && playableSkeleton(room.state.config.templateId, room.state.seats.length));
    room.match = match;
    match.prepareStart();
    publishSeats(room, 'match_started');
    match.start();
  }

  private handle(member: Session, message: ClientNetMessage, waitForOpening: boolean): void {
    if (message.type === 'ping') {
      member.send({ type: 'pong', sentAt: message.sentAt });
      if (member.membership && message.rttMs !== undefined) {
        const { room, player } = member.membership;
        const previous = player.rttMs;
        const rtt = message.rttMs;
        const band = (ms: number) => ms > 220 ? 2 : ms > 120 ? 1 : 0;
        const changed = previous === undefined || band(previous) !== band(rtt) || Math.abs(previous - rtt) >= 20;
        if (room.state.phase !== 'lobby' || changed) player.rttMs = rtt;
        if (room.state.phase === 'lobby' && changed) publishSeats(room);
      }
      return;
    }
    if (message.type === 'create_room' || message.type === 'join_room' || message.type === 'reconnect_room') {
      if (message.protocolVersion !== LOCKSTEP_PROTOCOL_VERSION || !message.simulationBuild) {
        return error(member, 'version_mismatch', '客户端与房间服版本不兼容，请刷新或同步版本。');
      }
      if (message.type === 'reconnect_room') return this.reconnect(member, message, waitForOpening);
      const playerName = message.playerName.trim();
      if (!playerName) return error(member, 'invalid_name', '玩家昵称不能为空。');
      if (message.type === 'create_room') return this.create(member, { ...message, playerName }, message.simulationBuild);
      return this.join(member, { ...message, playerName });
    }
    if (message.type === 'leave_room') return this.leave(member, true);
    if (!member.membership) return error(member, 'not_in_room', '请先加入房间。');
    const { room, player } = member.membership;
    const { seat } = player;
    if (message.type === 'chat') {
      const text = message.text.trim();
      if (!text) return error(member, 'invalid_message', '聊天内容不能为空。');
      const now = performance.now();
      const times = member.chatTimes;
      while (times.length && now - times[0]! >= CHAT_WINDOW_MS) times.shift();
      if (times.length >= CHAT_LIMIT) return error(member, 'CHAT_RATE_LIMIT', '消息发送过快，请稍后再发。');
      times.push(now);
      return broadcast(room, { type: 'chat', seatIndex: seat.seatIndex, senderName: player.name, text });
    }
    if (message.type === 'turn_commands' || message.type === 'hash_report') {
      if (!room.match || room.state.phase !== 'playing') return error(member, 'wrong_phase', '当前没有正在进行的对局。');
      if (message.type === 'hash_report') return reportHash(room, player, message.tick, message.stateHash);
      const issue = room.match.submit(player, message.turn, message.commands);
      if (issue) error(member, issue.code, issue.message);
      return;
    }
    if (message.type !== 'update_seat' && room.state.hostClientId !== player.id) {
      return error(member, 'forbidden', '仅房主可操作。');
    }
    if (message.type === 'set_match_pause' || message.type === 'set_match_speed' || message.type === 'force_ai_takeover') {
      if (!room.match || room.state.phase !== 'playing') return error(member, 'wrong_phase', '当前没有正在进行的对局。');
      if (message.type === 'set_match_pause') return room.match.setHostPaused(message.paused);
      if (message.type === 'set_match_speed') return room.match.setSpeed(message.speed);
      const target = room.state.seats[message.seatIndex];
      if (!target || !room.match.forceTakeover(target)) return error(member, 'invalid_seat', '该席位未在等待重连。');
      return;
    }
    if (room.state.phase !== 'lobby') return error(member, 'wrong_phase', '对局开始后不可更改大厅。');
    if (message.type === 'update_seat') return changeSeat(room, member, player, message);
    if (message.type === 'start_match') return this.start(room, member);
    if (message.type === 'kick_seat' || message.type === 'transfer_host') {
      const target = onlinePlayers(room).find(candidate => candidate.seat.seatIndex === message.seatIndex && candidate !== player);
      if (!target?.session) return error(member, 'invalid_seat', '请选择另一位已连接的真人队员。');
      if (message.type === 'kick_seat') {
        target.session.send({ type: 'kicked', reason: '你已被房主请出房间。' });
        return this.leave(target.session, true);
      }
      room.state.hostClientId = target.id;
    } else if (message.type === 'resize_room') {
      const { seats } = room.state;
      if (seats.slice(message.seatCount).some(s => s.occupant === 'human')) {
        return error(member, 'seat_occupied', '缩减席位将移除真人队员，请先移出该队员。');
      }
      if (!validMap(room.simulationBuild, room.state.config.templateId, message.seatCount)) {
        return error(member, 'invalid_map', '地图不支持所选席位数。');
      }
      seats.splice(message.seatCount);
      while (seats.length < message.seatCount) seats.push(openSeat(seats.length));
    } else {
      if (message.config.templateId !== undefined && !validMap(room.simulationBuild, message.config.templateId, room.state.seats.length)) {
        return error(member, 'invalid_map', '地图模板不存在。');
      }
      if (message.config.allowCoRule === false && onlinePlayers(room).length > room.state.seats.filter(s => s.occupant === 'human').length) {
        return error(member, 'seat_occupied', '同一席位仍有多位玩家。');
      }
      Object.assign(room.state.config, message.config);
      resetGuestReadiness(room);
    }
    publishSeats(room);
  }
}

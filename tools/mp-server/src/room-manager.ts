import { randomInt, randomUUID } from 'node:crypto';
import {
  ClientNetMessageSchema, NetRoomConfigSchema,
  type ClientNetMessage, type NetRoomState, type NetSeatState, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/dist/index.js';

type Send = (message: ServerNetMessage) => void;
type Session = { id: string; send: Send; chatTimes: number[]; membership?: { room: Room; seat: NetSeatState } };
type Room = {
  state: NetRoomState;
  members: Map<number, Session>;
  nextTurn: number;
  submissions: Map<number, SimCommand[]>;
  hashes: Map<number, { values: Map<number, number>; warned: boolean }>;
  timeout?: NodeJS.Timeout;
};

const CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const CHAT_WINDOW_MS = 2_000;
const CHAT_LIMIT = 5;
const civIds = BASE_CONTENT_PACK.civilizations.map((civ) => civ.id);
const maps = new Set(BASE_CONTENT_PACK.mapTemplates.map((template) => template.id));

function error(session: Session, code: string, message: string): void {
  session.send({ type: 'error', code, message });
}

function broadcast(room: Room, message: ServerNetMessage): void {
  for (const member of room.members.values()) member.send(message);
}

function publishSeats(room: Room, type: 'room_state' | 'match_started' = 'room_state'): void {
  for (const [yourSeatIndex, member] of room.members) {
    member.send({ type, room: room.state, yourSeatIndex });
  }
}

function assignSeat(room: Room, seat: NetSeatState, member: Session, name: string): void {
  Object.assign(seat, { occupant: 'human', clientId: member.id, name, ready: false, connected: true });
  member.membership = { room, seat };
  room.members.set(seat.seatIndex, member);
}

function changeSeat(
  room: Room, member: Session, mine: NetSeatState, message: Extract<ClientNetMessage, { type: 'update_seat' }>,
): void {
  const target = room.state.seats[message.seatIndex];
  if (!target) return error(member, 'invalid_seat', '席位不存在。');
  const hostConfiguresBot = member.id === room.state.hostClientId && target.occupant !== 'human';
  if (target !== mine && !hostConfiguresBot) return error(member, 'forbidden', '无权调整这个席位。');
  if (!hostConfiguresBot && (message.occupant !== undefined || message.aiDifficulty !== undefined)) {
    return error(member, 'forbidden', '仅房主可设置空位或电脑席位。');
  }
  if (message.civId !== undefined && !civIds.includes(message.civId)) {
    return error(member, 'invalid_civ', '文明不存在。');
  }
  if (message.civId !== undefined) target.civId = message.civId;
  if (message.team !== undefined) target.team = message.team;
  if (message.aiDifficulty !== undefined) target.aiDifficulty = message.aiDifficulty;
  if (message.occupant !== undefined) {
    target.occupant = message.occupant;
    target.name = message.occupant === 'ai' ? '电脑' : '空位';
  }
  if (target.occupant === 'human' && message.ready !== undefined) target.ready = message.ready;
  publishSeats(room);
}

function reportHash(room: Room, seat: number, tick: number, hash: number): void {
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
  if (report.values.has(seat)) return;
  report.values.set(seat, hash);
  if (!report.warned && [...report.values.values()].some((value) => value !== hash)) {
    report.warned = true;
    broadcast(room, { type: 'desync_detected', tick, hashes: Object.fromEntries(report.values) });
  }
}

export class RoomManager {
  private readonly rooms = new Map<string, Room>();

  constructor(private readonly turnTimeoutMs = 15_000) {}

  connect(send: Send) {
    const session: Session = { id: randomUUID(), send, chatTimes: [] };
    let connected = true;
    send({ type: 'welcome', clientId: session.id, serverVersion: '1' });
    return {
      receive: (text: string): void => {
        if (!connected) return;
        let json: unknown;
        try { json = JSON.parse(text); } catch {
          return error(session, 'invalid_message', '消息不是有效 JSON。');
        }
        const parsed = ClientNetMessageSchema.safeParse(json);
        if (!parsed.success) return error(session, 'invalid_message', '消息不符合联机协议。');
        this.handle(session, parsed.data);
      },
      disconnect: (): void => {
        connected = false;
        this.leave(session);
      },
    };
  }

  close(): void {
    for (const room of this.rooms.values()) {
      clearTimeout(room.timeout);
      for (const member of room.members.values()) member.membership = undefined;
      room.members.clear();
    }
    this.rooms.clear();
  }

  private create(member: Session, message: Extract<ClientNetMessage, { type: 'create_room' }>): void {
    if (member.membership) return error(member, 'already_in_room', '请先离开当前房间。');
    const config = NetRoomConfigSchema.parse({ seed: randomInt(0x80000000), ...message.config });
    if (!maps.has(config.templateId)) return error(member, 'invalid_map', '地图模板不存在。');
    let roomCode: string;
    do {
      roomCode = Array.from({ length: 6 }, () => CODE_ALPHABET[randomInt(CODE_ALPHABET.length)]).join('');
    } while (this.rooms.has(roomCode));
    const seats = Array.from({ length: message.seatCount }, (_, seatIndex): NetSeatState => ({
      seatIndex, occupant: 'open', name: '空位', civId: civIds[seatIndex % civIds.length]!,
      team: seatIndex, aiDifficulty: 'standard', ready: false, connected: false,
    }));
    const room: Room = {
      state: { roomCode, hostClientId: member.id, phase: 'lobby', seats, config },
      members: new Map(), submissions: new Map(), nextTurn: 1, hashes: new Map(),
    };
    this.rooms.set(roomCode, room);
    assignSeat(room, seats[0]!, member, message.playerName);
    publishSeats(room);
  }

  private join(member: Session, message: Extract<ClientNetMessage, { type: 'join_room' }>): void {
    if (member.membership) return error(member, 'already_in_room', '请先离开当前房间。');
    const room = this.rooms.get(message.roomCode.toUpperCase());
    if (!room) return error(member, 'room_not_found', '房间不存在。');
    if (room.state.phase !== 'lobby') return error(member, 'wrong_phase', '对局已开始。');
    const seat = room.state.seats.find((candidate) => candidate.occupant === 'open');
    if (!seat) return error(member, 'room_full', '房间已满。');
    assignSeat(room, seat, member, message.playerName);
    publishSeats(room);
  }

  private leave(member: Session): void {
    if (!member.membership) return;
    const { room, seat } = member.membership;
    member.membership = undefined;
    room.members.delete(seat.seatIndex);
    room.submissions.delete(seat.seatIndex);
    delete seat.clientId;
    seat.connected = false;
    seat.ready = false;
    if (room.members.size === 0) {
      clearTimeout(room.timeout);
      this.rooms.delete(room.state.roomCode);
      return;
    }
    if (room.state.hostClientId === member.id) {
      room.state.hostClientId = room.members.get(Math.min(...room.members.keys()))!.id;
    }
    if (room.state.phase === 'lobby') {
      seat.occupant = 'open';
      seat.name = '空位';
      publishSeats(room);
      return;
    }
    seat.occupant = 'ai';
    broadcast(room, { type: 'player_disconnected', seatIndex: seat.seatIndex, replacedByAI: true });
    publishSeats(room);
    this.advanceIfReady(room);
  }

  private start(room: Room): void {
    for (const seat of room.state.seats) {
      if (seat.occupant === 'open') {
        seat.occupant = 'ai';
        seat.name = '电脑';
      }
    }
    room.state.phase = 'playing';
    publishSeats(room, 'match_started');
    broadcast(room, { type: 'turn_bundle', bundle: { turn: 0, startTick: 0, commands: [] } });
    this.armDeadline(room);
  }

  private armDeadline(room: Room): void {
    clearTimeout(room.timeout);
    room.timeout = setTimeout(() => {
      // Snapshot the missing submissions before a departure can release the barrier.
      const missing = [...room.members].filter(([index]) => !room.submissions.has(index));
      for (const [, member] of missing) {
        error(member, 'turn_timeout', '回合超时，席位已交给电脑。');
        this.leave(member);
      }
    }, this.turnTimeoutMs).unref();
  }

  private advanceIfReady(room: Room): void {
    if (room.members.size === 0 || room.submissions.size !== room.members.size) return;
    const commands = room.state.seats.flatMap((seat) => room.submissions.get(seat.seatIndex) ?? []);
    const turn = room.nextTurn++;
    room.submissions.clear();
    broadcast(room, { type: 'turn_bundle', bundle: { turn, startTick: turn * room.state.config.turnTicks, commands } });
    this.armDeadline(room);
  }

  private handle(member: Session, message: ClientNetMessage): void {
    if (message.type === 'ping') return member.send({ type: 'pong', sentAt: message.sentAt });
    if (message.type === 'create_room') return this.create(member, message);
    if (message.type === 'join_room') return this.join(member, message);
    if (message.type === 'leave_room') return this.leave(member);
    if (!member.membership) return error(member, 'not_in_room', '请先加入房间。');
    const { room, seat } = member.membership;
    if (message.type === 'chat') {
      const text = message.text.trim();
      if (!text) return error(member, 'invalid_message', '聊天内容不能为空。');
      const now = performance.now();
      const times = member.chatTimes;
      while (times.length && now - times[0]! >= CHAT_WINDOW_MS) times.shift();
      if (times.length >= CHAT_LIMIT) return error(member, 'CHAT_RATE_LIMIT', '消息发送过快，请稍后再发。');
      times.push(now);
      return broadcast(room, { type: 'chat', seatIndex: seat.seatIndex, senderName: seat.name, text });
    }
    if (message.type === 'turn_commands' || message.type === 'hash_report') {
      if (room.state.phase !== 'playing') return error(member, 'wrong_phase', '对局尚未开始。');
      if (message.type === 'hash_report') return reportHash(room, seat.seatIndex, message.tick, message.stateHash);
      if (message.turn !== room.nextTurn) return error(member, 'wrong_turn', '指令回合过期或超前。');
      if (room.submissions.has(seat.seatIndex)) return error(member, 'duplicate_turn', '此回合已提交。');
      if (message.commands.some((cmd) => cmd.playerId !== seat.seatIndex)) {
        return error(member, 'invalid_player_id', '指令玩家与发送席位不符。');
      }
      if (message.commands.some((cmd) => cmd.type.startsWith('debug_'))) {
        return error(member, 'forbidden', '联机对局禁用调试指令。');
      }
      room.submissions.set(seat.seatIndex, message.commands);
      return this.advanceIfReady(room);
    }
    if (room.state.phase !== 'lobby') return error(member, 'wrong_phase', '对局开始后不可更改大厅。');
    if (message.type === 'update_seat') return changeSeat(room, member, seat, message);
    if (room.state.hostClientId !== member.id) return error(member, 'forbidden', '仅房主可操作。');
    if (message.type === 'start_match') return this.start(room);
    if (message.config.templateId !== undefined && !maps.has(message.config.templateId)) {
      return error(member, 'invalid_map', '地图模板不存在。');
    }
    Object.assign(room.state.config, message.config);
    for (const other of room.state.seats) if (other !== seat) other.ready = false;
    publishSeats(room);
  }
}

import { randomUUID } from 'node:crypto';
import type { LockstepTurnBundle, NetRoomState, NetSeatState, ServerNetMessage } from '../../../packages/contracts/dist/index.js';
import type { RoomLockstep } from './room-lockstep.js';

export type Send = (message: ServerNetMessage) => void;
type ReplayHeader = Omit<Extract<ServerNetMessage, { type: 'reconnect_snapshot' }>, 'bundles'>;
export type SendReplay = (header: ReplayHeader, turns: Iterable<LockstepTurnBundle>) => void;
export type Session = {
  id: string; send: Send; sendReplay: SendReplay; chatTimes: number[]; membership?: { room: Room; player: Player };
};
export type Player = { id: string; seat: NetSeatState; name: string; ready: boolean; token: string; session?: Session; rttMs?: number };
export type Room = {
  state: NetRoomState;
  simulationBuild: string;
  desktop: boolean;
  players: Map<string, Player>;
  match?: RoomLockstep;
  hashes: Map<number, { values: Map<string, number>; warned: boolean }>;
  emptyDeadline?: NodeJS.Timeout;
  lastLatencyAt?: number;
};

export function onlinePlayers(room: Room): Player[] {
  return [...room.players.values()].filter(player => player.session).sort((a, b) => a.seat.seatIndex - b.seat.seatIndex);
}

function seatLatency(members: Player[]): number | undefined {
  const maximum = Math.max(-1, ...members.map(player => player.rttMs ?? -1));
  return maximum < 0 ? undefined : maximum;
}

export function refreshSeat(room: Room, seat: NetSeatState): void {
  const players = [...room.players.values()].filter(player => player.seat === seat);
  const online = players.filter(player => player.session);
  const primary = room.state.config.allowCoRule ? players[0] : online[0];
  if (primary) {
    seat.clientId = primary.id;
    seat.name = primary.name;
  } else delete seat.clientId;
  seat.connected = online.length > 0;
  seat.ready = room.state.config.allowCoRule
    ? seat.connected && online.every(player => player.ready || player.id === room.state.hostClientId)
    : !!primary?.ready;
  const rtt = seatLatency(online);
  if (rtt === undefined) delete seat.rttMs;
  else seat.rttMs = rtt;
  if (room.state.config.allowCoRule) {
    seat.coRulers = players.map(player => player.id);
    seat.coRulerMembers = players.map(player => ({ clientId: player.id, name: player.name, online: !!player.session, ready: player.ready }));
  } else {
    delete seat.coRulers;
    delete seat.coRulerMembers;
  }
}

export function attach(room: Room, session: Session, player: Player): void {
  player.session = session;
  session.membership = { room, player };
  refreshSeat(room, player.seat);
}

export function assignSeat(room: Room, seat: NetSeatState, session: Session, name: string): void {
  const player: Player = { id: session.id, seat, name, ready: false, token: randomUUID() };
  room.players.set(player.token, player);
  seat.occupant = 'human';
  attach(room, session, player);
}

export function broadcast(room: Room, message: ServerNetMessage): void {
  for (const player of onlinePlayers(room)) player.session?.send(message);
}

export function publishSeats(room: Room, type: 'room_state' | 'match_started' = 'room_state'): void {
  for (const seat of room.state.seats) refreshSeat(room, seat);
  const state = structuredClone(room.state);
  for (const player of onlinePlayers(room)) {
    const yourClientId = room.desktop || room.state.config.allowCoRule ? player.id : undefined;
    player.session?.send({ type, room: state, yourSeatIndex: player.seat.seatIndex, yourClientId, reconnectToken: player.token,
      ...(type === 'match_started' && { initialSeats: room.match!.initialSeats }) });
  }
}

// Only heartbeats drive these updates. No extra room timers and no per-frame roster traffic.
export function recordLatency(room: Room, player: Player, rtt: number): void {
  const band = (ms: number) => ms > 220 ? 2 : ms > 120 ? 1 : 0;
  const previous = player.rttMs;
  if (room.state.phase === 'lobby') {
    if (previous !== undefined && band(previous) === band(rtt) && Math.abs(previous - rtt) < 20) return;
    player.rttMs = rtt;
    publishSeats(room);
    return;
  }
  player.rttMs = rtt;
  if (!room.desktop || room.state.phase !== 'playing') return;
  const now = performance.now();
  if (now - (room.lastLatencyAt ?? -Infinity) < 3_000) return;
  const online = onlinePlayers(room);
  if (!room.state.seats.some(seat => seat.rttMs !== seatLatency(online.filter(peer => peer.seat === seat)))) return;
  room.lastLatencyAt = now;
  room.match?.refreshPauseRemaining();
  publishSeats(room);
}

export function resetGuestReadiness(room: Room): void {
  for (const player of room.players.values()) {
    if (player.id !== room.state.hostClientId) player.ready = false;
  }
}

// V3 is scoped to one ordered connection. All turn and report numbers are
// absolute; dropping a command can never silently renumber a later one.
import type { LockstepTurnBundle, NetSeatState, ServerNetMessage } from '../../../packages/contracts/dist/index.js';
import { decodeClient, encodeServer } from './turn-codec.js';
import { TurnTokens } from './turn-tokens.js';
import { expandSelections } from './turn-selection.js';

type RoomUpdate = Extract<ServerNetMessage, { type: 'room_state' | 'match_started' | 'reconnect_snapshot' }>;
type LiveTurn = Extract<ServerNetMessage, { type: 'turn_bundle' }>;

// RoomLockstep broadcasts a single sealed message to all players. Serialize
// and tokenize it once per frozen opening roster, not once per co-ruler.
// Only retain the latest public turn, never a private update or a replay.
type Broadcast = { tokens: TurnTokens; message?: LiveTurn; text: string };
const openings = new WeakMap<readonly NetSeatState[], Broadcast>();
function opening(seats: readonly NetSeatState[]): Broadcast {
  let shared = openings.get(seats);
  if (!shared) {
    shared = { tokens: new TurnTokens(seats), text: '' };
    openings.set(seats, shared);
  }
  return shared;
}

// First character: tag + 4 bits. Each following printable byte adds 6
// more bits, least significant first. The range is disjoint from h/T/{/p.
function counter(text: string): number {
  if (text.length > 6) throw new Error('oversized turn counter');
  let value = (text.charCodeAt(0) - 33) & 15;
  for (let i = 1, scale = 16; i < text.length; ++i, scale *= 64) {
    const chunk = text.charCodeAt(i) - 33;
    if (chunk < 0 || chunk > 63 || (chunk === 0 && i === text.length - 1)) {
      throw new Error('invalid turn counter');
    }
    value += chunk * scale;
  }
  if (value > 0xffff_ffff) throw new Error('turn counter overflow');
  return value;
}

export class TurnStream {
  private broadcast?: Broadcast;
  private lastHash?: number;
  private roster?: string;

  decode(text: string): unknown {
    const first = text.charCodeAt(0);
    if (first >= 33 && first <= 48) {
      return { type: 'turn_commands', turn: counter(text), commands: [] };
    }
    if (first >= 49 && first <= 64) {
      if (this.lastHash === undefined) throw new Error('no previous checkpoint');
      return { type: 'hash_report', tick: counter(text), stateHash: this.lastHash };
    }
    if (text[0] === 'p') {
      const pair: unknown = JSON.parse(text.slice(1));
      if (!Array.isArray(pair) || pair.length !== 2) return null;
      return { type: 'ping', sentAt: pair[0], rttMs: pair[1] ?? undefined };
    }
    // Only a validated, fixed-width V2 hash can define the reference. It
    // isn't a vote: every report still passes the normal room/author checks.
    const message = decodeClient(text[0] === 'T' ? expandSelections(text) : text, true, true);
    if (text[0] === 'h' && message && typeof message === 'object'
        && 'stateHash' in message && typeof message.stateHash === 'number') {
      this.lastHash = message.stateHash;
    }
    return message;
  }

  encode(message: ServerNetMessage, turns?: Iterable<LockstepTurnBundle>): string {
    if (message.type === 'pong') return 'P' + JSON.stringify(message.sentAt);
    const frame = this.broadcast;
    if (frame && message.type === 'turn_bundle') {
      if (frame.message !== message) {
        frame.text = encodeServer(message, frame.tokens, true);
        frame.message = message;
      }
      return frame.text;
    }
    if (message.type === 'match_started' || message.type === 'reconnect_snapshot') {
      this.broadcast = opening(message.initialSeats ?? message.room.seats);
      this.lastHash = undefined;
      this.roster = this.stableFields(message);
    } else if (message.type === 'room_state') {
      const stable = this.stableFields(message);
      if (this.roster === stable) {
        // All slots, including clears. Never retransmit the private reconnect
        // token or all co-ruler names just to publish a new latency sample.
        return 'L' + JSON.stringify([message.room.roomCode, message.room.seats.map(s => s.rttMs)]);
      }
      this.roster = stable;
    }
    return encodeServer(message, this.broadcast?.tokens, true, turns);
  }

  private stableFields(message: RoomUpdate): string {
    const { room, yourSeatIndex, yourClientId, reconnectToken } = message;
    // Compare the actual serialized values, not a digest or mutable references.
    // Pauses, pipeline depth, credentials and membership changes force a keyframe.
    const seats = room.seats.map(seat => ({ ...seat, rttMs: undefined }));
    return JSON.stringify([{ ...room, seats }, yourSeatIndex, yourClientId, reconnectToken]);
  }
}

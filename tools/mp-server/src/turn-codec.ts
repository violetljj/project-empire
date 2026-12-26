// X-Empire-Turns: 1 is optional and scoped to one socket. Keep every application
// field, including the relay-only prefix. Readers on both sides still validate
// the original commands; format negotiation changes only their representation.
import type { LockstepTurnBundle, ServerNetMessage } from '../../../packages/contracts/dist/index.js';
import { expandSubmission, type TurnTokens } from './turn-tokens.js';
import { packSelections } from './turn-selection.js';
import { TurnHistory } from './turn-history.js';

type RelayRow = LockstepTurnBundle & { systemCommandCount?: number };

function shortClock(ticks?: number): ticks is number {
  return ticks !== undefined && Number.isInteger(ticks) && ticks >= 1 && ticks <= 10;
}

function row(bundle: RelayRow, tokens?: TurnTokens, stream = false): string {
  const { turn, startTick, ticks, systemCommandCount = 0, commands } = bundle;
  if (stream && tokens && shortClock(ticks)) {
    // A..J = 1..10 ticks. Use the fixed-clock identity only when it is
    // exactly true; adaptive turns keep an explicit absolute start tick.
    return String.fromCharCode(64 + ticks) + turn.toString(36)
      + (startTick === turn * ticks ? '' : ':' + startTick.toString(36))
      + (systemCommandCount ? ';' + systemCommandCount.toString(36) : '')
      + (commands.length ? packSelections(tokens.pack(JSON.stringify(commands), true)) : '');
  }
  const text = JSON.stringify([turn, startTick, ticks, systemCommandCount, commands]);
  return tokens ? tokens.pack(text) : text;
}

// One literal dot per *additional* empty turn, only on an unchanged clock.
// Never fold a nonempty turn, even an exact duplicate order. Avoid a peer-
// supplied repetition count or a second materialized list of empty objects.
function streamHistory(lines: string[], turns: Iterable<RelayRow>, tokens: TurnTokens): void {
  const emit = (anchor: RelayRow, idle: number) => lines.push(row(anchor, tokens, true) + '.'.repeat(idle));
  if (turns instanceof TurnHistory) return turns.forEachRun(emit);
  let first: RelayRow | undefined;
  let extra = 0;
  for (const bundle of turns) {
    if (first && !bundle.commands.length && !bundle.systemCommandCount &&
        shortClock(first.ticks) && first.ticks === bundle.ticks &&
        first.turn + extra + 1 === bundle.turn &&
        first.startTick + first.ticks * (extra + 1) === bundle.startTick) {
      extra++;
      continue;
    }
    if (first) emit(first, extra);
    first = bundle;
    extra = 0;
  }
  if (first) emit(first, extra);
}

// A legacy socket still needs one JSON message. Do not retain every
// reconstructed idle object simultaneously just to stringify that array.
export function plainReplay(snapshot: Extract<ServerNetMessage, { type: 'reconnect_snapshot' }>,
    turns: Iterable<RelayRow>): string {
  const head = JSON.stringify({ ...snapshot, bundles: undefined });
  const chunks: string[] = [];
  const page: RelayRow[] = [];
  const flush = () => {
    chunks.push(JSON.stringify(page).slice(1, -1));
    page.length = 0;
  };
  for (const bundle of turns) {
    page.push(bundle);
    if (page.length === 256) flush();
  }
  if (page.length) flush();
  return head.slice(0, -1) + ',"bundles":[' + chunks.join(',') + ']}';
}

export function encodeServer(message: ServerNetMessage, tokens?: TurnTokens, stream = false,
    turns?: Iterable<LockstepTurnBundle>): string {
  switch (message.type) {
    case 'turn_bundle': {
      const encoded = row(message.bundle, tokens, stream);
      return encoded.startsWith('[') ? 'T' + encoded : encoded;
    }
    case 'reconnect_snapshot': {
      // One WebSocket message. JSON strings escape literal newlines, so the
      // receiver can decode each row directly without building a history DOM.
      const lines = ['R' + JSON.stringify({ ...message, bundles: [] })];
      const history = turns ?? message.bundles;
      if (stream && tokens) streamHistory(lines, history, tokens);
      else for (const bundle of history) lines.push(row(bundle, tokens));
      return lines.join('\n');
    }
    default: return JSON.stringify(message);
  }
}

export function decodeClient(text: string, packed = false, stream = false): unknown {
  const tag = text[0];
  if (packed && tag === 'h') {
    // Lowercase hex tick, then exactly eight digits of the u32 state hash.
    if (!/^h[0-9a-f]{9,16}$/.test(text)) return null;
    return { type: 'hash_report', tick: Number.parseInt(text.slice(1, -8), 16), stateHash: Number.parseInt(text.slice(-8), 16) };
  }
  if (tag !== 'T' && tag !== 'H') return JSON.parse(text);
  if (packed && tag === 'T') text = expandSubmission(text, stream);
  const row: unknown = JSON.parse(text.slice(1));
  if (!Array.isArray(row) || row.length !== 2) return null;
  // RoomManager runs the SAME ClientNetMessageSchema and seat checks after this.
  return tag === 'T' ? { type: 'turn_commands', turn: row[0], commands: row[1] }
    : { type: 'hash_report', tick: row[0], stateHash: row[1] };
}

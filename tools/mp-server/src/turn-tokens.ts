import type { NetSeatState } from '../../../packages/contracts/dist/index.js';
import tokens from './turn-tokens-v2.json' with { type: 'json' };
import extended from './turn-tokens-v3.json' with { type: 'json' };
import { MAX_MESSAGE_BYTES } from './ws-frames.js';

// V2 is byte-for-byte reversible shorthand for V1 rows. Compact JSON emits
// no literal C0 controls, even inside strings. Keep the table immutable across
// versions: it is also embedded by empire-net. No state depends on prior turns.
const codes = new Map<string, string>();
for (const [index, literal] of tokens.entries()) {
  if (literal) codes.set(literal, String.fromCharCode(index));
}
// Stream-only lexical extension. Match longer fragments (e.g. whole
// key-value pairs) first. Never infer a command variant or skip validation.
const extra = new Map<string, string>(extended.map((s, i) => [s, '\0' + String.fromCharCode(i + 33)] as const));
function matcher(book: Map<string, string>) {
  const fragments = [...book.keys()].map(s => s.replace(/[.*+?^$\{\}()|[\]\\]/g, '\\$&'));
  return new RegExp([',"clientId":"[a-zA-Z0-9_-]{1,64}"', ...fragments].join('|'), 'g');
}
const match = matcher(codes);
const streamMatch = matcher(new Map([...extra, ...codes]));

// Server-to-client only. The compact author byte indexes the frozen opening
// roster, never the current connection IDs. Unknown IDs remain literal.
export class TurnTokens {
  private readonly authors = new Map<string, string>();
  constructor(seats: readonly NetSeatState[] = []) {
    const ids = seats.flatMap(s => [...(s.clientId ? [s.clientId] : []), ...s.coRulers ?? []]);
    for (const [index, id] of ids.slice(0, 94).entries()) {
      this.authors.set(',"clientId":"' + id + '"', '\x01' + String.fromCharCode(33 + index));
    }
  }
  pack(row: string, stream = false): string {
    return row.replace(stream ? streamMatch : match, key =>
      codes.get(key) ?? this.authors.get(key) ?? (stream ? extra.get(key) : undefined) ?? key);
  }
}

// Clients cannot send roster references. Enforce the same pre-compression
// limit before allocating the expanded payload. One pass, no nested tokens.
export function expandSubmission(text: string, stream = false): string {
  let bytes = Buffer.byteLength(text);
  let start = 0;
  let expanded = '';
  for (let i = 0; i < text.length; ++i) {
    const code = text.charCodeAt(i);
    if (code >= 32) continue;
    const pair = code === 0 && stream;
    const literal = pair ? extended[text.charCodeAt(i + 1) - 33] : tokens[code];
    if (!literal) throw new Error('invalid turn token');
    bytes += literal.length - (pair ? 2 : 1);
    if (bytes > MAX_MESSAGE_BYTES) throw new Error('oversized turn submission');
    expanded += text.slice(start, i) + literal;
    if (pair) ++i;
    start = i + 1;
  }
  return expanded + text.slice(start);
}

// V3 extends V2's entityIds token (06) with an optional compact array:
// TAB, signed deltas in selection order, '~'. No sorting or cross-turn
// dictionary. Descending IDs, gaps and duplicates all round-trip.
import { MAX_MESSAGE_BYTES } from './ws-frames.js';

const limit = 1024; // SimCommandSchema.entityIds

export function packSelections(text: string): string {
  return text.replace(/\x06\[([0-9]+,[0-9,]+)\]/g, (original: string, body: string) => {
    if (body.length > 11 * limit) return original;
    const ids = body.split(',');
    if (ids.length > limit) return original;
    let previous = 0, encoded = '\x06\t';
    for (const number of ids) {
      const id = Number(number);
      if (id <= 0 || id > 0xffff_ffff || String(id) !== number) return original;
      const difference = id - previous;
      previous = id;
      // Up to 33 bits. JS bitwise operators would truncate the sign or MSB.
      let value = difference < 0 ? -2 * difference - 1 : 2 * difference;
      while (value >= 32) {
        encoded += String.fromCharCode(65 + value % 32);
        value = Math.floor(value / 32);
      }
      encoded += String.fromCharCode(33 + value);
    }
    return encoded.length + 1 < original.length ? encoded + '~' : original;
  });
}

function decodeGroup(text: string, start: number, end: number): string {
  if (end <= start || end - start > 7 * limit) throw new Error('missing or oversized selection');
  const ids: number[] = [];
  let previous = 0, value = 0, scale = 1;
  for (let i = start; i < end; ++i) {
    const digit = text.charCodeAt(i) - 33;
    if (digit < 0 || digit > 63 || scale > 2 ** 30) throw new Error('invalid selection digit');
    value += (digit % 32) * scale;
    if (digit >= 32) {
      scale *= 32;
      continue;
    }
    if (scale !== 1 && digit === 0) throw new Error('noncanonical selection');
    previous += value % 2 === 0 ? value / 2 : -(value + 1) / 2;
    if (previous <= 0 || previous > 0xffff_ffff || ids.length >= limit) throw new Error('invalid selection');
    ids.push(previous);
    value = 0;
    scale = 1;
  }
  if (scale !== 1) throw new Error('incomplete selection');
  return '[' + ids.join(',') + ']';
}

export function expandSelections(text: string): string {
  if (!text.includes('\x06\t')) return text;
  let bytes = Buffer.byteLength(text);
  let start = 0, expanded = '';
  for (;;) {
    const marker = text.indexOf('\x06\t', start);
    if (marker < 0) return expanded + text.slice(start);
    const end = text.indexOf('~', marker + 2);
    const array = decodeGroup(text, marker + 2, end);
    const extra = array.length - (end - marker);
    bytes += extra;
    if (extra <= 0 || bytes > MAX_MESSAGE_BYTES) throw new Error('oversized selection expansion');
    expanded += text.slice(start, marker + 1) + array;
    start = end + 1;
  }
}

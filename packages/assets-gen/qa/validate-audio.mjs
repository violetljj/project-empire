import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const audioRoot = fileURLToPath(new URL('../../../crates/empire-client/assets/audio/', import.meta.url));

export async function audioRegistry() {
  const [cueSheet, manifest] = await Promise.all(['music/cues.json', 'manifest.json'].map(async file =>
    JSON.parse(await readFile(path.join(audioRoot, file), 'utf8'))));
  const registry = new Map();
  for (const cue of cueSheet.cues) {
    if (registry.has(cue.id)) throw new Error(`Duplicate audio ID: ${cue.id}`);
    registry.set(cue.id, { files: [cue.file], loop: cue.loop, start: cue.loopStartSample, end: cue.loopEndSample });
  }
  for (const [id, event] of Object.entries(manifest.events)) {
    if (registry.has(id)) throw new Error(`Duplicate audio ID: ${id}`);
    registry.set(id, { files: event.variants, loop: event.loop });
  }
  return registry;
}

// Ogg uses a non-reflected CRC, with the four checksum bytes treated as zero.
const crcTable = Uint32Array.from({ length: 256 }, (_, index) => {
  let crc = index << 24;
  for (let bit = 0; bit < 8; bit++) crc = (crc << 1) ^ (crc < 0 ? 0x04c11db7 : 0);
  return crc;
});

function checksum(bytes, start, end) {
  let crc = 0;
  for (let i = start; i < end; i++) {
    const octet = i >= start + 22 && i < start + 26 ? 0 : bytes[i];
    crc = (crc << 8) ^ crcTable[(crc >>> 24) ^ octet];
  }
  return crc >>> 0;
}

export function inspectAudio(bytes) {
  let offset = 0, sequence = 0, serial, packet = 0, continued = false, packetSize = 0;
  let lastPosition = 0n, frames, channels, largestBlock;
  const headerParts = [];
  while (offset < bytes.length) {
    if (offset + 27 > bytes.length || bytes.toString('latin1', offset, offset + 5) !== 'OggS\0') {
      throw new Error(`Invalid or truncated Ogg page at byte ${offset}`);
    }
    const flags = bytes[offset + 5];
    const stream = bytes.readUInt32LE(offset + 14);
    const first = sequence === 0;
    if (first) serial = stream;
    if (bytes.readUInt32LE(offset + 18) !== sequence || stream !== serial ||
        ((flags & 2) !== 0) !== first || ((flags & 1) !== 0) !== continued || (flags & ~7)) {
      throw new Error(`Invalid logical stream, sequence or packet continuation on Ogg page ${sequence}`);
    }
    const tableStart = offset + 27, payload = tableStart + bytes[offset + 26];
    if (payload > bytes.length) throw new Error('Truncated Ogg segment table');
    const lacing = bytes.subarray(tableStart, payload);
    let end = payload;
    for (const size of lacing) end += size;
    if (end > bytes.length || checksum(bytes, offset, end) !== bytes.readUInt32LE(offset + 22)) {
      throw new Error(`Truncated payload or CRC mismatch on Ogg page ${sequence}`);
    }
    let cursor = payload;
    for (const size of lacing) {
      if (packet < 3) headerParts.push(bytes.subarray(cursor, cursor + size));
      else if (!packetSize && size && (bytes[cursor] & 1)) throw new Error('Expected Vorbis audio packet');
      packetSize += size;
      cursor += size;
      continued = size === 255;
      if (continued) continue;
      if (packet < 3) {
        const header = Buffer.concat(headerParts, packetSize);
        headerParts.length = 0;
        if (header.length < 7 || header[0] !== 2 * packet + 1 || header.toString('ascii', 1, 7) !== 'vorbis') {
          throw new Error('Missing or misordered Vorbis headers');
        }
        if (packet === 0) {
          if (header.length !== 30 || header.readUInt32LE(7) !== 0 || header.readUInt32LE(12) !== 48000 ||
              ![1, 2].includes(header[11]) || header[29] !== 1) throw new Error('Expected 48 kHz mono/stereo Vorbis');
          const small = header[28] & 15, large = header[28] >>> 4;
          if (small < 6 || small > large || large > 13) throw new Error('Invalid Vorbis block size');
          largestBlock = 2 ** large;
          channels = header[11];
        }
      } else if (!packetSize) {
        throw new Error('Empty Vorbis audio packet');
      }
      packet++;
      packetSize = 0;
    }
    const position = bytes.readBigInt64LE(offset + 6);
    if (position !== -1n) {
      if (position < lastPosition) throw new Error('Ogg PCM granule position moves backwards');
      lastPosition = position;
    }
    if (flags & 4) {
      if (continued || end !== bytes.length || position <= 0n || position > BigInt(Number.MAX_SAFE_INTEGER)) {
        throw new Error('Invalid end-of-stream page or PCM frame count');
      }
      frames = Number(position);
    }
    offset = end;
    sequence++;
  }
  if (!frames || packet < 4) throw new Error('No final Vorbis EOS or no audio packets');
  // Overlapping Vorbis windows yield at most half a large block per packet.
  if (frames > (packet - 3) * largestBlock / 2) throw new Error('EOS duration exceeds the available audio packets');
  return { frames, channels };
}

async function inspectVariant(file, entry) {
  if (typeof file !== 'string' || path.isAbsolute(file) || path.extname(file).toLowerCase() !== '.ogg') {
    throw new Error('Expected a relative Ogg asset path');
  }
  const resolved = path.resolve(audioRoot, file), rel = path.relative(audioRoot, resolved);
  if (rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel)) throw new Error('Asset path escapes audio root');
  const { frames, channels } = inspectAudio(await readFile(resolved));
  // Both cue markers are optional in empire-audio. A missing marker denotes
  // the clip boundary, and an intentional loop can end before the EOS granule.
  const start = entry.start ?? 0, end = entry.end ?? frames;
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 0 || start >= end || end > frames) {
    throw new Error(`Invalid sample range [${start}, ${end}) for ${frames} PCM frames`);
  }
  return `${channels}ch, ${frames} frames`;
}

export async function validateAudio(registry, ids, quiet) {
  let failures = 0, files = 0;
  for (const id of ids) {
    const entry = registry.get(id);
    if (typeof entry.loop !== 'boolean' || !Array.isArray(entry.files) || !entry.files.length) {
      console.error(`[audio] ${id}: missing variants or invalid loop flag`);
      failures++;
      continue;
    }
    for (const file of entry.files) {
      try {
        const info = await inspectVariant(file, entry);
        if (!quiet) console.log(`[audio] ${id}: ${file} (${info})`);
        files++;
      } catch (error) {
        console.error(`[audio] ${id} (${file}): ${error.message}`);
        failures++;
      }
    }
  }
  console.log(`[audio] ${files} Ogg file(s) passed; ${failures} failure(s)`);
  return Number(failures > 0);
}

import type { ReplayDocument } from '@empire/contracts';

const GZIP_PREFIX = 'empire:gzip:1:';
const JSON_TYPE = 'application/json';
const GZIP_TYPE = 'application/gzip';

/** Serialize the two unbounded log arrays in small chunks with stream backpressure. */
function* jsonChunks(document: ReplayDocument): Generator<string> {
  const { commandLog, checksums, ...header } = document;
  let part = JSON.stringify(header).slice(0, -1);
  for (const [key, entries] of [['commandLog', commandLog], ['checksums', checksums]] as const) {
    part += `,"${key}":[`;
    for (let i = 0; i < entries.length; i++) {
      if (i) part += ',';
      part += JSON.stringify(entries[i]);
      if (part.length >= 32_768) { yield part; part = ''; }
    }
    part += ']';
  }
  yield part + '}';
}

export async function replayFile(document: ReplayDocument, forceJson = false): Promise<Blob> {
  let plain: string | undefined;
  if (document.commandLog.length + document.checksums.length < 512) {
    plain = JSON.stringify(document);
    if (plain.length < 65_536) return new Blob([plain], { type: JSON_TYPE });
  }
  if (forceJson || typeof CompressionStream === 'undefined') {
    return new Blob(plain === undefined ? [...jsonChunks(document)] : [plain], { type: JSON_TYPE });
  }
  const chunks = plain === undefined ? jsonChunks(document) : [plain].values();
  const encoder = new TextEncoder();
  const input = new ReadableStream<Uint8Array<ArrayBuffer>>({
    pull(controller) {
      const next = chunks.next();
      if (next.done) controller.close();
      else controller.enqueue(encoder.encode(next.value));
    },
  });
  const compressed = await new Response(input.pipeThrough(new CompressionStream('gzip'))).blob();
  return compressed.slice(0, compressed.size, GZIP_TYPE);
}

export async function readReplayFile(blob: Blob): Promise<string> {
  const magic = new Uint8Array(await blob.slice(0, 2).arrayBuffer());
  if (magic[0] !== 0x1f || magic[1] !== 0x8b) return blob.text();
  if (typeof DecompressionStream !== 'undefined') {
    return new Response(blob.stream().pipeThrough(new DecompressionStream('gzip'))).text();
  }
  const { gunzipSync } = await import('three/examples/jsm/libs/fflate.module.js');
  return new TextDecoder().decode(gunzipSync(new Uint8Array(await blob.arrayBuffer())));
}

/** Storage adapters also support localStorage, whose values must be strings. */
export async function encodeReplayRecord(document: ReplayDocument): Promise<string> {
  const file = await replayFile(document);
  if (file.type !== GZIP_TYPE) return file.text();
  const bytes = new Uint8Array(await file.arrayBuffer());
  const parts: string[] = [];
  // Each chunk except the last contains a multiple of three bytes: no internal padding.
  for (let i = 0; i < bytes.length; i += 24_576) {
    parts.push(btoa(String.fromCharCode(...bytes.subarray(i, i + 24_576))));
  }
  return GZIP_PREFIX + parts.join('');
}

export async function decodeReplayRecord(record: string): Promise<string> {
  if (!record.startsWith(GZIP_PREFIX)) return record;
  const binary = atob(record.slice(GZIP_PREFIX.length));
  const bytes = Uint8Array.from(binary, c => c.charCodeAt(0));
  return readReplayFile(new Blob([bytes]));
}

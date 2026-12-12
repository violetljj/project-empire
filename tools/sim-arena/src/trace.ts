import { createHash } from 'node:crypto';
import { closeSync, fstatSync, openSync, readFileSync, readSync, writeFileSync } from 'node:fs';
import { parse, resolve } from 'node:path';
import { gzipSync, gunzipSync } from 'node:zlib';
import type { ArenaReport } from './report.js';
import type { TelemetryResult } from './telemetry.js';

export type SamplePolicy = 'all' | 'final' | 'compact';
type Sample = TelemetryResult['samples'][number];
type Entry = ArenaReport['matches'][number];
interface Span { offset: number; length: number; sha256: string }
interface Block { start: number; end: number; data: Uint8Array }
interface SampleSpan extends Span { start: number; end: number }
interface FixtureSpan extends Span { prefix: Span; blocks: SampleSpan[] }
interface TraceIndex { version: 1; header: Span; fixtures: FixtureSpan[]; footer: Span }

export function timingPath(filename: string): string {
  const { dir, name } = parse(resolve(filename));
  return resolve(dir, `${name}.timing.json`);
}

// RFC 1952: concatenated gzip members decompress into ONE ordinary v1 JSON
// report. Keep only compressed blocks across worker messages, even at 20 Hz.
export class PackedSamples {
  private readonly blocks: Block[] = [];
  private text = '';
  private start = 0;
  private end = 0;

  push(sample: Sample): void {
    if (!this.text) this.start = sample.tick;
    this.end = sample.tick;
    if (this.text || this.blocks.length) this.text += ',';
    this.text += JSON.stringify(sample);
    if (this.text.length >= 256 * 1024) this.flush();
  }

  private flush(): void {
    // Copy only used bytes: zlib's final buffer may share a larger slab.
    this.blocks.push({ start: this.start, end: this.end, data: new Uint8Array(gzipSync(this.text)) });
    this.text = '';
  }

  finish(): Block[] {
    if (this.text) this.flush();
    return this.blocks;
  }
}

function blocksOf(telemetry: TelemetryResult) {
  if (telemetry.packed) return telemetry.packed;
  const packed = new PackedSamples();
  for (const sample of telemetry.samples) packed.push(sample);
  return packed.finish();
}

const samplePrefix = ',"telemetry":{"samples":[';

export function writeTrace(path: string, report: ArenaReport) {
  const { matches, ...header } = report;
  const fd = openSync(path, 'wx');
  const hash = createHash('sha256');
  let position = 0;
  function append(data: Uint8Array, fixture?: ReturnType<typeof createHash>): Span {
    const offset = position;
    writeFileSync(fd, data);
    position += data.byteLength;
    hash.update(data);
    fixture?.update(data);
    return { offset, length: data.byteLength, sha256: createHash('sha256').update(data).digest('hex') };
  }
  function appendFixture({ telemetry, ...head }: Entry, i: number): FixtureSpan {
    const offset = position, digest = createHash('sha256');
    const prefix = append(gzipSync((i ? ',' : '') + JSON.stringify(head).slice(0, -1) + samplePrefix), digest);
    const blocks = blocksOf(telemetry).map(({ data, start, end }) => ({ ...append(data, digest), start, end }));
    append(gzipSync('],"players":' + JSON.stringify(telemetry.players) + '}}'), digest);
    return { offset, length: position - offset, sha256: digest.digest('hex'), prefix, blocks };
  }
  try {
    const traceIndex: TraceIndex = {
      version: 1,
      header: append(gzipSync(JSON.stringify(header).slice(0, -1) + ',"matches":[')),
      fixtures: matches.map(appendFixture),
      footer: append(gzipSync(']}\n')),
    };
    return { traceIndex, reportSha256: hash.digest('hex') };
  } finally { closeSync(fd); }
}

function indexOf(timing: unknown): TraceIndex {
  const index = (timing as { traceIndex?: TraceIndex } | null)?.traceIndex;
  if (index?.version !== 1 || !Array.isArray(index.fixtures)) throw new Error('Missing compact report index');
  return index;
}

function readMember(fd: number, size: number, span: Span, total?: ReturnType<typeof createHash>): string {
  if (!span || !Number.isSafeInteger(span.offset) || span.offset < 0 || !Number.isSafeInteger(span.length)
      || span.length < 1 || span.offset + span.length > size) throw new Error('Invalid compact report range');
  const data = Buffer.allocUnsafe(span.length);
  for (let pos = 0; pos < data.length;) {
    const n = readSync(fd, data, pos, data.length - pos, span.offset + pos);
    if (!n) throw new Error('Truncated compact report');
    pos += n;
  }
  if (createHash('sha256').update(data).digest('hex') !== span.sha256) throw new Error('Report range does not match its timing index');
  total?.update(data);
  return gunzipSync(data).toString('utf8');
}

function decodeFixture(text: string, index: number): Entry {
  if (index !== 0 && text[0] !== ',') throw new Error('Missing fixture separator');
  const match: Entry = JSON.parse(index ? text.slice(1) : text);
  if (match.index !== index || !Array.isArray(match.telemetry?.samples)) throw new Error('Unexpected fixture in report');
  return match;
}

/** Only a selected fixture is authenticated and decoded. Not a whole-report check. */
export function extractFixture(path: string, companion: string, index: number): Entry {
  const entry = indexOf(JSON.parse(readFileSync(companion, 'utf8'))).fixtures[index];
  if (!entry) throw new Error('Fixture outside compact report: ' + index);
  const fd = openSync(path, 'r');
  try { return decodeFixture(readMember(fd, fstatSync(fd).size, entry), index); }
  finally { closeSync(fd); }
}

/** The sidecar has two levels: a fixture, then blocks ordered by game tick.
 * Authenticate the selected bytes, not unrelated matches, and never interpolate. */
export function extractSample(path: string, companion: string, index: number, tick: number) {
  const row = indexOf(JSON.parse(readFileSync(companion, 'utf8'))).fixtures[index];
  if (!row || !Array.isArray(row.blocks)) throw new Error('Fixture outside compact report: ' + index);
  let lo = 0, hi = row.blocks.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (row.blocks[mid]!.end < tick) lo = mid + 1;
    else hi = mid;
  }
  const chunk = row.blocks[lo];
  if (!chunk || tick < chunk.start) throw new Error('No recorded sample at tick ' + tick);
  const fd = openSync(path, 'r');
  try {
    const size = fstatSync(fd).size;
    const prefix = readMember(fd, size, row.prefix);
    if (!prefix.endsWith(samplePrefix) || chunk.offset < row.offset + row.prefix.length ||
        chunk.offset + chunk.length > row.offset + row.length) throw new Error('Invalid sample index');
    const head = decodeFixture(prefix + ']}}', index);
    const text = readMember(fd, size, chunk);
    const samples: Sample[] = JSON.parse('[' + (lo ? text.slice(1) : text) + ']');
    const sample = samples.find(s => s.tick === tick);
    if (!sample) throw new Error('No recorded sample at tick ' + tick);
    return { index, fixtureKey: head.fixtureKey, sample };
  } finally { closeSync(fd); }
}

/** Compare aggregates without expanding every telemetry timeline at the same time. */
export function traceBaseline(path: string, timing: unknown) {
  const index = indexOf(timing);
  const hash = createHash('sha256');
  const fd = openSync(path, 'r');
  try {
    const size = fstatSync(fd).size;
    let position = 0;
    const read = (span: Span) => {
      if (position !== span?.offset) throw new Error('Non-contiguous compact report index');
      const result = readMember(fd, size, span, hash);
      position += span.length;
      return result;
    };
    const header = read(index.header);
    const matches = index.fixtures.map((span, i) => {
      const { telemetry, ...match } = decodeFixture(read(span), i);
      return match;
    });
    const footer = read(index.footer);
    if (position !== size || !header.endsWith('"matches":[') || footer !== ']}\n') throw new Error('Invalid compact report boundaries');
    return { baseline: { ...JSON.parse(header + footer), matches }, digest: hash.digest('hex') };
  } finally { closeSync(fd); }
}

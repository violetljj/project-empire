import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { parseArgs, promisify } from 'node:util';
import { gunzip } from 'node:zlib';
import type { SimEngine } from '../../../packages/sim/dist/index.js';
import { hex, stateDiff } from './diff.js';
import type { Recording, verify } from './playback.js';

const usage = [
  'pnpm replay:doctor --self-test',
  'pnpm replay:doctor --file <replay.json> [--emit-test <out.test.ts>]',
  'pnpm replay:doctor --file <replay.json> --summary',
  'pnpm replay:doctor --compare <replayA.json> <replayB.json>',
].join('\n');

async function load<T>(path: string, decode: (input: unknown) => T): Promise<T> {
  try {
    const bytes = await readFile(path);
    const content = bytes[0] === 0x1f && bytes[1] === 0x8b ? await promisify(gunzip)(bytes) : bytes;
    return decode(JSON.parse(content.toString('utf8').replace(/^\uFEFF/, '')));
  }
  catch (error) { throw new Error(path + ': ' + (error instanceof Error ? error.message : String(error))); }
}

function reportCheck(rec: Recording, label: string, { checked, mismatches, first }: ReturnType<typeof verify>) {
  console.log(label + ' · ' + (checked - mismatches) + '/' + checked + ' checksums match; last recorded tick ' + rec.lastTick);
  if (!checked) console.error('No recorded checksums. Integrity cannot be verified.');
  if (first) {
    console.error('First failed checkpoint at tick ' + first.tick + ': expected ' + hex(first.stateHash) + ', replayed ' + hex(first.actual));
    console.error(first.previous === undefined ? 'No earlier matching checkpoint.' : 'Previous matching checkpoint: ' + first.previous);
  }
  return { ok: checked > 0 && !mismatches, first };
}

function resources(engine: SimEngine, label: string) {
  const lines: string[] = [];
  for (const p of engine.players.values()) lines.push('  ' + label + ' player[' + p.playerId + '].resources ' + JSON.stringify(p.resources));
  return lines;
}

function checkpointContext(engine: SimEngine, rec: Recording, tick: number, previous = -1) {
  const lines = resources(engine, 'replayed');
  const ids = new Set<number>();
  const recent = [...rec.orders.keys()].filter(t => t > previous && t <= tick).sort((a, b) => b - a);
  for (const t of recent) {
    for (const cmd of rec.orders.get(t)!) {
      for (const key of ['entityIds', 'builderIds', 'buildingIds', 'buildingId', 'targetEntityId', 'resourceEntityId'] as const) {
        if (!(key in cmd)) continue;
        const value: unknown = Reflect.get(cmd, key);
        if (typeof value === 'number') ids.add(value);
        else if (Array.isArray(value)) for (const id of value) ids.add(id);
      }
    }
    if (ids.size >= 6) break;
  }
  for (const id of [...ids].slice(0, 6)) {
    const e = engine.entities.get(id);
    if (e) lines.push('  replayed entity[' + id + ' ' + e.defId + '] (referenced by a recorded order) '
      + JSON.stringify({ x: e.x, y: e.y, hp: e.hp, action: e.action, carryAmount: e.carryAmount }));
  }
  return lines;
}

async function main() {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: {
    'self-test': { type: 'boolean' }, file: { type: 'string' }, compare: { type: 'string' },
    'emit-test': { type: 'string' }, summary: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) { console.log(usage); return; }
  if (process.argv.length === 2) values['self-test'] = true;
  if ([values['self-test'], values.file, values.compare].filter(Boolean).length !== 1 ||
      positionals.length !== (values.compare ? 1 : 0) || (values['emit-test'] !== undefined && !values.file)
      || (values.summary && (!values.file || values['emit-test'] !== undefined))) throw new Error(usage);
  if (values.summary && values.file) {
    const { summarizeReplay } = await import('./summary.js');
    console.log(await load(values.file, summarizeReplay));
    return;
  }
  if (values['self-test']) {
    const { selfTest } = await import('./self-test.js');
    selfTest();
    return;
  }
  const { compare, firstChangedOrder, inspectRecording, prepareCompatible } = await import('./playback.js');
  if (values.file) {
    let context: string[] = [];
    const { rec, verified } = await load(values.file, input => inspectRecording(input, (...args) => {
      context = checkpointContext(...args);
    }));
    const check = reportCheck(rec, values.file, verified);
    if (check.first) {
      for (const line of context) console.log(line);
      console.error('Replay v1 stores hashes, not historical fields. Use --compare with a reference recording to locate the exact tick and field diff.');
    }
    if (values['emit-test'] !== undefined) {
      if (!values['emit-test']) throw new Error('--emit-test requires a file path');
      const { emitTest } = await import('./emit-test.js');
      await emitTest(rec.doc, values['emit-test']);
      console.log('Vitest regression written to ' + resolve(values['emit-test']));
    }
    if (!check.ok) process.exitCode = 1;
    return;
  }
  const [a, b] = await Promise.all([load(values.compare!, prepareCompatible), load(positionals[0]!, prepareCompatible)]);
  const { verifiedA, verifiedB, split } = compare(a, b);
  const left = reportCheck(a, 'A', verifiedA), right = reportCheck(b, 'B', verifiedB);
  const order = firstChangedOrder(a, b);
  if (order) {
    const describe = (cmd: typeof order.left) => cmd ? JSON.stringify(cmd).slice(0, 400) : '<absent>';
    console.log(`First input difference at tick ${order.tick}, slot ${order.slot} (not necessarily causal): `
      + `A=${describe(order.left)} B=${describe(order.right)}`);
  }
  if (split) {
    console.error('First ' + (split.initial ? 'initial-state divergence before command tick ' : 'state divergence after command tick ')
      + split.tick + ': A=' + hex(split.leftHash) + ' B=' + hex(split.rightHash));
    if (split.reproduced) {
      for (const line of [...resources(split.left, 'A'), ...resources(split.right, 'B')]) console.log(line);
      for (const line of stateDiff(split.left, split.right)) console.log('  ' + line);
    } else console.error('A diagnostic rerun changed the hashes again; the observed field differences are not reproducible.');
  } else {
    const end = Math.min(a.lastTick, b.lastTick);
    console.log(end >= 0 ? 'No reconstructed stateHash divergence through recorded tick ' + end + '.' : 'No common recorded steps.');
    if (!left.ok || !right.ok) console.error('Stored checksum evidence cannot supply missing reference fields.');
  }
  if (a.lastTick !== b.lastTick) console.error('Recorded coverage differs: A ends at ' + a.lastTick + ', B ends at ' + b.lastTick + '.');
  if (split || !left.ok || !right.ok || a.lastTick !== b.lastTick) process.exitCode = 1;
}

main().catch((error: unknown) => {
  console.error('[replay:doctor] ' + (error instanceof Error ? error.message : String(error)));
  process.exitCode = 1;
});

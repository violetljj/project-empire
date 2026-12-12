import { readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { sha256 } from './fixed-rules-fixtures.mjs';

// A local receipt is an optimization, not a trust anchor or a new test run. Only
// the explicit --reuse-passed path reads receipts. The merge gate always replays.
export function receiptKey(engine, registry, entry, everyTick, runner) {
  return sha256(JSON.stringify([engine, registry, entry, everyTick, runner,
    process.platform, process.arch, process.version]));
}

export function readReceipt(path, key, entry, checks) {
  let bytes;
  try {
    bytes = readFileSync(path, 'utf8');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    return;
  }
  try {
    const { record, digest } = JSON.parse(bytes);
    if (record.key !== key) return;
    if (sha256(JSON.stringify(record)) !== digest || record.id !== entry.id
        || record.hashChecks !== checks || record.finalHash !== entry.finalHash
        || record.ticks !== entry.ticks || record.passed !== true) {
      throw new Error('invalid proof');
    }
    return { id: entry.id, suite: entry.suite, ticks: entry.ticks, matched: true, reused: true,
      hashChecks: checks, finalHash: entry.finalHash, source: record.source, elapsedMs: 0 };
  } catch (error) {
    console.warn(`[fixed-rules] Ignoring damaged receipt ${path}: ${error.message}`);
  }
}

export function saveReceipt(path, key, checked, logs, scratch) {
  const { id, ticks, hashChecks, finalHash, matched, code } = checked;
  const record = { key, id, ticks, hashChecks, finalHash, passed: matched && code === 0,
    source: join(logs, id + '.log') };
  const temp = join(scratch, id + '.receipt');
  writeFileSync(temp, JSON.stringify({ record, digest: sha256(JSON.stringify(record)) }));
  renameSync(temp, path);
}

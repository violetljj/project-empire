// Explicit version pin for a tuning session. Never infer a runner from
// --reuse-from, --out or another project's writable report directory.
import { createHash } from 'node:crypto';
import { mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { queueJob } from '../job-lock/run.mjs';
import { inheritedLease } from '../job-lock/queue.mjs';

export async function prepare(root, dir, pgo = false) {
  if (inheritedLease()) throw Error('Invoke --prepare directly to queue the build');
  const directory = resolve(root, dir);
  mkdirSync(directory, { recursive: true });
  if (readdirSync(directory).length) throw Error('--prepare needs an empty directory');
  if (pgo) return (await import('./tune.mjs')).prepareTuned(directory);
  const entry = fileURLToPath(new URL('../job-lock/native.mjs', import.meta.url));
  return queueJob('arena-build', [process.execPath, entry, 'arena', directory], {
    cwd: root, resource: 'compile', threads: 8, outputs: [directory],
  });
}

export function prepared(root, dir) {
  const directory = resolve(root, dir);
  const record = JSON.parse(readFileSync(resolve(directory, 'build.json'), 'utf8'));
  const binary = resolve(directory, 'empire-sim-arena.exe');
  if (record.kind !== 'arena' || record.binary !== binary ||
      createHash('sha256').update(readFileSync(binary)).digest('hex') !== record.engine) {
    throw Error('Prepared arena binary or manifest changed: ' + directory);
  }
  if (record.registrySha256 !== undefined && !/^[a-f0-9]{64}$/.test(record.registrySha256)) {
    throw Error('Invalid prepared registry fingerprint: ' + directory);
  }
  return { binary, engine: record.engine, registrySha256: record.registrySha256 };
}

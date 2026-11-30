import { spawnSync } from 'node:child_process';
import { isDeepStrictEqual } from 'node:util';
import { fileURLToPath } from 'node:url';
import { fixtures } from './fixtures.js';

type JsonObject = Record<string, unknown>;

function firstDifference(expected: unknown, actual: unknown, path = '$'): string | undefined {
  if (isDeepStrictEqual(expected, actual)) {
    return undefined;
  }
  if (expected && actual && typeof expected === 'object' && typeof actual === 'object') {
    const left = expected as JsonObject;
    const right = actual as JsonObject;
    for (const key of new Set([...Object.keys(left), ...Object.keys(right)])) {
      const difference = firstDifference(left[key], right[key], path + '.' + key);
      if (difference) {
        return difference;
      }
    }
  }
  return path;
}

const cases = fixtures();
const args = ['run', '--quiet', '-p', 'empire-contracts', '--example', 'contract-roundtrip'];
// Windows developer machines may expose Cargo through a .cmd launcher.
const windows = process.platform === 'win32';
const cargo = windows ? 'cmd.exe' : 'cargo';
const cargoArgs = windows ? ['/d', '/s', '/c', 'cargo ' + args.join(' ')] : args;
const rust = spawnSync(cargo, cargoArgs, {
  cwd: fileURLToPath(new URL('../../../', import.meta.url)),
  input: JSON.stringify(cases.map(({ kind, label, value }) => ({ kind, label, value }))),
  encoding: 'utf8',
  maxBuffer: 16 * 1024 * 1024,
});

if (rust.error || rust.status !== 0) {
  throw new Error('Rust contract roundtrip failed\n' + (rust.stderr || String(rust.error)));
}

const replies: unknown = JSON.parse(rust.stdout);
if (!Array.isArray(replies) || replies.length !== cases.length) {
  throw new Error('Rust contract roundtrip returned the wrong number of cases');
}
for (const [index, { kind, label, expected }] of cases.entries()) {
  const difference = firstDifference(expected, replies[index]);
  if (difference) {
    throw new Error(kind + ' ' + label + ' diverged at ' + difference);
  }
}
const roots = new Set(cases.map(fixture => fixture.kind));
console.log('Contract roundtrip passed ' + cases.length + ' cases across ' + roots.size + ' roots, including 3 real replays.');

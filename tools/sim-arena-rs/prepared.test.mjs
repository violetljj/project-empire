import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { prepared } from './prepared.mjs';
import { checkTraining } from './tune.mjs';

test('PGO retirement requires an exact flag and refuses mixed or foreign output', { skip: process.platform !== 'win32' }, () => {
  const file = fileURLToPath(new URL('./pgo-artifacts.tests.ps1', import.meta.url));
  const run = spawnSync('pwsh.exe', ['-NoProfile', '-NonInteractive', '-File', file],
    { encoding: 'utf8', windowsHide: true });
  assert.equal(run.status, 0, run.stderr || run.stdout);
});

test('calibration must use the leased lanes, finish all eight live games and one replay', () => {
  const run = { workers: 4, completedThisRun: 8, resumedGames: 0, reusedGames: 0, replaysThisRun: 1, ticksThisRun: 100 };
  checkTraining(run, 4);
  for (const [key, value] of Object.entries(run)) {
    assert.throws(() => checkTraining({ ...run, [key]: value ? 0 : 1 }, 4), /training batch/);
  }
  for (const n of [2, 3.5, 9]) assert.throws(() => checkTraining({ ...run, workers: n }, n));
});

test('reject invalid scheduling hints before starting a build or borrowing a lease', () => {
  const runner = fileURLToPath(new URL('./run.mjs', import.meta.url));
  for (const [args, reason] of [
    [['--min-workers'], /requires a value/],
    [['--min-workers=0'], /positive integer/],
    [['--workers', '2', '--min-workers=3'], /cannot exceed/],
    [['--workers=0', '--min-workers', '1'], /positive integer/],
    [['--min-workers', '1', '--min-workers=1'], /duplicate/],
    [['--workers', '1', '--workers=1'], /duplicate/],
    [['--prepare', 'x', '--min-workers', '2'], /standalone/],
    [['--prepared', 'x', '--pgo'], /--pgo requires/],
    [['--prepare', 'x', '--pgo', '--matches', '1'], /standalone/],
    [['--pgo', '--prepare', 'x', '--pgo'], /standalone/],
    [['--prepare', 'x', '--background'], /standalone/],
    [['--background', '--workers=7'], /background/],
    [['--background', '--workers', '4', '--workers=4'], /duplicate/],
    [['--background', '--workers=4', '--prepare', 'x'], /standalone/],
    [['--background', '--min-workers', '2'], /background/],
    [['--background', '--profile'], /background/],
    [['--background', '--background'], /background/],
  ]) {
    const run = spawnSync(process.execPath, [runner, ...args], { encoding: 'utf8', windowsHide: true });
    assert.equal(run.status, 1);
    assert.match(run.stderr, reason);
  }
});

test('the pinned arena must be the exact binary in the selected directory', t => {
  const root = mkdtempSync(join(tmpdir(), 'empire-arena-pin-'));
  t.after(() => rmSync(root, { recursive: true }));
  const binary = join(root, 'empire-sim-arena.exe');
  const engine = createHash('sha256').update('release').digest('hex');
  const record = override => writeFileSync(join(root, 'build.json'),
    JSON.stringify({ kind: 'arena', binary, engine, ...override }));
  writeFileSync(binary, 'release');
  record();
  assert.deepEqual(prepared(root, '.'), { binary, engine, registrySha256: undefined });
  record({ registrySha256: 'x' });
  assert.throws(() => prepared(root, '.'), /registry fingerprint/);
  const registrySha256 = createHash('sha256').update('content').digest('hex');
  record({ registrySha256 });
  assert.deepEqual(prepared(root, '.'), { binary, engine, registrySha256 });
  record({ kind: 'desktop' });
  assert.throws(() => prepared(root, '.'), /manifest changed/);
  record({ binary: join(root, 'other.exe') });
  assert.throws(() => prepared(root, '.'), /manifest changed/);
  record();
  writeFileSync(binary, 'changed');
  assert.throws(() => prepared(root, '.'), /manifest changed/);
});

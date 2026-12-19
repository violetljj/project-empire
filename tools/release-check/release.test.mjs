import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { options, plan, runSteps } from './cli.mjs';

const here = new URL('./', import.meta.url);
const tasks = (...args) => plan(options(args), 'run', 'temp');

test('one full verification (including queued workspace build), one desktop build, two native gates', () => {
  const full = tasks();
  assert.deepEqual(full.map(s => s.id), [
    'verify:full', 'desktop:build', 'qa:desktop', 'qa:play', 'desktop:package', 'stage', 'launch', 'cleanup',
  ]);
  assert.match(full[0].detail, /verify:full --with-build/);
  assert.match(full[4].detail, /--out-dir dist\/desktop\/run$/);
  assert.match(full[5].detail, /[\\/]run[\\/]ProjectEmpire-.*-win64\.zip$/);
});

test('smoke needs exactly one explicit source and never compiles or packages', () => {
  for (const args of [['--smoke'], ['--dir', '.'], ['--zip', 'x'], ['--smoke', '--zip', ''],
    ['--smoke', '--check'], ['--smoke', '--dir', 'd', '--zip', 'x'], ['--smoke', '--zip', 'a', '--zip', 'b']]) {
    assert.throws(() => options(args));
  }
  for (const kind of ['--dir', '--zip']) {
    assert.deepEqual(tasks('--smoke', kind, 'x y').map(s => s.id), ['stage', 'launch', 'cleanup']);
    assert.deepEqual(tasks('--check', kind, 'x y').map(s => s.id), ['layout']);
  }
  assert.deepEqual(tasks('--check').map(s => s.id), ['inventory']);
});

test('stop on first failure, but always release the private staging area', async () => {
  const called = [];
  const rows = await runSteps(['stage', 'launch', 'cleanup'].map(id => ({
    id, detail: 'test fixture', run() {
      called.push(id);
      if (id === 'stage') throw Error('invalid archive');
    },
  })));
  assert.deepEqual(called, ['stage', 'cleanup']);
  assert.deepEqual(rows.map(row => row.status), ['FAIL', 'SKIP', 'PASS']);
  assert.match(rows[0].detail, /invalid archive/);
  assert.ok(rows.every(row => Number.isInteger(row.ms)));
});

test('an already existing output directory cannot be used as a fresh package destination',
  { skip: process.platform !== 'win32' }, () => {
    const r = spawnSync(process.execPath, ['../desktop-package/cli.mjs', '--out-dir', '.'],
      { cwd: here, encoding: 'utf8', windowsHide: true });
    assert.equal(r.status, 1);
    assert.match(r.stderr, /new directory/);
  });

test('in-memory archive, profile isolation, release telemetry and process ownership', () => {
  execFileSync(process.platform === 'win32' ? 'python.exe' : 'python3',
    ['-B', 'portable_test.py'], { cwd: here, windowsHide: true });
});

import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm, utimes, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { recentSweepMinutes, targetSizeBytes } from './cargo-build.mjs';

const now = Date.UTC(2026, 11, 5, 12);
const minute = 60_000;
const headroom = {
  now,
  freeBytes: async () => 20_000_000_000n,
  targetBytes: async () => 35_000_000_000n,
};

async function fixture(t) {
  const target = await mkdtemp(join(tmpdir(), 'empire-cache-sweep-'));
  t.after(() => rm(target, { recursive: true }));
  const directory = join(target, '.desktop-cache');
  await mkdir(directory);
  return { target, directory };
}

const receipt = (directory, age, status, cleanExit) => writeFile(join(directory, 'last-clean.json'),
  JSON.stringify({ status, cleanExit, finishedAt: new Date(now - age * minute).toISOString() }));

test('no successful sweep or a thirty-minute-old success makes cleanup due', async t => {
  const { target, directory } = await fixture(t);
  await receipt(directory, 1, 'failed', 1);
  assert.equal(await recentSweepMinutes(target, false, headroom), null);
  await receipt(directory, 29, 'completed', 0);
  assert.equal(await recentSweepMinutes(target, false, headroom), 29);
  await receipt(directory, 30, 'completed', 0);
  assert.equal(await recentSweepMinutes(target, false, headroom), null);
});

test('a deferred receipt does not replace the last successful sweep', async t => {
  const { target, directory } = await fixture(t);
  const marker = join(directory, 'last-successful-sweep');
  const sevenMinutesAgo = new Date(now - 7 * minute);
  await writeFile(marker, sevenMinutesAgo.toISOString());
  await utimes(marker, sevenMinutesAgo, sevenMinutesAgo);
  await receipt(directory, 1, 'deferred', 75);
  assert.equal(await recentSweepMinutes(target, false, headroom), 7);
});

test('a new native client and either storage limit make cleanup due', async t => {
  const { target, directory } = await fixture(t);
  await receipt(directory, 0, 'completed', 0);
  assert.equal(await recentSweepMinutes(target, true, headroom), null);
  assert.equal(await recentSweepMinutes(target, false, headroom), 0);
  assert.equal(await recentSweepMinutes(target, false, {
    ...headroom, freeBytes: async () => 19_999_999_999n,
    targetBytes: async () => assert.fail('low space already requires cleanup'),
  }), null);
  assert.equal(await recentSweepMinutes(target, false, {
    ...headroom, targetBytes: async () => 35_000_000_001n,
  }), null);
});

test('the Windows size probe totals plain files in nested directories', { skip: process.platform !== 'win32' }, async t => {
  const { target } = await fixture(t);
  const nested = join(target, 'nested');
  await mkdir(nested);
  await writeFile(join(target, 'first'), Buffer.alloc(15));
  await writeFile(join(nested, 'second'), Buffer.alloc(817));
  assert.equal(await targetSizeBytes(target), 832n);
});

import assert from 'node:assert/strict';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { checkpoint, compare } from './checkpoints.mjs';
import { provenance } from './evidence.mjs';

const legacy = 'test ... LAN 2v2 seed=1000 teams=0,0,1,1 seat=0 tick=90 hash=40342dac tag=1122334455667788 orders=aabbaa00bb113344 counts=1,1';
const point = checkpoint(legacy + ' worlds=' + '0a0b0c00,'.repeat(29) + '40342dac');
const other = { ...point, seat: 1 };

test('checks both seats, session, order count, ordered tape and same-tick hash', () => {
  assert.equal(compare([other, point]).hash, '40342dac');
  assert.throws(() => compare([point]));
  for (const bad of [{ seat: 0 }, { tag: '1122334455667789' }, { counts: [1, 2] },
    { orders: '0011223344556677' }, { tick: 91 }, { hash: '40342dad' }]) {
    assert.throws(() => compare([point, { ...other, ...bad }]));
  }
  assert.equal(checkpoint('LAN ROOM SECRET (waiting...)'), undefined);
});

test('a matching last turn cannot mask earlier divergence or a repeated checkpoint', () => {
  assert.equal(checkpoint(legacy), undefined);
  assert.equal(checkpoint(legacy + ' worlds=' + '40342dac,'.repeat(29) + '40342dac'), undefined);
  assert.equal(checkpoint(legacy + ' worlds=' + '0a0b0c00,'.repeat(30) + '40342dac'), undefined);
  assert.throws(() => compare([point, { ...other, worlds: undefined }]), /旧版/);
  const worlds = [...other.worlds];
  worlds[3] = '00000001';
  assert.throws(() => compare([point, { ...other, worlds }]), /第 12 刻/);
});

test('provenance fingerprints the actual executable and options without copying diagnostics', async () => {
  const exe = fileURLToPath(import.meta.url);
  const first = await provenance(exe, { durationMs: 1000 });
  const second = await provenance(exe, { durationMs: 3000 });
  assert.equal(first.runMode, 'fresh');
  assert.equal(first.dirty, first.dirtyFiles > 0);
  assert.match(first.revision, /^[0-9a-f]{40,64}$/);
  assert.match(first.exeSha256, /^[0-9a-f]{64}$/);
  assert.match(first.inputSha256, /^[0-9a-f]{64}$/);
  assert.equal(first.exeSha256, second.exeSha256);
  assert.notEqual(first.inputSha256, second.inputSha256);
  assert.ok(!JSON.stringify(first).includes('checkpoints.test.mjs'));
});

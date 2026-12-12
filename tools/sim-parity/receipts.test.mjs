import { strict as assert } from 'node:assert';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { readReceipt, receiptKey, saveReceipt } from './receipts.mjs';

test('reuse is tied to executable, registry, runner, frozen trace, density and an intact green receipt', () => {
  const scratch = mkdtempSync(join(tmpdir(), 'fixed-receipts-'));
  const path = join(scratch, 'sample.json');
  const entry = { id: 'fixture', sha256: 'fixture-hash', ticks: 200, finalHash: 42 };
  const identity = ['native', 'content', entry, false, ['runner']];
  const key = receiptKey(...identity);
  try {
    const read = () => readReceipt(path, key, entry, 3);
    assert.equal(read(), undefined);
    const checked = { ...entry, hashChecks: 3, matched: true, code: 0 };
    saveReceipt(path, key, checked, scratch, scratch);
    assert.equal(read().reused, true);
    for (const i of identity.keys()) {
      const other = receiptKey(...identity.with(i, 'different'));
      assert.equal(readReceipt(path, other, entry, 3), undefined);
    }
    saveReceipt(path, key, { ...checked, matched: false, code: 1 }, scratch, scratch);
    assert.equal(read(), undefined);
    writeFileSync(path, '{');
    assert.equal(read(), undefined);
  } finally { rmSync(scratch, { recursive: true }); }
});

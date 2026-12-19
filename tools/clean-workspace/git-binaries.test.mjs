import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { changes, check, reason, summarize } from './git-binaries.mjs';

test('the same bytes in HEAD and multiple refs count once, even after a rename', () => {
  const blobs = [
    { oid: 'current', bytes: 200, stored: 20 },
    { oid: 'previous', bytes: 155, stored: 100 },
    { oid: 'archived', bytes: 500, stored: 85 },
  ];
  const name = 'packages/assets-gen/模型 草稿.glb';
  const current = new Map([['current', name]]);
  const paths = new Map([['current', 'old.glb'], ['previous', name], ['archived', 'tmp/probe.zip']]);
  const report = summarize(blobs, current, paths, 10);
  assert.deepEqual(report.totals.head, { count: 1, bytes: 200, stored: 20 });
  assert.deepEqual(report.totals.history, { count: 2, bytes: 655, stored: 185 });
  assert.deepEqual(report.byPath.map(row => [row.name, row.versions]), [[name, 2], ['tmp/probe.zip', 1]]);
  assert.equal(report.byType[0].name, '.glb');
  assert.equal(report.byArea[0].name, 'packages/assets-gen');
});

test('check names from the index/commit log, preserving whitespace and duplicates, not working files', () => {
  const changeset = changes([
    ':000000 100644 0000 a123 A', 'art/城堡 草案.glb',
    ':100644 100644 b345 a123 M', 'tmp/城堡 草案.glb',
    ':100644 100644 b345 a123 M', 'tmp/城堡 草案.glb',
    ':000000 160000 0000 c567 A', 'submodule',
    ':000000 100644 0000 d123 A', 'tmp/old.pdb',
    '',
  ].join('\0'));
  assert.equal(changeset.size, 2);
  const blobs = [...changeset.keys()].map(oid => ({ oid, bytes: 3_000_000 }));
  const issues = check(changeset, blobs, new Set(), () => new Set(['d123']));
  assert.deepEqual(issues.map(item => item.path), ['tmp/城堡 草案.glb']);
  assert.throws(() => changes(':000000 000000 0000 0000 U\0conflict\0'), /unmerged/);
});

test('only reviewed art paths can override size limits; outputs cannot opt out', () => {
  const allowed = new Set(['art/check.glb', 'art/*.png', 'art/music.wav', 'dist/check.glb']);
  assert.equal(reason('art/check.glb', 55_000_000, allowed), undefined);
  assert.match(reason('art/changed.png', 55_000_000, allowed), /art >50 MB/);
  assert.match(reason('dist/check.glb', 55_000_000, allowed), /generated/);
  assert.match(reason('crates/empire-client/assets/vat/rig/positions.png', 4_000_000, allowed), /generated/);
  assert.equal(reason('crates/empire-client/assets/audio/music/test.ogg', 3_000_000, allowed), undefined);
  assert.match(reason('art/test.wav', 2_000_000, allowed), /raw media/);
  assert.equal(reason('art/music.wav', 2_000_000, allowed), undefined);
  assert.match(reason('unknown.data', 1_000_001, allowed), /non-art/);
  assert.equal(reason('unknown.data', 1_000_000, allowed), undefined);
});

test('empty change range succeeds without looking at the working tree', () => {
  const cli = fileURLToPath(new URL('./git-binaries.mjs', import.meta.url));
  const sha = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  const result = execFileSync(process.execPath, [cli, '--json', '--range', sha + '..' + sha], { encoding: 'utf8' });
  assert.deepEqual(JSON.parse(result), { candidates: 0, issues: [] });
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { Script } from 'node:vm';
import { desktopSummary } from './desktop.mjs';
import { desktopRun, fixedRun, freshness, receipt } from './aggregate.mjs';
import { html } from './cli.mjs';

const old = '2020-01-02T12:30:40Z';
const commit = 'c'.repeat(40);
const git = { commit, changes: 0 };
const legacy = {
  passed: false, summary: { total: 2, passed: 1, minFps: 0 },
  sessions: [{ checks: [
    { scene: 'battle', passed: false, screenshot: 'battle-1.png',
      evidence: { before: '../secret.png', after: '//server/image.png', heatmap: 'battle-1-heatmap.png' } },
    { scene: 'battle', passed: true },
  ] }],
};

test('legacy QA is historical, and a focused run cannot replace a full result', () => {
  const row = desktopSummary(legacy, 'full', old);
  assert.equal(row.recordedAt, old);
  assert.equal(row.minFps, 0);
  assert.deepEqual(row.failedScenes, ['battle']);
  assert.equal(freshness(row, git), '版本未知');
  assert.throws(() => desktopSummary({ ...legacy, scope: 'focused' }, 'full', old));
  assert.throws(() => desktopSummary({ ...legacy, sessions: [{ checks: {} }] }, 'full', old));
  assert.throws(() => desktopSummary({ ...legacy, passed: true }, 'full', old));
  assert.throws(() => desktopSummary({ ...legacy, summary: { total: 3, passed: 1 } }, 'full', old));
});

test('evidence paths stay inside the artifact folder; fingerprint equality is not a build attestation', () => {
  const current = { binarySha256: 'f'.repeat(64), sourceSha256: 'd'.repeat(64), assetsSha256: '0'.repeat(64) };
  const data = { ...legacy, binarySha256: current.binarySha256, artifactsDirectory: 'run-id',
    provenance: { ...current, commit, dirty: true, freshness: 'not-newer' } };
  const row = desktopRun({ data, file: 'report.json', summary: desktopSummary(data, 'full', old) });
  const c = row.cases[0];
  assert.equal(c.heatmap, 'tools/qa-desktop/out/run-id/battle-1-heatmap.png');
  assert.equal(c.before, null);
  assert.equal(c.after, null);
  assert.equal(freshness(row, git, current), '指纹相符');
  assert.equal(freshness(row, git), '构建待核');
  assert.equal(freshness(row, git, { ...current, binarySha256: 'b'.repeat(64) }), '指纹不同');
  assert.equal(freshness({ ...row, freshness: 'stale' }, git, current), '输入已变化');
});

test('malformed, incomplete, interrupted and uncovered runs never become valid passes', () => {
  const pass = { schema: 1, passed: true, steps: [{ id: 'x', status: 'PASS' }], scope: 'smoke' };
  const run = change => receipt({ ...pass, ...change }, 'release', 'report.json', old);
  assert.equal(run().mode, 'smoke');
  assert.equal(run().passed, true);
  assert.equal(run({ steps: [] }).passed, null);
  assert.equal(run({ steps: [{ status: 'SKIP' }] }).passed, null);
  assert.equal(run({ uncovered: ['new-file'] }).passed, null);
  assert.equal(run({ interrupted: true }).passed, null);
  assert.equal(run({ expected: ['x', 'y'] }).passed, null);
  assert.equal(run({ passed: false }).passed, false);
  assert.throws(() => run({ schema: 999 }));
});

test('pass identity requires known clean revision and a completion timestamp', () => {
  const row = { kind: 'verify', finishedAt: old, commit, dirty: false };
  assert.equal(freshness(row, git), '同一提交');
  assert.equal(freshness({ ...row, finishedAt: '' }, git), '状态未知');
  assert.equal(freshness({ ...row, dirty: undefined }, git), '状态未知');
  assert.equal(freshness({ ...row, dirty: true }, git), '含本地改动');
  assert.equal(freshness(row, { ...git, changes: 1 }), '含本地改动');
  assert.equal(freshness(row, { commit: 'a'.repeat(40) }), '其他提交');
  assert.equal(freshness({ ...row, kind: 'release', mode: 'smoke' }, git), '仅冒烟');
  assert.equal(freshness({ ...row, kind: 'playtest', mode: 'focused' }, git), '仅定向');
  assert.equal(freshness({ ...row, kind: 'playtest', mode: 'full' }, git), '构建待核');
  assert.equal(freshness({ ...row, finishedAt: '2999-12-31T23:59:00Z' }, git), '状态未知');
});

test('fixed-rules trend separates full checkpoints from duplicated, partial, reused or denser cases', () => {
  const one = { id: 'a', matched: true, ticks: 150, hashChecks: 3, elapsedMs: 6 };
  const two = { ...one, id: 'b', elapsedMs: 12 };
  const manifest = { registry: { sha256: 'v1' }, cases: [one, two] };
  const result = (cases, more) => fixedRun({ registrySha256: 'v1', passed: true, cases, ...more }, 'file', old, manifest);
  assert.equal(result([one]).full, false);
  assert.equal(result([one, one]).full, false);
  assert.equal(result([one, two]).full, true);
  assert.equal(result([one, two]).everyTick, false);
  assert.equal(result([one, two], { registrySha256: 'v0' }).full, false);
  assert.equal(result([{ ...one, hashChecks: 151 }]).everyTick, true);
  assert.equal(result([one, { ...two, reused: true }]).slowest.id, 'a');
  assert.deepEqual(result([one, { ...two, matched: false }]).failures, ['b']);
});

test('single-file offline HTML embeds data as JSON, not script or markup', async () => {
  const label = '</script><script>bad()</script><img src="server" onerror="bad()">&';
  const page = await html({ label });
  assert.equal(page.includes(label), false);
  assert.equal(page.includes('<script src='), false);
  const scripts = [...page.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 2);
  assert.equal(JSON.parse(scripts[0][1]).label, label);
  assert.doesNotThrow(() => new Script(scripts[1][1]));
});

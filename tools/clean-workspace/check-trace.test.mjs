import assert from 'node:assert/strict';
import { link, mkdir, mkdtemp, readFile, rm, utimes, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { LEASE_ENV } from '../job-lock/queue.mjs';
import { beginCheckTrace, retainedCheckFamilies } from './check-trace.mjs';

test('test and Clippy retain the latest complete graph per worktree and requested package', async t => {
  // This fixture has its own target and queue. A real parallel Cargo job may
  // be publishing in the checkout, which must not defer this fixture's reads.
  const lease = process.env[LEASE_ENV];
  if (lease !== undefined) {
    delete process.env[LEASE_ENV];
    t.after(() => { process.env[LEASE_ENV] = lease; });
  }
  const fixture = await mkdtemp(join(tmpdir(), 'empire-unit-graphs-'));
  t.after(() => rm(fixture, { recursive: true }));
  const tree = join(fixture, 'main'), art = tree + '-art', target = join(tree, 'target');
  for (const root of [tree, art]) {
    for (const name of ['sim', 'host']) {
      await mkdir(join(root, 'crates', name), { recursive: true });
      await writeFile(join(root, 'crates', name, 'Cargo.toml'), '[package]\nname = "' + name + '"\n');
    }
  }
  const unit = (pkg, n) => pkg + '/' + n.toString(16).padStart(16, '0');
  function artifact(root, family, kind = 'lib', profileTest = false) {
    const pkg = family.split('/')[0];
    const filename = join(target, 'debug', 'build', family, 'out', profileTest ? 'suite.exe' : 'unit.rmeta');
    return { reason: 'compiler-artifact', target: { name: pkg, kind: [kind] }, profile: { test: profileTest },
      manifest_path: join(root, 'crates', pkg, 'Cargo.toml'), filenames: [filename], executable: profileTest ? filename : null };
  }
  async function publish(root, action, name, events, succeeded = true, options = []) {
    const finish = await beginCheckTrace(action, [action, '-p', name, ...options], target, root);
    await finish(events.map(record => JSON.stringify(record)), succeeded, writeFile);
  }
  const selected = async () => new Set((await retainedCheckFamilies(tree)).families);

  const shared = unit('sim', 1), simTest = unit('sim', 2), example = unit('sim', 3);
  const promoted = join(target, 'debug', 'examples', 'small-map.exe');
  await mkdir(dirname(promoted), { recursive: true });
  const original = join(target, 'debug', 'build', example, 'out', 'small_map.exe');
  await mkdir(dirname(original), { recursive: true });
  await writeFile(original, 'linked executable');
  await link(original, promoted);
  const different = join(target, 'debug', 'build', unit('sim', 99), 'out', 'small_map.exe');
  await mkdir(dirname(different), { recursive: true });
  await writeFile(different, 'unrelated build with the same filename');
  const promotedEvent = { ...artifact(tree, example, 'example'), target: { name: 'small-map', kind: ['example'] },
    executable: promoted, filenames: [promoted] };
  const simTrace = [artifact(tree, shared), artifact(tree, simTest, 'lib', true), promotedEvent];
  await publish(tree, 'test', 'sim', simTrace);
  const hostSim = unit('sim', 4), hostTest = unit('host', 5), lintSim = unit('sim', 6), artSim = unit('sim', 7);
  await publish(tree, 'test', 'host', [artifact(tree, hostSim), artifact(tree, hostTest, 'lib', true)]);
  await publish(tree, 'clippy', 'sim', [artifact(tree, lintSim)]);
  const selectedLint = unit('sim', 10);
  await publish(tree, 'clippy', 'sim', [artifact(tree, selectedLint, 'test', true)], true, ['--all-targets']);
  const unified = unit('host', 11);
  await publish(tree, 'test', 'host', [artifact(tree, unified, 'lib', true)], true, ['-p', 'sim']);
  await publish(art, 't', 'sim', [artifact(art, artSim, 'lib', true)]);
  const expected = new Set([shared, simTest, example, hostSim, hostTest, lintSim, selectedLint, unified, artSim]);
  assert.deepEqual(await selected(), expected);

  // Neither a failed test nor a focused lint should displace the default test graph.
  await publish(tree, 'test', 'sim', [artifact(tree, unit('sim', 8), 'lib', true)], false);
  assert.deepEqual(await selected(), expected);
  const latest = unit('sim', 9);
  await publish(tree, 'test', 'sim', [artifact(tree, latest, 'lib', true)]);
  assert.deepEqual(await selected(), new Set([latest, hostSim, hostTest, lintSim, selectedLint, unified, artSim]));
  // Receipts from before workload graphs existed remain readable.
  const receiptPath = join(target, '.desktop-cache', 'check-main.json');
  const { tree: owner, inputs } = JSON.parse(await readFile(receiptPath, 'utf8'));
  await writeFile(receiptPath, JSON.stringify({ tree: owner, inputs, desktop: [shared], focused: [] }));
  assert.deepEqual(await selected(), new Set([shared, artSim]));

  const testMeta = n => {
    const event = artifact(tree, unit('sim', n));
    event.profile.test = true;
    return event;
  };
  await publish(tree, 'check', 'sim', [testMeta(12)], true, ['--tests']);
  await publish(tree, 'check', 'sim', [testMeta(13)], false, ['--tests']);
  assert.deepEqual(await selected(), new Set([shared, artSim, unit('sim', 12)]));
  await publish(tree, 'check', 'sim', [testMeta(14)], true, ['--tests']);
  const next = JSON.parse(await readFile(receiptPath, 'utf8'));
  assert.deepEqual(next.workloads['check:sim:selected'], [unit('sim', 14)]);
  assert.deepEqual(await selected(), new Set([shared, artSim, unit('sim', 14)]));
  const quick = ['--config', 'profile.test.package.empire-sim.opt-level=0'];
  await publish(tree, 'test', 'sim', [artifact(tree, unit('sim', 15), 'lib', true)]);
  for (const id of [16, 17]) {
    await publish(tree, 'test', 'sim', [artifact(tree, unit('sim', id), 'lib', true)], true, quick);
  }
  assert.deepEqual(await selected(), new Set([shared, artSim, unit('sim', 14), unit('sim', 15), unit('sim', 17)]));
  for (const flag of ['--test', '--target', '--release', '--all-targets']) {
    assert.equal(await beginCheckTrace('check', ['check', '--tests', flag], target, tree), undefined);
  }
});

test('disk pressure keeps recent whole graphs by action and tree, including all-fresh hits but not failures', async t => {
  const fixture = await mkdtemp(join(tmpdir(), 'empire-cache-pressure-'));
  t.after(() => rm(fixture, { recursive: true }));
  const tree = join(fixture, 'main'), art = tree + '-art', target = join(tree, 'target');
  const lease = process.env[LEASE_ENV];
  process.env[LEASE_ENV] = JSON.stringify({ id: 'test', directory: join(fixture, 'queue') });
  t.after(() => {
    if (lease === undefined) delete process.env[LEASE_ENV];
    else process.env[LEASE_ENV] = lease;
  });
  for (const root of [tree, art]) await mkdir(join(root, 'crates'), { recursive: true });
  const hour = 3_600_000;
  let now = Date.UTC(2026, 11, 29);
  t.mock.method(Date, 'now', () => now);
  const unit = key => key + '/' + '1'.repeat(16);
  async function publish(root, action, name, dependencies = [], success = true, flags = []) {
    const finish = await beginCheckTrace(action, [action, '-p', name, ...flags], target, root);
    const trace = [name, ...dependencies].map(pkg => JSON.stringify({
      reason: 'compiler-artifact', fresh: true, target: { name: pkg, kind: ['lib'] }, profile: { test: false },
      manifest_path: join(root, 'crates', pkg, 'Cargo.toml'),
      filenames: [join(target, 'debug', 'build', unit(pkg), 'out', 'lib.rmeta')],
    }));
    await finish(trace, success, writeFile);
  }
  const retained = async (slots, hours = 6) =>
    new Set((await retainedCheckFamilies(tree, { slots, hours, now })).families);
  const expected = (...names) => new Set(names.map(unit));
  await publish(tree, 'check', 'focus');
  await publish(tree, 'test', 'sim', ['solver', 'shared']);
  await publish(tree, 'test', 'net', ['shared']);
  await publish(tree, 'clippy', 'lint');
  await publish(art, 'test', 'art');
  assert.deepEqual(await retained(1), expected('focus', 'net', 'shared', 'lint', 'art'));
  now += hour;
  await publish(tree, 'test', 'sim', ['solver', 'shared']);
  await publish(tree, 'test', 'net', [], false);
  assert.deepEqual(await retained(1), expected('focus', 'sim', 'solver', 'shared', 'lint', 'art'));
  await publish(tree, 'test', 'sim', ['solver', 'shared'], true, ['--lib']);
  assert.deepEqual(await retained(2), expected('focus', 'sim', 'solver', 'shared', 'net', 'lint', 'art'));
  now += 5 * hour;
  await publish(tree, 'test', 'sim', ['solver', 'shared']);
  now += 2 * hour;
  assert.deepEqual(await retained(2), expected('focus', 'sim', 'solver', 'shared'));
  assert.deepEqual(await retained(), expected('focus', 'sim', 'solver', 'shared', 'net', 'lint', 'art'));

  // Initial upgrade: missing slot times inherit the old receipt mtime.
  // Rewriting one slot must not pin yesterday's other four graphs again.
  const path = join(target, '.desktop-cache', 'check-main.json');
  const receipt = JSON.parse(await readFile(path, 'utf8'));
  delete receipt.workloadUsedAt;
  await writeFile(path, JSON.stringify(receipt));
  const yesterday = new Date(now - 24 * hour);
  await utimes(path, yesterday, yesterday);
  await publish(tree, 'test', 'client');
  assert.deepEqual(await retained(4), expected('focus', 'client'));
  assert.deepEqual(await retained(), expected('focus', 'sim', 'solver', 'shared', 'net', 'lint', 'art', 'client'));
});

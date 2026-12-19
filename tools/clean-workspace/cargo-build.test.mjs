import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { copyFile, link, mkdir, mkdtemp, readFile, readdir, realpath, rm, utimes, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { cargoEnvironment, cargoEnvironmentForCheckout } from '../build-cache/env.mjs';
import { JobQueue } from '../job-lock/queue.mjs';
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
    ...headroom, outputsChanged: true, freeBytes: async () => 19_999_999_999n,
    targetBytes: async () => assert.fail('low space already requires cleanup'),
  }), null);
  assert.equal(await recentSweepMinutes(target, false, {
    ...headroom, targetBytes: async () => 35_000_000_001n,
  }), null);
});

test('reuses a live size for ten minutes and reads volume headroom every time', async t => {
  const { target, directory } = await fixture(t);
  await receipt(directory, 0, 'completed', 0);
  let scans = 0, volumes = 0;
  const options = {
    ...headroom,
    freeBytes: async () => { volumes++; return 20_000_000_000n; },
    targetBytes: async () => ++scans === 1 ? 35_000_000_000n : 35_000_000_001n,
  };
  assert.equal(await recentSweepMinutes(target, false, options), 0);
  assert.equal(await recentSweepMinutes(target, false, { ...options, now: now + 10 * minute - 1 }), 9);
  assert.equal(await recentSweepMinutes(target, false, { ...options, now: now + 10 * minute }), null);
  assert.equal(await recentSweepMinutes(target, true, options), null);
  assert.equal(await recentSweepMinutes(target, false, { ...options, now: now + 30 * minute }), null);
  assert.equal(scans, 2);
  assert.equal(volumes, 5);
});

test('a new sweep, unreadable contents or a future reading forces a fresh size', async t => {
  const { target, directory } = await fixture(t);
  const record = join(directory, 'target-size.json');
  await receipt(directory, 2, 'completed', 0);
  let scans = 0;
  const options = { ...headroom, targetBytes: async () => BigInt(++scans) };
  assert.equal(await recentSweepMinutes(target, false, options), 2);
  await receipt(directory, 1, 'completed', 0);
  assert.equal(await recentSweepMinutes(target, false, options), 1);
  await writeFile(record, '{');
  assert.equal(await recentSweepMinutes(target, false, { ...options, now: now + minute }), 2);
  assert.equal(await recentSweepMinutes(target, false, options), 1);
  assert.equal(scans, 4);
});

test('an older concurrent scan cannot mask later Cargo output', async t => {
  const { target, directory } = await fixture(t);
  await receipt(directory, 0, 'completed', 0);
  const entered = Promise.withResolvers();
  const release = Promise.withResolvers();
  let size = 1n;
  const first = recentSweepMinutes(target, false, {
    ...headroom, targetBytes: async () => {
      const observed = size;
      entered.resolve();
      await release.promise;
      return observed;
    },
  });
  await entered.promise;
  size = 35_000_000_001n;
  try {
    assert.equal(await recentSweepMinutes(target, false, {
      ...headroom, outputsChanged: true, targetBytes: async () => size,
    }), null);
  } finally {
    release.resolve();
  }
  assert.equal(await first, null);
  assert.equal(await recentSweepMinutes(target, false, {
    ...headroom, targetBytes: () => assert.fail('the new generation has an intact size'),
  }), null);
});

test('verified Cargo roots preserve worktree isolation and standalone checkout discovery', async t => {
  const { target } = await fixture(t);
  const base = await realpath(target);
  const primary = join(base, 'primary'), linked = join(base, 'linked');
  const archive = join(base, 'archive'), bare = join(base, 'bare');
  const git = (...args) => execFileSync('git', args, { windowsHide: true, stdio: 'pipe' });
  git('init', '--quiet', primary);
  git('-C', primary, '-c', 'user.name=test', '-c', 'user.email=test@example.invalid',
    '-c', 'commit.gpgsign=false', 'commit', '--quiet', '--no-verify', '--allow-empty', '-m', 'fixture');
  git('-C', primary, 'worktree', 'add', '--quiet', '--detach', linked);
  git('init', '--quiet', '--bare', bare);
  await mkdir(join(linked, 'crate'));
  await mkdir(archive);
  const inherited = { PATH: '', RUSTC_WRAPPER: 'caller-cache', RUSTC_WORKSPACE_WRAPPER: 'caller-workspace' };
  const seen = [];
  for (const [cwd, root, checkout] of [
    [primary, primary, primary], [join(linked, 'crate'), primary, linked], [archive, archive, archive], [bare, bare, bare],
  ]) {
    const discovered = cargoEnvironment(cwd, inherited);
    assert.equal(discovered.CARGO_TARGET_DIR, join(root, 'target'));
    const verified = cargoEnvironmentForCheckout({ primary: root, checkout }, inherited,
      (env, shared, worktree) => seen.push([env.RUSTC_WORKSPACE_WRAPPER, shared, worktree]));
    assert.deepEqual(verified, discovered);
  }
  assert.deepEqual(seen, [['caller-workspace', join(primary, 'target'), linked]]);
});

test('the Windows size probe totals plain files in nested directories', { skip: process.platform !== 'win32' }, async t => {
  const { target } = await fixture(t);
  const nested = join(target, 'nested');
  await mkdir(nested);
  await writeFile(join(target, 'first'), Buffer.alloc(15));
  await writeFile(join(nested, 'second'), Buffer.alloc(817));
  assert.equal(await targetSizeBytes(target), 832n);
});

test('only the proven missing client graph is coalesced, until its inputs or storage limits change',
  { skip: process.platform !== 'win32' }, async t => {
    const root = await mkdtemp(join(tmpdir(), 'empire-missing-client-'));
    t.after(() => rm(root, { recursive: true }));
    execFileSync('git', ['init', '--quiet', root], { windowsHide: true });
    const source = fileURLToPath(new URL('../../', import.meta.url));
    const tools = ['clean-workspace/maintenance.ps1', 'clean-workspace/filesystem.ps1', 'clean-workspace/target.ps1',
      'clean-workspace/cache-policy.ps1', 'clean-workspace/cache-trace.ps1', 'clean-workspace/check-trace.mjs',
      'clean-workspace/checkout-policy.mjs', 'clean-workspace/cargo-build.mjs',
      'clean-workspace/verify-lease.mjs', 'job-lock/queue.mjs', 'build-cache/env.mjs', 'build-cache/worktree.mjs'];
    for (const tool of tools) {
      const path = join(root, 'tools', tool);
      await mkdir(dirname(path), { recursive: true });
      await copyFile(join(source, 'tools', tool), path);
    }
    // The maintained script resolves its target from its own Git common dir,
    // not the caller's cwd. Both the entry and its lease belong to this fixture.
    const queue = await JobQueue.open(join(root, '.git', 'empire-job-lock'));
    const lease = { id: 'client-proof', directory: queue.directory, ownerPid: process.pid, exclusive: true };
    await queue.update(jobs => jobs.push({ ...lease, slots: 2, supervisorPid: process.pid }));
    const env = { ...process.env, EMPIRE_JOB_LOCK_LEASE: JSON.stringify(lease) };
    const target = join(root, 'target'), profile = join(target, 'debug'), store = join(target, '.desktop-cache');
    const src = join(profile, 'build', 'empire-client', '1111111111111111');
    const fp = join(src, 'fingerprint', 'bin-empire-client');
    const canonical = join(store, 'client-debug.jsonl'), pending = join(store, 'pending');
    await mkdir(join(src, 'out'), { recursive: true });
    await mkdir(dirname(fp)); await mkdir(store);
    const binary = join(src, 'out', 'empire-client.exe');
    await writeFile(binary, 'fixture'); await link(binary, join(profile, 'empire-client.exe'));
    await writeFile(join(profile, '.cargo-lock'), '');
    await writeFile(fp, '0100000000000000');
    await writeFile(fp + '.json', JSON.stringify({ deps: [[0, 'empire_render', false, 42]] }));
    const stale = '{"reason":"build-finished","success":true}';
    await writeFile(canonical, stale);
    const { afterBuild } = await import(pathToFileURL(join(root, 'tools/clean-workspace/cargo-build.mjs')));
    const clean = (limits = headroom, native = false, age = null) => afterBuild(root, target, [stale], native, env, 'build', 0, { limits, age });
    const last = async () => JSON.parse(await readFile(join(store, 'last-clean.json'), 'utf8'));
    const manual = (...args) => execFileSync('pwsh', ['-NoProfile', '-NonInteractive', '-File',
      join(root, 'tools/clean-workspace/maintenance.ps1'), '-Mode', 'cache', ...args], { env, stdio: 'pipe' });
    await Promise.all([clean(), clean(), clean()]);
    const first = await last();
    assert.equal(first.status, 'missing-client');
    assert.match(first.missing, /Missing fingerprint for empire_render \(42\)/);
    assert.equal((await readdir(pending)).length, 1, 'concurrent callers register and diagnose the same failure once');
    await writeFile(join(store, 'target-size-generation'), 'unrelated-native-output'); await clean();
    assert.equal((await last()).request, first.request, 'unrelated Cargo writes do not repeat the same failure');
    assert.throws(() => manual('-Preview'), error => error.status === 1 && error.stderr.toString().includes('Missing fingerprint for empire_render (42)'));
    const low = { ...headroom, freeBytes: () => 19_999_999_999n };
    await clean(low); await clean(low);
    assert.equal((await readdir(pending)).length, 2, 'crossing the free-space limit retries once, not on every Cargo invocation');
    await clean(headroom, false, 1); await clean(low);
    assert.equal((await readdir(pending)).length, 3, 'a return to normal headroom arms the next crossing');
    const large = { ...headroom, now: now + 10 * minute, targetBytes: () => 35_000_000_001n };
    await clean(large); await clean(large);
    assert.equal((await readdir(pending)).length, 4, 'crossing the target-size limit also retries exactly once');
    await writeFile(canonical, stale + '\n');
    await clean();
    assert.equal((await readdir(pending)).length, 5, 'new trace must retry');
    await clean(headroom, true);
    assert.equal((await last()).status, 'failed', 'a genuinely rebuilt client bypasses the proof; invalid explicit trace is not cached');
    await clean();
    assert.equal((await last()).status, 'missing-client');

    // A deliberate manual repair needs no build: explicit maintenance always
    // rechecks the real graph and settles all outstanding requests on success.
    const provider = join(profile, 'build', 'renamed-package', '2222222222222222', 'fingerprint', 'lib-different');
    await mkdir(dirname(provider), { recursive: true });
    await writeFile(provider + '.json', '{"deps":[]}');
    await writeFile(provider, '2a00000000000000');
    manual();
    await clean(headroom, false, 0);
    assert.equal((await last()).status, 'resolved');
    assert.deepEqual(await readdir(pending), []);
    await rm(fp);
    await clean();
    const missingRoot = await last();
    assert.match(missingRoot.missing, /Missing fingerprint for currently promoted client unit/);
    await clean();
    assert.equal((await last()).request, missingRoot.request);
    await writeFile(fp, '0100000000000000'); await writeFile(binary, 'rebuilt native fixture client');
    const liveClock = { freeBytes: headroom.freeBytes, targetBytes: headroom.targetBytes };
    // A due non-test build invalidated the old hint. Refresh it for the
    // successful sweep, not for the duplicate caller or the next hot edit.
    await writeFile(join(store, 'target-size-generation'), 'new-output');
    let scans = 0;
    const refresh = { ...liveClock, targetBytes: () => { scans++; return 123n; } };
    await clean(refresh);
    assert.equal(scans, 1);
    assert.equal(JSON.parse(await readFile(join(store, 'target-size.json'), 'utf8')).generation, 'new-output');
    await clean(refresh, false, 1);
    assert.equal(scans, 1);
    const recovered = await Promise.all([clean(liveClock), clean(liveClock)]);
    assert.equal(recovered.filter(status => status === 'completed').length, 1, 'one successful sweep also settles a concurrent caller');
    assert.equal((await last()).status, 'completed');
  });

test('a due post-test sweep receives current pressure data without delaying ordinary builds or suppressing cleanup', async t => {
  const { target, directory } = await fixture(t);
  await receipt(directory, 31, 'completed', 0);
  let scans = 0;
  const options = { ...headroom, targetBytes: async () => { scans++; return 100n; } };
  assert.equal(await recentSweepMinutes(target, false, options), null);
  assert.equal(scans, 0);
  assert.equal(await recentSweepMinutes(target, false, { ...options, sizeDuringTests: true, outputsChanged: true }), null);
  assert.equal(scans, 1);
  assert.equal(await recentSweepMinutes(target, false, { ...options, sizeDuringTests: true }), null);
  assert.equal(scans, 1);
  assert.equal(await recentSweepMinutes(target, false, { ...options, sizeDuringTests: true, freeBytes: async () => 0n }), null);
  assert.equal(scans, 1);
});

import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { constants, copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { cargoEnvironment } from '../build-cache/env.mjs';
import { inheritedLease, requireLease } from './queue.mjs';
import { queueJob } from './run.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const entry = fileURLToPath(import.meta.url);
const scratch = join(root, 'tmp/native-jobs');
const profiles = {
  arena: {
    args: ['--release', '--locked', '--manifest-path', 'tools/sim-arena-rs/Cargo.toml'],
    binary: 'release/empire-sim-arena.exe',
  },
  fixed: {
    args: ['-p', 'empire-sim', '--example', 'economy-profile', '--release'],
    binary: 'release/examples/economy-profile.exe',
  },
  desktop: {
    args: ['-p', 'empire-client', '--bin', 'empire-client'],
    binary: 'debug/empire-client.exe',
  },
};

const digest = path => createHash('sha256').update(readFileSync(path)).digest('hex');
// Match sim:lab's cross-worktree input fingerprint (CRLF is not content).
const registryDigest = () => createHash('sha256')
  .update(readFileSync(join(root, 'crates/empire-client/src/host/registry.generated.json'), 'utf8').replace(/\r\n/g, '\n'))
  .digest('hex');

function run(program, args, env) {
  const child = spawnSync(program, args, { cwd: root, env, stdio: 'inherit', windowsHide: true });
  if (child.error) throw child.error;
  if (child.status !== 0) throw Error(`${program} failed (${child.signal ?? child.status})`);
}

// Only the compile worker touches the shared target, including Cargo's
// worktree invalidation and the final copy. An old exclusive lease is safe too.
async function prepare(kind, directory) {
  const lease = await requireLease(inheritedLease()?.exclusive);
  if (!lease.exclusive && lease.resource !== 'compile') throw Error('Native builds need a compile or exclusive lease');
  const start = performance.now();
  const profile = profiles[kind];
  const env = cargoEnvironment(root);
  const registrySha256 = kind === 'arena' ? registryDigest() : undefined;
  const args = ['build', ...profile.args, '--jobs', '8'];
  console.log(`[${kind}] cargo ${args.join(' ')}`);
  run(process.execPath, ['tools/build-cache/cargo.mjs', ...args], env);
  if (kind === 'arena' && registrySha256 !== registryDigest()) throw Error('Arena registry changed during build');
  const target = env.CARGO_TARGET_DIR;
  const source = join(target, profile.binary);
  const binary = join(directory, basename(source));
  if (kind === 'desktop') {
    // Use the same PE import walker as desktop-probe; PATH into target/debug
    // would leave Bevy DLLs locked while the interactive game is running.
    run('python', ['-B', '-c', [
      'import sys',
      'from pathlib import Path',
      'sys.path.insert(0, "tools/desktop-probe")',
      'from runtime import stage',
      'stage(Path(sys.argv[1]), Path(sys.argv[2]))',
    ].join('; '), source, directory], env);
  } else {
    copyFileSync(source, binary, constants.COPYFILE_EXCL);
  }
  const engine = kind === 'desktop' ? undefined : digest(binary);
  const buildMs = Math.round(performance.now() - start);
  writeFileSync(join(directory, 'build.json'), JSON.stringify({
    kind, target, source, binary, engine, registrySha256, buildMs, queueMs: lease.waitMs ?? 0,
  }), { flag: 'wx' });
}

export async function withPrepared(kind, use) {
  mkdirSync(scratch, { recursive: true });
  const directory = mkdtempSync(join(scratch, kind + '-'));
  try {
    if (inheritedLease()) await prepare(kind, directory);
    else {
      const code = await queueJob(kind + '-build', [process.execPath, entry, kind, directory],
        { cwd: root, resource: 'compile' });
      if (code !== 0) return code;
    }
    const built = JSON.parse(readFileSync(join(directory, 'build.json'), 'utf8'));
    return await use(built);
  } finally {
    // Only the transient client/engine copies belong here, never reports.
    const exe = join(directory, basename(profiles[kind].binary));
    const files = readdirSync(directory);
    if (files.includes(basename(exe))) {
      try { unlinkSync(exe); }
      catch (error) {
        if (kind !== 'desktop' || !['EBUSY', 'EPERM'].includes(error.code)) throw error;
        // Returning to the lobby starts a new client from this same private
        // copy before the old one exits. Never retire its DLLs mid-session.
        run('pwsh.exe', ['-NoProfile', '-NonInteractive', '-Command', [
          'do {',
          '  $mine = Get-Process -Name empire-client -ErrorAction SilentlyContinue | Where-Object Path -EQ $env:EMPIRE_STAGED_EXE',
          '  if ($mine) { $mine | Wait-Process -ErrorAction SilentlyContinue }',
          '} while ($mine)',
          'exit 0',
        ].join('\n')], { ...process.env, EMPIRE_STAGED_EXE: exe });
        unlinkSync(exe);
      }
    }
    for (const file of files) {
      if (file === 'build.json' || (kind === 'desktop' && /\.dll$/i.test(file))) unlinkSync(join(directory, file));
    }
    if (!readdirSync(directory).length) rmdirSync(directory);
  }
}

// Re-enter the JS runner inside a supervised CPU job. The outer process
// owns the snapshot until all children exit, including failures.
export async function simulation(name, kind, options, execute) {
  const parent = inheritedLease();
  if (parent) {
    const lease = await requireLease(parent.exclusive);
    if (lease.exclusive) {
      return kind ? withPrepared(kind, execute) : execute({ queueMs: lease.waitMs ?? 0, buildMs: 0 });
    }
    // long-match-gates used an old shared slot to run an already pinned
    // --engine. It never needs to promote the lease for a build.
    if (!kind && options.legacyShared && (!lease.resource || lease.resource === 'shared')) {
      return execute({ queueMs: lease.waitMs ?? 0, buildMs: 0 });
    }
    if (lease.resource !== 'sim' || lease.threads < (options.minThreads ?? options.threads)) {
      throw Error('Insufficient simulation lease');
    }
    if (kind && !process.env.EMPIRE_JOB_SNAPSHOT) throw Error('Invoke this runner directly to queue its build before simulation');
    const built = kind ? JSON.parse(process.env.EMPIRE_JOB_SNAPSHOT) : { queueMs: 0, buildMs: 0 };
    if (kind && (built.kind !== kind || digest(built.binary) !== built.engine)) {
      throw Error('Prepared simulation executable changed before launch');
    }
    built.queueMs += lease.waitMs ?? 0;
    if (options.minThreads !== undefined) built.workerLimit = Math.min(lease.threads, options.threads);
    return execute(built);
  }
  const queue = built => queueJob(name, [process.execPath, ...process.argv.slice(1)], {
    ...options, resource: 'sim',
    env: built ? { ...process.env, EMPIRE_JOB_SNAPSHOT: JSON.stringify(built) } : process.env,
  });
  return kind ? withPrepared(kind, queue) : queue();
}

if (process.argv[1] && resolve(process.argv[1]) === entry) {
  const [kind, directory] = process.argv.slice(2);
  if (!Object.hasOwn(profiles, kind)) throw Error('Unknown build profile');
  await prepare(kind, directory);
}

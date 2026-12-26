import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

test('two real leases, fake Cargo: pinned bytes survive a relink; a modified copy fails closed', () => {
  const tmp = fileURLToPath(new URL('../../tmp/', import.meta.url));
  mkdirSync(tmp, { recursive: true });
  const cwd = mkdtempSync(join(tmp, 'job-lock-native-'));
  const directories = ['tools', 'tools/job-lock', 'tools/build-cache', 'tmp', 'tmp/native-jobs', 'queue', 'target', 'target/release',
    'crates', 'crates/empire-client', 'crates/empire-client/src', 'crates/empire-client/src/host'];
  const put = (name, data) => writeFileSync(join(cwd, name), data);
  try {
    for (const dir of directories) mkdirSync(join(cwd, dir));
    put('crates/empire-client/src/host/registry.generated.json', '{}\r\n');
    // Copy only the launcher. Use the real CLI, worker and supervisor with
    // an isolated queue, and never let Cargo touch this checkout's target.
    copyFileSync(new URL('native.mjs', import.meta.url), join(cwd, 'tools/job-lock/native.mjs'));
    put('tools/job-lock/queue.mjs', `export * from '${new URL('queue.mjs', import.meta.url)}';`);
    put('tools/job-lock/run.mjs', `
      import { writeFileSync } from 'node:fs';
      import { queueJob as submit } from '${new URL('run.mjs', import.meta.url)}';
      export function queueJob(name, command, opts) {
        if (opts.resource === 'sim') {
          const { source, binary } = JSON.parse(opts.env.EMPIRE_JOB_SNAPSHOT);
          writeFileSync(process.env.TAMPER ? binary : source, 'next build');
        }
        return submit(name, command, opts);
      }`);
    put('tools/build-cache/env.mjs', `
      export const cargoEnvironment = root => ({...process.env, CARGO_TARGET_DIR: root + 'target'});
    `);
    put('tools/build-cache/cargo.mjs', `
      import assert from 'node:assert/strict';
      import { writeFileSync } from 'node:fs';
      import { requireLease } from '../job-lock/queue.mjs';
      assert.equal((await requireLease()).resource, 'compile');
      assert.equal(process.argv.at(-1), '8');
      if (process.env.TAMPER === 'registry') {
        writeFileSync('crates/empire-client/src/host/registry.generated.json', 'changed');
      }
      writeFileSync('target/release/empire-sim-arena.exe', 'our build');
    `);
    put('test.mjs', `
      import assert from 'node:assert/strict';
      import { readFileSync } from 'node:fs';
      import { simulation } from './tools/job-lock/native.mjs';
      import { requireLease } from './tools/job-lock/queue.mjs';
      import { createHash } from 'node:crypto';
      process.exitCode = await simulation('test', 'arena', { threads: 3 }, async ({ binary, source, registrySha256 }) => {
        assert.equal(registrySha256, createHash('sha256').update('{}\\n').digest('hex'));
        const lease = await requireLease();
        assert.equal(lease.resource, 'sim');
        assert.equal(lease.threads, 3);
        assert.equal(readFileSync(binary, 'utf8'), 'our build');
        assert.equal(readFileSync(source, 'utf8'), 'next build');
        console.log('checked snapshot');
        return 0;
      });
    `);
    const env = { ...process.env, EMPIRE_JOB_LOCK_DIR: join(cwd, 'queue') };
    delete env.EMPIRE_JOB_LOCK_LEASE;
    for (const TAMPER of ['', 'yes', 'registry']) {
      const child = spawnSync(process.execPath, ['test.mjs'], {
        env: { ...env, TAMPER }, cwd, windowsHide: true, encoding: 'utf8', timeout: 30000,
      });
      assert.equal(child.status, TAMPER ? 1 : 0, child.stderr);
      if (TAMPER === 'registry') assert.match(child.stderr, /registry changed during build/);
      else if (TAMPER) assert.match(child.stderr, /executable changed before launch/);
      else assert.match(child.stdout, /checked snapshot/);
      assert.deepEqual(readdirSync(join(cwd, 'tmp/native-jobs')), []);
    }
    put('shared.mjs', `
      import assert from 'node:assert/strict';
      import { simulation } from './tools/job-lock/native.mjs';
      const run = legacyShared => simulation('pinned', null, { threads: 8, legacyShared }, () => 'ran');
      await assert.rejects(run(undefined), /Insufficient simulation lease/);
      assert.equal(await run(true), 'ran');
    `);
    const cli = fileURLToPath(new URL('cli.mjs', import.meta.url));
    const shared = spawnSync(process.execPath, [cli, 'run', '--name', 'test-shared', '--', process.execPath, 'shared.mjs'], {
      env, cwd, windowsHide: true, encoding: 'utf8', timeout: 30000,
    });
    assert.equal(shared.status, 0, shared.stderr);
  } finally {
    for (const name of [...directories.reverse(), '']) {
      const path = join(cwd, name);
      for (const file of readdirSync(path, { withFileTypes: true })) if (file.isFile()) unlinkSync(join(path, file.name));
      rmdirSync(path);
    }
  }
});

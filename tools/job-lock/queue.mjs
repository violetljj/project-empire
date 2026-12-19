import { execFileSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, realpath, rename, unlink, writeFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

export const CAPACITY = 2;
export const LEASE_ENV = 'EMPIRE_JOB_LOCK_LEASE';

function sharedDirectory() {
  const checkout = fileURLToPath(new URL('../../', import.meta.url));
  const common = execFileSync('git', [
    '-C', checkout, 'rev-parse', '--path-format=absolute', '--git-common-dir',
  ], { encoding: 'utf8', windowsHide: true }).trim();
  return join(common, 'empire-job-lock');
}

export function processExists(pid) {
  if (!Number.isSafeInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    if (error.code === 'ESRCH') return false;
    if (error.code === 'EPERM' || error.code === 'EACCES') return true;
    throw error;
  }
}

export function isRunning(job) {
  return Boolean(job.guardianPid || job.supervisorPid || job.childPid);
}

async function acquire(pipe) {
  // libuv binds the first Windows pipe instance exclusively. The OS closes it after a crash.
  for (;;) {
    const server = createServer(socket => socket.destroy());
    try {
      await new Promise((ready, reject) => {
        server.once('error', reject);
        server.listen(pipe, ready);
      });
      return () => new Promise(done => server.close(done));
    } catch (error) {
      if (error.code !== 'EADDRINUSE') throw error;
      await delay(35);
    }
  }
}

export class JobQueue {
  static async open(directory = process.env.EMPIRE_JOB_LOCK_DIR) {
    if (process.platform !== 'win32') throw new Error('job-lock requires Windows named pipes');
    const path = resolve(directory || sharedDirectory());
    await mkdir(path, { recursive: true });
    return new JobQueue(await realpath(path));
  }

  constructor(directory) {
    this.directory = directory;
    this.file = join(directory, 'queue.json');
    const key = createHash('sha256').update(directory.toLowerCase()).digest('hex');
    this.pipe = `\\\\.\\pipe\\empire-job-lock-${key}`;
  }

  async update(action) {
    const unlock = await acquire(this.pipe);
    try {
      const raw = await readFile(this.file, 'utf8').catch(error => {
        if (error.code === 'ENOENT') return '[]';
        throw error;
      });
      const jobs = JSON.parse(raw).filter(job => (
        processExists(job.ownerPid) || processExists(job.guardianPid) ||
        processExists(job.supervisorPid) || processExists(job.childPid)
      ));
      let saved = raw;
      const save = async () => {
        const next = JSON.stringify(jobs);
        if (next === saved) return;
        const draft = join(this.directory, `${process.pid}-${randomUUID()}.next`);
        try {
          await writeFile(draft, next, { flag: 'wx' });
          await rename(draft, this.file);
        } catch (error) {
          await unlink(draft).catch(cleanup => {
            if (cleanup.code !== 'ENOENT') throw cleanup;
          });
          throw error;
        }
        saved = next;
      };
      const result = await action(jobs, save);
      await save();
      return result;
    } finally {
      await unlock();
    }
  }
}

export function inheritedLease() {
  const raw = process.env[LEASE_ENV];
  return raw ? JSON.parse(raw) : null;
}

export async function requireLease(exclusive = false) {
  const lease = inheritedLease();
  if (typeof lease?.directory !== 'string' || (exclusive && !lease.exclusive)) {
    throw new Error('Run this operation through job-lock run' + (exclusive ? ' --exclusive' : ''));
  }
  const queue = await JobQueue.open(lease.directory);
  await queue.update(jobs => {
    const running = jobs.filter(isRunning);
    const current = running.find(job => job.id === lease.id && job.ownerPid === lease.ownerPid);
    if (!current || !processExists(current.supervisorPid) ||
        (lease.exclusive && (current.resource || current.slots !== CAPACITY)) ||
        (current.resource && (current.resource !== lease.resource || current.threads !== lease.threads)) ||
        (!current.resource && lease.resource && lease.resource !== (current.slots === CAPACITY ? 'exclusive' : 'shared')) ||
        (exclusive && running.length !== 1)) {
      throw new Error('The inherited job-lock lease is no longer ' + (exclusive ? 'exclusive' : 'active'));
    }
    if (current.startedAt && current.since) lease.waitMs = current.startedAt - current.since;
  });
  return lease;
}

export const requireExclusiveLease = () => requireLease(true);

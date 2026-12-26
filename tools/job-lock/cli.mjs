import { fork, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { constants } from 'node:os';
import { win32 } from 'node:path';
import { watch } from 'node:fs';
import { parseArgs } from 'node:util';

import { CAPACITY, inheritedLease, isRunning, JobQueue, processExists, requireLease } from './queue.mjs';
import { grant, describe, request, SIM_BUDGET, THREAD_BUDGET } from './resources.mjs';

const USAGE = 'Usage: node tools/job-lock/cli.mjs run --name <label> [--exclusive | --resource compile|sim|gpu|light [--threads N] [--min-threads N (lease-aware sim) | --background (fixed sim, up to 6)] [--output path]] [--dir <path>] -- <program> [args...]';

function parse(argv) {
  const separator = argv.indexOf('--');
  if (argv[0] !== 'run' || separator < 0 || separator + 1 === argv.length) throw new Error(USAGE);
  const { values } = parseArgs({
    args: argv.slice(1, separator),
    options: {
      name: { type: 'string' }, exclusive: { type: 'boolean' }, dir: { type: 'string' },
      resource: { type: 'string' }, threads: { type: 'string' }, output: { type: 'string', multiple: true },
      'min-threads': { type: 'string' }, background: { type: 'boolean' },
    },
  });
  if (!values.name?.trim() || /[\r\n]/.test(values.name)) throw new Error(USAGE);
  return { ...values, minThreads: values['min-threads'], command: argv.slice(separator + 1) };
}

function launchArgs([program, ...args]) {
  let command = program;
  if (/^[\w.-]+$/.test(program)) {
    const found = spawnSync('where.exe', [program], { encoding: 'utf8', windowsHide: true });
    command = found.stdout?.split(/\r?\n/).find(path => /\.(?:exe|com|cmd|bat)$/i.test(path)) ?? program;
  }
  if (!['.cmd', '.bat'].includes(win32.extname(command).toLowerCase())) {
    return { command, args };
  }
  // CreateProcess cannot open a batch shim directly. Keep this shell path to literal arguments.
  const tokens = [command, ...args];
  if (tokens.some(value => /["%!^&|<>\r\n\0]/.test(value))) {
    throw new Error('Use the native executable for arguments containing Windows shell metacharacters');
  }
  const quoted = tokens.map(value => `"${value.replace(/\\+$/, '$&$&')}"`).join(' ');
  return {
    command: process.env.ComSpec ?? 'cmd.exe',
    args: ['/d', '/s', '/v:off', '/c', `"${quoted}"`],
    windowsVerbatimArguments: true,
  };
}

function startWorker() {
  const child = fork(new URL('./worker.mjs', import.meta.url), [], {
    stdio: ['inherit', 'inherit', 'inherit', 'ipc'],
    windowsHide: true,
    execArgv: [],
  });
  let reportSupervisor;
  let reportStart;
  const supervised = new Promise(resolve => { reportSupervisor = resolve; });
  const launched = new Promise(resolve => { reportStart = resolve; });
  child.on('message', message => {
    if (message.stage === 'supervised') reportSupervisor(message.pid);
    if (message.stage === 'started') reportStart(message.pid);
  });
  child.once('error', error => console.error(`[job-lock] ${error.message}`));
  const done = new Promise(resolve => child.once('close', (code, signal) => {
    reportSupervisor(undefined);
    reportStart(undefined);
    resolve(code ?? (128 + (constants.signals[signal] || 1)));
  }));
  return { child, supervised, launched, done };
}

function send(worker, message) {
  if (worker?.child.connected) worker.child.send(message, () => {});
}

function labels(jobs) {
  const shown = jobs.slice(0, 3).map(job => `${job.name} (PID ${job.ownerPid})`).join(', ');
  return jobs.length > 3 ? `${shown}, … (${jobs.length} total)` : shown || 'none';
}

// Arm while holding the mutex so a completion between unlock and await is
// never lost. Watch the directory: queue.json is replaced with an atomic rename.
// A dead owner may leave no notification, so periodically reap stale tickets.
function queueChange(directory) {
  let notify;
  const done = new Promise(resolve => { notify = resolve; });
  let watcher, timer;
  const cancel = () => {
    clearTimeout(timer);
    watcher?.close();
    notify();
  };
  const poll = error => {
    console.warn(`[job-lock] file notifications unavailable; polling instead: ${error.message}`);
    watcher?.close();
    clearTimeout(timer);
    timer = setTimeout(cancel, 250);
  };
  try {
    watcher = watch(directory, (_, file) => {
      if (!file || file.toLowerCase() === 'queue.json') cancel();
    });
    watcher.on('error', poll);
    timer = setTimeout(cancel, 6000);
  } catch (error) { poll(error); }
  return { done, cancel };
}

async function status(args) {
  const { values } = parseArgs({ args, options: { dir: { type: 'string' }, json: { type: 'boolean' } } });
  const queue = await JobQueue.open(values.dir);
  const rows = await queue.update(jobs => jobs.map(job => ({
    name: job.name, state: isRunning(job) ? 'running' : 'waiting', slots: job.slots,
    ownerPid: job.ownerPid, childPid: job.childPid ?? null, ...describe(job),
    queuedSeconds: job.since ? Math.floor((Date.now() - job.since) / 1000) : null,
    waitSeconds: job.since && (job.startedAt || !isRunning(job))
      ? Math.floor(((job.startedAt ?? Date.now()) - job.since) / 1000) : null,
    runningSeconds: job.startedAt ? Math.floor((Date.now() - job.startedAt) / 1000) : null,
  })));
  if (values.json) console.log(JSON.stringify({ capacity: CAPACITY, threadBudget: THREAD_BUDGET, simBudget: SIM_BUDGET, jobs: rows }));
  else if (rows.length) console.table(rows);
  else console.log('[job-lock] idle');
}

// Prepared long-match gates previously used clean-workspace's exclusive
// verifier. Keep its shared-directory check without relaxing cleanup's policy.
async function requireLane(resource) {
  if (!['compile', 'sim'].includes(resource)) throw Error('Expected require compile|sim');
  const lease = await requireLease(inheritedLease()?.exclusive);
  const shared = await JobQueue.open('');
  if (lease.directory.toLowerCase() !== shared.directory.toLowerCase()) {
    throw Error('This operation requires the repository’s shared job queue');
  }
  if (lease.exclusive) return;
  if (resource === 'sim' && (!lease.resource || lease.resource === 'shared')) return;
  if (lease.resource !== resource || lease.threads !== 8) throw Error('Expected an 8-thread ' + resource + ' lease');
}

async function run(options) {
  const queue = await JobQueue.open(options.dir);
  const launch = launchArgs(options.command);
  const { name, exclusive = false } = options;
  const lease = { directory: queue.directory, id: randomUUID(), ownerPid: process.pid, exclusive };
  const ticket = { id: lease.id, ownerPid: process.pid, name, since: Date.now(), ...request(options) };
  const parentLease = inheritedLease();
  let worker;
  let stopping, changed;
  let queued = false;
  let launched = false;
  const signalHandlers = Object.entries({ SIGINT: 130, SIGTERM: 143, SIGBREAK: 149 })
    .map(([signal, code]) => [signal, () => {
      stopping ??= code;
      changed?.cancel();
      send(worker, { action: 'stop' });
    }]);
  for (const [signal, handler] of signalHandlers) process.on(signal, handler);

  try {
    await queue.update(async (jobs, save) => {
      if (parentLease?.directory?.toLowerCase() === queue.directory.toLowerCase() &&
          jobs.some(job => job.id === parentLease.id && isRunning(job))) {
        throw new Error('This command already holds a job-lock slot. Run the nested program directly.');
      }
      jobs.push(ticket);
      await save();
      queued = true;
      console.error(`[job-lock] queued ${name}`);
    });

    let lastWait;
    while (!stopping) {
      const wait = await queue.update(async (jobs, save) => {
        const index = jobs.findIndex(job => job.id === ticket.id);
        const current = jobs[index];
        const running = jobs.filter(isRunning);
        const ahead = jobs.slice(0, index).filter(job => !isRunning(job));
        if (stopping || current === undefined) return null;
        const admission = grant(current, running, ahead);
        if (!admission) {
          changed = queueChange(queue.directory);
          const hint = running.length > 3 || ahead.length > 3 ? '; full queue: pnpm jobs:status' : '';
          return `[job-lock] ${name} waiting for active jobs [${labels(running)}] and earlier tickets [${labels(ahead)}]${hint}`;
        }

        if (admission !== current) current.threads = admission.threads;
        worker = startWorker();
        current.guardianPid = worker.child.pid;
        // Native and Python children read their lease directly. Capture
        // admission time here; requireLease can refine it after launch.
        Object.assign(lease, describe(current), { waitMs: Math.max(0, Date.now() - current.since) });
        await save();
        send(worker, stopping ? { action: 'stop' } : { action: 'prepare', launch, lease });
        const supervisorPid = await worker.supervised;
        if (supervisorPid !== undefined) {
          current.supervisorPid = supervisorPid;
          await save();
          send(worker, { action: stopping ? 'stop' : 'launch' });
        }
        const pid = await worker.launched;
        if (pid !== undefined) {
          current.childPid = pid;
          current.startedAt = Date.now();
          await save();
          launched = true;
          console.error(`[job-lock] started ${name}`);
        }
        return null;
      });
      if (!wait) break;
      if (wait !== lastWait) console.error(wait);
      lastWait = wait;
      await changed.done;
      changed = undefined;
    }
    const code = worker ? await worker.done : 1;
    if (!stopping && code === 0 && !launched) throw new Error(`No process started for ${name}`);
    return stopping ?? code;
  } finally {
    changed?.cancel();
    // Closing IPC asks the worker to cancel its Windows Job Object on failed launch or interruption.
    if (worker?.child.connected) worker.child.disconnect();
    if (worker) await worker.done;
    try {
      if (queued) await queue.update(jobs => {
        const index = jobs.findIndex(job => job.id === ticket.id);
        if (index < 0) return;
        const current = jobs[index];
        if (processExists(current.supervisorPid) || processExists(current.childPid)) {
          // A worker killed externally may leave its command running. Keep the slot until it exits.
          current.ownerPid = 0;
          delete current.guardianPid;
        } else {
          jobs.splice(index, 1);
        }
      });
    } finally {
      for (const [signal, handler] of signalHandlers) process.off(signal, handler);
    }
  }
}

try {
  if (process.argv[2] === 'status') await status(process.argv.slice(3));
  else if (process.argv[2] === 'require') await requireLane(process.argv[3]);
  else process.exitCode = await run(parse(process.argv.slice(2)));
} catch (error) {
  console.error(`[job-lock] ${error.message}`);
  process.exitCode = 1;
}

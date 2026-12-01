import { fork, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { constants } from 'node:os';
import { win32 } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { parseArgs } from 'node:util';

import { CAPACITY, inheritedLease, isRunning, JobQueue, processExists } from './queue.mjs';

const USAGE = 'Usage: node tools/job-lock/cli.mjs run --name <label> [--exclusive] [--dir <path>] -- <program> [args...]';

function parse(argv) {
  const separator = argv.indexOf('--');
  if (argv[0] !== 'run' || separator < 0 || separator + 1 === argv.length) throw new Error(USAGE);
  const { values } = parseArgs({
    args: argv.slice(1, separator),
    options: { name: { type: 'string' }, exclusive: { type: 'boolean' }, dir: { type: 'string' } },
  });
  if (!values.name?.trim() || /[\r\n]/.test(values.name)) throw new Error(USAGE);
  return { ...values, command: argv.slice(separator + 1) };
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
  return jobs.map(job => `${job.name} (PID ${job.ownerPid})`).join(', ') || 'none';
}

async function run(options) {
  const queue = await JobQueue.open(options.dir);
  const launch = launchArgs(options.command);
  const { name, exclusive = false } = options;
  const lease = { directory: queue.directory, id: randomUUID(), ownerPid: process.pid, exclusive };
  const ticket = { id: lease.id, ownerPid: process.pid, name, slots: exclusive ? CAPACITY : 1 };
  const parentLease = inheritedLease();
  let worker;
  let stopping;
  let queued = false;
  let launched = false;
  const signalHandlers = Object.entries({ SIGINT: 130, SIGTERM: 143, SIGBREAK: 149 })
    .map(([signal, code]) => [signal, () => {
      stopping ??= code;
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
        const activeSlots = running.reduce((total, job) => total + job.slots, 0);
        if (stopping || current === undefined) return null;
        if (ahead.length || activeSlots + current.slots > CAPACITY) {
          return `[job-lock] ${name} waiting for active jobs [${labels(running)}] and earlier tickets [${labels(ahead)}]`;
        }

        worker = startWorker();
        current.guardianPid = worker.child.pid;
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
          await save();
          launched = true;
          console.error(`[job-lock] started ${name}`);
        }
        return null;
      });
      if (!wait) break;
      if (wait !== lastWait) console.error(wait);
      lastWait = wait;
      await delay(120);
    }
    const code = worker ? await worker.done : 1;
    if (!stopping && code === 0 && !launched) throw new Error(`No process started for ${name}`);
    return stopping ?? code;
  } finally {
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
  process.exitCode = await run(parse(process.argv.slice(2)));
} catch (error) {
  console.error(`[job-lock] ${error.message}`);
  process.exitCode = 1;
}

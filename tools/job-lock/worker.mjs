import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { createServer } from 'node:net';
import { constants } from 'node:os';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';

import { LEASE_ENV } from './queue.mjs';

const windowsJob = fileURLToPath(new URL('./windows-job.ps1', import.meta.url));
let server;
let control;
let supervisor;
let launching = false;
let dispatched = false;
let stopped = false;

function notify(message) {
  if (process.connected) process.send(message, () => {});
}

function finish() {
  control?.destroy();
  server?.close(() => {});
  if (process.connected) process.disconnect();
}

function stop() {
  if (stopped) return;
  stopped = true;
  if (!supervisor) {
    finish();
  } else if (dispatched) {
    // EOF tells the Windows supervisor to terminate only its own Job Object.
    control.destroy();
  } else {
    supervisor.kill();
  }
}

function dispatch() {
  if (launching && control && !stopped && !dispatched) {
    dispatched = true;
    control.write('run\n');
  }
}

function quoteArg(value) {
  if (value && !/[\s"]/u.test(value)) return value;
  return `"${value.replace(/(\\*)"/g, '$1$1\\"').replace(/\\+$/, '$&$&')}"`;
}

async function prepare({ launch, lease }) {
  const name = `empire-job-control-${randomUUID()}`;
  server = createServer(socket => {
    if (stopped || control) {
      socket.destroy();
      return;
    }
    control = socket;
    socket.on('error', stop);
    createInterface({ input: socket, crlfDelay: Infinity }).once('line', line => {
      const pid = Number(line);
      if (Number.isSafeInteger(pid) && pid > 0) notify({ stage: 'started', pid });
    });
    dispatch();
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(`\\\\.\\pipe\\${name}`, resolve);
  });
  if (stopped) return;

  const commandLine = [quoteArg(launch.command), ...(
    launch.windowsVerbatimArguments ? launch.args : launch.args.map(quoteArg)
  )].join(' ');
  supervisor = spawn('powershell.exe', [
    '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', windowsJob, '-ControlPipe', name,
  ], {
    stdio: 'inherit',
    windowsHide: true,
    env: { ...process.env, [LEASE_ENV]: JSON.stringify(lease), EMPIRE_JOB_LOCK_COMMAND_LINE: commandLine },
  });
  supervisor.once('spawn', () => notify({ stage: 'supervised', pid: supervisor.pid }));
  supervisor.once('error', error => console.error(`[job-lock] ${error.message}`));
  supervisor.once('close', (code, signal) => {
    process.exitCode = code ?? (128 + (constants.signals[signal] || 1));
    // The launch report and process exit use different handles. Drain the report before exiting.
    if (control && !control.closed) control.once('close', finish);
    else finish();
  });
}

for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.on(signal, stop);
process.on('disconnect', stop);
process.on('message', message => {
  if (message.action === 'stop') stop();
  if (message.action === 'launch') {
    launching = true;
    dispatch();
  }
  if (message.action === 'prepare' && !stopped && !server) {
    prepare(message).catch(error => {
      console.error(`[job-lock] ${error.message}`);
      process.exitCode = 1;
      stop();
    });
  }
});

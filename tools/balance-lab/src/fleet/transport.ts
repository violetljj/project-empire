import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { gzipSync } from 'node:zlib';
import type { BatchConfig, BatchResult } from '../batch/types.js';

export interface FleetWorker {
  run(index: number): Promise<BatchResult>;
  close(): Promise<void>;
}

// This code runs in a fresh Node process on either host. Its event loop must stay
// responsive to stdin EOF even when a match is spending minutes in synchronous JS.
const supervisor = String.raw`
const { createInterface } = require('node:readline');
const { Worker } = require('node:worker_threads');
let thread, stopping = false;
const send = value => process.stdout.write(JSON.stringify(value) + '\n');
function stop(error) {
  if (stopping) return;
  stopping = true;
  if (error) { send({ error: String(error) }); process.exitCode = 1; }
  if (thread) thread.terminate();
  process.stdin.destroy();
}
const input = createInterface({ input: process.stdin, crlfDelay: Infinity });
input.on('line', line => {
  if (stopping) return;
  try {
    const message = JSON.parse(line);
    if (thread) { thread.postMessage(message.index); return; }
    const code = require('node:zlib').gunzipSync(Buffer.from(message.gzip, 'base64')).toString('utf8');
    thread = new Worker(code, {
      eval: true, workerData: message.config, execArgv: [], stdout: true, stderr: true
    });
    thread.stdout.pipe(process.stderr, { end: false });
    thread.stderr.pipe(process.stderr, { end: false });
    thread.on('message', send);
    thread.once('error', stop);
    thread.once('exit', code => stop(new Error('runner exited with code ' + code)));
  } catch (error) { stop(error); }
});
input.once('close', () => stop());
process.stdin.on('error', () => stop());
process.stdout.on('error', () => stop());
`;

// The CJS bundle and this entry point share the same worker and module.exports.
const runnerEntry = String.raw`
;(async () => {
  const { parentPort, workerData } = require('node:worker_threads');
  const run = await module.exports.createRunner(workerData);
  if (typeof run !== 'function') throw new Error('createRunner did not return a function');
  parentPort.on('message', async index => {
    try { parentPort.postMessage({ index, result: await run(index) }); }
    catch (error) { parentPort.postMessage({ index, error: String(error) }); }
  });
  parentPort.postMessage({ ready: true });
})().catch(error => { throw error; });
`;

// One immutable payload for every lane. Base64 keeps the line-oriented SSH
// protocol intact, including for bundles with non-ASCII game content.
export function packFleetKernel(bundle: string) {
  return { gzip: gzipSync(bundle + '\n' + runnerEntry, { level: 5 }).toString('base64') };
}

function spawnWorker(host: string) {
  const options = { windowsHide: true, stdio: 'pipe' as const };
  if (host === 'local') return spawn(process.execPath, ['-e', supervisor], options);
  if (host.startsWith('-') || !/^[a-z\d_.:@%[\]-]+$/i.test(host)) throw new Error(`Invalid SSH destination: ${host}`);
  // ssh executes this through the login shell. Base64 avoids expanding JS
  // syntax in either a POSIX shell, cmd or PowerShell; the source travels on stdin.
  const bootstrap = Buffer.from(supervisor).toString('base64');
  const command = `node -e "eval(Buffer.from('${bootstrap}','base64').toString())"`;
  return spawn('ssh', ['-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
    '-o', 'ConnectTimeout=15', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3',
    '--', host, command], options);
}

interface Pending {
  index: number;
  resolve: (result: BatchResult) => void;
  reject: (cause: Error) => void;
}

function isOfficialResult(value: unknown): value is BatchResult {
  if (!value || typeof value !== 'object') return false;
  const result = value as Partial<BatchResult>;
  return (result.outcome === 'a' || result.outcome === 'b' || result.outcome === 'draw') &&
    [result.ticks, result.aRemaining, result.bRemaining].every(n => Number.isSafeInteger(n) && n! >= 0);
}

export async function startFleetWorker(host: string, bundle: string | ReturnType<typeof packFleetKernel>,
  config: BatchConfig, signal?: AbortSignal): Promise<FleetWorker> {
  signal?.throwIfAborted();
  if (config.mode !== 'rts' || !config.untilVictory) throw new Error('Fleet workers require official-victory RTS mode');
  const child = spawnWorker(host);
  let pending: Pending | undefined;
  let stopped: Error | undefined;
  let ready = false, stderr = '';
  let forceClose: NodeJS.Timeout | undefined;
  let finishInit!: () => void;
  let failInit!: (reason: Error) => void;
  const initialized = new Promise<void>((resolve, reject) => { finishInit = resolve; failInit = reject; });
  function stop(reason: string) {
    if (stopped) return;
    const where = pending ? ` at index ${pending.index}` : '';
    stopped = new Error(`Fleet worker ${host}${where}: ${reason}`);
    failInit(stopped);
    pending?.reject(stopped);
    pending = undefined;
    child.stdin.end(); // Remote supervisor terminates its worker thread on EOF.
    forceClose = setTimeout(() => child.kill('SIGKILL'), 2500).unref();
  }
  const closed = new Promise<void>(resolve => {
    child.once('close', (code, signal) => {
      stop(`process exited (${signal ?? code})${stderr ? ': ' + stderr.trim() : ''}`);
      clearTimeout(forceClose);
      resolve();
    });
  });
  child.on('error', error => stop(error.message));
  child.stdin.on('error', error => stop(error.message));
  child.stderr.setEncoding('utf8').on('data', (part: string) => { stderr = (stderr + part).slice(-2048); });
  const lines = createInterface({ input: child.stdout, crlfDelay: Infinity });
  lines.on('close', () => stop(`stdout closed${stderr ? ': ' + stderr.trim() : ''}`));
  lines.on('error', error => stop(error.message));
  lines.on('line', line => {
    if (stopped) return;
    try {
      const reply = JSON.parse(line);
      if (typeof reply.error === 'string') { stop(reply.error); return; }
      if (!ready && reply.ready === true) { ready = true; finishInit(); return; }
      if (!pending || reply.index !== pending.index || !isOfficialResult(reply.result)) {
        stop('invalid match response'); return;
      }
      const current = pending;
      pending = undefined;
      current.resolve(reply.result);
    } catch (error) { stop(String(error)); }
  });
  const abortInit = () => {
    stop(String(signal?.reason ?? 'aborted'));
    child.kill(); // An SSH process may still be connecting and unable to receive stdin EOF.
  };
  signal?.addEventListener('abort', abortInit, { once: true });
  try {
    const packed = typeof bundle === 'string' ? packFleetKernel(bundle) : bundle;
    child.stdin.write(JSON.stringify({ ...packed, config }) + '\n');
    await initialized;
  } catch (error) {
    stop(String(error));
    await closed;
    throw error;
  } finally {
    signal?.removeEventListener('abort', abortInit);
  }
  return {
    async run(index) {
      if (stopped) throw stopped;
      if (!Number.isSafeInteger(index) || index < 0 || index >= config.matches) throw new RangeError(`Invalid fleet index ${index}`);
      if (pending) throw new Error(`Fleet worker ${host} is running index ${pending.index}`);
      return new Promise<BatchResult>((resolve, reject) => {
        pending = { index, resolve, reject };
        child.stdin.write(JSON.stringify({ index }) + '\n');
      });
    },
    async close() { stop('closed'); await closed; },
  };
}

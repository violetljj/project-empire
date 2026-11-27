import { availableParallelism } from 'node:os';
import { Worker } from 'node:worker_threads';
import { addResult, emptySummary, mergeSummary } from './summary.js';
import type { ActiveMatch, BatchConfig, BatchResult, BatchSummary } from './types.js';

const progressIntervalMs = 3000;

export interface BatchRange {
  start: number;
  end: number;
}

async function makeRunner(config: BatchConfig, active?: (match: ActiveMatch) => void): Promise<(index: number) => BatchResult> {
  if (config.mode === 'skirmish') {
    const { makeSkirmish } = await import('./skirmish.js');
    return makeSkirmish(config);
  }
  const { makeEngineRunner, makeRtsRunner } = await import('./engine.js');
  return config.mode === 'rts' ? makeRtsRunner(config, active) : makeEngineRunner(config);
}

// Each isolate initializes the rules once and keeps its counters local. The shared
// cursor counts chunks, not games, so even very cheap games avoid per-game messaging.
export async function runLane(
  config: BatchConfig, range: BatchRange, chunkSize: number, cursor?: Int32Array,
  advance?: (completedSinceLastUpdate: number) => void, active?: (match: ActiveMatch) => void,
): Promise<BatchSummary> {
  const run = await makeRunner(config, active);
  const summary = emptySummary();
  const stride = config.mode === 'skirmish' ? 128 : 1;
  let pending = 0;
  for (;;) {
    const start = range.start + (cursor ? Atomics.add(cursor, 0, 1) * chunkSize : 0);
    if (start >= range.end) break;
    const end = Math.min(start + chunkSize, range.end);
    for (let index = start; index < end; index++) {
      try {
        addResult(summary, index, run(index));
      } catch (cause) {
        throw new Error(`Batch ${config.mode} failed at index ${index}, base seed ${config.seed}: ${String(cause)}`, { cause });
      }
      if (advance && ++pending === stride) {
        advance(pending);
        pending = 0;
      }
    }
    if (!cursor) break;
  }
  if (advance && pending) advance(pending);
  return summary;
}

export async function runBatch(
  config: BatchConfig, onProgress?: (done: number, active?: ActiveMatch) => void, range: BatchRange = { start: 0, end: config.matches },
): Promise<BatchSummary> {
  if (!Number.isSafeInteger(range.start) || !Number.isSafeInteger(range.end) ||
    range.start < 0 || range.start > range.end || range.end > config.matches) {
    throw new RangeError(`Invalid batch range [${range.start}, ${range.end}) for ${config.matches} fixtures`);
  }
  const count = range.end - range.start;
  if (count === 0) return emptySummary();
  const lanes = Math.min(config.workers, count, availableParallelism());
  if (lanes === 1) {
    if (!onProgress) return runLane(config, range, count);
    // This lane runs synchronously; a timer cannot fire while it is simulating.
    let done = 0, next = performance.now() + progressIntervalMs;
    const report = (match?: ActiveMatch) => {
      const now = performance.now();
      if (now >= next && done < count) {
        onProgress(done, match);
        next = now + progressIntervalMs;
      }
    };
    return runLane(config, range, count, undefined, delta => { done += delta; report(); }, report);
  }
  // Slot 0 allocates work. Slot 1, when requested, counts only completed games.
  const cursor = new Int32Array(new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT * (onProgress ? 2 : 1)));
  // Natural finishes have very different lengths. A slow game should not reserve
  // any future fixtures while other lanes are available to run them.
  const chunkSize = config.untilVictory ? 1 : Math.ceil(count / (lanes * 16));
  const workers: Worker[] = [];
  let reportTimer: ReturnType<typeof setInterval> | undefined;
  try {
    const activeMatches = new Map<number, ActiveMatch>();
    const jobs = Array.from({ length: lanes }, (_, lane) => new Promise<BatchSummary>((resolve, reject) => {
      const worker = new Worker(new URL('./worker.mjs', import.meta.url), {
        workerData: { config, chunkSize, cursor, range }, execArgv: [],
      });
      workers.push(worker);
      worker.once('error', reject);
      worker.once('exit', code => reject(new Error(`Batch worker exited before returning results (code ${code})`)));
      worker.on('message', (msg: BatchSummary | { active: ActiveMatch }) => {
        if ('active' in msg) activeMatches.set(lane, msg.active);
        else { activeMatches.delete(lane); resolve(msg); }
      });
    }));
    const parts = await new Promise<BatchSummary[]>((resolve, reject) => {
      if (onProgress) {
        let last = 0;
        reportTimer = setInterval(() => {
          const done = Atomics.load(cursor, 1);
          if (done === count) return;
          const match = done === last ? activeMatches.values().next().value : undefined;
          if (done === last && !match) return;
          last = done;
          try { onProgress(done, match); } catch (cause) { reject(cause); }
        }, progressIntervalMs);
      }
      Promise.all(jobs).then(resolve, reject);
    });
    const summary = emptySummary();
    for (const part of parts) mergeSummary(summary, part);
    return summary;
  } finally {
    clearInterval(reportTimer);
    await Promise.all(workers.map(worker => worker.terminate()));
  }
}

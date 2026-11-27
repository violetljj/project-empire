import { availableParallelism } from 'node:os';
import { Worker } from 'node:worker_threads';
import { bundleBatchEntry } from './kernel.js';
import { progressReporter, runLane, type BatchProgress, type BatchRange } from './lane.js';
import { emptySummary, mergeSummary } from './summary.js';
import type { ActiveMatch, BatchConfig, BatchSummary } from './types.js';

export type { BatchRange } from './lane.js';

export async function runBatch(
  config: BatchConfig, onProgress?: BatchProgress, range: BatchRange = { start: 0, end: config.matches },
): Promise<BatchSummary> {
  if (!Number.isSafeInteger(range.start) || !Number.isSafeInteger(range.end) ||
    range.start < 0 || range.start > range.end || range.end > config.matches) {
    throw new RangeError(`Invalid batch range [${range.start}, ${range.end}) for ${config.matches} fixtures`);
  }
  const count = range.end - range.start;
  if (count === 0) return emptySummary();
  const lanes = Math.min(config.workers, count, availableParallelism());
  if (lanes === 1) return runLane(config, range, count, undefined, onProgress);

  const kernel = await bundleBatchEntry("import './worker.mjs'");
  const cursor = new Int32Array(new SharedArrayBuffer(Int32Array.BYTES_PER_ELEMENT));
  // Natural finishes vary in length. Keep future fixtures available to idle lanes.
  const chunkSize = config.untilVictory ? 1 : Math.ceil(count / (lanes * 16));
  const workers: Worker[] = [];
  const report = onProgress && progressReporter(count, onProgress);
  let completed = 0, ticks = 0;
  try {
    const jobs = Array.from({ length: lanes }, () => new Promise<BatchSummary>((resolve, reject) => {
      const worker = new Worker(kernel, {
        eval: true, execArgv: [], workerData: { config, chunkSize, cursor, range, progress: !!report },
      });
      workers.push(worker);
      worker.once('error', reject);
      worker.once('exit', code => reject(new Error(`Batch worker exited before returning results (code ${code})`)));
      let laneDone = 0, laneTicks = 0;
      const update = (done: number, totalTicks: number, active?: ActiveMatch) => {
        completed += done - laneDone;
        ticks += totalTicks - laneTicks;
        laneDone = done;
        laneTicks = totalTicks;
        report?.(completed, active, ticks);
      };
      worker.on('message', (message: BatchSummary | { done: number; ticks: number; active?: ActiveMatch }) => {
        try {
          if ('done' in message) update(message.done, message.ticks, message.active);
          else {
            if (report) update(Object.values(message.counts).reduce((a, b) => a + b, 0), message.ticks);
            resolve(message);
          }
        } catch (cause) { reject(cause); }
      });
    }));
    const summary = emptySummary();
    for (const part of await Promise.all(jobs)) mergeSummary(summary, part);
    return summary;
  } finally {
    await Promise.all(workers.map(worker => worker.terminate()));
  }
}

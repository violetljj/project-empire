import { addResult, emptySummary } from './summary.js';
import type { ActiveMatch, BatchConfig, BatchResult, BatchSummary } from './types.js';

export interface BatchRange { start: number; end: number }
export type BatchProgress = (done: number, active: ActiveMatch | undefined, ticks: number) => void;

// Long games report on the clock. Fast runs still expose their first result and quarters.
export function progressReporter(count: number, publish: BatchProgress, lanes = 1): BatchProgress {
  const step = Math.max(1, Math.ceil(count / (4 * lanes)));
  let nextMark = 1, nextTime = performance.now() + 3000;
  return (done, active, ticks) => {
    if (done >= count) return;
    const now = performance.now();
    if (now < nextTime && (count < 8 || done < nextMark)) return;
    nextTime = now + 3000;
    nextMark = Math.floor(done / step + 1) * step;
    publish(done, active, ticks);
  };
}

async function makeRunner(config: BatchConfig, active?: (match: ActiveMatch) => void): Promise<(index: number) => BatchResult> {
  if (config.mode === 'skirmish') {
    const { makeSkirmish } = await import('./skirmish.js');
    return makeSkirmish(config);
  }
  const { makeEngineRunner, makeRtsRunner } = await import('./engine.js');
  return config.mode === 'rts' ? makeRtsRunner(config, active) : makeEngineRunner(config);
}

// All game results stay local. Only batched progress snapshots and a final summary cross threads.
export async function runLane(config: BatchConfig, range: BatchRange, chunkSize: number,
  cursor?: Int32Array, onProgress?: BatchProgress): Promise<BatchSummary> {
  const count = range.end - range.start;
  const lanes = cursor ? config.workers : 1;
  const report = onProgress && progressReporter(count, onProgress, lanes);
  const stride = config.mode === 'skirmish' ? Math.max(1, Math.min(128, Math.ceil(count / (4 * lanes)))) : 1;
  const summary = emptySummary();
  let done = 0;
  const run = await makeRunner(config, report && (match => report(done, match, summary.ticks)));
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
      done++;
      if (report && (done === 1 || done % stride === 0)) report(done, undefined, summary.ticks);
    }
    if (!cursor) break;
  }
  return summary;
}

import { stripVTControlCharacters } from 'node:util';
import type { Step } from './planner.js';

// An error in one crate need not wait for unrelated linkers, rustdoc or
// cleanup. Keep the full failure summary at exit, but stream the first fault.
export function cargoProgress() {
  let first = true;
  let context = 0;
  return (raw: string): boolean => {
    const line = stripVTControlCharacters(raw);
    if (/^\s*Finished `.+` profile|^\[desktop-cache\] cleanup /.test(line)) return true;
    if (first && /^(?:error(?:\[E\d+\])?:|test .+ \.\.\. FAILED|thread .+ panicked at )/.test(line)) {
      first = false;
      context = 6;
      return true;
    }
    if (!line.trim()) context = 0;
    if (!context) return false;
    context--;
    return true;
  };
}

// With an outer job-lock lease the Cargo wrapper and the fixed-rule runner both
// skip the shared queue. Keep those compilers in one lane inside this process;
// a prior failure frees the lane but is not a dependency of an unrelated test.
export function nativeLane(inheritedLease: boolean) {
  let free: Promise<unknown> = Promise.resolve();
  return function admit<T>(step: Pick<Step, 'id' | 'command'>, run: (waitMs?: number) => Promise<T>): Promise<T> {
    if (!inheritedLease || (step.command !== 'cargo' && !['sim:fixed-rules', 'sim:lab'].includes(step.id))) return run();
    const queued = performance.now();
    const result = free.then(() => run(performance.now() - queued));
    free = result.catch(() => undefined);
    return result;
  };
}

/** Preserve every Vitest failure location, including named pools (|isolated|),
 * instead of returning the first incomplete diff and the last suite's footer. */
export function failureSummary(tail: string): string {
  const lines = stripVTControlCharacters(tail).trim().split(/\r?\n/);
  const keep = new Set<number>();
  function include(start: number, count: number) {
    for (let i = start; i < Math.min(lines.length, start + count); i++) keep.add(i);
  }
  let firstDiagnostic = true;
  for (const [i, line] of lines.entries()) {
    if (/^\s*FAIL\s+/.test(line) || /^sccache: (?:error|caused by)/i.test(line)) include(i, 2);
    if (/^\s*❯ .*\.test\.[cm]?[jt]sx?:\d+/.test(line)) include(i, 1);
    if (/^\s*(?:AssertionError|TypeError|Error):/.test(line)) include(i, 9);
    if (firstDiagnostic && /^(?:error(?:\[E\d+\])?:|.*: error TS\d+|✖ |not ok )/.test(line)) {
      include(i, 6);
      firstDiagnostic = false;
    }
  }
  include(Math.max(0, lines.length - 12), 12);
  return [...keep].sort((a, b) => a - b).map(i => lines[i]).join('\n');
}

/** Only attribute time between matching admission markers to the shared queue.
 * Missing markers (e.g. inherited leases) do not imply a zero-cost wait. */
export class QueueTiming {
  private queued?: { job: string; at: number };
  waitMs?: number;
  observe(line: string, at: number) {
    const job = /^\[job-lock\] queued (.+)$/.exec(line)?.[1];
    if (job) this.queued ??= { job, at };
    if (this.queued && line === '[job-lock] started ' + this.queued.job) {
      this.waitMs = (this.waitMs ?? 0) + at - this.queued.at;
      this.queued = undefined;
    }
  }
}

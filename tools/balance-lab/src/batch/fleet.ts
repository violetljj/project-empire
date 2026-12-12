import { createHash } from 'node:crypto';
import { bundleBatchEntry } from './kernel.js';
import { progressReporter, type BatchProgress } from './lane.js';
import type { BatchRange } from './pool.js';
import { addResult, emptySummary } from './summary.js';
import { packFleetKernel, startFleetWorker } from '../fleet/transport.js';
import type { BatchConfig } from './types.js';

/** Allocate slots across hosts in round-robin order even when the fixture has fewer games than slots. */
export function fleetSlots(specs: string[], limit: number): string[] {
  const hosts = specs.map(spec => {
    const [host, slots = '1', extra] = spec.split('=');
    if (!host || host.startsWith('-') || !/^[\w@.:[\]-]+$/.test(host) ||
        !/^[1-9]\d*$/.test(slots) || !Number.isSafeInteger(Number(slots)) || extra !== undefined) {
      throw new Error('使用 --host local=4 或 --host user@hostname=4 指定工作进程数');
    }
    return { host, slots: Number(slots) };
  });
  const assigned: string[] = [];
  for (let slot = 0; assigned.length < limit; slot++) {
    const before = assigned.length;
    for (const entry of hosts) {
      if (entry.slots > slot && assigned.length < limit) assigned.push(entry.host);
    }
    if (assigned.length === before) break;
  }
  return assigned;
}

/** Bundle current rules, AI, content and worker entry once. All lanes execute the very same bytes. */
export async function buildFleetKernel(): Promise<string> {
  return bundleBatchEntry("export { makeRtsRunner as createRunner } from './engine.ts'");
}

export async function runFleet(config: BatchConfig, range: BatchRange, hosts: string[],
  onProgress: BatchProgress, deadlineAt?: number) {
  if (!hosts.length || !config.untilVictory || config.mode !== 'rts') throw new Error('工作节点只运行正式终局赛程');
  const kernel = await buildFleetKernel();
  const packed = packFleetKernel(kernel);
  const summary = emptySummary();
  const active = new Set<Awaited<ReturnType<typeof startFleetWorker>>>();
  const abort = new AbortController();
  let next = range.start, completed = 0;
  let failure: Error | undefined;
  const stop = (cause: unknown) => {
    failure ??= cause instanceof Error ? cause : new Error(String(cause));
    abort.abort(failure);
    for (const worker of active) void worker.close().catch(() => {});
  };
  const timedOut = () => stop(new Error(`超过整批墙钟时限，正式完赛 ${completed}/${range.end - range.start} 局`));
  if (deadlineAt !== undefined && performance.now() >= deadlineAt) {
    throw new Error(`仿真包构建时已超过整批墙钟时限，正式完赛 0/${range.end - range.start} 局`);
  }
  const timeout = deadlineAt === undefined ? undefined : setTimeout(timedOut, deadlineAt - performance.now());
  const interrupted = () => stop(new Error('工作节点赛程已中断'));
  const report = progressReporter(range.end - range.start, onProgress);
  const timer = setInterval(() => report(completed, undefined, summary.ticks), 3000);
  process.on('SIGINT', interrupted);
  process.on('SIGTERM', interrupted);
  try {
    const lanes = hosts.map(async host => {
      const worker = await startFleetWorker(host, packed, config, abort.signal);
      active.add(worker);
      try {
        while (!failure && next < range.end) {
          const index = next++;
          const result = await worker.run(index);
          if (deadlineAt !== undefined && performance.now() >= deadlineAt) { timedOut(); break; }
          if (result.outcome !== 'a' && result.outcome !== 'b') throw new Error(`index=${index} 未分出胜负`);
          addResult(summary, index, result);
          completed++;
          report(completed, undefined, summary.ticks);
        }
      } finally {
        active.delete(worker);
        await worker.close();
      }
    });
    await Promise.all(lanes.map(lane => lane.catch(stop)));
    if (failure) throw failure;
    return { summary, kernelSha256: createHash('sha256').update(kernel).digest('hex') };
  } finally {
    clearInterval(timer);
    clearTimeout(timeout);
    process.off('SIGINT', interrupted);
    process.off('SIGTERM', interrupted);
  }
}

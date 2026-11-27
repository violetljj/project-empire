import { Worker } from 'node:worker_threads';
import { runMatch, type MatchJob, type MatchOutput } from './match.js';

function createWorker(): Worker {
  if (import.meta.url.endsWith('.js')) return new Worker(new URL('./worker.js', import.meta.url));
  // A Worker has its own module registry. Register tsx inside that isolate; absolute file
  // URLs also work on Windows drives (and do not depend on PowerShell escaping or cwd).
  const loader = import.meta.resolve('tsx/esm/api');
  const entry = new URL('./worker.ts', import.meta.url).href;
  const bootstrap = `import { tsImport } from ${JSON.stringify(loader)};
    await tsImport(${JSON.stringify(entry)}, ${JSON.stringify(import.meta.url)});`;
  return new Worker(new URL(`data:text/javascript,${encodeURIComponent(bootstrap)}`), { execArgv: [] });
}

export async function runFixtures(
  jobs: MatchJob[], lanes: number, progress: (completed: number) => void,
): Promise<MatchOutput[]> {
  if (lanes === 1) return jobs.map((job, i) => {
    const match = runMatch(job);
    progress(i + 1);
    return match;
  });
  const pool: Worker[] = [];
  try {
    return await new Promise<MatchOutput[]>((resolve, reject) => {
      const ordered: MatchOutput[] = new Array(jobs.length);
      let dispatched = 0;
      let completed = 0;
      for (let lane = 0; lane < Math.min(lanes, jobs.length); lane++) {
        const worker = createWorker();
        pool.push(worker);
        let job = jobs[dispatched++]!;
        worker.on('error', (cause: Error) => reject(new Error(
          `Fixture #${job.index + 1}, seed ${job.seed}, ${job.templateId}: ${cause.message}`, { cause },
        )));
        worker.on('exit', code => {
          if (completed < jobs.length) reject(new Error(`Worker exited (${code}) during fixture #${job.index + 1}`));
        });
        worker.on('message', (match: MatchOutput) => {
          if (match.index !== job.index) { reject(new Error('Arena worker returned the wrong fixture')); return; }
          ordered[match.index] = match;
          progress(++completed);
          if (completed === jobs.length) resolve(ordered);
          else if (dispatched < jobs.length) {
            job = jobs[dispatched++]!;
            worker.postMessage(job);
          }
        });
        worker.postMessage(job);
      }
    });
  } finally {
    await Promise.all(pool.map(worker => worker.terminate()));
  }
}

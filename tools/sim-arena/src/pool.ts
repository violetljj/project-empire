import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { Worker } from 'node:worker_threads';
import type { MatchJob, MatchOutput } from './match.js';

function workerEntry(): URL {
  if (import.meta.url.endsWith('.js')) return new URL('./worker.js', import.meta.url);
  // A source CLI must not pair freshly edited arena logic with an older compiled worker.
  // Compare tsc's embedded sources once per pool, including checkouts with preserved timestamps.
  const src = new URL('./', import.meta.url), dist = new URL('../dist/', src);
  const inputs = readdirSync(src, { recursive: true, encoding: 'utf8' }).filter(file => file.endsWith('.ts'));
  const current = inputs.every(file => {
    const js = new URL(file.slice(0, -3) + '.js', dist);
    try {
      const map: { sourcesContent?: string[] } = JSON.parse(readFileSync(new URL(js.href + '.map'), 'utf8'));
      return existsSync(js) && map.sourcesContent?.[0] === readFileSync(new URL(file, src), 'utf8');
    } catch {
      return false; // Missing or incomplete build. The source worker remains usable.
    }
  });
  if (current) return new URL('worker.js', dist);
  // A Worker has its own module registry. Register tsx inside that isolate; absolute file
  // URLs also work on Windows drives (and do not depend on PowerShell escaping or cwd).
  const loader = import.meta.resolve('tsx/esm/api');
  const entry = new URL('./worker.ts', import.meta.url).href;
  const bootstrap = `import { tsImport } from ${JSON.stringify(loader)};
    await tsImport(${JSON.stringify(entry)}, ${JSON.stringify(import.meta.url)});`;
  return new URL(`data:text/javascript,${encodeURIComponent(bootstrap)}`);
}

export async function runFixtures(
  jobs: MatchJob[], lanes: number, progress: (completed: number, match: MatchOutput) => void,
): Promise<MatchOutput[]> {
  if (lanes === 1 || jobs.length < 2) {
    const { runMatch } = await import('./match.js');
    return jobs.map((job, i) => {
      const match = runMatch(job);
      progress(i + 1, match);
      return match;
    });
  }
  const pool: Worker[] = [];
  const entry = workerEntry();
  try {
    return await new Promise<MatchOutput[]>((resolve, reject) => {
      const ordered: MatchOutput[] = new Array(jobs.length);
      let dispatched = 0;
      let completed = 0;
      for (let lane = 0; lane < Math.min(lanes, jobs.length); lane++) {
        const worker = new Worker(entry, { execArgv: [] });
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
          progress(++completed, match);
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

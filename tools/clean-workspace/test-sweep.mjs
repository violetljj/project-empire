// Background only after a successful gate. Never enqueue maintenance ahead of a waiting build.
import { stat } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { JobQueue } from '../job-lock/queue.mjs';
import { queueJob } from '../job-lock/run.mjs';

const { values } = parseArgs({ options: {
  preview: { type: 'boolean' }, apply: { type: 'boolean' }, automatic: { type: 'boolean' },
} });
if (Object.values(values).filter(Boolean).length > 1) throw new Error('Choose one cleanup mode');
const root = fileURLToPath(new URL('../../', import.meta.url));
const marker = join(root, 'tmp/clean-workspace/last-tests.json');
async function due() {
  try {
    const age = Date.now() - (await stat(marker)).mtimeMs;
    if (age >= 0 && age < 6 * 3_600_000) return false;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  const queue = await JobQueue.open();
  return queue.update(jobs => jobs.length === 0);
}

if (!values.automatic || await due()) {
  const flags = values.automatic ? ['-Automatic'] : values.apply ? [] : ['-Preview'];
  process.exitCode = await queueJob('clean:tests', ['pwsh', '-NoProfile', '-NonInteractive', '-File',
    join(root, 'tools/clean-workspace/test-sweep.ps1'), ...flags], { cwd: root, exclusive: true });
} else {
  console.log('[clean:tests] deferred (recent sweep or busy queue)');
}

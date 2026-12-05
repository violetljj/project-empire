import { JobQueue, requireLease } from '../job-lock/queue.mjs';

try {
  const lease = await requireLease(process.argv[2] !== '--allow-shared');
  const shared = await JobQueue.open('');
  if (lease.directory.toLowerCase() !== shared.directory.toLowerCase()) {
    throw new Error('This operation requires the repository’s shared job queue');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

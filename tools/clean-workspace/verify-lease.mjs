import { JobQueue, requireExclusiveLease } from '../job-lock/queue.mjs';

try {
  const lease = await requireExclusiveLease();
  const shared = await JobQueue.open('');
  if (lease.directory.toLowerCase() !== shared.directory.toLowerCase()) {
    throw new Error('Shared workspace cleanup requires the repository’s shared job queue');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

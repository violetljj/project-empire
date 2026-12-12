import { parentPort } from 'node:worker_threads';
import { runMatch, type MatchJob } from './match.js';

const port = parentPort;
if (!port) throw new Error('Arena worker needs a parent port');
port.on('message', (job: MatchJob) => {
  const result = runMatch(job);
  // PackedSamples owns each exact-size ArrayBuffer. Move it out of the worker
  // instead of retaining a second copy in the structured-clone queue.
  const transfers: ArrayBuffer[] = [];
  for (const { data } of result.telemetry.packed ?? []) {
    if (data.buffer instanceof ArrayBuffer) transfers.push(data.buffer);
  }
  port.postMessage(result, transfers);
});

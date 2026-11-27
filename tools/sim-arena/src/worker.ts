import { parentPort } from 'node:worker_threads';
import { runMatch, type MatchJob } from './match.js';

const port = parentPort;
if (!port) throw new Error('Arena worker needs a parent port');
port.on('message', (job: MatchJob) => port.postMessage(runMatch(job)));

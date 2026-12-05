import { parentPort, workerData } from 'node:worker_threads';
import { inspectVat } from './vat-bounds.mjs';

for (const job of workerData) parentPort.postMessage(await inspectVat(job));

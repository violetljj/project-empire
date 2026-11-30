import { parentPort, workerData } from 'node:worker_threads';
import { convertModels, type ModelBatch } from './pipeline.js';

parentPort?.postMessage(await convertModels(workerData as ModelBatch));

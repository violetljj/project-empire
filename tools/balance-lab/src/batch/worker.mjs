import { parentPort, workerData } from 'node:worker_threads';
import { runLane } from './lane.js';

const { config, chunkSize, cursor, range, progress } = workerData;
const report = progress ? (done, active, ticks) => parentPort.postMessage({ done, active, ticks }) : undefined;
runLane(config, range, chunkSize, cursor, report).then(summary => parentPort.postMessage(summary));

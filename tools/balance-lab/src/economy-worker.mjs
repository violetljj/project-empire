import { parentPort, workerData } from 'node:worker_threads';
import { ContentRegistry } from '../../../packages/data/src/registry.ts';
import { simulateEconomies } from './economy-simulation.ts';

const { pack, civIds, ticks, difficulty, seed } = workerData;
parentPort.postMessage(simulateEconomies(new ContentRegistry([pack]), civIds, ticks, difficulty, seed));

import { parentPort, workerData } from 'node:worker_threads';
import { register } from 'tsx/esm/api';

register();
const [{ ContentRegistry }, { simulateEconomies }] = await Promise.all([
  import('../../../packages/data/src/registry.ts'), import('./economy-simulation.ts'),
]);
const { pack, civIds, ticks, difficulty, seed } = workerData;
parentPort.postMessage(simulateEconomies(new ContentRegistry([pack]), civIds, ticks, difficulty, seed));

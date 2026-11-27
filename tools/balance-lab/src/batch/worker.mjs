import { fileURLToPath } from 'node:url';
import { parentPort, workerData } from 'node:worker_threads';
import { register } from 'tsx/esm/api';

// Workers have separate loaders. Resolve package aliases to the same working-tree
// sources as the CLI, independent of the current directory or an older dist build.
register({ tsconfig: fileURLToPath(new URL('../../tsconfig.quick.json', import.meta.url)) });
const { runLane } = await import('./pool.ts');
const { config, chunkSize, cursor, range } = workerData;
const advance = cursor.length > 1 ? delta => Atomics.add(cursor, 1, delta) : undefined;
const active = advance && config.untilVictory ? match => parentPort.postMessage({ active: match }) : undefined;
parentPort.postMessage(await runLane(config, range, chunkSize, cursor, advance, active));

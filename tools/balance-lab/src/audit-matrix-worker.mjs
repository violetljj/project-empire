import { parentPort, workerData } from 'node:worker_threads';
import { register } from 'tsx/esm/api';

// Worker threads need their own TypeScript loader for the simulation source imports.
register();
const { auditAgeMatrix } = await import('./audit-matrices.ts');
parentPort.postMessage(auditAgeMatrix('castle', workerData));

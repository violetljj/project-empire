import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { queueJob } from '../../job-lock/run.mjs';

const args = process.argv.slice(2);
const root = fileURLToPath(new URL('../../../', import.meta.url));
const script = fileURLToPath(new URL('./launcher.py', import.meta.url));
const shared = resolve(process.env.LOCALAPPDATA, 'ProjectEmpirePublisher');
if (process.platform !== 'win32') throw new Error('Windows x64 required');
process.env.PYTHONUTF8 = '1';
process.exitCode = await queueJob('empire-launcher-' + (args[0] ?? 'help'),
  ['python', '-B', script, ...args], {
    cwd: root, resource: 'light', threads: 2,
    outputs: args[0] === 'test' ? [resolve(root, 'tmp/cnb-updates/test')] : [shared],
  });

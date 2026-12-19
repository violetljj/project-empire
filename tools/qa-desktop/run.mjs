import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { queueJob } from '../job-lock/run.mjs';

const [suite, ...args] = process.argv.slice(2);
if (!['desktop', 'play'].includes(suite)) throw Error('Expected desktop or play');
const cwd = fileURLToPath(new URL('../../', import.meta.url));
const env = { ...process.env, PYTHONUTF8: '1' };
const command = ['python', '-B', suite === 'desktop' ? 'tools/qa-desktop' : 'tools/desktop-playtest', ...args];
// A read-only plan should still be instant during a long, exclusive benchmark.
if (args.some(arg => ['--plan', '--help', '-h'].includes(arg)) && !args.includes('--')) {
  const result = spawnSync(command[0], command.slice(1), { cwd, env, stdio: 'inherit', windowsHide: true });
  if (result.error) throw result.error;
  process.exitCode = result.status ?? 1;
} else {
  process.exitCode = await queueJob('qa-' + suite, command, { cwd, env, resource: 'gpu' });
}

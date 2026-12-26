import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export function queueJob(name, command, options = {}) {
  const entry = fileURLToPath(new URL('./cli.mjs', import.meta.url));
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [entry, 'run', '--name', name,
      ...(options.exclusive ? ['--exclusive'] : []),
      ...(options.resource === undefined ? [] : ['--resource', options.resource]),
      ...(options.threads === undefined ? [] : ['--threads', String(options.threads)]),
      ...(options.minThreads === undefined ? [] : ['--min-threads', String(options.minThreads)]),
      ...(options.background ? ['--background'] : []),
      ...(options.outputs ?? []).flatMap(path => ['--output', path]),
      '--', ...command], {
      cwd: options.cwd, env: options.env, stdio: 'inherit', windowsHide: true,
    });
    child.once('error', reject);
    child.once('close', (code, signal) => resolve(code ?? (signal === 'SIGINT' ? 130 : 1)));
  });
}

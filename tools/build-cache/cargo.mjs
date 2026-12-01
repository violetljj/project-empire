import { spawn } from 'node:child_process';

import { cargoEnvironment } from './env.mjs';

const cwd = process.cwd();
const env = cargoEnvironment(cwd);
const args = process.argv.slice(2);
if (!args.length) throw new Error('Pass a Cargo command, for example: node tools/build-cache/cargo.mjs build -p empire-client');
if (process.platform === 'win32' && args.some(arg => /["%!^&|<>\r\n\0]/.test(arg))) {
  throw new Error('Run Cargo directly for arguments containing Windows shell metacharacters');
}
const windows = process.platform === 'win32';
const child = spawn(windows ? env.ComSpec ?? 'cmd.exe' : 'cargo', windows ? ['/d', '/c', 'cargo', ...args] : args,
  { cwd, env, stdio: 'inherit', windowsHide: true });
child.once('error', error => {
  console.error(error.message);
  process.exitCode = 1;
});
child.once('close', (code, signal) => { process.exitCode = code ?? (signal === 'SIGINT' ? 130 : 1); });

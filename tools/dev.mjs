// Low-startup path for everyday commands. Use the exact package entry and argv,
// not a second planner. Do not emulate a shell, hooks or workspace recursion.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = new URL('../', import.meta.url);
const { scripts } = JSON.parse(readFileSync(new URL('package.json', root), 'utf8'));
const commands = [
  'verify:fast', 'verify:smart', 'squad:status', 'jobs:status', 'dev:dashboard',
  'qa:desktop', 'qa:play', 'sim:timing', 'data:lint', 'contracts:gen',
];
const [name, ...args] = process.argv.slice(2);
if (!name || ['-h', '--help'].includes(name)) {
  console.log('node tools/dev.mjs <script> [args...]\n' + commands.join('  '));
} else if (!commands.includes(name)) {
  console.error('Unknown shortcut. Use node tools/dev.mjs --help or pnpm <script>.');
  process.exitCode = 1;
} else {
  const match = /^node (--import tsx )?(tools\/[\w./-]+\.(?:mjs|ts))((?: [\w:-]+)*)$/.exec(scripts[name]);
  if (!match || scripts['pre' + name] || scripts['post' + name]) throw Error('Use pnpm ' + name);
  const [, loader, entry, defaults] = match;
  process.chdir(fileURLToPath(root));
  const url = new URL(entry, root);
  process.argv = [process.execPath, fileURLToPath(url), ...defaults.split(' ').filter(Boolean), ...args];
  if (loader) await import('tsx');
  await import(url.href);
}

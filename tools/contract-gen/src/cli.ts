import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { RustEmitter } from './rust.js';
import { exportSchema } from './schema.js';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const generated = 'crates/empire-contracts/src/generated';
const args = process.argv.slice(2);
const check = args.length === 1 && args[0] === '--check';

if (!check && args.length !== 0) {
  throw new Error('Usage: pnpm contracts:gen [--check]');
}

const { catalog, groups, sourceHash } = exportSchema();
const files = new Map([['tools/contract-gen/contracts.schema.json', JSON.stringify(catalog, null, 2) + '\n']]);
for (const [name, content] of new RustEmitter(catalog, groups).emit(sourceHash)) {
  files.set(generated + '/' + name, content);
}

const stale: string[] = [];
for (const [relative, expected] of files) {
  const path = join(root, relative);
  const current = existsSync(path) ? readFileSync(path, 'utf8').replaceAll('\r\n', '\n') : undefined;
  if (current === expected) {
    continue;
  }
  stale.push(relative);
  if (!check) {
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, expected, 'utf8');
  }
}

if (check && stale.length) {
  console.error('Generated contracts are stale:\n' + stale.join('\n') + '\nRun pnpm contracts:gen.');
  process.exitCode = 1;
} else {
  console.log('Contracts: ' + groups.size + ' Zod schemas, ' + files.size + ' generated files'
    + (stale.length ? ', ' + stale.length + ' updated' : ', up to date'));
}

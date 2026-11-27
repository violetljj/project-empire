import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const sourceDirs = ['packages/contracts/src', 'packages/math/src', 'packages/data/src', 'packages/sim/src',
  'tools/balance-lab/src', 'tools/sim-arena/src'];

// Include uncommitted rules and normalize checkout line endings across machines.
// A baseline comparison deliberately permits different revisions. Shards of one
// dataset must instead have run the same code, dependency lock and Node version.
export async function shardSourceDigest(): Promise<string> {
  const files = ['pnpm-lock.yaml', 'tsconfig.base.json', 'tools/balance-lab/tsconfig.json', 'tools/balance-lab/tsconfig.quick.json'];
  for (const dir of sourceDirs) {
    for (const name of await readdir(join(root, dir), { recursive: true })) {
      if (/\.(?:m?[jt]s|json)$/.test(name)) files.push(dir + '/' + name.replaceAll('\\', '/'));
    }
  }
  const hash = createHash('sha256').update(process.versions.node).update('\0');
  for (const path of files.sort()) {
    const source = await readFile(join(root, path), 'utf8');
    hash.update(path).update('\0').update(source.replaceAll('\r\n', '\n')).update('\0');
  }
  return hash.digest('hex');
}

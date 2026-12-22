// Keep reports portable. Neither argv, environment, endpoint, working tree
// paths nor native process logs belong in a shared network diagnosis.
import { execFileSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));

function git(...args) {
  return execFileSync('git', args, { cwd: root, encoding: 'utf8', windowsHide: true });
}

async function inputs(settings) {
  const digest = createHash('sha256').update(JSON.stringify(settings));
  for (const [folder, ext] of [['tools/lan-check', '.mjs'], ['tools/mp-server/src', '.ts']]) {
    const files = await readdir(resolve(root, folder), { recursive: true });
    const names = files.map(name => name.replaceAll('\\', '/')).filter(name => name.endsWith(ext)).sort();
    for (const name of names) {
      const file = folder + '/' + name;
      const bytes = await readFile(resolve(root, file));
      digest.update('\0' + file + '\0' + bytes.length + ':').update(bytes);
    }
  }
  return digest.digest('hex');
}

export async function provenance(executable, settings) {
  const startedAt = new Date().toISOString();
  const revision = git('rev-parse', 'HEAD').trim();
  const changes = git('status', '--porcelain=v1', '--no-renames', '-z', '--untracked-files=all');
  const dirtyFiles = changes.split('\0').filter(Boolean).length;
  const inputSha256 = await inputs(settings);
  const digest = createHash('sha256');
  for await (const bytes of createReadStream(executable)) digest.update(bytes);
  return {
    revision, dirty: dirtyFiles !== 0, dirtyFiles, exeSha256: digest.digest('hex'),
    inputSha256, runMode: 'fresh', startedAt,
  };
}

export async function saveReport(folder, mode, result) {
  const dir = resolve(root, 'tmp', folder);
  await mkdir(dir, { recursive: true });
  const name = mode + '-' + randomUUID() + '.json';
  const report = { ...result, finishedAt: new Date().toISOString() };
  await writeFile(resolve(dir, name), JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
  console.log('tmp/' + folder + '/' + name);
}

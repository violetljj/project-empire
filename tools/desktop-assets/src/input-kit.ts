import { execFileSync } from 'node:child_process';
import { lstat, mkdir, mkdtemp, rename, rm, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { desktopModelSource, legacyPaths, legacyReader, objectId } from './legacy-inputs.js';
import { wardModels } from './ward.js';
import { repo } from './paths.js';

function frozenFiles() {
  return legacyPaths.filter(file => !file.endsWith('.glb') || (!desktopModelSource(file) && !wardModels.some(model => model.file === file)));
}

// cat-file alone can succeed by finding a blob only in local history. Check
// that a shallow clone of the staged tree (or a named revision) will own it.
export function checkInputIndex(tree?: string) {
  const git = (...args: string[]) => execFileSync('git', args, {
    cwd: repo, windowsHide: true, encoding: 'utf8', maxBuffer: 32 << 20,
    env: { ...process.env, GIT_NO_LAZY_FETCH: '1', GIT_NO_REPLACE_OBJECTS: '1', GIT_OPTIONAL_LOCKS: '0' },
  });
  const listing = tree === undefined ? git('ls-files', '--stage', '-z')
    : git('ls-tree', '-r', '-z', git('rev-parse', '--verify', '--end-of-options', tree + '^{tree}').trim());
  const ids = new Set<string>();
  for (const entry of listing.split('\0')) {
    const match = /^100(?:644|755) (?:blob )?([a-f0-9]{40})(?: 0)?\t/.exec(entry);
    if (match?.[1]) ids.add(match[1]);
  }
  const files = frozenFiles();
  const missing = files.filter(file => !ids.has(objectId(file)));
  const label = tree ?? 'staged index';
  if (missing.length) {
    throw new Error('Desktop inputs absent from ' + label + ' (shallow checkout would fail):\n'
      + missing.map(file => file + ' ' + objectId(file)).join('\n'));
  }
  console.log('Verified ' + files.length + ' frozen desktop inputs directly in ' + label + '. No files written.');
}

// The kit is only for source distributions without a local object database.
// Normal development never materializes a second copy of these inputs.
export async function checkInputKit(output?: string) {
  const files = frozenFiles();
  const read = legacyReader(files);
  const destination = output === undefined ? undefined : resolve(output);
  if (destination) {
    try {
      await lstat(destination);
      throw new Error('Use a new output directory, not an existing path: ' + destination);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    }
  }
  let stage = destination && await mkdtemp(join(dirname(destination), '.desktop-kit-'));
  try {
    for (const file of files) {
      const bytes = await read(file);
      if (stage) {
        const path = join(stage, file);
        await mkdir(dirname(path), { recursive: true });
        await writeFile(path, bytes, { flag: 'wx' });
      }
    }
    if (stage && destination) {
      await rename(stage, destination);
      stage = undefined;
    }
  } finally {
    if (stage) await rm(stage, { recursive: true });
  }
  console.log('Verified desktop inputs: ' + files.length + ' frozen files; '
    + (legacyPaths.length - files.length) + ' superseded models omitted.'
    + (destination ? ' Exported to ' + destination : ' No files written.'));
}

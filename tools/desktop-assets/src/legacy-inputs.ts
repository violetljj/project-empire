import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { repo } from './paths.js';
import { authoredDesktopSource } from '../../../packages/assets-gen/src/desktop-models.js';
import { buildingAtlasModel } from './building-atlas.js';

// Desktop's frozen import of the remaining shared models. Paths are the public
// model IDs, not checkout paths. The OIDs refer to blobs directly: no historical
// commit, Git index, browser worktree or network is required. Desktop authoring
// takes precedence over this list (including the atlas and VAT contracts).
const records: Record<string, string> = JSON.parse(readFileSync(new URL('./legacy-inputs.json', import.meta.url), 'utf8'));
export const legacyPaths = Object.keys(records);

export function desktopModelSource(file: string) {
  return authoredDesktopSource(file) ?? buildingAtlasModel(file);
}

export function objectId(file: string) {
  if (!/^(?:manifest\.json|models\/v2\/manifest\.json|models\/(?:[\w-]+\/)*[\w-]+\.glb|models\/v2\/v2_[\w-]+\.png)$/.test(file)) {
    throw new Error('Unregistered desktop input: ' + file);
  }
  const id = records[file];
  if (typeof id !== 'string' || !/^[\da-f]{40}$/.test(id)) throw new Error('Unregistered desktop input: ' + file);
  return id;
}

const hint = 'Supply EMPIRE_DESKTOP_SOURCE_ROOT (manifest.json + models/) or use a checkout with the pinned blobs.';

function verify(file: string, bytes: Buffer) {
  const digest = createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
  if (digest !== objectId(file)) throw new Error('Corrupt desktop input: ' + file);
  return bytes;
}

function readBatch(files: string[]) {
  let stream: Buffer;
  const ids = files.map(objectId);
  try {
    stream = execFileSync('git', ['cat-file', '--batch'], {
      cwd: repo, windowsHide: true, input: ids.join('\n') + '\n', maxBuffer: 256 << 20,
      env: { ...process.env, GIT_NO_LAZY_FETCH: '1', GIT_NO_REPLACE_OBJECTS: '1' },
      stdio: ['pipe', 'pipe', 'pipe'],
    });
  } catch (cause) {
    throw new Error('Cannot read the local desktop source objects. ' + hint, { cause });
  }
  const result = new Map<string, Buffer>();
  let pos = 0;
  for (const file of files) {
    const end = stream.indexOf(10, pos);
    const [id, type, length] = stream.toString('ascii', pos, end).split(' ');
    const size = Number(length);
    if (end < 0 || id !== objectId(file) || type !== 'blob' || !Number.isSafeInteger(size) || size <= 0) {
      throw new Error('Missing desktop input ' + file + ' (' + objectId(file) + '). ' + hint);
    }
    const bytes = stream.subarray(end + 1, end + 1 + size);
    pos = end + 2 + size;
    if (stream[pos - 1] !== 10) throw new Error('Corrupt desktop input: ' + file);
    verify(file, bytes);
    // cat-file prepends a variable-length header. GLB typed array views
    // require an aligned starting offset, just like readFile() provides.
    result.set(file, bytes.byteOffset % 4 ? Buffer.from(bytes) : bytes);
  }
  return result;
}

// Prefetch only a small group of files at a time, in conversion order.
// One instance per worker; never copy/export the entire legacy model set.
export function legacyReader(files: readonly string[] = [], source = process.env.EMPIRE_DESKTOP_SOURCE_ROOT) {
  const directory = source && resolve(source);
  let batch = new Map<string, Buffer>();
  return async (file: string): Promise<Buffer> => {
    objectId(file);
    if (directory) return verify(file, await readFile(join(directory, file)));
    if (!batch.has(file)) {
      const index = files.indexOf(file);
      batch = readBatch(index < 0 ? [file] : files.slice(index, index + 8));
    }
    return batch.get(file)!;
  };
}

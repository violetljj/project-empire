import { spawn } from 'node:child_process';
import { watch } from 'node:fs';
import { readFile, stat } from 'node:fs/promises';
import { relative, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';

const authoring = fileURLToPath(new URL('../blender/v2/authoring/', import.meta.url));
const command = fileURLToPath(new URL('./validate-assets.mjs', import.meta.url));

// Only map authored inputs. A generated copy or an arbitrary GLB with the same
// basename must not return a green check for a different file.
export function sourceId(file) {
  const local = relative(authoring, resolve(file)).replaceAll('\\', '/');
  return /^(?:building-atlases|terrain-props|desktop)\/(v2_[\w-]+)\.glb$/.exec(local)?.[1]
    ?? /^desktop\/vat\/(v2_[\w-]+)\/(?:positions\.png|normals\.png|vat\.json)$/.exec(local)?.[1];
}

async function selection(items) {
  const ids = new Set();
  for (const item of items) {
    if (/^[\w.-]+$/.test(item)) { ids.add(item); continue; }
    const id = sourceId(item);
    if (!id) throw new Error(`Expected an asset ID or authoring GLB/VAT path: ${item}`);
    if (!(await stat(item)).isFile()) throw new Error(`Not a source file: ${item}`);
    ids.add(id);
  }
  if (!ids.size) throw new Error('Empty review selection');
  return [...ids];
}

// The module loader retains the desktop roster. Check its inputs by content,
// not timestamps. All ordinary browser and audio manifests are reread per call.
const roster = [
  '../src/desktop-models.ts', '../src/v2/ships.ts', '../src/v2/slice-units.ts', '../src/v2/vessel-lengths.json',
  '../blender/v2/authoring/desktop/animals.json', '../blender/v2/authoring/building-atlases/manifest.json',
  '../blender/v2/authoring/terrain-props/manifest.json',
].map(file => new URL(file, import.meta.url));

const snapshot = () => Promise.all(roster.map(file => readFile(file)));

export async function guardedReview(validate, reload, read = snapshot) {
  const original = await read();
  let stale = false;
  async function changed() {
    const current = await read();
    return current.length !== original.length || current.some((bytes, i) => !bytes.equals(original[i]));
  }
  return async ids => {
    if (!stale) {
      const status = await changed() ? undefined : await validate(ids);
      if (status !== undefined && !await changed()) return status;
      stale = true;
      console.warn('[asset-review] Roster changed. Checking in fresh processes; restart the session for warm reviews.');
    }
    return reload(ids);
  };
}

function freshReview(ids, quiet) {
  return new Promise((done, reject) => {
    const child = spawn(process.execPath,
      ['--import', 'tsx', command, '--only', ids.join(','), ...(quiet ? ['--quiet'] : [])],
      { windowsHide: true, stdio: ['ignore', 'inherit', 'inherit'] });
    child.once('error', reject);
    child.once('close', code => done(code ?? 1));
  });
}

export async function watchSources(review, watcher = watch(authoring, { recursive: true })) {
  const pending = new Set();
  let timer, tail = Promise.resolve();
  function flush() {
    clearTimeout(timer);
    if (!pending.size) return;
    const files = [...pending].sort();
    pending.clear();
    tail = tail.then(() => review(files));
  }
  const stop = () => watcher.close();
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  try {
    await new Promise((done, reject) => {
      watcher.on('change', (_, name) => {
        if (!name) { reject(new Error('No filename from filesystem watcher; run full validation')); return; }
        const file = resolve(authoring, name);
        if (!sourceId(file)) return;
        pending.add(file);
        clearTimeout(timer);
        timer = setTimeout(flush, 250);
      });
      watcher.once('close', done);
      watcher.once('error', reject);
      console.log('[asset-review] Listening for authored GLB/VAT saves only; no initial sweep. Ctrl+C to stop.');
    });
  } finally {
    process.off('SIGINT', stop);
    process.off('SIGTERM', stop);
    watcher.close();
    flush();
    await tail;
  }
}

export async function reviewSession({ quiet, stdin }, validate) {
  const checked = await guardedReview(validate, ids => freshReview(ids, quiet));
  let failed = false, sequence = 0;
  async function review(items) {
    const begin = performance.now();
    const cpu = process.cpuUsage();
    let status = 1, ids;
    try {
      ids = await selection(items);
      status = await checked(ids);
    } catch (error) {
      console.error('[asset-review]', error.message);
    }
    if (status) failed = true;
    const { user, system } = process.cpuUsage(cpu);
    console.log('[asset-review]', JSON.stringify({
      sequence: ++sequence, ids, status, wallMs: Math.round(performance.now() - begin), hostCpuMs: Math.round((user + system) / 1000),
    }));
  }
  if (stdin) {
    const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
    for await (const line of lines) if (line.trim()) await review(line.split(',').map(item => item.trim()));
    if (!sequence) throw new Error('--stdin expects one comma-separated review selection per line');
  } else await watchSources(review);
  return Number(failed);
}

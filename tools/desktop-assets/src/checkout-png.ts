import { lstatSync, readFileSync, realpathSync } from 'node:fs';
import { mkdir, open, readFile, unlink } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { optionalRead, publish, sha } from './files.js';
import { repo } from './paths.js';

interface Stamp { bytes: number; mtimeNs: string; sha256: string }
type Index = { version: 1; files: Record<string, Stamp> };
const receipt = '.desktop-cache/checkout-png.json';
const standard = (root: string) => resolve(root, 'crates/empire-client/assets');

export function pngSource(root: string, key: string) {
  const base = join(root, 'packages/assets-gen');
  if (/^vat\/v2_[a-z0-9_]+\/(positions|normals)\.png$/u.test(key))
    return join(base, 'blender/v2/authoring/desktop', key);
  if (/^materials\/[a-z0-9_]+\/[a-z_]+\.png$/u.test(key))
    return join(base, 'materials/shared', key.slice(10));
  if (/^materials\/trims\/[a-z0-9_]+\/[a-z_]+\.png$/u.test(key)) return join(base, key);
}

function parse(bytes: Buffer): Index {
  const data = JSON.parse(bytes.toString('utf8')) as Index;
  if (data?.version !== 1 || !data.files || typeof data.files !== 'object' || Array.isArray(data.files))
    throw new Error('Invalid checkout-png.json; regenerate with pnpm assets:desktop');
  return data;
}

function stamp(file: string) {
  const item = lstatSync(file, { bigint: true, throwIfNoEntry: false });
  if (!item?.isFile() || item.nlink !== 1n || realpathSync.native(file) !== file) return;
  return { bytes: Number(item.size), mtimeNs: item.mtimeNs.toString() };
}

async function lockMerge(path: string) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await open(path, 'wx');
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST' || attempt >= 80) throw error;
      await delay(25);
    }
  }
}

// Asset audits count only the physical bytes, but check logical coverage.
export function checkoutImages(target: string, root = repo) {
  const keys = new Set<string>();
  const path = join(target, receipt);
  if (resolve(target) !== standard(root) || !lstatSync(path, { throwIfNoEntry: false })?.isFile()) return keys;
  for (const [key, expected] of Object.entries(parse(readFileSync(path)).files)) {
    const file = pngSource(root, key);
    const now = file && stamp(file);
    if (now && now.bytes === expected.bytes && now.mtimeNs === expected.mtimeNs) keys.add(key);
  }
  return keys;
}

// Commit references only after the complete batch has passed validation.
// A custom asset root must always work without the repository.
export class CheckoutPng {
  private changes: Record<string, Stamp> = {};
  constructor(private target: string, private root = repo) {}

  async read(key: string, input: string) {
    const allowed = resolve(this.target) === standard(this.root) && !process.env.EMPIRE_DESKTOP_ASSET_ROOT
      && process.env.EMPIRE_DESKTOP_COPY_PNG !== '1' && pngSource(this.root, key) === input;
    const before = allowed && stamp(input);
    const png = await readFile(input);
    if (!before) return { png, virtual: false, hash: undefined };
    const after = stamp(input);
    if (before.bytes !== png.length || before.mtimeNs !== after?.mtimeNs || before.bytes !== after.bytes)
      throw new Error('Source changed while publishing: ' + key);
    const hash = sha(png);
    this.changes[key] = { ...before, sha256: hash };
    const virtual = !lstatSync(join(this.target, key), { throwIfNoEntry: false });
    return { png, virtual, hash };
  }

  async commit(validate = false) {
    if (!Object.keys(this.changes).length) return;
    const path = join(this.target, receipt);
    await mkdir(dirname(path), { recursive: true });
    // Serialize just the merge; overlapping --only jobs must not lose each other's references.
    const lock = await lockMerge(path + '.lock');
    try {
      const old = await optionalRead(path);
      const previous = old ? parse(old).files : {};
      for (const [key, next] of Object.entries(this.changes)) {
        if (validate && previous[key] && previous[key].sha256 !== next.sha256
          && !lstatSync(join(this.target, key), { throwIfNoEntry: false }))
          throw new Error('Stale desktop VAT: ' + key + '. Sync before validating.');
      }
      const files = { ...previous, ...this.changes };
      const ordered = Object.fromEntries(Object.keys(files).sort().map(key => [key, files[key]]));
      const data = JSON.stringify({ version: 1, files: ordered }) + '\n';
      if (old?.toString('utf8') !== data) await publish(path, data);
      this.changes = {};
    } finally {
      await lock.close();
      await unlink(path + '.lock');
    }
  }
}

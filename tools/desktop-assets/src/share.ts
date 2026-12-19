import { execFileSync } from 'node:child_process';
import { lstatSync, realpathSync } from 'node:fs';
import { link, lstat, readFile, unlink } from 'node:fs/promises';
import { dirname, join, relative, resolve } from 'node:path';
import { repo } from './paths.js';

// Only the generated binaries for which every publisher stages + renames.
// In particular, never share editable authoring inputs, JSON, audio, or custom roots.
const assets = 'crates/empire-client/assets/';
const generated = /^(models\/v2\/v2_[a-z0-9_]+\.glb|vat\/v2_[a-z0-9_]+\/(positions|normals)\.png|textures\/v2\/[0-9a-f]{64}-(linear|srgb)(-mask-[0-9_]+)?\.(ktx2|png))$/;
const folders = ['models/v2', 'vat', 'textures/v2'].map(name => assets + name);
const git = (cwd: string, ...args: string[]) => execFileSync('git', ['-C', cwd, ...args], {
  encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true, maxBuffer: 8 << 20,
});

function ordinary(path: string): boolean {
  return realpathSync.native(path) === resolve(path) && !lstatSync(path).isSymbolicLink();
}

function discover(root: string) {
  const common = (cwd: string) => resolve(git(cwd, 'rev-parse', '--path-format=absolute', '--git-common-dir').trim());
  const primary = dirname(common(root));
  const art = primary + '-art';
  if (root !== primary && root !== art) return;
  const peer = root === primary ? art : primary;
  if (!ordinary(peer) || common(peer) !== join(primary, '.git') ||
      !git(root, 'worktree', 'list', '--porcelain', '-z').split('\0').includes('worktree ' + peer.replaceAll('\\', '/'))) return;

  // Cache the eligible names once per publishing process, not once per PNG.
  const ignored = new Set(git(peer, 'ls-files', '-z', '--others', '--ignored', '--exclude-standard', '--', ...folders).split('\0'));
  for (const path of git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', ...folders).split('\0')) {
    ignored.delete(path);
  }
  return { peer, ignored };
}

export function exportLinker(root: string) {
  let registry: ReturnType<typeof discover> | null;
  return async (path: string, bytes: Uint8Array | string, stage: string): Promise<boolean> => {
    if (typeof bytes === 'string' || bytes.byteLength < 65536 || process.env.EMPIRE_DESKTOP_ASSET_ROOT ||
        process.env.EMPIRE_ASSET_SHARE === '0') return false;
    const rel = relative(join(root, assets), path).replaceAll('\\', '/');
    if (!generated.test(rel)) return false;
    let created = false;
    try {
      if (registry === undefined) {
        registry = null;
        registry = discover(root) ?? null;
      }
      if (!registry?.ignored.has(assets + rel)) return false;
      const donor = join(registry.peer, assets, rel);
      if (!ordinary(dirname(path)) || !ordinary(dirname(donor))) return false;
      const info = await lstat(donor);
      if (!info.isFile() || info.size !== bytes.byteLength || !(info.mode & 0o200)) return false;

      // Link first: a concurrent rename of the donor cannot change the file we compare.
      await link(donor, stage);
      created = true;
      if ((await lstat(stage)).isFile() && (await readFile(stage)).equals(bytes)) return true;
    } catch {
      // No sibling, busy, different volume, unsupported filesystem: use the original private write.
    }
    if (created) await unlink(stage);
    return false;
  };
}

export const tryLinkExport = exportLinker(resolve(repo));

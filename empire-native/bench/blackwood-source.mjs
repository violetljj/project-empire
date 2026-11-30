import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

export const repo = fileURLToPath(new URL('../../', import.meta.url));
export const history = join(repo, 'empire-native/local/history');
export const revision = '7ff087138c579d88463faa2ddd369998b6c12741';
export const digest = bytes => createHash('sha256').update(bytes).digest('hex');
export const replayFile = fileURLToPath(new URL('fixtures/forest-t7180.replay.json', import.meta.url));
export const core = ['contracts', 'data', 'math', 'sim'];
export const git = args => execFileSync('git', args, { cwd: repo, maxBuffer: 96 * 1024 * 1024 });
export const blob = file => git(['show', revision + ':' + file]);

// Git's ustar archive keeps old simulator code and assets independent of the live working tree.
export function sources(paths) {
  const tar = git(['archive', '--format=tar', revision, ...paths]);
  const files = new Map();
  for (let offset = 0; offset + 512 <= tar.length;) {
    const field = (start, end) => tar.toString('utf8', offset + start, offset + end).split('\0')[0];
    const name = field(0, 100);
    if (!name) break;
    const size = parseInt(field(124, 136), 8);
    const prefix = field(345, 500);
    if (tar[offset + 156] === 48) files.set(prefix ? prefix + '/' + name : name, tar.subarray(offset + 512, offset + 512 + size));
    offset += 512 + Math.ceil(size / 512) * 512;
  }
  return files;
}

export async function persist(path, bytes) {
  await mkdir(dirname(path), { recursive: true });
  await writeFile(path, bytes);
}

export async function pinnedReplay() {
  const worker = 'packages/client/src/worker/';
  const entry = worker + 'replay-runtime.ts';
  const files = sources([...core.map(name => 'packages/' + name + '/src'),
    ...['replay-runtime.ts', 'replay-setup.ts', 'roster-builder.ts', 'replay-versions.ts'].map(name => worker + name)]);
  const result = await build({
    stdin: { contents: "export {openReplay} from '@recorded-game';" }, bundle: true, platform: 'node', format: 'esm', write: false,
    plugins: [{ name: 'recorded-game', setup(b) {
      const pinned = path => ({ path, namespace: 'recorded' });
      b.onResolve({ filter: /^@recorded-game$/ }, () => pinned(entry));
      b.onResolve({ filter: /^@empire\// }, arg => pinned('packages/' + arg.path.slice(8) + '/src/index.ts'));
      b.onResolve({ filter: /^\.\/legacy\//, namespace: 'recorded' }, arg => ({ path: arg.path, external: true }));
      b.onResolve({ filter: /^\./, namespace: 'recorded' }, arg =>
        pinned(posix.join(posix.dirname(arg.importer), arg.path).replace(/\.js$/, '.ts')));
      b.onResolve({ filter: /^zod$/, namespace: 'recorded' }, arg =>
        b.resolve('zod', { kind: arg.kind, resolveDir: join(repo, 'packages/contracts') }));
      b.onLoad({ filter: /.*/, namespace: 'recorded' }, arg => {
        if (!files.has(arg.path)) throw new Error('Missing ' + arg.path + ' in ' + revision);
        return { contents: files.get(arg.path), loader: 'ts' };
      });
    } }],
  });
  return import('data:text/javascript;base64,' + Buffer.from(result.outputFiles[0].contents).toString('base64'));
}

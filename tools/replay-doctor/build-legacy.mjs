import { execFileSync } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import { dirname, join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const root = fileURLToPath(new URL('../../', import.meta.url));
const output = join(root, 'packages/client/src/worker/legacy');
const releases = {
  m19: '6f9f0cc350692ff1cb80d70147675f3b3e063488',
  m20: 'f18cb5fb2d7458cb8dea0ce932e0a227d3f10634',
  m21: 'c69a4e7f2be35338180bd1f678777d6a47db5b71',
  m22: '41386abc3570af6cb17e8c7ae6d2b302affad3f6',
  m23: 'd174e896567a71fd84b404e8ed53d3bc2b107b41',
  'm24-7ff0871': '7ff087138c579d88463faa2ddd369998b6c12741',
};

// Load only the pinned source trees. The active working copy is never used for
// Empire modules, even when the running build changes the same files.
function historicalSources(commit) {
  const tar = execFileSync('git', ['archive', '--format=tar', commit, ...['contracts', 'data', 'math', 'sim'].map(
    name => `packages/${name}/src`),
    'packages/client/src/worker/roster-builder.ts'], { cwd: root, maxBuffer: 16 * 1024 * 1024 });
  const sources = new Map();
  for (let offset = 0; offset + 512 <= tar.length;) {
    const field = (from, to) => tar.toString('utf8', offset + from, offset + to).split('\0', 1)[0];
    const name = field(0, 100);
    if (!name) break;
    const prefix = field(345, 500);
    const size = parseInt(field(124, 136), 8);
    if (tar[offset + 156] === 48) {
      sources.set(prefix ? `${prefix}/${name}` : name, tar.toString('utf8', offset + 512, offset + 512 + size));
    }
    offset += 512 + Math.ceil(size / 512) * 512;
  }
  return sources;
}

await mkdir(output, { recursive: true });
for (const [version, commit] of Object.entries(releases)) {
  if (process.argv.length > 2 && !process.argv.slice(2).includes(version)) continue;
  const sources = historicalSources(commit);
  await build({
    absWorkingDir: root,
    stdin: { sourcefile: 'legacy-simulation.ts', contents: `
      export { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
      export { SimEngine, SANDBOX_SCENARIOS, createSandboxScenario, generateStarterMap } from '@empire/sim';
      export { assignPlayerStarts } from '@legacy/roster';
    ` },
    outfile: join(output, `${version}.mjs`), bundle: true, format: 'esm',
    platform: 'browser', target: 'es2022', minify: true, legalComments: 'inline',
    banner: { js: `// Historical simulation from ${commit}. Regenerate with node tools/replay-doctor/build-legacy.mjs.` },
    plugins: [{
      name: 'historical-simulation',
      setup(builder) {
        builder.onResolve({ filter: /^@empire\// }, ({ path }) => ({
          path: `packages/${path.slice('@empire/'.length)}/src/index.ts`, namespace: 'history',
        }));
        builder.onResolve({ filter: /^@legacy\/roster$/ }, () => ({
          path: 'packages/client/src/worker/roster-builder.ts', namespace: 'history',
        }));
        builder.onResolve({ filter: /^\./, namespace: 'history' }, ({ path, importer }) => ({
          path: posix.join(posix.dirname(importer), path).replace(/\.js$/, '.ts'), namespace: 'history',
        }));
        builder.onResolve({ filter: /^zod$/, namespace: 'history' }, args => builder.resolve(args.path, {
          kind: args.kind, resolveDir: join(root, 'packages/contracts'),
        }));
        builder.onLoad({ filter: /.*/, namespace: 'history' }, ({ path }) => {
          if (!sources.has(path)) return { errors: [{ text: `Missing ${path} at ${commit}` }] };
          return { contents: sources.get(path), loader: 'ts', resolveDir: dirname(join(root, path)) };
        });
      },
    }],
  });
}

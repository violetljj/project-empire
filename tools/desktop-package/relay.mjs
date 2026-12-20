// Build the native launcher's LAN helper without shipping a workspace, tsx, or npm.
import { build } from 'esbuild';
import { constants, copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { isBuiltin } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));

export function publicEndpoint(raw) {
  if (raw === undefined) return;
  // A portable package is distributed to all players. Never publish query
  // parameters, usernames, credentials, or a token embedded in the path.
  if (/^wss:\/\/(?:[a-zA-Z0-9.-]+|\[[a-fA-F0-9:.]+\])(?::[0-9]{1,5})?(?:\/(?:mp)?)?$/.test(raw)
      && URL.canParse(raw)) {
    const url = new URL(raw);
    if (url.port !== '0' && !url.hostname.startsWith('.') && !url.hostname.includes('..')) return url.href;
  }
  throw new Error('EMPIRE_PUBLIC_RELAY must be wss://host[:port]/ or wss://host[:port]/mp without credentials');
}

function notices(inputs) {
  // Use esbuild's actual (potentially pnpm-resolved) inputs, not an
  // unrelated copy or version of the license in the top-level install.
  const licenses = new Set();
  for (const file of Object.keys(inputs)) {
    const parts = file.split('node_modules/');
    if (parts.length === 1) continue;
    const suffix = parts.at(-1);
    if (!suffix.startsWith('zod/')) throw new Error('Review relay dependency and notices: ' + file);
    licenses.add(resolve(root, file.slice(0, -suffix.length) + 'zod'));
  }
  return ['Node.js ' + process.version + ': see NODE-LICENSE.txt (including bundled dependencies).',
    ...Array.from(licenses, dir => {
      const { name, version } = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8'));
      return name + ' ' + version + '\n' + readFileSync(join(dir, 'LICENSE'), 'utf8');
    })].join('\n\n') + '\n';
}

export async function prepareRelay(folder) {
  if (process.platform !== 'win32' || process.arch !== 'x64' || parseInt(process.versions.node, 10) < 22) {
    throw new Error('The portable LAN relay needs the Windows x64 Node.js 22+ runtime.');
  }
  const endpoint = publicEndpoint(process.env.EMPIRE_PUBLIC_RELAY);
  const license = readFileSync(join(dirname(process.execPath), 'LICENSE'));
  if (!license.includes('Node.js contributors')) throw new Error('Missing Node.js redistribution license');
  const { outputFiles, metafile } = await build({
    absWorkingDir: root, entryPoints: ['tools/mp-server/src/embedded.ts'],
    bundle: true, platform: 'node', target: 'node22', format: 'cjs', charset: 'utf8',
    minify: true, write: false, metafile: true,
    // The native package can be built from a checkout with stale or no TS dist/.
    plugins: [{ name: 'source-contracts', setup(builder) {
      builder.onResolve({ filter: /^(?:@empire\/contracts|.*\/packages\/contracts\/dist\/index\.js)$/ },
        () => ({ path: join(root, 'packages/contracts/src/index.ts') }));
    } }],
  });
  if (outputFiles.length !== 1 || Object.values(metafile.outputs).some(
    item => item.imports.some(dep => !isBuiltin(dep.path)))) {
    throw new Error('The relay must be a single file with only Node built-ins.');
  }
  const files = {
    'server.cjs': outputFiles[0].contents,
    'NODE-LICENSE.txt': license,
    'THIRD-PARTY-NOTICES.txt': notices(metafile.inputs),
  };
  if (endpoint) files['public.txt'] = endpoint + '\n';
  if (folder) {
    mkdirSync(folder);
    copyFileSync(process.execPath, join(folder, 'node.exe'), constants.COPYFILE_EXCL);
    for (const [name, data] of Object.entries(files)) writeFileSync(join(folder, name), data, { flag: 'wx' });
  }
  console.log('[desktop-package] Embedded LAN relay, Node.js ' + process.version +
    (endpoint ? ', public relay configured' : ', LAN only by default'));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { await prepareRelay(process.argv[2]); }
  catch (error) { console.error('[desktop-package]', error.message); process.exitCode = 1; }
}

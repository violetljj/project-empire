import { createRequire } from 'node:module';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { basename, dirname, join, posix, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { blob, core, digest, history, replayFile, repo, revision, sources } from '../bench/blackwood-source.mjs';
import { adaptStateHash, hashImplementation, hashPath } from './hash-adapter.mjs';

const output = resolve(process.argv[2] ?? join(history, '..', 'live-runtime'));
const worker = 'packages/client/src/worker/';
const setup = worker + 'replay-setup.ts';
const fog = 'packages/client/src/render/terrain-fog.ts';
const files = sources([...core.map(name => 'packages/' + name + '/src'), setup, worker + 'roster-builder.ts', fog]);
const aliases = { '@history/setup': setup, '@history/fog': fog };
const models = JSON.parse(blob('packages/client/public/assets/manifest.json')).models
  .map(({id, logicalKey, age, archStyle}) => ({id, logicalKey, age, archStyle}));
const gameRequire = createRequire(join(repo, 'packages/client/package.json'));
const schemaRequire = createRequire(join(repo, 'packages/contracts/package.json'));
const threeDir = dirname(dirname(gameRequire.resolve('three')));
const zodDir = dirname(schemaRequire.resolve('zod/package.json'));
const virtual = path => ({ path, namespace:'recorded' });
await mkdir(output, {recursive:true});
await build({
  entryPoints:[fileURLToPath(new URL('host.mjs', import.meta.url))],
  outfile:join(output, 'host.mjs'), platform:'node', target:'node24', format:'esm', bundle:true,
  define:{ __SIM_REVISION__:JSON.stringify(revision) },
  plugins:[{name:'historical-deterministic-kernel', setup(b) {
    b.onResolve({filter:/^@history\/models$/}, () => ({path:'models',namespace:'models'}));
    b.onLoad({filter:/.*/,namespace:'models'}, () => ({contents:JSON.stringify(models),loader:'json'}));
    b.onResolve({filter:/^@history\//}, arg => virtual(aliases[arg.path]));
    b.onResolve({filter:/^@empire\//}, arg => virtual('packages/'+arg.path.slice(8)+'/src/index.ts'));
    b.onResolve({filter:/^\./,namespace:'recorded'}, arg =>
      virtual(posix.join(posix.dirname(arg.importer),arg.path).replace(/\.js$/,'.ts')));
    b.onResolve({filter:/^three$/,namespace:'recorded'}, () => ({path:join(threeDir,'build/three.module.js')}));
    b.onResolve({filter:/^zod$/,namespace:'recorded'}, () => ({path:join(zodDir,'index.js')}));
    b.onLoad({filter:/.*/,namespace:'recorded'}, arg => {
      if (!files.has(arg.path)) throw Error('Missing '+arg.path+' in '+revision);
      if (arg.path===hashPath) return {contents:adaptStateHash(files.get(arg.path)),loader:'ts'};
      return { contents:files.get(arg.path),loader:'ts' };
    });
  }}],
});
const binary = basename(process.execPath);
const payload = new Map([
  [binary,process.execPath], ['replay.json',replayFile],
  ['LICENSE-node.txt',join(dirname(process.execPath),'LICENSE')],
  ['LICENSE-zod.txt',join(zodDir,'LICENSE')], ['LICENSE-three.txt',join(threeDir,'LICENSE')],
]);
for (const [name, source] of payload) {
  const dest = join(output,name);
  const same = await readFile(dest).then(bytes => readFile(source).then(input => bytes.equals(input)), err => {
    if (err.code!=='ENOENT') throw err;
    return false;
  });
  if (!same) await copyFile(source,dest);
}
const hashes = {};
for (const name of [...payload.keys(),'host.mjs']) hashes[name] = digest(await readFile(join(output,name)));
await writeFile(join(output,'manifest.json'), JSON.stringify({
  revision, hashImplementation, replaySha256:hashes['replay.json'], nodeVersion:process.version, files:hashes,
}, null, 2)+'\n');
console.log('Built Blackwood live runtime in '+output);

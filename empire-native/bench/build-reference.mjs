import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { readFile } from 'node:fs/promises';
import { core, history, persist, repo, revision, sources } from './blackwood-source.mjs';
import { observeLiveWorld } from './worker-probe.mjs';

const packages = join(history, 'reference-source/packages');
const client = join(packages, 'client');
const requireClient = createRequire(join(repo, 'packages/client/package.json'));
const requireContracts = createRequire(join(repo, 'packages/contracts/package.json'));
const { build } = await import(pathToFileURL(join(dirname(requireClient.resolve('vite/package.json')), 'dist/node/index.js')));
const paths = [...core.map(p => 'packages/' + p + '/src'), 'packages/client/src', 'packages/client/index.html'];
const files = sources(paths);
for (const [name, bytes] of files) await persist(join(history, 'reference-source', name), bytes);
const probe = await readFile(new URL('game-probe.mjs', import.meta.url), 'utf8');
const three = dirname(requireClient.resolve('three'));
const alias = [
  ...core.map(name => ({ find: '@empire/' + name, replacement: join(packages, name, 'src/index.ts') })),
  { find: /^three$/, replacement: join(three, 'three.module.js') },
  { find: 'three/examples', replacement: join(three, '../examples') },
  { find: 'three/addons', replacement: join(three, '../examples/jsm') },
  { find: /^zod$/, replacement: requireContracts.resolve('zod') },
];
function hook(source, from, to) {
  if (source.split(from).length !== 2) throw new Error('Ambiguous or missing benchmark hook: ' + from);
  return source.replace(from, to);
}
await build({ root: client, publicDir: false, configFile: false, logLevel: 'warn', resolve: { alias },
  define: { __EMPIRE_SIMULATION_BUILD__: JSON.stringify(revision) },
  plugins: [{ name: 'observe-presented-game', enforce: 'pre', transform(src, id) {
    if (!id.replaceAll('\\', '/').endsWith('/client/src/main.ts')) return;
    const start = 'world.renderFrame(dt, sample ? timings : undefined);';
    src = hook(src, start, 'globalThis.empireProbe?.before(now, world);\n' + start);
    src = hook(src, '    requestAnimationFrame(loop);', '    globalThis.empireProbe?.after(now);\n    requestAnimationFrame(loop);');
    return { code: probe + '\n' + src, map: null };
  } }],
  worker: { format: 'es', plugins: () => [{ name: 'observe-live-worker', enforce: 'pre', transform(src,id) {
    if (!id.replaceAll('\\', '/').endsWith('/client/src/worker/sim.worker.ts')) return;
    const receive = 'function receive(msg: ClientToWorkerMsg): void {';
    const observe = `let benchReadLive;
      ${observeLiveWorld.toString()}
      ${receive}
      if (msg.type === 'bench_begin_live') {
        if (!engine || benchReadLive) throw Error('Invalid benchmark simulation state');
        benchReadLive = observeLiveWorld(engine, tick => {
          if (msg.startClock && tick === msg.endTick) speedMultiplier = 0;
        });
        if (msg.startClock) {
          receive({type:'set_speed',speed:1});
          startLoop();
        }
        return;
      }
      if (msg.type === 'bench_read_live') {
        self.postMessage({type:'bench_live_stats', stats:benchReadLive()});
        return;
      }`;
    return { code:hook(src,receive,observe), map:null };
  } }] }, build: { outDir: join(history, 'old-game'), emptyOutDir: false,
    copyPublicDir: false, target: 'es2022', chunkSizeWarningLimit: 4800 } });

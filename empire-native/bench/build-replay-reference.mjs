import { build } from 'esbuild';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { history, repo, persist } from './blackwood-source.mjs';

const site=join(history,'three-replay');
await persist(join(site,'index.html'),'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="icon" href="data:,"><style>body{margin:0;overflow:hidden}canvas{display:block}</style><body><script type=module src="/scene.js"></script>');
await build({entryPoints:[fileURLToPath(new URL('three-replay.mjs',import.meta.url))],bundle:true,format:'esm',
  platform:'browser',target:'es2022',nodePaths:[join(repo,'packages/client/node_modules')],outfile:join(site,'scene.js')});

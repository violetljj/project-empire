/** Bundle an offline WebGL review copy. Source scenes are always separate. */
import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const pkg = path.resolve(here, '../../../../..');
const modules = path.resolve(pkg, '../client/node_modules');
const require = createRequire(import.meta.url);
const { build } = createRequire(require.resolve('tsx'))('esbuild');
const out = path.resolve(process.argv[2]);
for (const name of ['Spear','Archer']) {
  for (const ext of ['js','blend']) fs.accessSync(path.join(out,name+'.'+ext));
  fs.copyFileSync(path.join(pkg,'concepts/form-guard',name+'.png'),path.join(out,name+'.png'));
}
fs.copyFileSync(path.join(here,'Guard.html'),path.join(out,'Guard.html'));
await build({
  entryPoints:[path.join(here,'gallery.js')], format:'iife', bundle:true, minify:true,
  outfile:path.join(out,'gallery.js'),nodePaths:[modules],legalComments:'inline',
  footer:{js:'/*\n'+fs.readFileSync(path.join(modules,'three/LICENSE'),'utf8')+'\n*/'},
});

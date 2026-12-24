// Offline art review. Run after audit.py. No deployed meshes are written.
import fs from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const here=path.dirname(fileURLToPath(import.meta.url));
const pkg=path.resolve(here,'../../../../..');
const modules=path.resolve(pkg,'../client/node_modules');
const require=createRequire(import.meta.url);
const {build}=createRequire(require.resolve('tsx'))('esbuild');
const out=path.resolve(process.argv[2]);
for (const name of ['Warden','Levy','Knight','Tack','Design']) {
  if(!['Design','Tack'].includes(name)) {
    for(const ext of ['blend','js'])fs.accessSync(path.join(out,name+'.'+ext));
  }
  fs.copyFileSync(path.join(pkg,'concepts/form-oath',name+'.png'),path.join(out,name+'.png'));
}
fs.copyFileSync(path.join(here,'Oath.html'),path.join(out,'Oath.html'));
await build({
  entryPoints:[path.join(here,'atelier.js')],format:'iife',bundle:true,minify:true,
  outfile:path.join(out,'atelier.js'),nodePaths:[modules],legalComments:'inline',
  footer:{js:'/*\n'+fs.readFileSync(path.join(modules,'three/LICENSE'),'utf8')+'\n*/'},
});

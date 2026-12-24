/** Bundle the offline inspector using the client and workspace dependencies. */
import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const pkg = path.resolve(here, '../../../../..');
const modules = path.resolve(pkg, '../client/node_modules');
const require = createRequire(import.meta.url);
const { build } = createRequire(require.resolve('tsx'))('esbuild');
const out = process.env.FORM_OUT;
if (!out) throw Error('Set FORM_OUT to the folder containing M.blend and F.blend.');
for (const id of ['M', 'F']) {
  fs.accessSync(path.join(out, id + '.blend'));
  for (let i = 0; i < 3; i++) fs.accessSync(path.join(out, 'data', id + i + '.js'));
}
const concept = path.join(pkg, 'concepts/form-study/Concept.png');
if (path.resolve(concept) !== path.resolve(out, 'Concept.png')) {
  fs.copyFileSync(concept, path.join(out, 'Concept.png'));
}
let page = fs.readFileSync(path.join(here, 'Studio.html'), 'utf8');
const original = process.env.FORM_BASELINE;
if (original) {
  fs.mkdirSync(path.join(out, 'base'), { recursive: true });
  for (const id of ['M','F']) {
    fs.copyFileSync(path.join(original,id+'.blend'),path.join(out,'base',id+'.blend'));
    for (let i=0; i<3; i++){
      const key=id+i, src=fs.readFileSync(path.join(original,'data',key+'.js'),'utf8');
      const prefix="window.models['"+key+"']=";
      if (!src.startsWith(prefix)) throw Error('Unknown preview format for '+key);
      fs.writeFileSync(path.join(out,'data','prior'+key+'.js'),src.replace(prefix,"window.models['prior"+key+"']="));
    }
  }
  page = page.replace('<!-- comparison -->','<script>window.dual=true</script>');
}
const galleries = ['plates','base/plates','hand1','hand2'];
if (original && fs.existsSync(path.join(original,'plates'))) {
  fs.cpSync(path.join(original,'plates'),path.join(out,'base/plates'),{ recursive:true });
}
if(original && galleries.every(dir=>fs.existsSync(path.join(out,dir)))){
  const panels = ['M_h25_1','F_h-25_1','M_18_1','F_-18_1','F_-35_31','M_35_61','F_180_1'];
  for (const dir of galleries) {
    const names=dir.startsWith('hand') ? ['M_w74_1','F_w0_91'] : panels;
    for (const name of names) fs.accessSync(path.join(out,dir,name+'.png'));
  }
  fs.copyFileSync(path.join(here,'Compare.html'), path.join(out,'Compare.html'));
  page = page.replace('<!-- compare-plates -->','<a href="Compare.html">渲染对比</a>');
}
fs.writeFileSync(path.join(out,'Studio.html'),page);
for (const file of ['MakeModel.cmd','derive.py']) fs.copyFileSync(path.join(here, file),path.join(out,file));
await build({
  entryPoints: [path.join(here, 'view.js')], format: 'iife', bundle: true, minify: true,
  outfile: path.join(out, 'studio.js'), nodePaths: [modules], legalComments: 'inline',
  footer: { js: '/*\n' + fs.readFileSync(path.join(modules, 'three/LICENSE'), 'utf8') + '\n*/' },
});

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
fs.copyFileSync(path.join(here, 'Studio.html'), path.join(out, 'Studio.html'));
for (const file of ['MakeModel.cmd','derive.py']) fs.copyFileSync(path.join(here, file),path.join(out,file));
await build({
  entryPoints: [path.join(here, 'view.js')], format: 'iife', bundle: true, minify: true,
  outfile: path.join(out, 'studio.js'), nodePaths: [modules], legalComments: 'inline',
  footer: { js: '/*\n' + fs.readFileSync(path.join(modules, 'three/LICENSE'), 'utf8') + '\n*/' },
});

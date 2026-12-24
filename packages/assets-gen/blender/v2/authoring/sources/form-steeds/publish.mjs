// Validate staged GLB + VAT before issuing a single authored asset.
// The desktop deployment itself is centrally grouped and separately verified.
import { inspectVat } from '../../../../../qa/vat-bounds.mjs';
import { readFile, writeFile, mkdir, copyFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const base = fileURLToPath(new URL('../../', import.meta.url));
const output = resolve('tmp/steeds50');
const orders = JSON.parse(await readFile(new URL('../../../../../qa/remake-plan.json',import.meta.url)));
const riders = [...orders[5].ids.slice(0,3),...orders[6].ids.slice(0,7)];
const codeNames = ['Falcon','Lark','Gobi','Thunder','Kite','Wolf','Iron','Swift','Eagle','Swallow'];
for (const code of process.argv.slice(2)) {
  const id = riders[codeNames.indexOf(code)];
  if (!id?.endsWith('_steppe_nomad')) throw new Error('Expected a registered steppe rider');
  const stage = join(output, '_scratch', code, 'issued');
  const glb = 'desktop/' + id + '.glb';
  const vat = 'desktop/vat/' + id;
  const reference = 'sources/form-guard/reference/' + id + '.json';
  const files = [glb, ...['vat.json','normals.png','positions.png'].map(f=>vat+'/'+f), reference];
  const verification = await inspectVat({id,model:join(stage,glb),folder:join(stage,vat)});
  if (!verification.pass) throw new Error(verification.error);
  const bytes = await readFile(join(stage, glb));
  const doc = JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)));
  const triangles = doc.meshes.map(mesh=>doc.accessors[mesh.primitives[0].indices].count/3);
  const meta = JSON.parse(await readFile(join(stage,vat,'vat.json')));
  if (meta.assetId!==id || triangles.length!==4 || meta.frames!==269 || doc.nodes[0].name!=='Knight')
    throw new Error('Incorrect render package '+id);
  const report = {code,id,vertices:meta.vertices,triangles,source:meta.sourceSha256,...verification};
  console.log(report);
  if (!process.env.ORDOS_PUBLISH) continue;
  await mkdir(join(base,vat),{recursive:true});
  for (const file of files) {
    await copyFile(join(stage,file),join(base,file));
    if (!(await readFile(join(stage,file))).equals(await readFile(join(base,file))))
      throw new Error('Copy verification failed '+file);
  }
  await writeFile(join(output,code+'.json'),JSON.stringify(report,null,2)+'\n');
}

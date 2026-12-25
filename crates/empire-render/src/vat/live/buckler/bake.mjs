// From repo root: node crates/empire-render/src/vat/live/buckler/bake.mjs [--check]
// Follow the same points on the authored shield, not the animated AABB
// (which would shrink as the wrist turns). Values in signed millitiles.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = resolve('packages/assets-gen/blender/v2/authoring/desktop');
const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
const output = new URL('faces.json', import.meta.url);
sharp.cache(false);
sharp.concurrency(2);

async function extract(id) {
  const glb = readFileSync(join(source, id + '.glb'));
  const end = 20 + glb.readUInt32LE(12);
  const g = JSON.parse(glb.subarray(20, end));
  const attr = g.meshes[0].primitives[0].attributes;
  const read = (key, stride) => {
    const a = g.accessors[attr[key]], v = g.bufferViews[a.bufferView];
    if (a.componentType !== 5126) throw Error(id + ': expected float attribute');
    const offset = end + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
    return (i,k) => glb.readFloatLE(offset + (v.byteStride ?? stride)*i + k*4);
  };
  const position = read('POSITION',12), uv = read('TEXCOORD_1',8);
  const folder = join(source,'vat',id);
  const { vertices, frames, clips, bounds, atlas: { width } } =
    JSON.parse(readFileSync(join(folder,'vat.json')));
  const panel = [], arm = [];
  for (let i=0; i<vertices; i++) {
    const link = Math.round(uv(i,0));
    if (link === 153 && position(i,2) > .15) panel.push(i);
    if (link === 136) arm.push(i);
  }
  const span = k => {
    const points = panel.map(i => position(i,k));
    return [Math.min(...points), Math.max(...points)];
  };
  const [x0,x1] = span(0), [y0,y1] = span(1);
  if (x1-x0 < .22 || y1-y0 < .22 || !arm.length) throw Error(id + ': incomplete shield');
  const near = (set,x,y,z) => {
    const d = i => (position(i,0)-x)**2 + (position(i,1)-y)**2 + (position(i,2)-z)**2;
    return [...set].sort((a,b)=>d(a)-d(b)).slice(0,16);
  };
  const x = (x0+x1)/2, y = (y0+y1)/2;
  const line = y1-y0 > .60 ? .55 : y;
  const patches = [
    near(panel,x,y,.25), near(panel,x0,line,.19), near(panel,x1,line,.19),
    near(panel,.194,y1,.20), near(panel,x,y0,.20),
    near(arm,.136,.591,0)
  ];
  const tex = await sharp(join(folder,'positions.png')).toColourspace('rgb16')
    .raw({depth:'ushort'}).toBuffer();
  const raw = new Uint16Array(tex.buffer,tex.byteOffset,tex.length/2);
  const delta = bounds.min.map((v,i) => (bounds.max[i]-v)/65535);
  const at = (v,f,k) => bounds.min[k] + delta[k] *
    raw[3*((Math.floor(v/width)*frames + f)*width + v%width) + k];
  const key = f => patches.flatMap(set => [0,1,2].map(k =>
    Math.round(1000*set.reduce((s,i)=>s+at(i,f,k),0)/set.length)));
  const attack = clips.find(c => c.name === 'attack');
  const keys = [key(clips.find(c => c.name === 'idle').firstFrame)];
  if (attack) for(let i=0; i<attack.frameCount; i++) keys.push(key(attack.firstFrame+i));
  return [Math.round(500*(x1-x0)),Math.round(500*(y1-y0)),keys];
}

const lines = [];
for (const id of readdirSync(join(source,'vat')).sort()) {
  // Joint 9 alone is ambiguous: it can also be the rein hand on a mount.
  if (!/^v2_(shield_swordsman|pavise_warden|skirmisher|eagle_scout|jaguar_warrior)_/.test(id)) continue;
  lines.push(JSON.stringify(id) + ':' + JSON.stringify(await extract(id)));
}
const text = '{\n'+lines.join(',\n')+'\n}\n';
if (!lines.length || text.includes('null')) throw Error('Incomplete shield tracks');
if (process.argv.includes('--check')) {
  if (readFileSync(output,'utf8').replaceAll('\r\n','\n') !== text) throw Error('Stale shield tracks');
} else writeFileSync(output,text);
console.log(lines.length + ' fitted shields');

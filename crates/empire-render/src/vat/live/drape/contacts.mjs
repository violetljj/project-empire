// From repository root: node crates/empire-render/src/vat/live/drape/contacts.mjs [--check]
// Track actual issued cloth vertices through the strike, not the lance tip.
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
sharp.cache(false);
sharp.concurrency(2);
const source = resolve('packages/assets-gen/blender/v2/authoring/desktop');
const path = new URL('./contacts.json', import.meta.url);
const scores = JSON.parse(readFileSync(new URL('../../score/trajectories.json', import.meta.url)));

function smooth(a,b,value) {
  const x = Math.min(1,Math.max(0,(value-a)/(b-a)));
  return x*x*(3-2*x);
}

// Spread samples over the whole fly and hem, including corners.
function spread(vertices) {
  const out = [];
  for (let j=0; j<12 && vertices.length; j++) {
    const next = vertices.reduce((a,b)=>a.d>b.d?a:b);
    if (next.d < .001) break;
    out.push(next);
    for (const p of vertices) {
      p.d = Math.min(p.d, (p.x-next.x)**2+(p.y-next.y)**2+(p.z-next.z)**2);
    }
  }
  return out;
}

async function track(id) {
  const glb = readFileSync(join(source,id+'.glb'));
  const end = 20 + glb.readUInt32LE(12);
  const g = JSON.parse(glb.subarray(20,end).toString());
  const attributes = g.meshes[0].primitives[0].attributes;
  function reader(name,n) {
    const uv = g.accessors[attributes[name]], view = g.bufferViews[uv.bufferView];
    const pos = end+8+(view.byteOffset??0)+(uv.byteOffset??0);
    if (uv.componentType !== 5126) throw Error(id+': expected floats');
    return (i,k)=>glb.readFloatLE(pos+i*(view.byteStride??n*4)+4*k);
  }
  const xyz = reader('POSITION',3), link = reader('TEXCOORD_1',2);
  const count = g.accessors[attributes.POSITION].count;
  const flag = [], cape = [];
  let linked = false, loose = false, separate = false;
  for (let i=0; i<count; i++) {
    const code = Math.round(link(i,0));
    if (code===33) separate = true;
    const x=xyz(i,0), y=xyz(i,1), z=xyz(i,2);
    // Match skin::cloth; exclude rigid poles, swords and arm islands.
    let w = 0;
    if (code===255 && y>1.17 && z<0) w=smooth(0,-.22,z);
    if (code===34 && y>.70 && z<-.16) w=smooth(-.16,-.41,z);
    if (code===18) w=link(i,1);
    if (w<.12) continue;
    linked ||= code===18;
    loose ||= code===34;
    (code===255 ? flag : cape).push({x,y,z,i,w:Math.round(255*w),d:w});
  }
  if (!separate || !(flag.length+cape.length)) return;
  if (linked && loose) throw Error(id+': cannot share the hem row');
  const folder = join(source,'vat',id);
  const { vertices, frames, clips, bounds, atlas:{width} } = JSON.parse(readFileSync(join(folder,'vat.json')));
  const attack = clips.find(c=>c.name==='attack'), idle = clips.find(c=>c.name==='idle');
  if (vertices!==count || !attack || !idle) throw Error(id+': mismatched VAT');
  const tex = await sharp(join(folder,'positions.png')).toColourspace('rgb16').raw({depth:'ushort'}).toBuffer();
  const raw = new Uint16Array(tex.buffer,tex.byteOffset,tex.length/2);
  const delta = bounds.min.map((v,i)=>(bounds.max[i]-v)/65535);
  const keys = [idle.firstFrame,...Array.from({length:attack.frameCount},(_,k)=>attack.firstFrame+k)];
  const sample = ({i,w}) => [w,keys.map(f=>[0,1,2].map(k=>Math.round(1000*(bounds.min[k]+
    delta[k]*raw[3*((Math.floor(i/width)*frames+f)*width+i%width)+k]))))];
  return [linked,spread(flag).map(sample),spread(cape).map(sample)];
}

const lines = [];
for (const [id,[,feet]] of Object.entries(scores)) {
  if (!feet.length) continue;
  const profile = await track(id);
  if (profile) lines.push(JSON.stringify(id)+':'+JSON.stringify(profile));
}
const text = '{\n'+lines.join(',\n')+'\n}\n';
if (!lines.length || text.includes('null')) throw Error('Incomplete drape keys');
if (process.argv.includes('--check')) {
  if (readFileSync(path,'utf8').replaceAll('\r\n','\n')!==text) throw Error('Stale drape tracks');
} else writeFileSync(path,text);
console.log(lines.length+' mounted cloth profiles');

import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
sharp.cache(false);
sharp.concurrency(2);
const source = resolve('packages/assets-gen/blender/v2/authoring/desktop');
export function smooth(a,b,value) {
  const x = Math.min(1,Math.max(0,(value-a)/(b-a)));
  return x*x*(3-2*x);
}

export function mesh(id) {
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
  return {xyz,link,count};
}

export async function atlas(id, count) {
  const folder = join(source,'vat',id);
  const { vertices, frames, clips, bounds, atlas:{width} } = JSON.parse(readFileSync(join(folder,'vat.json')));
  const attack = clips.find(c=>c.name==='attack'), idle = clips.find(c=>c.name==='idle');
  if (vertices!==count || !attack || !idle) throw Error(id+': mismatched VAT');
  const tex = await sharp(join(folder,'positions.png')).toColourspace('rgb16').raw({depth:'ushort'}).toBuffer();
  const raw = new Uint16Array(tex.buffer,tex.byteOffset,tex.length/2);
  const delta = bounds.min.map((v,i)=>(bounds.max[i]-v)/65535);
  const point = (i,f)=>[0,1,2].map(k=>Math.round(1000*(bounds.min[k]+
    delta[k]*raw[3*((Math.floor(i/width)*frames+f)*width+i%width)+k])));
  return {point,frames,clips,attack,idle};
}

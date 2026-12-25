// Compile the original 30 Hz V2 takes to sparse contact tracks. Keep one
// blade vertex through the entire cut and the same four sole patches
// through each gait. Coordinates are signed millitiles in GLB (+Z ahead).
// From the repo root: node <this file> [--check]
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = resolve('packages/assets-gen/blender/v2/authoring/desktop');
const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
const output = 'crates/empire-render/src/vat/score/trajectories.json';
sharp.cache(false);
sharp.concurrency(2);

function mesh(id) {
  const glb = readFileSync(join(source, id + '.glb'));
  const end = 20 + glb.readUInt32LE(12);
  const g = JSON.parse(glb.subarray(20, end).toString());
  if (!g.meshes.some(m => m.name === 'GuardLOD1') && !g.nodes.some(n => n.name === 'FieldWorker')) return;
  const attr = g.meshes[0].primitives[0].attributes;
  const uv = g.accessors[attr.TEXCOORD_1];
  if (!uv) return () => 0;
  const view = g.bufferViews[uv.bufferView];
  const pos = end + 8 + (view.byteOffset ?? 0) + (uv.byteOffset ?? 0);
  if (uv.componentType !== 5126) throw Error(id + ': expected float joint pair');
  return i => Math.round(glb.readFloatLE(pos + i * (view.byteStride ?? 8))) & 15;
}

async function extract(id, joint) {
  const folder = join(source, 'vat', id);
  const meta = JSON.parse(readFileSync(join(folder, 'vat.json')));
  const { vertices, frames, clips, bounds, atlas: { width } } = meta;
  const find = name => clips.find(c => c.name === name);
  const attack = find('attack'), riding = !!find('charge');
  if (!attack && !riding) return [[], []];
  const tex = await sharp(join(folder, 'positions.png')).toColourspace('rgb16').raw({depth:'ushort'}).toBuffer();
  const raw = new Uint16Array(tex.buffer, tex.byteOffset, tex.length / 2);
  const delta = bounds.min.map((v,i) => (bounds.max[i] - v) / 65535);
  const at = (v,f,k) => bounds.min[k] + delta[k] * raw[3 * ((Math.floor(v / width)*frames + f)*width + v%width) + k];
  const patch = [[],[],[],[]];
  const idle = find('idle').firstFrame;
  const forward = attack && attack.firstFrame + Math.round(.56*(attack.frameCount-1));
  let tip = -1, reach = -Infinity;
  for(let v=0; v<vertices; v++) {
    const link = joint(v);
    // Never measure the muzzle or an outstretched shield as the sword.
    if (attack && (!link || link === 15 || link === 14)) {
      const z = at(v,forward,2);
      if (z > reach) { tip = v; reach = z; }
    }
    if (riding && link === 1 && at(v,idle,1) < .028) {
      const x = at(v,idle,0), z = at(v,idle,2);
      if (Math.abs(z) > .14 && Math.abs(z) < .52)
        patch[Number(x < 0) + 2*Number(z < 0)].push(v);
    }
  }
  const keys = (c, f) => Array.from({length:c.frameCount}, (_,i) => f(c.firstFrame+i));
  const point = tip >= 0 ? keys(attack, f => [0,1,2].map(k => Math.round(at(tip,f,k)*1000))) : [];
  if (!riding) return [point, []];
  if (patch.some(v=>v.length < 3)) throw Error(id + ': unbound hoof');
  const gait = clips.map(c => {
    if (!['idle','walk','run','attack','charge'].includes(c.name)) return [];
    return keys(c, f => patch.flatMap(set => [0,1,2].map(k =>
      Math.round(1000*set.reduce((sum,v) => sum+at(v,f,k),0)/set.length))));
  });
  return [point, gait];
}

const lines = [];
let mounts = 0;
for (const id of readdirSync(join(source, 'vat')).filter(x => x.startsWith('v2_')).sort()) {
  const joint = mesh(id);
  if (!joint) continue;
  const track = await extract(id, joint);
  if (track[1].length) mounts++;
  lines.push(JSON.stringify(id) + ':' + JSON.stringify(track));
}
const text = '{\n' + lines.join(',\n') + '\n}\n';
if (!mounts || !lines.length || text.includes('null')) throw Error('Incomplete contact tracks');
if (process.argv.includes('--check')) {
  if (readFileSync(output, 'utf8').replaceAll('\r\n','\n') !== text) throw Error('Stale combat tracks');
} else writeFileSync(output, text);
console.log(`${lines.length} profiles; ${mounts} four-hoof tracks`);

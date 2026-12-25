// From repository root: node crates/empire-render/src/vat/live/drape/contacts.mjs [--check]
// Track actual issued cloth vertices through the strike, not the lance tip.
import {readFileSync, writeFileSync} from 'node:fs';
import {mesh, atlas, smooth} from './atlas.mjs';
const path = new URL('./contacts.json', import.meta.url);
const scores = JSON.parse(readFileSync(new URL('../../score/trajectories.json', import.meta.url)));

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
  const {xyz,link,count}=mesh(id);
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
  const {point,attack,idle}=await atlas(id,count);
  const keys = [idle.firstFrame,...Array.from({length:attack.frameCount},(_,k)=>attack.firstFrame+k)];
  const sample = ({i,w}) => [w,keys.map(f=>point(i,f))];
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

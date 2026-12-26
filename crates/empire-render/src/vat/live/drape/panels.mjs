// node crates/empire-render/src/vat/live/drape/panels.mjs [--check]
// Generate the collision cage, not another copy of the cape mesh.
// Bind coordinates choose the strips; VAT coordinates move their samples.
import {readFileSync, writeFileSync} from 'node:fs';
import {mesh, atlas, smooth} from './atlas.mjs';

const path = new URL('./panels.json',import.meta.url);
const cloth = JSON.parse(readFileSync(new URL('./contacts.json',import.meta.url)));

async function extract(id,linked) {
  const {xyz,link,count} = mesh(id);
  const {frames,point,clips} = await atlas(id,count);
  const vertices = [], tack = [], chest = [];
  for (let i=0; i<count; ++i) {
    const [x,y,z] = [xyz(i,0),xyz(i,1),xyz(i,2)];
    const code=Math.round(link(i,0));
    if ([4,5,6,10,11,12,14].includes(code&15) || [4,5,6,10,11,12,14].includes(code>>4))
      throw Error(id+': mounted cloth rows in use');
    if (code===17 && y>.6 && z<-.1) tack.push({x,y,z,i});
    if (code===34 && y>.9 && z>-.15) chest.push({x,y,z,i});
    if (!(linked ? code===18 : code===34 && y>.70 && z<-.15)) continue;
    // The lining exits under the clasp. Feather out the shoulder
    // clearance towards both the free hem and the outer piping.
    const lift=linked ? smooth(.018,.078,-z)*(1-smooth(.12,.235,-z))*(1-smooth(.083,.166,x)) : 0;
    vertices.push({x,y,z,i,lift:Math.round(lift*255)});
  }
  const start = linked ? .069 : .15;
  const end = linked ? .45 : Math.max(...vertices.map(p=>-p.z));
  const split = vertices.every(p=>Math.abs(p.x)>.024) &&
    vertices.some(p=>p.x>0) && vertices.some(p=>p.x<0);
  const width = split ? 3 : 6;
  for (const p of vertices) {
    const t = Math.min(1,Math.max(0,(-p.z-start)/(end-start)));
    p.chain = split && p.x>0 ? 1 : 0;
    p.u = t*width;
  }
  // Keep the exact walk/run/attack/charge/recoil clock. The death
  // clip bypasses skinning and needs no samples.
  const death=clips.find(c=>c.name==='death');
  const keep = Array.from({length:frames},(_,f)=>f)
    .filter(f=>f<death.firstFrame || f>=death.firstFrame+death.frameCount);
  const track = p=>keep.map(f=>point(p.i,f));
  const nearest = (group,cost)=>group.reduce((a,b)=>cost(a)<cost(b)?a:b);
  const anchor = (group,y,z)=>track(nearest(group,p=>p.x**2+(p.y-y)**2+(p.z-z)**2));
  const body = [anchor(chest,.985,-.10),anchor(tack,.80,-.17),
    anchor(tack,.786,-.313),anchor(tack,.78,-.45)];
  // Seat-mounted wing: sample the inner edge of the wooden upright.
  const rail = linked ? [[-.085,.927,-.173],[-.113,1.173,-.248]].map(([x,y,z])=>
    track(nearest(tack,p=>(p.x-x)**2+(p.y-y)**2+(p.z-z)**2))) : [];
  const bands=[];
  for(let k=0;k<6;++k) {
    const j=k%width+1;
    const panel=vertices.filter(p=>p.chain===Math.floor(k/width));
    const low=Math.min(...panel.map(p=>p.x)), high=Math.max(...panel.map(p=>p.x));
    const band=[];
    for(const u of [0,.27,.50,.73,1]) {
      const x=low+(high-low)*u;
      // Include the low-facing lining as well as the two lateral corners.
      const p=nearest(panel,p=>(p.x-x)**2 + ((p.u-j)*(end-start)/width*1.6)**2 + p.y*.006);
      band.push([Math.round(p.u*255),p.lift,Math.round(254*(p.x-low)/(high-low))-127,track(p)]);
    }
    bands.push(band);
  }
  console.log(id,split?'paired':'single',Math.round(end*1000),body.map(a=>a[0]));
  return [linked,split,death.firstFrame,death.frameCount,body,bands,rail];
}

const lines=[];
for (const [id,[linked,,cape]] of Object.entries(cloth))
  if(cape.length) lines.push(JSON.stringify(id)+':'+JSON.stringify(await extract(id,linked)));
const text='{\n'+lines.join(',\n')+'\n}\n';
if (!lines.length || text.includes('null')) throw Error('Incomplete panel tracks');
if (process.argv.includes('--check')) {
  if (readFileSync(path,'utf8').replaceAll('\r\n','\n')!==text) throw Error('Stale panel tracks');
} else writeFileSync(path,text);

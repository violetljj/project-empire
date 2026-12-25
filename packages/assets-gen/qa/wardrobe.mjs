// Orthogonal clay studies from the actual desktop meshes + VAT. No camera
// tilt, colour grade, live skin or attached props. Not a client screenshot.
import { readFile, readdir, mkdir, open, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const sharp = createRequire(new URL('../../../tools/desktop-assets/package.json', import.meta.url))('sharp');
const assets = fileURLToPath(new URL('../../../crates/empire-client/assets/', import.meta.url));
const [dest, ...ids] = process.argv.slice(2);
const compare = ids[0] === '--ranks';
if (compare) ids.shift();
if (!dest || !ids.length) throw new Error('wardrobe.mjs OUTPUT v2_id ...');
await mkdir(dest, {recursive:true});
sharp.concurrency(2);

// Inventory what is actually installed. A file named v2_* can still be a
// first-generation character: never use the filename or an art grade as
// evidence of a remake. Do not decode hundreds of atlases for --list.
async function inventory() {
  const rows = [];
  for (const id of (await readdir(join(assets, 'vat'))).sort()) {
    if (!/^v2_[a-z0-9_]+$/.test(id)) continue;
    const file = await open(join(assets, 'models/v2', id+'.glb'));
    try {
      const header = Buffer.alloc(20);
      await file.read(header);
      const bytes = Buffer.alloc(header.readUInt32LE(12));
      const {bytesRead} = await file.read(bytes);
      if (bytesRead !== bytes.length) throw new Error('Truncated mesh header: ' + id);
      const {nodes, meshes} = JSON.parse(bytes.toString('utf8'));
      const actor = name => nodes.some(node => node.name === name);
      const ranks = ['GuardLOD1','GuardLOD2','GuardLOD3'].every(name => meshes.some(m => m.name === name));
      const rig = ranks ? 'guard' : actor('FieldWorker') ? 'worker' : actor('Hand.L') ? 'legacy' : null;
      if (rig) rows.push({id, rig, tiers: ranks ? 4 : 1});
    } finally {
      await file.close();
    }
  }
  return rows;
}
// Keep the migration queue stable when inventory changes. A source receipt
// is not a deployment, and a deployment is not an in-game acceptance.
async function production(rows) {
  const plan = JSON.parse(await readFile(new URL('./remake-plan.json',import.meta.url),'utf8'));
  const pending = new Map(rows.map(row => [row.id,row]));
  const ledger = [];
  for (const {batch,title,design,ids} of plan) {
    for (const id of ids) {
      const row = pending.get(id);
      if (!row) throw new Error('Missing or duplicate planned character: ' + id);
      pending.delete(id);
      const src = new URL('../blender/v2/authoring/',import.meta.url);
      const receipt = await readFile(new URL('sources/form-guard/reference/'+id+'.json',src),'utf8')
        .then(JSON.parse, e => { if(e.code !== 'ENOENT') throw e; });
      const vat = JSON.parse(await readFile(join(assets,'vat',id,'vat.json'),'utf8'));
      const current = row.rig !== 'legacy' && (!receipt || receipt.source === vat.sourceSha256);
      const stage = current ? 'deployed' : receipt ? 'authored' : 'planned';
      ledger.push({batch,title,design,id,stage,rig:row.rig});
    }
  }
  const missing = [...pending.values()].filter(row => row.rig === 'legacy');
  if (missing.length) throw new Error('Unscheduled: ' + missing.map(x=>x.id).join(', '));
  await writeFile(join(dest,'queue.json'),JSON.stringify(ledger,null,2)+'\n');
  console.log('Migration',ledger.length,'of which deployed',ledger.filter(x=>x.stage==='deployed').length);
}

if (ids[0] === '--list' || ids[0] === '--all') {
  const rows = await inventory();
  await writeFile(join(dest, 'inventory.json'), JSON.stringify(rows, null, 2)+'\n');
  await production(rows);
  console.log('Characters', rows.length, 'legacy', rows.filter(x => x.rig === 'legacy').length);
  ids.splice(0, ids.length, ...(ids[0] === '--all' ? rows.map(x => x.id) : []));
}

async function load(id) {
  if (!/^v2_[a-z0-9_]+$/.test(id)) throw new Error(id);
  const folder = join(assets, 'vat', id);
  const meta = JSON.parse(await readFile(join(folder, 'vat.json'), 'utf8'));
  const bytes = await readFile(join(assets, 'models/v2', id + '.glb'));
  const end = 20 + bytes.readUInt32LE(12);
  const gltf = JSON.parse(bytes.toString('utf8', 20, end));
  const read = (key, count) => {
    const a = gltf.accessors[key], view = gltf.bufferViews[a.bufferView];
    const Type = {5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array}[a.componentType];
    if (!Type || a.sparse) throw new Error('Unsupported stream');
    const stride = view.byteStride ? view.byteStride / Type.BYTES_PER_ELEMENT : count;
    const data = new Type(bytes.buffer, bytes.byteOffset + end + 8 + (view.byteOffset ?? 0) + (a.byteOffset ?? 0),
      (a.count-1)*stride + count);
    if (stride === count) return data;
    const packed = new Type(count * a.count);
    for (let j=0; j<a.count; j++) packed.set(data.subarray(j*stride, j*stride+count), j*count);
    return packed;
  };
  const bind = meta.primitives[0], prim = gltf.meshes[bind.mesh].primitives[bind.primitive];
  if (meta.primitives.length !== 1 || bind.vertexOffset !== 0 || bind.vertexCount !== meta.vertices) {
    throw new Error('Expected single atlas mesh for ' + id);
  }
  const index = read(prim.indices, 1);
  const tiers = compare ? gltf.meshes.slice(0,4).map(m => read(m.primitives[0].indices,1)) : [];
  const team = prim.attributes.COLOR_0 == null ? null : read(prim.attributes.COLOR_0, 4);
  const {data,info} = await sharp(join(folder, 'positions.png')).toColourspace('rgb16')
    .raw({depth:'ushort'}).toBuffer({resolveWithObject:true});
  const table = new Uint16Array(data.buffer, data.byteOffset, data.byteLength/2);
  const {bounds,atlas,frames,vertices} = meta;
  if (info.channels !== 3 || info.width !== atlas.width || info.height !== atlas.height) throw new Error('Invalid VAT');
  const scale = bounds.max.map((x,i) => (x - bounds.min[i])/65535);
  function sample(name, phase) {
    const clip = meta.clips.find(c => c.name === name);
    const t = clip.firstFrame + Math.round((clip.frameCount-1)*phase);
    const p = new Float32Array(vertices*3);
    for (let i=0; i<vertices; i++) {
      const offset = 3*((Math.floor(i/atlas.width)*frames+t)*atlas.width + i%atlas.width);
      for (let k=0; k<3; k++) p[3*i+k] = bounds.min[k] + table[offset+k]*scale[k];
    }
    return p;
  }
  const action = ['gather','attack','walk','idle'].find(name => meta.clips.some(c => c.name === name));
  const doubleSided = gltf.materials?.[prim.material]?.doubleSided === true;
  return {index,tiers,team,action,doubleSided, idle:sample('idle',0), active:sample(action,.55)};
}

// Depth-test triangles rather than projecting a point cloud: a gap at the
// jaw must remain an actual gap. Use one scale for all three views.
function project(model, p, angle, scale, w, h, mask) {
  const rgb = Buffer.alloc(w*h*3, Buffer.from([245,242,235]));
  const depth = new Float32Array(w*h).fill(-Infinity);
  const view = new Float32Array(p.length);
  const s = Math.sin(angle), c = Math.cos(angle);
  for (let i=0; i<p.length; i+=3) {
    view[i] = w/2 + scale*(c*p[i]-s*p[i+2]);
    view[i+1] = h-24 - scale*p[i+1];
    view[i+2] = scale*(s*p[i]+c*p[i+2]);
  }
  const {index,team} = model;
  for (let i=0; i<index.length; i+=3) {
    const a=3*index[i], b=3*index[i+1], d=3*index[i+2];
    const ax=view[a], ay=view[a+1], az=view[a+2];
    const bx=view[b]-ax, by=view[b+1]-ay, bz=view[b+2]-az;
    const cx=view[d]-ax, cy=view[d+1]-ay, cz=view[d+2]-az;
    const cross=bx*cy-by*cx;
    // View Y is down. A positive signed area is a back face, culled
    // in the desktop pass. Drawing it hid entire missing shield backs.
    if (Math.abs(cross)<1e-6 || (!model.doubleSided && cross>0)) continue;
    const nx=by*cz-bz*cy, ny=bz*cx-bx*cz;
    const shade=.55+.53*(.43*nx+.72*ny+.54*cross)*Math.sign(cross)/Math.hypot(nx,ny,cross);
    const cloth=team?.[4*index[i]]>0;
    const x0=Math.max(0, Math.ceil(ax+Math.min(0,bx,cx))), x1=Math.min(w-1,ax+Math.max(0,bx,cx));
    const y0=Math.max(0, Math.ceil(ay+Math.min(0,by,cy))), y1=Math.min(h-1,ay+Math.max(0,by,cy));
    for(let y=y0;y<=y1;y++) for(let x=x0;x<=x1;x++) {
      const u=((x-ax)*cy-(y-ay)*cx)/cross, v=((y-ay)*bx-(x-ax)*by)/cross;
      if (u<0 || v<0 || u+v>1) continue;
      const z=az+u*bz+v*cz, at=y*w+x;
      if(z<=depth[at]) continue;
      depth[at]=z;
      rgb[at*3]=15+shade*(cloth?60:191);
      rgb[at*3+1]=23+shade*(cloth?100:169);
      rgb[at*3+2]=36+shade*(cloth?163:136);
    }
  }
  if (mask) for(let i=0;i<depth.length;i++) mask[i]=Number.isFinite(depth[i])?1:0;
  return sharp(rgb,{raw:{width:w,height:h,channels:3}}).resize(w/2,h/2).png().toBuffer();
}

for (const id of ids) {
  const model=await load(id);
  const views=[[model.idle,0],[model.idle,Math.PI/2],[model.active,-Math.PI/2]];
  if (compare) views.push([model.idle,Math.PI]);
  const w=840,h=1080;
  let scale=Infinity;
  for(const [p,angle] of views) {
    for(let i=0;i<p.length;i+=3) {
      const x=Math.abs(Math.cos(angle)*p[i]-Math.sin(angle)*p[i+2]);
      scale=Math.min(scale,(w/2-10)/x,(h-40)/Math.max(0,p[i+1]));
    }
  }
  const tiles=[];
  if (compare) {
    if (model.tiers.length !== 4) throw new Error(id + ' has no four-tier fitting');
    const coverage = [];
    for (const [p,angle] of views) {
      const ref = new Uint8Array(w*h);
      const ratios = [];
      for (const [level,index] of model.tiers.entries()) {
        const mask = level === 0 ? ref : new Uint8Array(w*h);
        const input = await project({...model,index},p,angle,scale,w,h,mask);
        tiles.push({input,left:level*w/2,top:coverage.length*h/2});
        if (!level) continue;
        let union=0, both=0;
        for (let i=0;i<mask.length;i++) {
          union += mask[i] | ref[i];
          both += mask[i] & ref[i];
        }
        ratios.push(Number((both/union).toFixed(3)));
      }
      coverage.push(ratios);
    }
    await sharp({create:{width:w*2,height:h*views.length/2,channels:3,background:'#172b45'}})
      .composite(tiles).png().toFile(resolve(dest,id+'.png'));
    const worst = Math.min(...coverage.flat());
    console.log(id,worst,JSON.stringify(coverage));
    // This is a loss alarm, not art approval. A narrow missing weapon
    // may have little effect on the ratio; inspect the actual contact sheet.
    if (!Number.isFinite(worst) || worst < 0.8) process.exitCode = 1;
    continue;
  }
  for (const [p,angle] of views) {
    tiles.push({input:await project(model,p,angle,scale,w,h),left:tiles.length*w/2,top:54});
  }
  const label='<svg width="1260" height="54"><text x="28" y="36" font-family="Georgia" font-size="22" fill="#fbf6e7">'+id+'     /     FRONT            PROFILE            '+model.action.toUpperCase()+' 55%     /     '+Math.round(scale/2)+' px per tile</text></svg>';
  tiles.push({input:Buffer.from(label),left:0,top:0});
  await sharp({create:{width:1260,height:h/2+54,channels:3,background:'#172b45'}})
    .composite(tiles).png().toFile(resolve(dest,id+'.png'));
  console.log(id,model.index.length/3,model.action);
}

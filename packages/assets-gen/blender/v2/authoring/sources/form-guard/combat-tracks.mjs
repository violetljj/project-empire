// Compile the original 30 Hz V2 takes to sparse contact tracks. Keep one
// blade vertex through the entire cut and the same four sole patches
// through each gait. Coordinates are signed millitiles in GLB (+Z ahead).
// From the repo root: node <this file> [--check] [--arms | --edges]
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const source = resolve('packages/assets-gen/blender/v2/authoring/desktop');
const sharp = createRequire(resolve('tools/desktop-assets/package.json'))('sharp');
const arms = process.argv.includes('--arms');
const edges = process.argv.includes('--edges');
const dir = 'crates/empire-render/src/vat/score/';
const output = dir + (edges ? 'edges.json' : arms ? 'mounted-arms.json' : 'trajectories.json');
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

// Track the *same* little patches of the rigid right-hand island throughout
// the take. Never refind the lowest point after the lance pitches down.
function armTrack(id, vertices, joint, at, attack, keys) {
  const island = [];
  for (let i = 0; i < vertices; i++) {
    if (joint(i) === 15) island.push(i);
  }
  if (!island.length) return;
  const start = attack.firstFrame;
  const patch = (score, n) => island.map(i => [i, score(at(i,start,0), at(i,start,1), at(i,start,2))])
    .sort((a,b) => a[1] - b[1]).slice(0,n).map(item => item[0]);
  // Mounted V2 canter_rider elbow and glove in +Z forward GLB axes.
  const near = (x,y,z) => patch((a,b,c) => (x-a)**2 + (y-b)**2 + (z-c)**2, 64);
  const elbow = near(-.164,.974,.021), fist = near(-.269,1.019,.146);
  const low = patch((_,y) => y, 12);
  // Blades have no long ferrule below the stirrup. Start at the grip.
  const tail = at(low[0],start,1) < .68 ? low : fist;
  if (elbow.length < 64) throw Error(id + ': incomplete mounted bind');
  return keys(attack, f => [elbow,fist,tail].flatMap(group => [0,1,2].map(k =>
    Math.round(1000*group.reduce((s,i) => s+at(i,f,k),0)/group.length))));
}

// Track a patch on the exposed blade or haft, just past the hand.
// At full extension the first hand is near z=.4. Select only vertices
// rigid w.r.t. the actual point, never a second arm or a passing shield.
function forte(id, vertices, joint, at, attack, keys, tip, frame) {
  const dist = (v,f) => Math.hypot(...[0,1,2].map(k => at(tip,f,k)-at(v,f,k)));
  const end = attack.firstFrame + attack.frameCount-1;
  const span = Math.max(.18, at(tip,frame,2)-.413);
  const found = [];
  for (let i=0; i<vertices; i++) {
    const j = joint(i);
    if (j && j !== 15 && j !== 14) continue;
    const length = dist(i,frame);
    const error = Math.abs(length-span);
    if (length < span*.55 || at(i,frame,2) > .55) continue;
    if ([attack.firstFrame, end].some(f=>Math.abs(dist(i,f)-length) > .011)) continue;
    found.push([i,error+.5*Math.abs(at(i,frame,2)-.413),Math.min(1,span/length)]);
  }
  const patch = found.sort((a,b)=>a[1]-b[1]).slice(0,12);
  if (!patch.length) throw Error(id+': missing blade patch');
  return keys(attack, f => [0,1,2].map(k =>
    Math.round(1000*patch.reduce((s,[i,,t])=>s+t*at(i,f,k)+(1-t)*at(tip,f,k),0)/patch.length)));
}

async function extract(id, joint) {
  const folder = join(source, 'vat', id);
  const meta = JSON.parse(readFileSync(join(folder, 'vat.json')));
  const { vertices, frames, clips, bounds, atlas: { width } } = meta;
  const find = name => clips.find(c => c.name === name);
  const attack = find('attack'), riding = !!find('charge');
  if (edges && (riding || !attack || !/_(spearman|halberdier|militia|shield_swordsman|pavise_warden|eagle_scout|jaguar_warrior|frost_berserker|saga_champion|manor_bill|caravan_warden|cistern_guard|sun_snare|rail_maul)_/.test(id))) return;
  const thrown = id.startsWith('v2_herd_outrider_');
  if (arms && (!riding || !attack || thrown || /archer|carbine|mangudai/.test(id))) return;
  if (!attack && !riding) return [[], []];
  const tex = await sharp(join(folder, 'positions.png')).toColourspace('rgb16').raw({depth:'ushort'}).toBuffer();
  const raw = new Uint16Array(tex.buffer, tex.byteOffset, tex.length / 2);
  const delta = bounds.min.map((v,i) => (bounds.max[i] - v) / 65535);
  const at = (v,f,k) => bounds.min[k] + delta[k] * raw[3 * ((Math.floor(v / width)*frames + f)*width + v%width) + k];
  const keys = (c, f) => Array.from({length:c.frameCount}, (_,i) => f(c.firstFrame+i));
  if (arms) return armTrack(id, vertices, joint, at, attack, keys);
  const patch = [[],[],[],[]];
  const idle = find('idle').firstFrame;
  // This rider hands the dart to the projectile at contact. Identify its
  // point on the last held frame, not the empty glove on the release key.
  const forward = attack && attack.firstFrame + Math.round(.56*(attack.frameCount-1)) - Number(thrown);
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
  if (edges) return forte(id, vertices, joint, at, attack, keys, tip, forward);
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
  if (!track) continue;
  if (track[1].length) mounts++;
  lines.push(JSON.stringify(id) + ':' + JSON.stringify(track));
}
const text = '{\n' + lines.join(',\n') + '\n}\n';
if (!mounts || !lines.length || text.includes('null')) throw Error('Incomplete contact tracks');
if (process.argv.includes('--check')) {
  if (readFileSync(output, 'utf8').replaceAll('\r\n','\n') !== text) throw Error('Stale combat tracks');
} else writeFileSync(output, text);
console.log(edges ? `${lines.length} foot weapons` : arms ? `${lines.length} mounted weapon tracks` : `${lines.length} profiles; ${mounts} four-hoof tracks`);

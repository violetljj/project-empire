/**
 * node packages/assets-gen/check-playback.mjs [manifest model id ...]
 * The original Node-only path remains sufficient for untextured models. Chrome
 * supplies native image decoding and a real WebGL context for textured packs.
 */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {GLTFLoader} from '../client/node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {checkPlayback} from './qa/playback.mjs';

const publicDir=new URL('../client/public/',import.meta.url);
const manifest=JSON.parse(await readFile(new URL('assets/manifest.json',publicDir),'utf8'));
const wanted=new Set(process.argv.slice(2));
const entries=manifest.models.filter(m=>!wanted.size || wanted.has(m.id));
for (const id of wanted) assert(entries.some(m=>m.id===id),'unknown manifest id: '+id);
const files=await Promise.all(entries.map(m=>readFile(new URL(m.url.slice(1),publicDir))));
const needsImages=files.some(file=>JSON.parse(file.toString('utf8',20,20+file.readUInt32LE(12))).images?.length);
if (needsImages) {
  await import('./check-browser.mjs');
} else {
  const loader=new GLTFLoader();
  for (const [index,entry] of entries.entries()) {
    const bytes=files[index];
    const {scene,animations}=await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
    if (entry.expectsTeamColor) {
      let team=false;
      scene.traverse(mesh=>{
        if (mesh.isMesh && [mesh.material].flat().some(m=>m.name==='MAT_TEAM_COLOR') && mesh.geometry.attributes.position.count) team=true;
      });
      assert(team,entry.id+' has no team-color geometry');
    }
    const motion=checkPlayback(entry,scene,animations);
    console.log('PASS',entry.id,JSON.stringify(motion));
  }
}

import { readFile, writeFile, copyFile } from 'node:fs/promises';
import { join } from 'node:path';
import { crc32, deflateSync } from 'node:zlib';
import { transformSync } from 'esbuild';
import { T } from './gltf.mjs';
import { blob, digest, revision } from '../bench/blackwood-source.mjs';

// Run the pinned client's CPU roof picker, standard mesh and team cloth material
// factory during import. Their geometry and materials need no Three.js at runtime.
function compile(source, imports) {
  const { code } = transformSync(source, { loader:'ts', format:'cjs', target:'node20' });
  const result = { exports:{} };
  const resolve = id => {
    if (!(id in imports)) throw Error('Unknown historical appearance dependency '+id);
    return imports[id];
  };
  new Function('module','exports','require',code)(result,result.exports,resolve);
  return result.exports;
}

function encodeRepeatedTexture(texture) {
  const {width,height,data} = texture.image;
  const nx=width*texture.repeat.x, ny=height*texture.repeat.y;
  const raw=Buffer.alloc((1+nx*4)*ny);
  for(let y=0;y<ny;y++) for(let x=0;x<nx;x++) {
    const offset=((y%height)*width+(x%width))*4;
    raw.set(data.subarray(offset,offset+4),y*(nx*4+1)+1+x*4);
  }
  function chunk(tag,bytes) {
    const b=Buffer.alloc(bytes.length+12);
    b.writeUInt32BE(bytes.length); b.write(tag,4); bytes.copy(b,8);
    b.writeUInt32BE(crc32(b.subarray(4,-4)),b.length-4);
    return b;
  }
  const header=Buffer.alloc(13);
  header.writeUInt32BE(nx); header.writeUInt32BE(ny,4); header[8]=8; header[9]=6;
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',header),
    chunk('IDAT',deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]);
}

export async function historicalAppearance(site, output, sourceRevision) {
  if(sourceRevision!==revision) throw Error('Authored appearance requires the matching replay source revision');
  const {entities, selectedEntityIds=[]}=JSON.parse(await readFile(join(site,'appearance.json'),'utf8'));
  const primitives=blob('packages/contracts/src/primitives.ts').toString();
  const teamList=primitives.match(/export const TEAM_COLORS[^=]*=\s*(\[[^\]]*\])/)[1];
  const palette=compile('export const colors='+teamList,{}).colors;
  const modules={'three':T,'@empire/contracts':{TEAM_COLORS:palette,FogState:{VISIBLE:2}},
    '../assets/model-nodes.js':{isModelMesh:node=>node.isMesh===true}};
  const pennants=compile(blob('packages/client/src/render/faction-pennants.ts').toString(),modules);
  const source=blob('packages/client/src/assets/asset-manager.ts').toString();
  const methods=source.slice(source.indexOf('  private getTeamClothNormal('),source.indexOf('  private resolveFamily('));
  const {TeamCloth}=compile("import * as THREE from 'three';import {TEAM_COLORS} from '@empire/contracts';"+
    "const TEAM_COLOR_MATERIAL_NAME='MAT_TEAM_COLOR';export class TeamCloth { teamMaterials=new Map();"+methods+"}",modules);
  const factory=new TeamCloth(), cloth=factory.getTeamMaterial(0,T.FrontSide,true,true);
  const png=encodeRepeatedTexture(cloth.normalMap), normalFile='textures/'+digest(png)+'.png';
  await writeFile(join(output,normalFile),png);
  const materialFor=index=>factory.getTeamMaterial(index>=0?index:undefined).color.toArray();

  function heading(actor) {
    const e=entities[actor.id]?.entity;
    if (!e) return actor.yaw;
    if(e.kind==='unit') return Math.PI/2-actor.yaw;
    if(e.kind!=='building'||e.defId.endsWith('_wall')||e.defId.endsWith('_gate')) return actor.yaw;
    if((e.defId==='farm'||e.defId==='house')&&e.footprintTilesX===e.footprintTilesY) {
      // Same deterministic quarter-turn as EntityVariety.apply at this revision.
      let bits=e.id^Math.imul(3,0x9e3779b9);
      bits=Math.imul(bits^(bits>>>16),0x21f0aaad);
      bits=Math.imul(bits^(bits>>>15),0x735a2d97);
      return ((bits^(bits>>>15))>>>30)*Math.PI/2;
    }
    return 0;
  }
  function standard(entry, actor, sourceModel, ground) {
    const info=entities[actor.id];
    if(!info||info.entity.kind==='unit')return;
    const scene=new T.Scene(), manager=new pennants.FactionPennants(scene);
    try {
      const model=sourceModel.clone(true), root=new T.Group();
      model.scale.setScalar(entry.scale); model.rotation.y=heading(actor);
      model.userData.assetModelId=entry.id;
      root.position.set(actor.x,ground,actor.z); root.add(model); root.updateMatrixWorld(true);
      const height=new T.Box3().setFromObject(model,true).getSize(new T.Vector3()).y;
      manager.track({root,model,entity:info.entity,modelHeight:Math.max(.6,height),
        inView:true,fog:{state:2},factionColorIndex:info.factionColorIndex>=0?info.factionColorIndex:undefined},info.def);
      manager.frame(0);
      const mesh=scene.children[0]; if(!mesh.count)return;
      const pose=new T.Matrix4(), anchor=new T.Vector3(), rotation=new T.Quaternion(), scale=new T.Vector3(), dye=new T.Color();
      mesh.getMatrixAt(0,pose); mesh.getColorAt(0,dye); pose.decompose(anchor,rotation,scale);
      const geometry=mesh.geometry.clone(), fabric=geometry.attributes.fabric;
      const uv1=[],working=Number(scale.x>scale.y*1.08);
      for(let i=0;i<fabric.count;i++)uv1.push(fabric.getX(i),working);
      geometry.setAttribute('uv1',new T.Float32BufferAttribute(uv1,2));
      return {id:actor.id,geometry,x:anchor.x,z:anchor.z,y:anchor.y,scale:scale.y,
        yaw:new T.Euler().setFromQuaternion(rotation,'YXZ').y,team:dye.toArray()};
    } finally { manager.dispose(); }
  }
  function selectedGroundRing(elevationAt) {
    // SelectionRings and WorldRenderer.createNode use an axis-aligned local mark
    // on a fitted building. The projection follows the terrain in the fragment pass.
    const record=entities[selectedEntityIds[0]], e=record?.entity;
    if(e?.kind!=='building' || record.factionColorIndex<0) return;
    const x=e.x/1000,z=e.y/1000, w=e.footprintTilesX??2, h=e.footprintTilesY??2;
    const radius=Math.hypot(w+.10,h+.10)*.55*1.15;
    const color=new T.Color(palette[record.factionColorIndex]).lerp(new T.Color('#f9edc8'),.55);
    const atmospheric=blob('packages/client/src/render/atmosphere-fx.ts').toString();
    const fieldSrc=atmospheric.slice(atmospheric.indexOf('const defense ='),atmospheric.indexOf('type FieldKey'));
    const fields=compile(fieldSrc+';export {auraInk,influenceFields};',{});
    const aura=record.def.buildingAura, field=aura?{radius:aura.radiusTiles,ink:fields.auraInk(aura)}:fields.influenceFields[e.defId];
    return {entityId:e.id,footprint:[w,h],center:[x,elevationAt(x,z)+.034,z,radius],right:[radius,0,0,1/(radius*radius)],
      forward:[0,0,radius,1/(radius*radius)],ink:[...color.toArray(),1],influence:field?[...new T.Color(field.ink).toArray(),field.radius]:[0,0,0,0]};
  }
  return {normalFile,materialFor,roughness:cloth.roughness,metalness:cloth.metalness,normalScale:cloth.normalScale.x,
    teamIndex:actor=>entities[actor.id]?.factionColorIndex??actor.color,heading,standard,selectedGroundRing};
}

export async function copyFog(groundDir, output, fixture) {
  let bytes;
  try { bytes=await readFile(join(groundDir,'fog.json')); }
  catch(e) { if(e.code==='ENOENT')return; throw e; }
  const fog=JSON.parse(bytes), pixels=await readFile(join(groundDir,'fog.rgba'));
  if(fog.width!==fixture.width || fog.height!==fixture.height || fog.revision!==revision ||
    fog.interval!==fixture.poseInterval || fog.frames!==Math.round(fixture.path.seconds/fog.interval)+1 ||
    pixels.length!==fog.width*fog.height*fog.frames*4 || digest(pixels)!==fog.sha256) throw Error('Historical fog layout or hash mismatch');
  await copyFile(join(groundDir,'fog.json'),join(output,'fog.json'));
  await writeFile(join(output,'fog.rgba'),pixels);
}

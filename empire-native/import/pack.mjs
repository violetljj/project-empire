// node empire-native/import/pack.mjs <frozen-site-dir> <output-dir>
import { readFile, writeFile, mkdir, open, access, copyFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { T, loadModel, createDecoder } from './gltf.mjs';
import { rigFor, chooseClip, appendGeometry, sampleClip } from './geometry.mjs';
import { historicalAppearance, copyFog } from './appearance.mjs';
import { liveCatalog } from './live-catalog.mjs';

const args = process.argv.slice(2);
const live = args.at(-1) === '--live';
if (live) args.pop();
const [inputArg, outputArg, terrainFlag, terrainArg] = args;
if (live && terrainFlag !== '--terrain-dir') throw Error('Live scenes require authored terrain');
if (!inputArg || !outputArg || ((terrainFlag || terrainArg) && (terrainFlag !== '--terrain-dir' || !terrainArg))) {
  throw Error('Usage: node pack.mjs <frozen-site> <output-directory> [--terrain-dir <baked-terrain>]');
}
const site = resolve(inputArg), output = resolve(outputArg);
const groundDir = terrainArg && resolve(terrainArg);
const groundOverride = groundDir && JSON.parse(await readFile(join(groundDir,'terrain.json'),'utf8'));
const fixtureBytes = await readFile(join(site, 'fixture.json'));
const f = JSON.parse(fixtureBytes), sha = buffer => createHash('sha256').update(buffer).digest('hex');
// Historical exports keep provenance alongside the fixture. Browser captures keep
// it one level above their staged site. Validate the actual inputs against that run.
let reference;
for(const candidate of [join(site,'protocol.json'),join(site,'..','protocol.json')]) {
  try { reference=JSON.parse(await readFile(candidate,'utf8')); break; }
  catch(error) { if(error.code!=='ENOENT') throw error; }
}
const expectedFixtureHash=reference?.fixtureSha256 ?? reference?.fixture?.sha256;
if(expectedFixtureHash && sha(fixtureBytes)!==expectedFixtureHash) throw Error('Frozen fixture SHA-256 mismatch');
await mkdir(join(output,'textures'),{recursive:true});
const appearance=groundOverride && await historicalAppearance(site,output,reference?.revision??reference?.head);
const standards=[];
const templates = [];
const models = live ? await liveCatalog(site, f, output) : f.models;
const modelHashes={};
const decoder = await createDecoder(join(site, 'assets/draco'));
const mats = [], textures = [], texturesClamp = [], textureKeys = new Map();
const vertexBlocks = [], indexBlocks = [], animationBlocks = [], actors = [], clips = [], draws = [];
let vertexCount = 0, indexCount = 0, animatedMatrices = 0;
const teams = [0x4d87c4,0xbf534c,0x77944a,0xc09b38,0x915f9c,0x519c9d].map(hex => new T.Color(hex).toArray());
const groundColors = { grass:0x87964d, meadow:0xa2a063, forest:0x626e43, dirt:0xa08763, sand:0xb4a176,
  rock:0x858372, shallow_water:0x578788, deep_water:0x335f70, snow:0xc6d1cc };

function textureIndex(json, bin, ref) {
  if (ref == null) return null;
  const texture = json.textures[ref.index];
  const image = json.images[texture.extensions?.EXT_texture_webp?.source ?? texture.source];
  const view = json.bufferViews[image.bufferView], start = view.byteOffset ?? 0;
  const hash = sha(bin.subarray(start, start + view.byteLength));
  const sampler = json.samplers?.[texture.sampler];
  const clamp = sampler?.wrapS === 33071 && sampler?.wrapT === 33071;
  if ((sampler?.wrapS ?? 10497) !== (sampler?.wrapT ?? 10497) ||
    ![33071,10497].includes(sampler?.wrapS ?? 10497)) throw Error('Unsupported GLTF sampler wrap');
  const key = hash + ':' + clamp;
  if (!textureKeys.has(key)) {
    textureKeys.set(key, textures.length);
    textures.push('textures/' + hash + '.png');
    texturesClamp.push(clamp);
  }
  return textureKeys.get(key);
}

function material(json, bin, m) {
  if (m.alphaMode === 'BLEND') throw Error('Alpha-blended materials require a sorted pass: ' + m.name);
  const p = m.pbrMetallicRoughness ?? {};
  if (appearance && m.name==='MAT_TEAM_COLOR') {
    return {color:[1,1,1,1],roughness:appearance.roughness,metalness:appearance.metalness,emissive:[0,0,0],
      alpha_cutoff:0,team:true,double_sided:!!m.doubleSided,normal_scale:appearance.normalScale,ao_strength:0,
      uv_sets:[0,0,0,0],base_texture:null,normal_texture:textures.indexOf(appearance.normalFile),orm_texture:null,emissive_texture:null};
  }
  if (m.occlusionTexture && m.occlusionTexture.index !== p.metallicRoughnessTexture?.index) {
    throw Error('Standalone occlusion texture requires a separate material binding: ' + m.name);
  }
  const maps = [p.baseColorTexture,m.normalTexture,p.metallicRoughnessTexture,m.emissiveTexture];
  for (const map of maps) if (map?.extensions?.KHR_texture_transform) throw Error('Unbaked UV transform');
  const [base_texture,normal_texture,orm_texture,emissive_texture] = maps.map(ref => textureIndex(json,bin,ref));
  const power = m.extensions?.KHR_materials_emissive_strength?.emissiveStrength ?? 1;
  return { color:p.baseColorFactor ?? [1,1,1,1], roughness:p.roughnessFactor ?? 1, metalness:p.metallicFactor ?? 1,
    emissive:(m.emissiveFactor ?? [0,0,0]).map(x => x * power), alpha_cutoff:m.alphaMode === 'MASK' ? m.alphaCutoff ?? 0.5 : 0,
    team:m.name === 'MAT_TEAM_COLOR', double_sided:!!m.doubleSided, normal_scale:m.normalTexture?.scale ?? 1,
    ao_strength:m.occlusionTexture ? m.occlusionTexture.strength ?? 1 : 0,
    uv_sets:maps.map(x => x?.texCoord ?? 0), base_texture,normal_texture,orm_texture,emissive_texture };
}

function elevationAt(x,z) {
  const grid = groundOverride?.height_grid;
  if (grid) {
    const sx=(x-grid.x0)/grid.step, sz=(z-grid.z0)/grid.step;
    const ix=Math.floor(sx), iz=Math.floor(sz), fx=sx-ix, fz=sz-iz;
    const value=(dx,dz)=>grid.values[Math.min(grid.height-1,Math.max(0,iz+dz))*grid.width+
      Math.min(grid.width-1,Math.max(0,ix+dx))];
    const a=value(0,0), b=value(1,0), c=value(0,1), d=value(1,1);
    return fx+fz<=1 ? a+fx*(b-a)+fz*(c-a) : d+(fx-1)*(d-c)+(fz-1)*(d-b);
  }
  const tile = (i,j) => f.elevation[Math.min(f.height-1,Math.max(0,j))*f.width+Math.min(f.width-1,Math.max(0,i))]*0.75;
  const ix=Math.floor(x-0.5), iz=Math.floor(z-0.5), dx=x-0.5-ix, dz=z-0.5-iz;
  return (1-dz)*((1-dx)*tile(ix,iz)+dx*tile(ix+1,iz))+dz*((1-dx)*tile(ix,iz+1)+dx*tile(ix+1,iz+1));
}

function fixtureGroundGeometry() {
  const positions = [], colors = [], idx = [];
  for (let z=0;z<=f.height;z++) for (let x=0;x<=f.width;x++) {
    positions.push(x,elevationAt(x,z),z);
    const terrain=f.terrain[Math.min(z,f.height-1)*f.width+Math.min(x,f.width-1)];
    new T.Color(groundColors[terrain] ?? groundColors.grass).toArray(colors,colors.length);
    if (x===f.width || z===f.height) continue;
    const i=z*(f.width+1)+x;
    idx.push(i,i+f.width+1,i+1,i+1,i+f.width+1,i+f.width+2);
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return geo;
}

async function appendGround() {
  const mat=material({},null,{pbrMetallicRoughness:{roughnessFactor:0.94,metallicFactor:0}});
  let geo;
  if (groundOverride) {
    mat.terrain=true;
    const {positions,indices,uv,normals,colors,base_texture,roughness}=groundOverride;
    geo=new T.BufferGeometry();
    if(positions.length%3 || uv.length!==positions.length/3*2) throw Error('Invalid authored terrain vertex layout');
    geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));
    geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
    geo.setIndex(indices);
    if (normals) geo.setAttribute('normal',new T.Float32BufferAttribute(normals,3));
    else geo.computeVertexNormals();
    if (colors) geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
    if (base_texture) {
      const source=join(groundDir,base_texture), name='textures/'+sha(await readFile(source))+'.png';
      mat.base_texture=textures.length;
      textures.push(name); texturesClamp.push(true);
      await mkdir(join(output,'textures'),{recursive:true});
      await copyFile(source,join(output,name));
    }
    mat.roughness=roughness??mat.roughness;
  } else geo=fixtureGroundGeometry();
  geo.computeBoundingBox();
  const ground=appendGeometry(new T.Mesh(geo),false,0,0);
  vertexBlocks.push(ground.bytes); indexBlocks.push(ground.indices);
  vertexCount=ground.vertexCount; indexCount=ground.indices.length/4;
  mats.push(mat);
  actors.push({ x:0,z:0,yaw:0,scale:1,team:[-1,0,0],phase:0,clip:null,track:null,ground:true });
  draws.push({ first_index:0,index_count:indexCount,first_instance:0,instance_count:1,material:0,
    bounds_min:geo.boundingBox.min.toArray(), bounds_max:geo.boundingBox.max.toArray() });
}

async function appendModel(entry) {
  const members=f.entities.filter(a=>a.model===entry.id);
  if(!live && !members.length) return;
  const {json,binary,gltf,digest}=await loadModel(entry.file ?? join(site,entry.url),decoder);
  modelHashes[entry.url]=digest;
  if(reference?.assetSha256 && (!live || reference.assetSha256[entry.url]) && reference.assetSha256[entry.url]!==digest) {
    throw Error('Frozen GLB SHA-256 mismatch: '+entry.url);
  }
  const pieces=[];
  gltf.scene.traverse(node=>{if(node.isMesh)pieces.push(node);});
  if (!pieces.length) throw Error('Empty model: '+entry.id);
  const animated=pieces.some(p=>p.isSkinnedMesh) || ((live || members.some(a=>a.kind==='unit')) && gltf.animations.length>0);
  const rig=rigFor(pieces,animated), matBase=mats.length;
  for(const m of json.materials) mats.push(material(json,binary,m));
  const geometryByMaterial=new Map();
  for(const piece of pieces) {
    const materialId=matBase+gltf.parser.associations.get(piece.material).materials;
    const geometry=appendGeometry(piece,animated,rig.offsets.get(piece),vertexCount);
    vertexCount+=geometry.vertexCount; vertexBlocks.push(geometry.bytes);
    if(!geometryByMaterial.has(materialId)) geometryByMaterial.set(materialId,[]);
    geometryByMaterial.get(materialId).push(geometry.indices);
  }
  const primitives=[];
  for(const [id,blocks] of geometryByMaterial) {
    const count=blocks.reduce((s,b)=>s+b.length/4,0);
    primitives.push({first_index:indexCount,index_count:count,material:id});
    indexBlocks.push(...blocks); indexCount+=count;
  }
  const box=new T.Box3().setFromObject(gltf.scene,true);
  const radius=Math.max(...[box.min.x,box.max.x,box.min.z,box.max.z].map(Math.abs))*Math.SQRT2*entry.scale;
  // Conservatively allow animated limbs to extend outside the bind-pose bounds.
  const margin=animated ? Math.max(1,radius) : 0;
  if (live) {
    const animations={};
    if (animated) {
      for (const clip of gltf.animations.length ? gltf.animations : [undefined]) {
        const baked=sampleClip(gltf.scene,clip,rig.sources);
        animations[clip?.name.toLowerCase() ?? 'idle']=clips.length;
        clips.push({first:animatedMatrices,steps:baked.steps,joints:baked.joints,duration:baked.duration});
        animationBlocks.push(baked.bytes); animatedMatrices+=baked.bytes.length/64;
      }
    }
    const template={id:entry.id, key:entry.logicalKey, primitives, animations,scale:entry.scale,
      radius:radius+margin, bottom:box.min.y*entry.scale-margin, top:box.max.y*entry.scale+margin};
    templates.push(template);
    for (const actor of members) {
      if (actor.kind === 'unit') continue;
      const floor=elevationAt(actor.x,actor.z), flag=appearance.standard(entry,actor,gltf.scene,floor);
      if (flag) {
        const heading=appearance.heading(actor), dx=flag.x-actor.x, dz=flag.z-actor.z;
        flag.template=template;
        flag.offset=[Math.cos(heading)*dx-Math.sin(heading)*dz,flag.y-floor,Math.sin(heading)*dx+Math.cos(heading)*dz];
        flag.yaw-=heading;
        standards.push(flag);
        break;
      }
    }
    return;
  }
  const clipIds=new Map(),groups=new Map();
  for(const member of members) {
    const key=Math.floor(member.x/24)+','+Math.floor(member.z/24);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(member);
  }
  for(const group of groups.values()) {
    const first_instance=actors.length;
    const bounds_min=[Infinity,Infinity,Infinity],bounds_max=[-Infinity,-Infinity,-Infinity];
    for(const actor of group) {
      const yaw=appearance ? appearance.heading(actor) : actor.yaw;
      const track=actor.track?.map((value,i)=>appearance && i%3===2 && actor.kind==='unit' ? Math.PI/2-value : value);
      const team=appearance ? appearance.materialFor(appearance.teamIndex(actor)) : teams[actor.color]??[-1,0,0];
      if(appearance && actor.kind!=='unit') {
        const flag=appearance.standard(entry,actor,gltf.scene,elevationAt(actor.x,actor.z));
        if(flag) standards.push(flag);
      }
      let clip=null;
      if(animated) {
        const selected=chooseClip(gltf.animations,actor), key=selected?.uuid ?? 'rest';
        if(!clipIds.has(key)){
          const baked=sampleClip(gltf.scene,selected,rig.sources);
          clipIds.set(key,clips.length);
          clips.push({ first:animatedMatrices,steps:baked.steps,joints:baked.joints,duration:baked.duration });
          animationBlocks.push(baked.bytes);animatedMatrices+=baked.bytes.length/64;
        }
        clip=clipIds.get(key);
      }
      actors.push({x:actor.x,z:actor.z,yaw,scale:entry.scale,team,phase:(actor.id%37)/37,clip,track:track??null});
      const path=track??[actor.x,actor.z,yaw];
      for(let i=0;i<path.length;i+=3){
        const x=path[i],z=path[i+1],h=elevationAt(x,z);
        bounds_min[0]=Math.min(bounds_min[0],x-radius-margin);bounds_max[0]=Math.max(bounds_max[0],x+radius+margin);
        bounds_min[1]=Math.min(bounds_min[1],h+box.min.y*entry.scale-margin);bounds_max[1]=Math.max(bounds_max[1],h+box.max.y*entry.scale+margin);
        bounds_min[2]=Math.min(bounds_min[2],z-radius-margin);bounds_max[2]=Math.max(bounds_max[2],z+radius+margin);
      }
    }
    for(const primitive of primitives) draws.push({...primitive,first_instance,instance_count:group.length,bounds_min,bounds_max});
  }
}

function appendStandards() {
  if(!standards.length)return;
  const paint=material({},null,{pbrMetallicRoughness:{roughnessFactor:.87,metallicFactor:0},doubleSided:true});
  paint.pennant=true;
  const materialId=mats.length;
  mats.push(paint);
  for(const flag of standards) {
    if (live) {
      const geometry=appendGeometry(new T.Mesh(flag.geometry),false,0,vertexCount);
      const count=geometry.indices.length/4;
      flag.template.flag={offset:flag.offset,yaw:flag.yaw,scale:flag.scale,
        primitive:{first_index:indexCount,index_count:count,material:materialId}};
      vertexBlocks.push(geometry.bytes); indexBlocks.push(geometry.indices);
      vertexCount+=geometry.vertexCount; indexCount+=count;
      continue;
    }
    const ground=elevationAt(flag.x,flag.z), first_instance=actors.length;
    actors.push({x:flag.x,z:flag.z,y_offset:flag.y-ground,scale:flag.scale,yaw:flag.yaw,
      team:flag.team,phase:0,clip:null,track:null});
    const geometry=appendGeometry(new T.Mesh(flag.geometry),false,0,vertexCount);
    const count=geometry.indices.length/4, reach=1.55*flag.scale;
    draws.push({first_index:indexCount,index_count:count,first_instance,instance_count:1,material:materialId,
      bounds_min:[flag.x-reach,flag.y-.3*flag.scale,flag.z-reach],bounds_max:[flag.x+reach,flag.y+reach,flag.z+reach]});
    vertexBlocks.push(geometry.bytes); indexBlocks.push(geometry.indices);
    vertexCount+=geometry.vertexCount; indexCount+=count;
  }
}

await mkdir(output,{recursive:true});
await appendGround();
if(appearance) {textures.push(appearance.normalFile);texturesClamp.push(false); if (!live) await copyFog(groundDir,output,f);}
for(const model of models) await appendModel(model);
appendStandards();
const bin = await open(join(output,'scene.bin'),'w');
try {for(const buffer of [...vertexBlocks,...indexBlocks,...animationBlocks]) await bin.writeFile(buffer);}
finally {await bin.close();}
execFileSync(process.env.PYTHON ?? 'python',[fileURLToPath(new URL('textures.py',import.meta.url)),site,join(output,'textures'),...(live?['--files-stdin']:[])],
  {input:live?JSON.stringify(models.map(m=>m.file)):undefined,stdio:[live?'pipe':'inherit','inherit','inherit']});
for (const file of textures) await access(join(output,file));
const manifest={format:1,name:f.scene,tick:f.tick,stateHash:f.stateHash,fixtureSha256:sha(fixtureBytes),
  sourceRevision:reference?.revision??reference?.head,assetSha256:modelHashes,
  width:f.width,height:f.height,elevation:f.elevation,origin:[f.origin.x,f.origin.z],excursion:[f.path.x,f.path.z],
  camera_height:f.path.height,camera_offset:f.path.offset??[34,37,34],duration:f.path.seconds,pose_interval:f.poseInterval,
  entity_count:f.entities.length,vertex_count:vertexCount,index_count:indexCount,animated_matrices:animatedMatrices,
  height_grid:groundOverride?.height_grid,terrain_variant:groundOverride?'authored':'frozen-render-comparison',
  pennantEntityIds:appearance?standards.map(s=>s.id):undefined,
  selected_ground_ring:appearance?.selectedGroundRing?.(elevationAt),
  live:live?{templates,teams:Array.from({length:8},(_,i)=>appearance.materialFor(i)),neutral:appearance.materialFor(-1)}:undefined,
  textures,textures_clamp:texturesClamp,materials:mats,actors,clips,draws};
await writeFile(join(output,'scene.json'),JSON.stringify(manifest));
const roster=live ? `${templates.length} live model templates` : `${f.entities.length} entities`;
console.log(`Packed ${roster}, ${vertexCount} vertices, ${indexCount/3} triangles, ${clips.length} clips, ${textures.length} texture/sampler pairs to ${output}`);

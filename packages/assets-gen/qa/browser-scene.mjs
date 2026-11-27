/** Browser entry bundled with the actual client AssetManager and its Three.js runtime. */
import * as THREE from '../../client/node_modules/three/build/three.module.js';
import { AssetManager } from '../../client/src/assets/asset-manager.ts';

import {checkPlayback} from './playback.mjs';

function check(ok, message) {
  if (!ok) throw new Error(message);
}

function meshStats(group, manager, team) {
  let triangles=0, teamMeshes=0;
  let painted = false, hasPigment = false;
  const images = new Set();
  group.traverse(mesh => {
    if (!mesh.isMesh) return;
    triangles += (mesh.geometry.index?.count ?? mesh.geometry.attributes.position.count)/3;
    for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (mat === manager.getTeamMaterial(team,mat.side)) teamMeshes++;
      if (mat.name.startsWith('PBR ')) {
        painted = true;
        const color = mesh.geometry.getAttribute('color');
        for (let i=0; color && !hasPigment && i<color.count; i++) {
          hasPigment = Math.min(color.getX(i), color.getY(i), color.getZ(i)) < .9;
        }
      }
      for (const t of Object.values(mat)) {
        if (!t?.isTexture) continue;
        const src=t.source.data;
        check(src && src.width>0 && src.height>0, 'mesh image failed to decode');
        images.add(src);
      }
    }
  });
  check(!painted || hasPigment, 'PBR miniature lost its painted vertex colors during export');
  return {triangles,teamMeshes,images:images.size};
}

async function verify() {
  const [manifest, expected] = await Promise.all(['/assets/manifest.json','/qa/geometry.json'].map(async url => {
    const response=await fetch(url);
    check(response.ok,'HTTP error for ' + url);
    return response.json();
  }));
  const manager = new AssetManager();
  await manager.init();
  const renderer = new THREE.WebGLRenderer({alpha:true,antialias:false});
  renderer.setSize(192,192,false);
  const gl = renderer.getContext();
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  const rendererName = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  const target=new THREE.WebGLRenderTarget(192,192);
  renderer.setRenderTarget(target);
  const scene=new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff,0x8c94a0,1.7));
  const sun=new THREE.DirectionalLight(0xffefc9,2);
  sun.position.set(3,6,4);
  scene.add(sun);
  const camera=new THREE.OrthographicCamera();
  function render(group, mirrored=false) {
    scene.add(group);
    const box=new THREE.Box3().setFromObject(group,true);
    const center=box.getCenter(new THREE.Vector3());
    const radius=box.getSize(new THREE.Vector3()).length()/2;
    camera.left=camera.bottom=-radius;
    camera.top=camera.right=radius;
    camera.near=.001;
    camera.far=radius*6;
    camera.position.copy(center).addScaledVector(new THREE.Vector3(mirrored?-1:.93,1.01,1).normalize(),radius*3);
    camera.lookAt(center);
    camera.updateProjectionMatrix();
    renderer.render(scene,camera);
    const pixels=new Uint8Array(192*192*4);
    renderer.readRenderTargetPixels(target,0,0,192,192,pixels);
    scene.remove(group);
    check(pixels.some((v,i)=>i%4===3 && v>127),'empty rendered silhouette');
    return pixels;
  }
  function changedPixels(a,b) {
    let total=0;
    for (let i=0;i<a.length;i+=4) {
      if (Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))>3) total++;
    }
    return total;
  }

  const summary={renderer:rendererName,three:THREE.REVISION,models:0,animationClips:0,teamRecolors:0,minColorPixels:null,
    smallestTeamRegion:null,embeddedImages:0,linkedModelImages:0,externalTextures:0,icons:0,deer:null};
  const colors=[manager.getTeamMaterial(0),manager.getTeamMaterial(1)];
  check(!colors[0].color.equals(colors[1].color),'player colors are identical');
  const selection = new URLSearchParams(location.search).getAll('model');
  for (const id of selection) check(manifest.models.some(m => m.id===id),'unknown manifest model '+id);
  for (const entry of manifest.models.filter(m=>!selection.length || selection.includes(m.id))) {
    const entity={defId:entry.logicalKey,archStyle:entry.archStyle,age:entry.age??'dark'};
    const [a,b]=[0,1].map(team=>manager.createEntityVisual(entity,team));
    const stats=meshStats(a.group,manager,0);
    const other=meshStats(b.group,manager,1);
    check(stats.triangles===expected[entry.id].triangles,entry.id+' geometry or manifest resolution mismatch');
    if (entry.id==='prop_flowers_grass') check(stats.triangles<=180,'groundcover exceeds 180 triangles');
    if (entry.id==='castle_west_europe_castle') check(stats.triangles<=12500,'remastered castle exceeds 12,500 triangles');
    check(stats.images===expected[entry.id].images,entry.id+' texture source count mismatch');
    check(a.group!==b.group && !meshStats(a.group,manager,1).teamMeshes,entry.id+' shares player materials incorrectly');
    const blue=render(a.group);
    if (entry.expectsTeamColor) {
      check(stats.teamMeshes>0 && stats.teamMeshes===other.teamMeshes,entry.id+' has no recolorable slot');
      let changed=changedPixels(blue,render(b.group));
      if (!changed) changed=changedPixels(render(a.group,true),render(b.group,true));
      check(changed>0,entry.id+' recolor is invisible from both isometric angles');
      if (summary.minColorPixels===null || changed<summary.minColorPixels) {
        summary.minColorPixels=changed;
        summary.smallestTeamRegion=entry.id;
      }
      summary.teamRecolors++;
    }
    try {
      const samples=checkPlayback(entry,a.group,a.animations);
      summary.animationClips+=Object.keys(samples).length;
      if (entry.id==='deer') summary.deer=samples;
    } catch (error) {
      throw new Error(entry.id+': '+error.message);
    }
    summary.embeddedImages+=expected[entry.id].embedded;
    summary.linkedModelImages+=stats.images-expected[entry.id].embedded;
    summary.models++;
  }
  if (!selection.length) check(summary.deer,'deer absent from manifest; run assets:build');
  for (const id of Object.keys(manifest.textures)) {
    const tex=manager.getTexture(id);
    check([512,1024].includes(tex?.image?.width) && tex.image.height===tex.image.width,id+' terrain dimensions');
    check(tex.wrapS===THREE.RepeatWrapping && tex.wrapT===THREE.RepeatWrapping,id+' terrain wrapping');
    const material=new THREE.MeshBasicMaterial({map:tex,side:THREE.DoubleSide});
    const geometry=new THREE.PlaneGeometry(1,1);
    const swatch=new THREE.Mesh(geometry,material);
    const pixels=render(swatch);
    const colors=new Set();
    for (let i=0;i<pixels.length;i+=4) if (pixels[i+3]>127) colors.add((pixels[i]<<16)|(pixels[i+1]<<8)|pixels[i+2]);
    check(colors.size>12,id+' terrain produced a flat swatch');
    material.dispose(); geometry.dispose();
    summary.externalTextures++;
  }
  for (const url of Object.values(manifest.icons)) {
    const img = new Image();
    img.src=url;
    await img.decode();
    check(img.naturalWidth===128 && img.naturalHeight===128,url+' icon dimensions');
    summary.icons++;
  }
  check(gl.getError()===gl.NO_ERROR,'WebGL error after drawing assets');
  target.dispose(); renderer.dispose();
  return summary;
}

window.assetCheck = verify();

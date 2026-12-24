import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';

const $=q=>document.querySelector(q);
const all=q=>document.querySelectorAll(q);
const canvas=$('canvas');
const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(1.75,devicePixelRatio));
const scene=new T.Scene();
const cam=new T.OrthographicCamera(-1,1,1,-1,.01,35);
cam.position.set(0,1,4);
const orbit=new OrbitControls(cam,canvas);
orbit.zoomToCursor=true;
orbit.minZoom=.3;
orbit.maxZoom=35;
const draw=()=>renderer.render(scene,cam);
orbit.addEventListener('change',draw);
scene.add(new T.HemisphereLight(0xfffaff,0xc9b69e,1.33));
for(const [x,y,z,power,tint] of [[-4,5,4,2.14,0xffebd3],[3,1,4,1,0xd5e0ff],[2,4,-4,3,0xffedcf]]){
  const lamp=new T.DirectionalLight(tint,power);
  lamp.position.set(x,y,z);
  scene.add(lamp);
}
const material={
  coat:new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:.62}),
  clay:new T.MeshStandardMaterial({color:0xcab797,roughness:.7,side:T.DoubleSide}),
  wire:new T.MeshBasicMaterial({wireframe:true,color:0x1c304c}),
};
const models={};
const names={Company:'王国卫队',Warden:'重盾剑士',Levy:'民兵',Knight:'骑士与战马'};
const grips={Warden:[[-.292,.954,.196,-45],[.389,1.114,.316,129]],Knight:[[-.503,1.991,.317,-36],[.146,1.875,.404,37]],Levy:[[-.262,.9,.182,32],[.31,.855,.07,42]]};
let unit='Company',angle='pose',mode='coat',height=3.4,width=6.5;

async function unpack(str,Type){
  const bytes=Uint8Array.from(atob(str),c=>c.charCodeAt(0));
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Type(await new Response(stream).arrayBuffer());
}
async function load(id) {
  const data=window.parts[id];
  delete window.parts[id];
  const [p,t,c]=await Promise.all([unpack(data.p,Int16Array),unpack(data.t,Uint32Array),unpack(data.c,Uint8Array)]);
  const geo=new T.BufferGeometry();
  const colors=Float32Array.from(p,(_,i)=>(c[4*Math.floor(i/3)+i%3]/255)**2.2);
  geo.setAttribute('position',new T.BufferAttribute(Float32Array.from(p,v=>v*.0001),3));
  geo.setAttribute('color',new T.BufferAttribute(colors,3));
  geo.setIndex(new T.BufferAttribute(t,1));
  geo.computeVertexNormals();
  geo.rotateX(-Math.PI/2);
  const mesh=new T.Mesh(geo,material.coat);
  scene.add(mesh);
  models[id]=mesh;
}
function resize(){
  const w=canvas.clientWidth,h=canvas.clientHeight;
  const ratio=w/h;
  const y=Math.max(height,width/ratio)/2;
  Object.assign(cam,{top:y,bottom:-y,left:-y*ratio,right:y*ratio});
  cam.updateProjectionMatrix();
  renderer.setSize(w,h,false);
  draw();
}
function render(){
  const team=unit==='Company', horse=unit==='Knight', close=['grip','off'].includes(angle);
  let count=0;
  for(const [id,m] of Object.entries(models)){
    m.visible=team||id===unit;
    if(m.visible) count+=m.geometry.index.count/3;
    m.rotation.y=team&&angle==='pose'?{Warden:.12,Levy:.18,Knight:-1.08}[id]:0;
    m.position.x=team?{Warden:-2.21,Levy:-.84,Knight:1.32}[id]:0;
    m.material=material[mode];
  }
  const yaw={front:0,pose:team?0:horse?61:-11,side:90,back:180,field:team?20:47};
  let [x,y,z,a]=close?grips[unit][angle==='grip'?0:1]:[0,team||horse?1.49:.92,.1,yaw[angle]];
  height=close?.234:team||horse?3.45:2.13;
  width=close?.26:team?6.25:horse?3.42:1.65;
  orbit.target.set(x,y,z);
  cam.position.copy(orbit.target).add(new T.Vector3(6*Math.sin(a*Math.PI/180),angle==='field'?5.13:close?1.19:.39,6*Math.cos(a*Math.PI/180)));
  cam.zoom=1;
  orbit.update();
  resize();
  $('h2').textContent=names[unit];
  $('#status').textContent=count.toLocaleString('zh-CN')+' 三角形 · 审片网格';
  $('#source').href=team?'Validation.json':unit+'.blend';
  $('#source').textContent=team?'核验数据':names[unit]+' .blend';
  for(const b of all('[data-view]'))b.classList.toggle('on',b.dataset.view===angle);
  for(const b of all('[data-unit]'))b.classList.toggle('on',b.dataset.unit===unit);
  for(const b of all('[data-mat]'))b.classList.toggle('on',b.dataset.mat===mode);
}
function show(k){
  $('dialog img').src=k+'.png';
  for(const b of all('[data-sheet]'))b.classList.toggle('on',b.dataset.sheet===k);
  if(!$('dialog').open)$('dialog').showModal();
}
$('#design').onclick=()=>show(unit==='Company'?'Design':unit);
$('#proof').onclick=()=>show('Company');
$('#close').onclick=()=>$('dialog').close();
for(const b of all('[data-sheet]'))b.onclick=()=>show(b.dataset.sheet);
async function main(){
  for(const id of ['Warden','Levy','Knight'])await load(id);
  for(const b of all('[data-unit]'))b.onclick=()=>{unit=b.dataset.unit;angle='pose';render()};
  for(const b of all('[data-view]'))b.onclick=()=>{
    angle=b.dataset.view;
    if(unit==='Company'&&['grip','off'].includes(angle))unit='Warden';
    render();
  };
  for(const b of all('[data-mat]'))b.onclick=()=>{mode=b.dataset.mat;render()};
  $('#reset').onclick=()=>{mode='coat';angle='pose';render()};
  window.addEventListener('resize',resize);
  render();
}
main().catch(e=>{$('#status').textContent='无法展开模型，请在新版 Edge 中打开完整目录。';console.error(e)});

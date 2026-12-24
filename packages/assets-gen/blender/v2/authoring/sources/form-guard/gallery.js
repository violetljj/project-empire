import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const el=selector=>document.querySelector(selector)
const canvas=el("canvas")
const r=new T.WebGLRenderer({canvas,alpha:true,antialias:true})
r.setPixelRatio(Math.min(2,devicePixelRatio))
const scene=new T.Scene()
const camera=new T.OrthographicCamera(-1,1,1,-1,.01,40)
camera.position.set(1,1,4)
const orbit=new OrbitControls(camera,canvas)
orbit.minZoom=.62
orbit.maxZoom=26
orbit.zoomToCursor=true
orbit.rotateSpeed=.68
orbit.minPolarAngle=.05
orbit.maxPolarAngle=3
function light(hex,power,x,y,z){
  const lamp=new T.DirectionalLight(hex,power)
  lamp.position.set(x,y,z)
  if(x<0){
    r.shadowMap.enabled=true
    r.shadowMap.type=T.PCFShadowMap
    r.shadowMap.autoUpdate=false
    lamp.castShadow=true
    lamp.shadow.mapSize.set(2048,2048)
    lamp.target.position.y=1.15
    scene.add(lamp.target)
    Object.assign(lamp.shadow.camera,{left:-1.49,right:1.49,top:1.5,bottom:-1.5,near:.1,far:15})
    lamp.shadow.camera.updateProjectionMatrix()
    lamp.shadow.normalBias=.002
    lamp.shadow.bias=-.00015
  }
  scene.add(lamp)
}
light(0xffeedd,2.4,-3.6,5,4.3)
light(0xffdfb5,3.5,2.65,2.2,-3.7)
light(0xc1d9ff,.88,3,.45,2)
scene.add(new T.HemisphereLight(0xe9efff,0xffe3cb,1.23))
const tex=document.createElement('canvas')
tex.width=tex.height=128
const ctx=tex.getContext('2d')
const gradient=ctx.createRadialGradient(64,64,0,64,64,64)
gradient.addColorStop(0,'#31250a75')
gradient.addColorStop(.65,'#331f0b19')
gradient.addColorStop(1,'#35250d00')
ctx.fillStyle=gradient
ctx.fillRect(0,0,128,128)
const shadow=new T.MeshBasicMaterial({map:new T.CanvasTexture(tex),transparent:true,depthWrite:false})
const coat=new T.MeshStandardMaterial({side:T.DoubleSide,vertexColors:true,roughness:.55})
// Vertex metal factor distinguishes polished fittings from cloth in the inspection copy.
coat.onBeforeCompile=shader=>{
  shader.vertexShader='attribute float fittings; varying float shine;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nshine=fittings;')
  shader.fragmentShader='varying float shine;\n'+shader.fragmentShader.replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(.65,.35,shine);')
}
const clay=new T.MeshStandardMaterial({side:T.DoubleSide,color:0xbda788,roughness:.64})
const wire=new T.MeshBasicMaterial({wireframe:true,color:0x223041})
const parts={}
const labels={Pair:"王家步军",Spear:"长枪兵",Archer:"弓箭手"}
let role='Pair',view='angle',surface=coat
const draw=()=>r.render(scene,camera)
orbit.addEventListener('change',draw)
async function unpack(raw,Type){
  const bin=Uint8Array.from(atob(raw),ch=>ch.charCodeAt(0))
  const stream=new Blob([bin]).stream().pipeThrough(new DecompressionStream("deflate"))
  return new Type(await new Response(stream).arrayBuffer())
}
async function load(name){
  const data=window.parts[name]
  const [p,c,t]=await Promise.all([unpack(data.p,Int16Array),unpack(data.c,Uint8Array),unpack(data.t,Uint32Array)])
  delete window.parts[name]
  const geo=new T.BufferGeometry()
  geo.setAttribute("position",new T.BufferAttribute(Float32Array.from(p,v=>v/10000),3))
  const colors=new Float32Array(p.length)
  for(let i=0;i<p.length/3;i++) for(let k=0;k<3;k++){
    colors[3*i+k]=(c[4*i+k]/255)**2.2
  }
  geo.setAttribute('fittings',new T.BufferAttribute(Float32Array.from({length:p.length/3},(_,i)=>c[4*i+3]/255),1))
  geo.setAttribute("color" ,new T.BufferAttribute(colors,3))
  geo.setIndex(new T.BufferAttribute(t,1))
  geo.computeVertexNormals()
  geo.rotateX(-Math.PI/2)
  const mesh=new T.Mesh(geo,surface)
  mesh.castShadow=mesh.receiveShadow=true
  const base=new T.Mesh(new T.PlaneGeometry(.96,.61),shadow)
  base.rotation.x=-Math.PI/2
  base.position.z=.048
  mesh.add(base)
  scene.add(mesh)
  parts[name]=mesh
}
function frame(){
  let count=0
  for(const [name,m] of Object.entries(parts)){
    const both=role==='Pair'
    m.rotation.y=both&&view==='angle'&&name==='Archer'?.74:0
    m.visible=both||name===role
    m.position.x=both?(name==='Archer'?.49:-.49):0
    m.material=surface
    if(m.visible)count+=m.geometry.index.count/3
  }
  r.shadowMap.needsUpdate=true
  el('h2').textContent=labels[role]
  el('#status').textContent=count.toLocaleString('zh-CN')+' 三角形 · 定姿网格'
  const detail=view==='detail'
  const a={front:0,angle:role==='Archer'?-.44:.39,above:.59,back:Math.PI-.29,detail:role==='Archer'?-.38:.29}[view]
  const y=role==='Archer'?.96:1.19
  orbit.target.set(0,detail?(role==='Archer'?1.376:1.42):y,.09)
  camera.position.copy(orbit.target).add(new T.Vector3(5*Math.sin(a),view==='above'?4.1:.38,5*Math.cos(a)))
  camera.zoom=1
  resize()
  orbit.update()
  for(const b of document.querySelectorAll('[data-role]'))b.classList.toggle('active',b.dataset.role===role)
  for(const b of document.querySelectorAll('[data-view]'))b.classList.toggle('active',b.dataset.view===view)
}
function resize(){
  const w=canvas.clientWidth,h=canvas.clientHeight,ratio=w/h
  const height=view==='detail'?.99:role==='Archer'?2.08:2.61
  const span=Math.max(height,(role==='Pair'?2.05:1.09)/ratio)/2
  Object.assign(camera,{top:span,bottom:-span,left:-span*ratio,right:span*ratio})
  camera.updateProjectionMatrix()
  r.setSize(w,h,false)
  draw()
}
function preview(name){
  el('dialog img').src=name+'.png'
  for(const b of document.querySelectorAll('[data-sheet]'))b.classList.toggle('active',b.dataset.sheet===name)
}
el('#concept').onclick=()=>{preview(role==='Archer'?role:'Spear');el('dialog').showModal()}
el('#close').onclick=()=>el('dialog').close()
for(const b of document.querySelectorAll('[data-sheet]'))b.onclick=()=>preview(b.dataset.sheet)
async function boot(){
  await Promise.all(['Spear','Archer'].map(load))
  for(const b of document.querySelectorAll('[data-role]')) b.onclick=()=>{role=b.dataset.role;frame()}
  for(const b of document.querySelectorAll('[data-view]')) b.onclick=()=>{view=b.dataset.view;frame()}
  for(const [s,m] of [['clay',clay],['wire',wire]])el('#'+s).onclick=()=>{
    surface=surface===m?coat:m
    for(const a of Object.values(parts)) a.material=surface
    el('#clay').classList.toggle('active',surface===clay)
    el('#wire').classList.toggle('active',surface===wire)
    draw()
  }
  el('#reset').onclick=()=>{
    surface=coat
    el('#clay').classList.remove('active')
    el('#wire').classList.remove('active')
    view='angle'
    frame()
  }
  window.addEventListener('resize',resize)
  frame()
}
boot().catch(e=>{el('#status').textContent="模型载入失败，请用新版 Edge 打开解压后的完整文件夹";console.error(e)})

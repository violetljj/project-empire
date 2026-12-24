import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'

const $=id=>document.getElementById(id)
window.models={}
const stage=$('stage'), status=$('status'),canvas=$('scene')
function fatal(message){status.hidden=false;status.textContent=message}
let renderer
try{renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'high-performance'})}
catch(error){fatal('需要 WebGL 2，请使用启用硬件加速的浏览器。');throw error}
renderer.setPixelRatio(Math.min(2,Math.max(1.5,devicePixelRatio)))
renderer.shadowMap.enabled=true
renderer.shadowMap.type=T.PCFSoftShadowMap
renderer.shadowMap.autoUpdate=false
const scene=new T.Scene()
const camera=new T.OrthographicCamera(-1,1,1,-1,.01,40)
camera.position.set(1,1,4)
const orbit=new OrbitControls(camera,canvas)
orbit.minZoom=.58;orbit.maxZoom=30
orbit.minPolarAngle=.10;orbit.maxPolarAngle=Math.PI-.10
orbit.zoomToCursor=true
orbit.panSpeed=.9
orbit.rotateSpeed=.72
const figure=new T.Group()
figure.rotation.x=-Math.PI/2
scene.add(figure)
const key=new T.DirectionalLight(0xfff3e2,2.75)
key.position.set(-3.6,4.75,4.3);key.target.position.y=.88
key.castShadow=true
key.shadow.mapSize.set(2048,2048)
Object.assign(key.shadow.camera,{near:.1,far:12,left:-1.45,right:1.45,bottom:-1.4,top:1.4})
key.shadow.camera.updateProjectionMatrix()
key.shadow.normalBias=.0018
key.shadow.bias=-.0001
const edge=new T.DirectionalLight(0xffdfb5,3.6)
edge.position.set(2.65,2.2,-3.7)
const fill=new T.DirectionalLight(0xc1d9ff,.71)
fill.position.set(3,.45,2)
scene.add(key,key.target,edge,fill,new T.HemisphereLight(0xe9efff,0xffe3cb,1.05))
const ground=new T.Mesh(new T.PlaneGeometry(24,24),new T.ShadowMaterial({opacity:.084,color:0x695436}))
ground.rotation.x=-Math.PI/2
ground.receiveShadow=true
ground.position.y=-.001
scene.add(ground)
const tex=document.createElement('canvas')
tex.width=tex.height=256
const ctx=tex.getContext('2d')
const gradient=ctx.createRadialGradient(128,128,0,128,128,128)
gradient.addColorStop(0,'#31250a47');gradient.addColorStop(.6,'#331f0b16');gradient.addColorStop(1,'#35250d00')
ctx.fillStyle=gradient;ctx.fillRect(0,0,256,256)
const occlusion=new T.Mesh(new T.PlaneGeometry(1.31,.64),new T.MeshBasicMaterial({map:new T.CanvasTexture(tex),transparent:true,depthWrite:false}))
occlusion.rotation.x=-Math.PI/2
occlusion.position.set(.016,0,.056)
scene.add(occlusion)
const feet=[0,1].map(()=>{
 const shade=new T.Sprite(new T.SpriteMaterial({map:occlusion.material.map,transparent:true,depthWrite:false,opacity:.78}))
 shade.scale.set(.36,.034,1)
 scene.add(shade)
 return shade
})
function setFeet(base){
 const totals=[[0,0,0],[0,0,0]]
 for(let i=0;i<base.length;i+=3){
  if(base[i+2]>.016)continue
  const pair=totals[Number(base[i]<0)]
  pair[0]+=base[i];pair[1]-=base[i+1];pair[2]++
 }
 for(const [i,[x,z,n]] of totals.entries()){
  feet[i].visible=n>0
  if(n)feet[i].position.set(x/n,-.002,z/n)
 }
}
const skin=new T.MeshStandardMaterial({vertexColors:true,roughness:.76,metalness:.01,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1})
const wire=new T.MeshBasicMaterial({wireframe:true,color:0x1b3037,transparent:true,opacity:.27,depthWrite:false})
const mesh=new T.Mesh(new T.BufferGeometry(),skin),lines=new T.Mesh(mesh.geometry,wire)
mesh.castShadow=true;mesh.receiveShadow=true
lines.visible=false
lines.renderOrder=1
figure.add(mesh,lines)
const structure=new T.Group()
structure.visible=false
figure.add(structure)
const sticks=new T.CylinderGeometry(.38,1,1,7)
const balls=new T.SphereGeometry(1,12,10)
function helper(geometry,color){
 const result=new T.InstancedMesh(geometry,new T.MeshBasicMaterial({color,transparent:true,depthTest:false,depthWrite:false,opacity:.97}),384)
 result.count=0;result.frustumCulled=false
 structure.add(result);return result
}
const shafts=helper(sticks,0x163b4c),joints=helper(balls,0xd88f28)
shafts.renderOrder=3;joints.renderOrder=4
const dummy=new T.Object3D(),up=new T.Vector3(0,1,0)
function setBones(pairs){
 shafts.count=joints.count=0
 for(const [a,b] of pairs){
  const from=new T.Vector3(...a),to=new T.Vector3(...b),len=from.distanceTo(to)
  if(len<.0001)continue
  const w=T.MathUtils.clamp(.06*len,.0025,.009)
  dummy.position.lerpVectors(from,to,.5)
  dummy.quaternion.setFromUnitVectors(up,to.clone().sub(from).normalize())
  dummy.scale.set(w,len,w);dummy.updateMatrix()
  shafts.setMatrixAt(shafts.count++,dummy.matrix)
  dummy.scale.setScalar(w*1.43)
  for(let p of [from,to]){
   dummy.position.copy(p);dummy.updateMatrix()
   joints.setMatrixAt(joints.count++,dummy.matrix)
  }
 }
 shafts.instanceMatrix.needsUpdate=joints.instanceMatrix.needsUpdate=true
}
let gender=0,pose=0,profile=0,active=null,current='M0',dirty=false,requested=false,angle=4
const tags=[]
for(let j=0;j<=40;j++){
 const tick=document.createElement('i')
 if(j%5===0)tick.innerHTML='<span>'+(j?j*5:'0 cm')+'</span>'
 $('ticks').append(tick)
 tags.push(tick)
}
function draw(){
 requested=false
 if(dirty&&active){
  dirty=false
  const {base,forms}=active
  const attr=mesh.geometry.attributes.position
  const arr=attr.array,delta=forms[profile],scale=Number($('mix').value)*1e-7
  for(let i=0;i<arr.length;i++)arr[i]=base[i]+delta[i]*scale
  attr.needsUpdate=true
  mesh.geometry.computeVertexNormals()
  mesh.geometry.computeBoundingSphere()
  renderer.shadowMap.needsUpdate=true
 }
 for(const foot of feet)foot.material.opacity=Math.max(0,.91-Math.abs(camera.position.y-orbit.target.y)*.56)
 renderer.render(scene,camera)
 const indicator=$('ticks')
 const hide=Math.abs(camera.position.y-orbit.target.y)>.8||camera.zoom>1.28
 if(hide!==indicator.hidden)indicator.hidden=hide
 if(!hide){
  const projection=new T.Vector3()
  for(let i=0;i<tags.length;i++){
   projection.set(0,i*.05,0).project(camera)
   let top=(1-projection.y)*50
   tags[i].style.top=top+'%'
   tags[i].hidden=top<4||top>96
  }
 }
}
function invalidate(){
 if(!requested)requestAnimationFrame(draw)
 requested=true
}
const buttons=id=>[...$(id).querySelectorAll('button')]
function choice(id,index){
 buttons(id).forEach((b,i)=>{
  b.classList.toggle('on',i===index)
  if(b.id!=='reset')b.setAttribute('aria-pressed',i===index)
 })
}
function toggle(id,target){
 $(id).onclick=()=>{
  target.visible=!target.visible
  $(id).classList.toggle('on',target.visible)
  $(id).setAttribute('aria-pressed',target.visible)
  invalidate()
 }
}
toggle('wire',lines);toggle('rig',structure)
const span=()=>Math.max(2.26,1.46*stage.clientHeight/stage.clientWidth,1.88*stage.clientHeight/Math.max(210,stage.clientHeight-110))
function fit(){
 const w=stage.clientWidth,h=stage.clientHeight,s=span()/2
 Object.assign(camera,{top:s,bottom:-s,left:-s*w/h,right:s*w/h})
 camera.updateProjectionMatrix()
 renderer.setSize(w,h,false)
 invalidate()
}
new ResizeObserver(fit).observe(stage)
function view(i){
 angle=i
 const theta=[0,Math.PI/2,Math.PI,.22,.30][i]
 const h=Number($('stature').value)/100
 const portrait=i===3
 const pitch=i===4?.085:0
 orbit.target.set(0,portrait?h-.16-(pose===2?.035:0):h*.5-.026,portrait?(pose===2?.17:.055):0)
 camera.position.set(Math.sin(theta)*4,4*pitch,Math.cos(theta)*4).add(orbit.target)
 camera.zoom=portrait?Math.min(span()/.51,span()*stage.clientWidth/stage.clientHeight/.41):1
 camera.updateProjectionMatrix()
 orbit.update()
 choice('views',i===4?-1:i)
 invalidate()
}
orbit.addEventListener('change',invalidate)
orbit.addEventListener('start',()=>{angle=-1;choice('views',-1)})
buttons('views').forEach((b,i)=>b.onclick=()=>view(i))
canvas.ondblclick=()=>view(4)
function decode(data,type){
 const s=atob(data),bytes=new Uint8Array(s.length)
 for(let i=0;i<bytes.length;i++)bytes[i]=s.charCodeAt(i)
 return new type(bytes.buffer)
}
function unpack(raw){
 const base=decode(raw.p,Float32Array),colors=decode(raw.c,Uint8Array),idx=decode(raw.t,Uint32Array)
 const forms=raw.shapes.map(s=>decode(s,Int16Array))
 if(colors.length!==base.length||forms.some(a=>a.length!==base.length)||forms.length!==4||!idx.length)throw Error('顶点数量不匹配')
 const lut=Float32Array.from({length:256},(_,i)=>(i<11?i/3294.6:((i/255+.055)/1.055)**2.4))
 const linear=new Float32Array(colors.length)
 for(let i=0;i<linear.length;i++)linear[i]=lut[colors[i]]
 const geom=new T.BufferGeometry()
 geom.setIndex(new T.BufferAttribute(idx,1))
 geom.setAttribute('position',new T.BufferAttribute(new Float32Array(base.length),3).setUsage(T.DynamicDrawUsage))
 geom.setAttribute('color',new T.BufferAttribute(linear,3))
 if(active)mesh.geometry.dispose()
 mesh.geometry=lines.geometry=geom
 active={base,forms}
 scaleFigure()
 setBones(raw.bones||[])
 dirty=true
 invalidate()
}
const pending=new Map()
function fetchModel(code){
 if(window.models[code])return Promise.resolve(window.models[code])
 if(pending.has(code))return pending.get(code)
 const job=new Promise((resolve,reject)=>{
  const s=document.createElement('script')
  s.src='data/'+code+'.js'
  s.onload=()=>{s.remove();resolve(window.models[code])}
  s.onerror=()=>{s.remove();reject(Error('无法读取 '+s.src))}
  document.body.append(s)
 }).finally(()=>pending.delete(code))
 pending.set(code,job)
 return job
}
let prior=false
if(window.dual){
 $('editions').hidden=false
 buttons('editions').forEach((b,i)=>b.onclick=()=>{
  if(prior===(i===0))return
  prior=i===0
  update(true)
 })
}
async function update(preserveView=false){
 const sex=gender?'F':'M'
 const code=(prior?'prior':'')+sex+pose
 current=code
 choice('sex',gender)
 choice('pose',pose)
 choice('editions',prior?0:1)
 $('recipeBox').hidden=prior
 $('file').href=(prior?'base/':'')+sex+'.blend'
 $('fileName').textContent=(window.dual?(prior?'V1 · ':'V2 · '):'')+(gender?'女':'男')+'版 .blend'
 $('serial').textContent=gender?'02':'01'
 $('legend').textContent=buttons('sex')[gender].textContent+' · '+buttons('pose')[pose].textContent
 fatal('正在载入母模…')
 figure.visible=false;invalidate()
 try{
  const raw=await fetchModel(code)
  if(code!==current)return
  unpack(raw)
  figure.visible=true
  status.hidden=true
  if(angle>=0&&!preserveView)view(angle)
 }catch(e){if(code===current)fatal('载入失败，请检查 data/'+code+'.js');console.error(e)}
}
buttons('sex').forEach((b,i)=>b.onclick=()=>{gender=i;$('stature').value=i?167:178;update()})
buttons('pose').forEach((b,i)=>b.onclick=()=>{pose=i;update()})
function morph(){
 const val=$('mix').value
 $('mix').style.setProperty('--value',val+'%')
 $('percent').textContent=val+' %'
 dirty=true;invalidate()
}
buttons('shape').forEach((b,i)=>b.onclick=()=>{
 profile=i;choice('shape',i)
 if(+$('mix').value===0)$('mix').value='100'
 morph()
})
$('mix').oninput=morph
function scaleFigure(){
 const h=Number($('stature').value)
 const scale=h/(gender?167:178)
 figure.scale.setScalar(scale)
 $('cm').textContent=h+' cm'
 $('stature').style.setProperty('--value',100*(h-148)/59+'%')
 if(active){
   setFeet(active.base)
   for(const foot of feet)foot.position.multiplyScalar(scale)
 }
 renderer.shadowMap.needsUpdate=true
 invalidate()
}
$('stature').oninput=()=>{scaleFigure();if(angle>=0)view(angle)}
$('clear').onclick=()=>{$('mix').value='0';$('stature').value=gender?167:178;scaleFigure();if(angle>=0)view(angle);morph()}
$('recipe').onclick=()=>{
 const opts={version:1,sex:gender?'F':'M',shape:['power','lean','stout','veteran'][profile],
  height:Number($('stature').value),mix:Number($('mix').value)/100}
 const href=URL.createObjectURL(new Blob([JSON.stringify(opts)],{type:'application/json'}))
 const a=document.createElement('a')
 a.href=href;a.download=[opts.sex,opts.height,opts.shape,$('mix').value].join('-')+'.json'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(href),1000)
 $('recipeText').textContent='把下载的 JSON 拖到 MakeModel.cmd 生成独立母模。'
}
choice('shape',profile)
fit();view(4);update()

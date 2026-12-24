import * as T from "three";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
const $=id=>document.getElementById(id);
const riders={Falcon:'怯薛弓骑',Lark:'游牧弓骑',Gobi:'骆驼骑兵',Thunder:'火铳龙骑',Kite:'弓骑兵',Wolf:'骠骑兵',Iron:'骑士',Swift:'斥候骑兵',Eagle:'重骑掌旗兵',Swallow:'轻骑掌旗兵'};
const names=Object.keys(riders);
const params=new URLSearchParams(location.search);
const code=names.includes(params.get('unit'))?params.get('unit'):'Falcon';
const serial=id=>String(names.indexOf(id)+1).padStart(2,"0");
for(const id of names){
 const a=document.createElement('a');
 a.href="?unit="+id;
 a.className=id===code?"chosen":"";
 a.innerHTML="<small>"+serial(id)+"</small>"+riders[id];
 $("units").append(a);
}
$("master").href=code+"Front.png";
$("seal").textContent=serial(code)+"  /  "+code.toUpperCase();
$("title").textContent=riders[code];
const fail=e=>$("loading").textContent="打开失败，请用新版 Chrome 或 Edge。"+String(e?.message||"");
window.onerror=message=>fail(new Error(message));
function decode(text){
 if(Uint8Array.fromBase64)return Uint8Array.fromBase64(text);
 const chars=atob(text), bytes=new Uint8Array(chars.length);
 for(let i=0;i<chars.length;i++)bytes[i]=chars.charCodeAt(i);
 return bytes;
}
// PNG UP decoder, not a canvas conversion: both 16-bit channels of the
// gray+alpha octahedral atlas must survive intact (no premultiplication).
async function unpack(text,meta,channels){
 const png=decode(text), view=new DataView(png.buffer),chunks=[];
 const {width,height}=meta.atlas;
 if(width!==view.getUint32(16)||height!==view.getUint32(20)||png[24]!==16)throw Error("PNG dimensions");
 for(let i=8;i<png.length;){
   const n=view.getUint32(i);
   if(view.getUint32(i+4)===0x49444154)chunks.push(png.subarray(i+8,i+8+n));
   i+=12+n;
 }
 const stream=new Blob(chunks).stream().pipeThrough(new DecompressionStream('deflate'));
 const raw=new Uint8Array(await new Response(stream).arrayBuffer());
 const pitch=width*channels*2;
 if(raw.length!==height*(pitch+1))throw Error("VAT length");
 const data=new Uint8Array(pitch*height);
 for(let i=0,j=0;i<raw.length;){
  if(raw[i++]!==2)throw Error("VAT filter");
  for(let k=0;k<pitch;k++,j++) data[j]=raw[i++]+(j<pitch?0:data[j-pitch]);
 }
 for(let j=0;j<data.length;j+=2){ const v=data[j];data[j]=data[j+1];data[j+1]=v;}
 return new Uint16Array(data.buffer);
}
async function model(b64){
 const glb=decode(b64),length=new DataView(glb.buffer).getUint32(12,true);
 const doc=JSON.parse(new TextDecoder().decode(glb.subarray(20,20+length)));
 function block(idx){
   const info=doc.bufferViews[idx], start=28+length+(info.byteOffset||0);
   return glb.subarray(start,start+info.byteLength);
 }
 function accessor(id){
    const info=doc.accessors[id], bytes=block(info.bufferView);
    const C=info.componentType===5126?Float32Array:info.componentType===5123?Uint16Array:Uint32Array;
    return new C(bytes.buffer,bytes.byteOffset+(info.byteOffset||0),bytes.length/C.BYTES_PER_ELEMENT);
 }
 const geom=new T.BufferGeometry();
 const attrs=doc.meshes[0].primitives[0].attributes;
 for(const [key,id,dim] of [["position","POSITION",3],["normal","NORMAL",3],["uv","TEXCOORD_0",2]])
    geom.setAttribute(key,new T.BufferAttribute(accessor(attrs[id]),dim));
 // COLOR_0.r is the native team mask. Use a fixed sky-blue review tint.
 const mask=block(doc.accessors[attrs.COLOR_0].bufferView);
 const tint=new Float32Array(geom.attributes.position.count*3);
 for(let i=0;i<tint.length/3;i++){
   const t=mask[4*i]/255;
   tint[3*i]=1-.91*t;tint[3*i+1]=1-.49*t;tint[3*i+2]=1+.06*t;
 }
 geom.setAttribute("color",new T.BufferAttribute(tint,3));
 const indices=doc.meshes.map(mesh=>new T.BufferAttribute(accessor(mesh.primitives[0].indices),1));
 const [map,surface,normalMap]=await Promise.all(doc.images.map(async src=>{
  const img=await createImageBitmap(new Blob([block(src.bufferView)],{type:src.mimeType}),{colorSpaceConversion:'none'});
  const t=new T.Texture(img);
  t.flipY=false;t.needsUpdate=true;
  return t;
 }));
 map.colorSpace=T.SRGBColorSpace;
 const mat=new T.MeshStandardMaterial({map,vertexColors:true,roughnessMap:surface,metalnessMap:surface,metalness:.78,normalMap,normalScale:new T.Vector2(.6,.6),aoMap:surface,aoMapIntensity:.75,side:T.DoubleSide});
 const mesh=new T.Mesh(geom,mat);mesh.frustumCulled=false;
 return {mesh,geom,indices};
}
function view(meta,mesh){
 const renderer=new T.WebGLRenderer({canvas:$("canvas"),alpha:true,antialias:true});
 renderer.setPixelRatio(Math.min(1.5,devicePixelRatio));
 const camera=new T.OrthographicCamera(-1,1,1,-1,.01,30);
 const scene=new T.Scene();
 scene.add(mesh,new T.HemisphereLight(0xfff4df,0xccd8ec,1.77));
 const ink=document.createElement('canvas');
 ink.width=ink.height=256;
 const pen=ink.getContext("2d"), feather=pen.createRadialGradient(128,128,0,128,128,128);
 feather.addColorStop(0,"rgba(65,45,24,.25)");
 feather.addColorStop(.68,"rgba(65,45,24,.105)");
 feather.addColorStop(1,"rgba(65,45,24,0)");
 pen.fillStyle=feather;pen.fillRect(0,0,256,256);
 const shade=new T.Mesh(new T.PlaneGeometry(1.14,2.24),new T.MeshBasicMaterial({map:new T.CanvasTexture(ink),transparent:true,depthWrite:false}));
 shade.rotation.x=-Math.PI/2;shade.position.y=-.002;scene.add(shade);
 for(const [x,y,z,power,tint] of [[2,3,2,2.2,0xfff5de],[-3,1.5,-2,2.8,0xffefd2],[-2,.8,1,1.25,0xcfdeff]]){
   const light=new T.DirectionalLight(tint,power);light.position.set(x,y,z);scene.add(light);
 }
 const controls=new OrbitControls(camera,renderer.domElement);
 const render=()=>renderer.render(scene,camera);
 controls.minZoom=.55;controls.maxZoom=7;
 const h=meta.bounds.max[1];
 function resize(){
   const {clientWidth:w,clientHeight:l}=$('stage');
   renderer.setSize(w,l);
   const r=Math.max(h*.565,1.13*l/w);
   camera.left=-(camera.right=r*w/l);
   camera.bottom=-(camera.top=r);
   camera.updateProjectionMatrix();
   render();
 }
 function reset(detail){
   camera.zoom=detail?3.05:1;
   controls.target.set(0,detail?1.19:h*.47,.1);
   camera.position.copy(controls.target).add(new T.Vector3(detail?-3:-4,1.12,["Falcon","Kite","Lark"].includes(code)?1.2:(detail?2.1:3.15)));
   camera.updateProjectionMatrix();controls.update();render();
 }
 new ResizeObserver(resize).observe($("stage"));
 controls.addEventListener("change",render);
 $("home").onclick=()=>reset(false);
 $("hands").onclick=()=>reset(true);
 reset(params.has("detail"));resize();
 return render;
}
async function open(meta,bytes,png,normals){
 const {mesh,geom,indices}=await model(bytes);
 const pos=await unpack(png,meta,3),norm=await unpack(normals,meta,2);
 const attr=geom.attributes;
 const p=attr.position.array,n=attr.normal.array,width=meta.atlas.width;
 const lo=meta.bounds.min, span=meta.bounds.max.map((v,i)=>(v-lo[i])/65535);
 let clip,frame=-1,playing=false;
 const render=view(meta,mesh);
 function animate(i){
   if(i===frame)return;
   frame=i;
   for(let k=0;k<meta.vertices;k++){
     const at=(Math.floor(k/width)*meta.frames+clip.firstFrame+i)*width+k%width;
     for(let c=0;c<3;c++)p[3*k+c]=lo[c]+span[c]*pos[3*at+c];
     let x=norm[2*at]/32767.5-1,y=norm[2*at+1]/32767.5-1;
     const z=1-Math.abs(x)-Math.abs(y);
     if(z<0){x+=x<0?-z:z;y+=y<0?-z:z;}
     const scale=1/Math.sqrt(x*x+y*y+z*z);
     n[k*3]=x*scale;n[k*3+1]=y*scale;n[k*3+2]=z*scale;
   }
   attr.position.needsUpdate=attr.normal.needsUpdate=true;
   $("slider").value=i;
   $("tick").textContent=(i+1)+" / "+clip.frameCount;
   render();
 }
 const labels=['待机','行走','奔跑','攻击','倒地','冲锋','收势'];
 function choose(i,at=0){
   clip=meta.clips[i];frame=-1;
   $("slider").max=clip.frameCount-1;
   Array.from($("clips").children).forEach((btn,j)=>btn.ariaPressed=String(j===i));
   animate(Math.min(clip.frameCount-1,Math.max(0,at)));
 }
 labels.forEach((label,i)=>{
    const b=document.createElement('button');b.textContent=label;
    b.onclick=()=>choose(i);$('clips').append(b);
 });
 $("lod").onchange=()=>{
   const ix=indices[$("lod").selectedIndex];geom.setIndex(ix);
   $("stats").textContent=(ix.count/3).toLocaleString()+" TRI   /   "+meta.fps+" FPS VAT";
   render();
 };
 $("lod").selectedIndex=[1,2,3].includes(+params.get("lod"))?+params.get("lod"):0;
 $("lod").onchange();
 let last=0,delta=0;
 function loop(now){
   if(!playing)return;
   delta+=Math.min(120,now-last)*meta.fps*Number($("speed").value)/1000;last=now;
   const steps=Math.floor(delta);delta-=steps;
   if(steps)animate((frame+steps)%clip.frameCount);
   handle=requestAnimationFrame(loop);
 }
 let handle;
 function pause(){
   playing=false;$("play").textContent="播放";
   cancelAnimationFrame(handle);
 }
 $("play").onclick=()=>{
   if(playing)return pause();
   playing=true;last=performance.now();delta=0;$("play").textContent="暂停";
   handle=requestAnimationFrame(loop);
 };
 $("slider").oninput=()=>{pause();animate(+$("slider").value)};
 for(const [id,d]of [["prev",-1],["next",1]])$(id).onclick=()=>{pause();animate((frame+d+clip.frameCount)%clip.frameCount)};
 const initial=meta.clips.findIndex(c=>c.name===params.get("clip"));
 choose(initial<0?3:initial,parseInt(params.get("frame"),10)||(initial<0?21:0));
 $("loading").hidden=true;
}
window.rider=(...args)=>open(...args).catch(fail);
const script=document.createElement("script");
script.src=code+"Motion.js";script.onerror=fail;
document.body.append(script);

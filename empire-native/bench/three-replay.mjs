// Render-only diagnostic. Both executables consume the same frozen poses and GLBs.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { clone } from 'three/addons/utils/SkeletonUtils.js';

const frame = () => new Promise(resolve=>requestAnimationFrame(resolve));
async function open() {
  const f=await (await fetch('/fixture.json')).json();
  const clock=(1/f.poseInterval), team=[0x4d87c4,0xbf534c,0x77944a,0xc09b38,0x915f9c,0x519c9d];
  const alt=(x,z)=>f.elevation[Math.min(f.height-1,Math.max(0,z))*f.width+Math.min(f.width-1,Math.max(0,x))]*.75;
  const height=(x,z)=>{const i=Math.floor(x-.5),j=Math.floor(z-.5),u=x-.5-i,v=z-.5-j;
    return (alt(i,j)*(1-u)+alt(i+1,j)*u)*(1-v)+(alt(i,j+1)*(1-u)+alt(i+1,j+1)*u)*v;};
  const renderer=new T.WebGLRenderer({antialias:false,powerPreference:'high-performance'});
  renderer.setPixelRatio(1);renderer.setSize(innerWidth,innerHeight);
  document.body.append(renderer.domElement);
  renderer.toneMapping=T.ACESFilmicToneMapping;renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFShadowMap;renderer.shadowMap.autoUpdate=false;
  const scene=new T.Scene();scene.background=new T.Color(0x9ba38b);
  scene.add(new T.HemisphereLight(0xffe5b9,0x687b76,1.35));
  const sun=new T.DirectionalLight(0xffe7be,2.2);sun.castShadow=true;
  sun.target.position.set(f.origin.x+f.path.x*.5,0,f.origin.z+f.path.z*.5);
  sun.position.copy(sun.target.position).add(new T.Vector3(-32,43,22));scene.add(sun,sun.target);
  sun.shadow.mapSize.set(2048,2048);sun.shadow.bias=-.00015;sun.shadow.normalBias=.045;
  Object.assign(sun.shadow.camera,{left:-36,right:36,bottom:-27,top:27,near:.5,far:125});sun.shadow.camera.updateProjectionMatrix();
  const palette={grass:0x87964d,meadow:0xa2a063,forest:0x626e43,dirt:0xa08763,sand:0xb4a176,rock:0x858372,
    shallow_water:0x578788,deep_water:0x335f70,snow:0xc6d1cc};
  const vertices=[],colors=[],indices=[],ink=new T.Color();
  for(let z=0;z<=f.height;z++)for(let x=0;x<=f.width;x++){
    vertices.push(x,height(x,z),z);const type=f.terrain[Math.min(z,f.height-1)*f.width+Math.min(x,f.width-1)];
    ink.setHex(palette[type]??palette.grass).toArray(colors,colors.length);
    if(x<f.width&&z<f.height){const i=z*(f.width+1)+x;indices.push(i,i+f.width+1,i+1,i+1,i+f.width+1,i+f.width+2);}
  }
  const ground=new T.BufferGeometry();
  ground.setAttribute('position',new T.Float32BufferAttribute(vertices,3));ground.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  ground.setIndex(indices);ground.computeVertexNormals();
  const land=new T.Mesh(ground,new T.MeshStandardMaterial({vertexColors:true,roughness:.94}));land.castShadow=land.receiveShadow=true;scene.add(land);
  const draco=new DRACOLoader().setDecoderPath('/assets/draco/').setWorkerLimit(2),loader=new GLTFLoader().setDRACOLoader(draco);
  const models=new Map(await Promise.all(f.models.map(async e=>{
    const gltf=await loader.loadAsync(e.url);gltf.scene.updateMatrixWorld(true);
    const meshes=[];gltf.scene.traverse(o=>{if(o.isMesh)meshes.push(o);});
    return [e.id,{ ...e,...gltf,meshes,skinned:meshes.some(m=>m.isSkinnedMesh||m.morphTargetInfluences) }];
  })));draco.dispose();
  const variants=new Map();
  const mat=(original,color)=>{
    if(Array.isArray(original))return original.map(m=>mat(m,color));
    if(original.name!=='MAT_TEAM_COLOR'||color<0)return original;
    const key=original.uuid+':'+color;
    if(!variants.has(key)){const copy=original.clone();copy.color.setHex(team[color%team.length]);variants.set(key,copy);}
    return variants.get(key);
  };
  const groups=new Map(), actors=[];
  const place=(o,e,s)=>{o.position.set(e.x,height(e.x,e.z),e.z);o.rotation.y=e.yaw;o.scale.setScalar(s);o.updateMatrix();};
  for(const e of f.entities){
    const m=models.get(e.model);
    if(e.kind==='unit'||m.skinned){
      const root=clone(m.scene);place(root,e,m.scale);root.traverse(o=>{if(o.isMesh){o.material=mat(o.material,e.color);o.castShadow=o.receiveShadow=true;}});
      const moving=e.track?.some((v,i)=>i%3!==2&&e.track[i%3]!==v);
      const action=moving?'walk':({attacking:'attack',gathering:'gather',building:'build'}[e.action]??'idle');
      const clip=m.animations.find(a=>a.name.toLowerCase().includes(action))??m.animations[0];
      const mixer=clip&&new T.AnimationMixer(root);mixer?.clipAction(clip).play();
      scene.add(root);actors.push({root,e,mixer});
    }else{
      const key=[e.model,e.color,Math.floor(e.x/24),Math.floor(e.z/24)].join(':');
      if(!groups.has(key))groups.set(key,[]);groups.get(key).push(e);
    }
  }
  const holder=new T.Object3D(),matrix=new T.Matrix4();
  for(const members of groups.values()) {
    const m=models.get(members[0].model);
    for(const piece of m.meshes){
      const instances=new T.InstancedMesh(piece.geometry,mat(piece.material,members[0].color),members.length);
      instances.castShadow=instances.receiveShadow=true;
      members.forEach((e,i)=>{place(holder,e,m.scale);instances.setMatrixAt(i,matrix.multiplyMatrices(holder.matrix,piece.matrixWorld));});
      instances.computeBoundingSphere();scene.add(instances);
    }
  }
  const half=f.path.height/2, aspect=innerWidth/innerHeight;
  const camera=new T.OrthographicCamera(-half*aspect,half*aspect,half,-half,.1,200);
  let shadowSlot=-1;
  function draw(t,force=false){
    const start=performance.now(),phase=t%f.path.seconds,p=(1-Math.cos(phase*Math.PI*2/f.path.seconds))/2;
    const x=f.origin.x+f.path.x*p,z=f.origin.z+f.path.z*p,y=height(x,z);
    camera.position.set(x+34,y+37,z+34);camera.lookAt(x,y,z);
    for(const {root,e,mixer} of actors){
      if(e.track){const sample=phase*clock,step=Math.floor(sample)*3,next=Math.min(step+3,e.track.length-3),frac=sample%1;
        const x=e.track[step]+(e.track[next]-e.track[step])*frac,z=e.track[step+1]+(e.track[next+1]-e.track[step+1])*frac;
        const d=e.track[next+2]-e.track[step+2];root.position.set(x,height(x,z),z);root.rotation.y=e.track[step+2]+Math.atan2(Math.sin(d),Math.cos(d))*frac;}
      mixer?.setTime(t+e.id%37/37);
    }
    const slot=Math.floor(t*8);
    renderer.shadowMap.needsUpdate=force||slot!==shadowSlot;shadowSlot=slot;
    renderer.render(scene,camera);return performance.now()-start;
  }
  const gl=renderer.getContext(),info=gl.getExtension('WEBGL_debug_renderer_info');
  return {meta:{adapter:info&&gl.getParameter(info.UNMASKED_RENDERER_WEBGL),initialHash:f.stateHash,entities:f.entities.length,
    models:f.models.length,buffer:[renderer.domElement.width,renderer.domElement.height],three:T.REVISION,shadowMap:2048,
    note:'Three WebGLRenderer with captured model cohort, baked extras, sampled poses and simple terrain. No live Worker, fog or HUD.'},
    async warm(){for(let i=0;i<16;i++){await frame();draw(i*.5,true);}gl.finish();},
    async picture(t){await frame();draw(t,true);gl.finish();},
    async measure(){let start,prev;const frames=[];shadowSlot=-1;for(;;){const now=await frame();start??=now;const phase=(now-start)/1000;
      if(phase>f.path.seconds)break;const cpuMs=draw(phase);
      frames.push({phase,frameMs:prev===undefined?null:now-prev,cpuMs});prev=now;}return frames;}
  };
}
globalThis.replay=open();

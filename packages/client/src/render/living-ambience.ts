import * as THREE from 'three';
import { FogState, type EntityDef, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import { isModelMesh } from '../assets/model-nodes.js';
import { VfxSystem } from './vfx-system.js';
import { isTreeResource, type Biome } from './cultural-scenery.js';
import { hasAmbientParticles } from './sunlight-atmosphere.js';
import { NeighborhoodProps } from './neighborhood-props.js';

// The lifecycle still drives its fire and damage effects. Everyday hearths share the plume draw below.
export class TownVfx extends VfxSystem {
  override spawnSmokePuff(x: number, y: number, z: number, kind: Parameters<VfxSystem['spawnSmokePuff']>[3], dx = 0, dz = 0): void {
    if (kind !== 'hearth') super.spawnSmokePuff(x, y, z, kind, dx, dz);
  }
}

interface TownNode { entity: EntityRenderState; root: THREE.Group; model: THREE.Group; modelHeight: number; inView?: boolean }
interface Outlet { source: THREE.Object3D; local: THREE.Vector3 }
interface Hearth extends Outlet { node: TownNode; seed: number; forge: boolean }
const hearths = new Set(['town_center', 'house', 'blacksmith', 'arsenal', 'steam_foundry', 'siege_workshop']);
const tau = 2 * Math.PI;
function phase(id: number): number {
  let n = Math.imul(id ^ (id >>> 16), 0x21f0aaad);
  n = Math.imul(n ^ (n >>> 15), 0x735a2d97);
  return ((n ^ (n >>> 15)) >>> 0) / 4294967296;
}

// The workshops bake their masonry into one PBR mesh. The top of one contiguous
// chimney cap locates its mouth even when there are two equally tall flues.
const roofPoints = new WeakMap<THREE.BufferGeometry, THREE.Vector3>();
function capOf(geometry: THREE.BufferGeometry): THREE.Vector3 {
  const cached = roofPoints.get(geometry);
  if (cached) return cached;
  const pos = geometry.getAttribute('position'), normal = geometry.getAttribute('normal');
  let top = -Infinity;
  for (let i = 0; i < pos.count; i++) if (!normal || normal.getY(i) > .65) top = Math.max(top, pos.getY(i));
  let firstX = 0, firstZ = 0, count = 0;
  const cap = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    if (pos.getY(i) < top - .025 || (normal && normal.getY(i) <= .65)) continue;
    const x = pos.getX(i), z = pos.getZ(i);
    if (!count) { firstX = x; firstZ = z; }
    if ((x-firstX)**2 + (z-firstZ)**2 > .48**2) continue;
    cap.x += x; cap.z += z; count++;
  }
  if (count) cap.set(cap.x/count, top + .025, cap.z/count);
  roofPoints.set(geometry, cap);
  return cap;
}

function outletOf(node: TownNode): Outlet {
  node.model.updateWorldMatrix(true, true);
  const socket = node.model.getObjectByName('SOCKET_SMOKE') ?? node.model.getObjectByName('SOCKET_FIRE_01');
  const sample = new THREE.Vector3(), fallback = node.root.getWorldPosition(new THREE.Vector3());
  if (socket && socket.getWorldPosition(sample).y - fallback.y > .55 * node.modelHeight) {
    return { source: socket, local: new THREE.Vector3() };
  }
  fallback.y += node.modelHeight;
  let highest = -Infinity, source: THREE.Object3D = node.model, local = node.model.worldToLocal(fallback);
  node.model.traverse(part => {
    if (!isModelMesh(part) || part.name === 'BuildingShadowProxy' || Array.isArray(part.material) || part.material.transparent ||
        /TEAM_COLOR|window|glass|flame|gilt/i.test(part.material.name)) return;
    const cap = capOf(part.geometry);
    sample.copy(cap).applyMatrix4(part.matrixWorld);
    if (sample.y > highest) { highest = sample.y; local = cap; source = part; }
  });
  return { source, local };
}

const fogTest = `
  uniform sampler2D vision;
  bool known(vec2 ground, int channel) {
    ivec2 cell = ivec2(floor(ground)), size = textureSize(vision,0);
    if (any(lessThan(cell,ivec2(0))) || any(greaterThanEqual(cell,size))) return false;
    return texelFetch(vision,cell,0)[channel] > .9;
  }`;
const output = '\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n';

function swallowGeometry(): THREE.BufferGeometry {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    0,.015,.21, -.052,0,.045, .052,0,.045, 0,0,-.16, -.075,0,-.20, .075,0,-.20,
    -.24,.025,.095, -.50,.044,-.005, -.24,.005,-.075, .24,.025,.095, .50,.044,-.005, .24,.005,-.075,
  ],3));
  geo.setIndex([0,1,2, 1,3,2, 1,4,3, 2,3,5, 1,6,8, 6,7,8, 2,11,9, 9,11,10]);
  geo.setAttribute('groundShift',new THREE.InstancedBufferAttribute(new Float32Array(8*3),3).setUsage(THREE.DynamicDrawUsage));
  return geo;
}

const laneCapacity = 160;
function laneGeometry(): THREE.BufferGeometry {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([-.5,0,-.5, -.5,0,.5, .5,0,.5, .5,0,-.5],3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([-.5,-.5, -.5,.5, .5,.5, .5,-.5],2));
  geo.setIndex([0,1,2,0,2,3]);
  geo.setAttribute('cornerY',new THREE.InstancedBufferAttribute(new Float32Array(laneCapacity*4),4).setUsage(THREE.DynamicDrawUsage));
  // Start distance, remaining distance, and paving type for this terrain segment.
  geo.setAttribute('laneRun', new THREE.InstancedBufferAttribute(new Float32Array(laneCapacity*3),3).setUsage(THREE.DynamicDrawUsage));
  return geo;
}

function laneMaterial(vision: THREE.DataTexture): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name: 'Weathered town paths', uniforms: { vision: { value: vision } },
    transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
    // Glaze the lit ground so shadow, terrain grain and seasonal colour survive through the path.
    blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, toneMapped: false,
    vertexShader: `attribute vec3 laneRun; attribute vec4 cornerY;
      varying vec2 ground, course, ends; varying float side, mode;
      void main() {
        vec4 world = instanceMatrix * vec4(position,1.);
        world.y = mix(mix(cornerY.x,cornerY.y,uv.y+.5),mix(cornerY.w,cornerY.z,uv.y+.5),uv.x+.5);
        ground = world.xz;
        vec2 right = normalize(instanceMatrix[0].xz), forward = normalize(instanceMatrix[2].xz);
        course = vec2(dot(ground,right),dot(ground,forward));
        float depth = length(instanceMatrix[2].xz);
        ends = laneRun.xy + vec2(uv.y,-uv.y)*depth;
        side = uv.x; mode = laneRun.z;
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: `${fogTest}
      varying vec2 ground, course, ends; varying float side, mode;
      float hash(vec2 p) {
        vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
        q += dot(q,q.yzx+33.33);
        return fract((q.x+q.y)*q.z);
      }
      float noiseAt(vec2 p) {
        vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
        return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
      }
      void main() {
        if (!known(ground,1)) discard;
        float drift = noiseAt(course*vec2(.66,.48));
        float wear = noiseAt(ground*2.6 + (drift-.5)*1.8);
        float grit = mix(noiseAt(ground*13.),.5,smoothstep(.18,.74,13.*max(fwidth(ground.x),fwidth(ground.y))));
        float edge = .5-abs(side);
        float shoulder = smoothstep(.035,.28,edge+.25*(wear-.55)+.18*(drift-.5));
        float weeds = (1.-smoothstep(.06,.30,edge))*smoothstep(.48,.78,wear+.24*(grit-.5));
        float cap = smoothstep(.0,.48,min(ends.x,ends.y)+.21*(wear-.5));
        float alpha = shoulder*smoothstep(0.,.09,edge)*cap*(.83+.12*wear)*(1.-.78*weeds);
        if (alpha < .005) discard;
        // These are multipliers on the lit ground. Dry sand lifts the red channel
        // out of green turf while the soil grain and cast shadows stay visible.
        vec3 mud = mix(vec3(1.24,.83,.64),vec3(1.74,1.12,.80),wear);
        float tread = 1.-smoothstep(.07,.26,abs(side-(drift-.5)*.17));
        vec3 pigment;
        if (mode < 3.5) {
          vec2 p = course*vec2(3.7,4.6) + vec2(.16,-.11)*(wear-.5);
          p.x += .5*mod(floor(p.y),2.);
          vec2 cell = floor(p), q = abs(fract(p)-.5);
          float aa = clamp(max(fwidth(course.x)*3.7,fwidth(course.y)*4.6),.014,.19);
          float bevel = 1.-smoothstep(.39-aa,.48+aa,pow(dot(q*q,q*q),.25));
          vec3 stone = mix(vec3(1.29,1.07,.91),vec3(1.65,1.36,1.18),hash(cell));
          float exposed = smoothstep(.28,.78,wear+.24*(hash(cell)-.5));
          pigment = mix(mud,stone,bevel*(.20+.64*exposed));
        } else {
          pigment = mix(mud,vec3(1.62,1.30,1.08),.55*smoothstep(.68,.87,grit));
        }
        gl_FragColor = vec4(pigment*(1.-.20*tread)*alpha,alpha);
      }`,
  });
}

// Six quads per chimney share one instance transform. Five wisps and a forge cinder
// have continuous phases; changing production weight never jumps a wisp up the stack.
function plumeGeometry(): THREE.BufferGeometry {
  const positions: number[] = [], layers: number[] = [], indices: number[] = [];
  for (let i = 0; i < 6; i++) {
    positions.push(-1,-1,0, 1,-1,0, 1,1,0, -1,1,0);
    layers.push(i,i,i,i);
    const a = 4*i; indices.push(a,a+1,a+2, a,a+2,a+3);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions,3));
  geo.setAttribute('puff', new THREE.Float32BufferAttribute(layers,1));
  geo.setIndex(indices);
  return geo;
}

/** Four petals per nearby tree, animated by the shared game clock in a single draw. */
class SakuraPetals {
  private readonly trees = new Map<THREE.Group,TownNode>();
  private readonly slots: TownNode[] = [];
  private readonly matrix = new THREE.Matrix4();
  private readonly petals: THREE.InstancedMesh<THREE.BufferGeometry,THREE.ShaderMaterial>;

  constructor(scene: THREE.Scene, clock: THREE.IUniform<number>, vision: THREE.DataTexture) {
    const pos: number[] = [], phases: number[] = [], indices: number[] = [];
    for (let i=0; i<4; i++) {
      const k=i*5;
      pos.push(0,-1,0, .66,.14,0, .42,.87,0, -.28,.71,0, -.64,.04,0);
      phases.push(i,i,i,i,i); indices.push(k,k+1,k+2, k,k+2,k+3, k,k+3,k+4);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
    geo.setAttribute('petal',new THREE.Float32BufferAttribute(phases,1));
    geo.setIndex(indices);
    const ink = new THREE.ShaderMaterial({ transparent:true, depthWrite:false, side:THREE.DoubleSide,
      uniforms:{ time:clock, vision:{value:vision} },
      vertexShader:`${fogTest} uniform float time; attribute float petal;
        varying float alpha, dye;
        void main(){
          vec3 base=instanceMatrix[3].xyz;
          float seed=fract(instanceMatrix[0][0]+petal*.618034);
          float life=fract(time*(.16+.045*seed)+seed);
          float a=6.283*seed, spin=time*(1.45+seed)+a;
          float h=instanceMatrix[1][1]*(.82+.13*sin(a));
          vec3 p=base+vec3(.71*cos(a)+life*.85+.22*sin(spin+life*2.),h*(1.-life)+.05,
                          .66*sin(a)+.26*sin(life*4.+a));
          vec2 blade=position.xy*vec2(.058*(.3+.7*abs(cos(spin))),.072);
          float tilt=.85*sin(spin*.72); blade=mat2(cos(tilt),sin(tilt),-sin(tilt),cos(tilt))*blade;
          vec4 eye=viewMatrix*vec4(p,1.); eye.xy+=blade;
          vec3 look=vec3(viewMatrix[0][2],viewMatrix[1][2],viewMatrix[2][2]);
          vec2 below=p.xz-look.xz*((p.y-base.y)/max(.16,look.y));
          if(!known(base.xz,2)||!known(p.xz,2)||!known(below,2)) {gl_Position=vec4(2.,2.,2.,1.);return;}
          alpha=smoothstep(0.,.10,life)*(1.-smoothstep(.85,1.,life)); dye=seed;
          gl_Position=projectionMatrix*eye;
        }`,
      fragmentShader:`varying float alpha,dye;
        void main(){
          gl_FragColor=vec4(mix(vec3(.98,.56,.64),vec3(1.,.92,.85),dye),alpha*.91);${output}}` });
    ink.forceSinglePass = true;
    this.petals = new THREE.InstancedMesh(geo,ink,64);
    this.petals.name='Drifting sakura petals';
    this.petals.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.petals.frustumCulled=this.petals.visible=false;
    scene.add(this.petals);
  }
  track(node: TownNode): void { this.trees.set(node.root,node); }
  remove(root: THREE.Group): void { this.trees.delete(root); }
  frame(fog: Uint8Array, width: number, enabled: boolean): void {
    if (!enabled) { this.petals.visible = false; return; }
    let count=0, changed=false;
    for (const node of this.trees.values()) {
      if (!node.root.visible || node.inView === false || node.entity.resourceFelled) continue;
      const {x,y,z} = node.root.position;
      if (fog[Math.floor(z)*width+Math.floor(x)] !== FogState.VISIBLE) continue;
      if (this.slots[count] !== node) {
        this.matrix.makeScale(phase(node.entity.id),node.modelHeight,1).setPosition(x,y,z);
        this.petals.setMatrixAt(count,this.matrix);
        this.petals.instanceMatrix.addUpdateRange(count*16,16);
        this.slots[count]=node; changed=true;
      }
      if (++count === this.petals.instanceMatrix.count) break;
    }
    this.slots.length=this.petals.count=count;
    this.petals.visible=count>0;
    if (changed) this.petals.instanceMatrix.needsUpdate=true;
  }
  dispose(): void {
    this.trees.clear(); this.slots.length=0;
    this.petals.removeFromParent(); this.petals.dispose(); this.petals.geometry.dispose(); this.petals.material.dispose();
  }
}

interface StreetSite {
  node: TownNode;
  inner: boolean;
  endpoint: boolean;
  blocking: boolean;
  gate: boolean;
  yaw: number;
  ready: boolean;
  alive: boolean;
  halfX: number;
  halfZ: number;
}
interface PavingPiece {
  x: number; z: number;
  heights: readonly [number, number, number, number];
}
interface Street {
  inner: boolean; length: number; width: number; angle: number;
  bounds: THREE.Sphere; pieces: PavingPiece[];
}
const innerTown = new Set(['town_center','house','market','mill','blacksmith']);
const outerTown = new Set(['farm','mining_camp','lumber_camp','siege_workshop','arsenal','steam_foundry']);
const cellKey = (x: number, z: number) => Math.floor(x/10) + 1024*Math.floor(z/10);

function bucketSite(buckets: Map<number,StreetSite[]>, key: number, site: StreetSite): void {
  const items = buckets.get(key);
  if (items) items.push(site); else buckets.set(key,[site]);
}

class TownStreets {
  private readonly sites = new Map<THREE.Group,StreetSite>();
  private readonly routes: Street[] = [];
  private dirty = true;
  private readonly folk: THREE.InstancedMesh;
  private readonly lanes: THREE.InstancedMesh<THREE.BufferGeometry,THREE.ShaderMaterial>;
  private readonly matrix = new THREE.Matrix4();
  private readonly scale = new THREE.Vector3();
  private next = -1;
  private fogVersion = -1;
  private tick = -1;

  constructor(scene: THREE.Scene, private readonly map: MapDocument, private readonly terrain: TerrainRig, birdInk: THREE.ShaderMaterial) {
    // Retain the named instance slots for the future skinned crowd.
    this.folk = new THREE.InstancedMesh(new THREE.BufferGeometry(),birdInk,48);
    this.folk.name = 'streetFolk';
    this.folk.visible = false;
    this.folk.count = 0;
    this.lanes = new THREE.InstancedMesh(laneGeometry(),laneMaterial(terrain.fogTexture),laneCapacity);
    this.lanes.name = 'townLanes';
    this.lanes.frustumCulled = false;
    this.lanes.count = 0;
    this.lanes.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    // Keep the empty lane batch mounted for the opening scene's compile pass.
    scene.add(this.folk,this.lanes);
  }

  sync(tick: number): void {
    if (tick < this.tick) this.next = -1;
    this.tick = tick;
  }

  track(node: TownNode, def?: EntityDef): void {
    const e = node.entity;
    if (e.kind !== 'building') return;
    const gate = !!def?.footprint.isGate;
    const inner = innerTown.has(e.defId) || !!def?.tags.some(t => innerTown.has(t));
    const outer = outerTown.has(e.defId) || !!def?.tags.some(t => t === 'drop_off' || t === 'farm' || t === 'siege_production');
    const endpoint = e.ownerId >= 0 && (inner || outer || gate);
    // A walkable crop still owns its planted bed. Keep unrelated cart lanes out of the furrows.
    const blocking = !gate && ((def?.footprint.blocksMovement ?? true) || e.defId === 'farm' || !!def?.tags.includes('farm'));
    if (!endpoint && !blocking) return;
    this.sites.set(node.root, {node, inner, endpoint, blocking, gate, yaw:node.model.rotation.y, ready:false, alive:false,
      halfX:(e.footprintTilesX ?? def?.footprint.tilesX ?? 1)/2,
      halfZ:(e.footprintTilesY ?? def?.footprint.tilesY ?? 1)/2});
    this.dirty = true;
  }

  remove(root: THREE.Group): void { if (this.sites.delete(root)) this.dirty = true; }

  private rebuild(): void {
    this.routes.length = 0;
    const towns = new Map<number,StreetSite[]>(), blockers = new Map<number,StreetSite[]>();
    for (const site of this.sites.values()) {
      const p = site.node.root.position;
      if (site.ready && !site.gate) bucketSite(towns,cellKey(p.x,p.z),site);
      if (!site.blocking || !site.alive) continue;
      // Index the entire footprint, including hostile and unfinished buildings.
      for (let z=Math.floor((p.z-site.halfZ)/10); z<=Math.floor((p.z+site.halfZ)/10); z++)
        for (let x=Math.floor((p.x-site.halfX)/10); x<=Math.floor((p.x+site.halfX)/10); x++)
          bucketSite(blockers,x+1024*z,site);
    }
    const edges = new Set<string>();
    // Put threshold-to-road links first so the busy market can keep its apron at the batch cap.
    for (const site of this.sites.values()) if (site.ready) {
      const id = site.node.entity.defId;
      if (site.gate || id === 'house' || id === 'mill' || id === 'market') {
        this.linkEntrance(site, 1, blockers);
        if (site.gate) this.linkEntrance(site, -1, blockers);
      }
    }
    for (const site of this.sites.values()) if (site.ready) {
      if (site.gate) continue;
      const pos=site.node.root.position, owner=site.node.entity.ownerId, key=cellKey(pos.x,pos.z);
      const nearby: {site:StreetSite;d:number}[]=[];
      for (let dz=-1;dz<=1;dz++) for (let dx=-1;dx<=1;dx++) {
        for (const other of towns.get(key+dx+dz*1024) ?? []) {
          if (other===site || other.node.entity.ownerId!==owner) continue;
          const {x,z}=other.node.root.position, d=(x-pos.x)**2+(z-pos.z)**2;
          if (d>=9 && d<=81) nearby.push({site:other,d});
        }
      }
      nearby.sort((a,b)=>a.d-b.d || a.site.node.entity.id-b.site.node.entity.id);
      let linked = 0;
      for (const {site: other, d} of nearby) {
        const a=site.node.entity.id,b=other.node.entity.id;
        const key=Math.min(a,b)+'/'+Math.max(a,b);
        if (edges.has(key)) { if (++linked === 2) break; continue; }
        if (this.addRoute(site,other,Math.sqrt(d),blockers)) {
          edges.add(key);
          if (++linked === 2) break;
        }
      }
    }
    this.dirty=false;
  }

  private linkEntrance(site: StreetSite, sign: number, blockers: ReadonlyMap<number, StreetSite[]>): void {
    // The front of the Y-up buildings is local +Z. Keep the paved approach in front of the door.
    const fx = sign*Math.sin(site.yaw), fz = sign*Math.cos(site.yaw);
    const width = site.gate ? .92 : site.node.entity.defId === 'market' ? 1.58 : site.node.entity.defId === 'mill' ? 1.22 : .94;
    const p = site.node.root.position;
    const reach = Math.min(site.halfX/Math.abs(fx),site.halfZ/Math.abs(fz)) + .04;
    const ax = p.x + reach*fx, az = p.z + reach*fz;
    let bx = ax, bz = az, best = Infinity;
    for (let z=Math.max(0,Math.floor(az-4)); z<=Math.min(this.map.height-1,Math.floor(az+4)); z++) {
      for (let x=Math.max(0,Math.floor(ax-4)); x<=Math.min(this.map.width-1,Math.floor(ax+4)); x++) {
        if (this.map.terrain[z*this.map.width+x] !== 'dirt') continue;
        const dx = x+.5-ax, dz = z+.5-az, advance = dx*fx+dz*fz, sideways = dx*fz-dz*fx;
        if (advance < .55 || Math.abs(sideways) > .65*advance || dx*dx+dz*dz > 16) continue;
        const cost = dx*dx+dz*dz+2*sideways*sideways;
        if (cost < best) { best=cost; bx=x+.5; bz=z+.5; }
      }
    }
    if (best === Infinity) return;
    const length=Math.hypot(bx-ax,bz-az);
    this.layStrip(ax,az,(bx-ax)/length,(bz-az)/length,length,width,false,blockers,site);
  }

  private addRoute(a: StreetSite, b: StreetSite, distance: number, blockers: ReadonlyMap<number,StreetSite[]>): boolean {
    const from = a.node.root.position, to = b.node.root.position;
    const ux = (to.x-from.x)/distance, uz = (to.z-from.z)/distance;
    const inner = a.inner && b.inner, width = inner ? .91 : 1.08, hw = width/2;
    const margin = (s: StreetSite) => .06 + Math.min((s.halfX+hw*Math.abs(uz))/Math.abs(ux),
      (s.halfZ+hw*Math.abs(ux))/Math.abs(uz));
    const start = margin(a), length = distance-start-margin(b);
    if (length < .35) return false;
    return this.layStrip(from.x+ux*start,from.z+uz*start,ux,uz,length,width,inner,blockers,a,b);
  }

  private layStrip(ax:number, az:number, ux:number, uz:number, length:number, width:number, inner:boolean,
    blockers: ReadonlyMap<number,StreetSite[]>, a:StreetSite, b?:StreetSite): boolean {
    const hw=width/2, mx=ax+ux*length/2, mz=az+uz*length/2;
    const halfX=Math.abs(ux)*length/2+Math.abs(uz)*hw, halfZ=Math.abs(uz)*length/2+Math.abs(ux)*hw;
    // Separating-axis test of the entire paved strip against each footprint. Even a
    // corner between two terrain samples blocks the route.
    for (let z=Math.floor((mz-halfZ)/10); z<=Math.floor((mz+halfZ)/10); z++) {
      for (let x=Math.floor((mx-halfX)/10); x<=Math.floor((mx+halfX)/10); x++) {
        for (const site of blockers.get(x+1024*z) ?? []) {
          if (site===a || site===b) continue;
          const dx=site.node.root.position.x-mx, dz=site.node.root.position.z-mz;
          if (Math.abs(dx)<=halfX+site.halfX && Math.abs(dz)<=halfZ+site.halfZ &&
              Math.abs(dx*ux+dz*uz)<=length/2+site.halfX*Math.abs(ux)+site.halfZ*Math.abs(uz) &&
              Math.abs(dx*uz-dz*ux)<=hw+site.halfX*Math.abs(uz)+site.halfZ*Math.abs(ux)) return false;
        }
      }
    }
    const count=Math.ceil(length/.65), depth=length/count, height=this.terrain.getHeightAtWorld;
    const crossSection=(s:number) => {
      const x=ax+ux*s, z=az+uz*s;
      return [height(x-uz*hw,z+ux*hw)+.018,height(x+uz*hw,z-ux*hw)+.018] as const;
    };
    const pieces: PavingPiece[]=[];
    let near=crossSection(0);
    for (let i=0;i<count;i++) {
      const s=(i+.5)*depth, x=ax+ux*s, z=az+uz*s;
      const tile=this.map.terrain[Math.floor(z)*this.map.width+Math.floor(x)];
      if (x<0||z<0||x>=this.map.width||z>=this.map.height||tile==='deep_water'||tile==='shallow_water') return false;
      const far=crossSection((i+1)*depth);
      pieces.push({x,z,heights:[near[0],far[0],far[1],near[1]]});
      near=far;
    }
    this.routes.push({inner,width,length,angle:Math.atan2(ux,uz),pieces,
      bounds:new THREE.Sphere(new THREE.Vector3(mx,height(mx,mz),mz),length/2+1.4)});
    return true;
  }

  frame(time:number, fog:Uint8Array, frustum:THREE.Frustum): void {
    this.folk.count = 0;
    const version=this.terrain.fogTexture.version;
    if (time<this.next && version===this.fogVersion && !this.dirty) return;
    this.next=time+.10; this.fogVersion=version;
    for (const site of this.sites.values()) {
      const e=site.node.entity;
      const alive=e.action!=='dead' && e.hp>0, ready=site.endpoint && alive && (e.constructionProgress ?? 1)>=1;
      const yaw = site.node.model.rotation.y;
      if (alive!==site.alive || ready!==site.ready || (ready && yaw!==site.yaw)) {
        site.alive=alive; site.ready=ready; site.yaw=yaw; this.dirty=true;
      }
    }
    if (this.dirty) this.rebuild();
    const matrices=this.lanes.instanceMatrix, geo=this.lanes.geometry;
    const run=geo.getAttribute('laneRun') as THREE.InstancedBufferAttribute;
    const heights=geo.getAttribute('cornerY') as THREE.InstancedBufferAttribute;
    let slot=0;
    for (const r of this.routes) {
      if (!frustum.intersectsSphere(r.bounds) || slot+r.pieces.length>laneCapacity) continue;
      const depth=r.length/r.pieces.length, mode=r.inner?3:4;
      for (const [i,p] of r.pieces.entries()) {
        if (!fog[Math.floor(p.z)*this.map.width+Math.floor(p.x)]) continue;
        this.matrix.makeRotationY(r.angle).scale(this.scale.set(r.width,1,depth)).setPosition(p.x,0,p.z);
        if (this.matrix.elements.some((v,k)=>matrices.array[slot*16+k]!==Math.fround(v))) {
          this.lanes.setMatrixAt(slot,this.matrix); matrices.addUpdateRange(slot*16,16); matrices.needsUpdate=true;
        }
        const along=Math.fround((i+.5)*depth), left=Math.fround(r.length-(i+.5)*depth);
        if (run.getX(slot)!==along || run.getY(slot)!==left || run.getZ(slot)!==mode) {
          run.setXYZ(slot,along,left,mode); run.addUpdateRange(slot*3,3); run.needsUpdate=true;
        }
        if (p.heights.some((v,k)=>heights.array[slot*4+k]!==Math.fround(v))) {
          heights.setXYZW(slot,...p.heights); heights.addUpdateRange(slot*4,4); heights.needsUpdate=true;
        }
        slot++;
      }
    }
    this.lanes.count=slot;
  }

  dispose(): void {
    this.sites.clear(); this.routes.length=0;
    this.lanes.material.dispose();
    for (const mesh of [this.folk,this.lanes]) { mesh.removeFromParent(); mesh.dispose(); mesh.geometry.dispose(); }
  }
}
export class LivingAmbience {
  private readonly outlets = new Map<string, { path: number[]; local: THREE.Vector3 }>();
  private readonly petals?: SakuraPetals;
  private readonly towns = new Map<THREE.Group,Hearth>();
  private readonly birds: THREE.InstancedMesh;
  private readonly streets: TownStreets;
  private readonly props: NeighborhoodProps;
  private smoke: THREE.InstancedMesh;
  private readonly roosts: THREE.Vector3[] = [];
  private readonly clock = { value: 0 };
  private readonly stamp = new THREE.Matrix4();
  private readonly sample = new THREE.Vector3();
  private readonly bounds = new THREE.Sphere(new THREE.Vector3(), 1.8);
  private readonly birdGround = Array.from({ length: 8 }, () => ({ x: NaN, z: NaN, dx: NaN, dz: NaN, drop: 0 }));
  private nextSmokeCheck = 0;
  private smokeFogVersion = -1;

  constructor(private readonly scene: THREE.Scene, private readonly map: MapDocument, private readonly terrain: TerrainRig, biome?: Biome) {
    this.props = new NeighborhoodProps(scene,map,terrain);
    if (biome === 'japanese_sakura') this.petals = new SakuraPetals(scene,this.clock,terrain.fogTexture);
    const uniforms = { time: this.clock, vision: { value: terrain.fogTexture } };
    const birdInk = new THREE.ShaderMaterial({ uniforms, side: THREE.DoubleSide,
      vertexShader: `attribute vec3 groundShift; uniform float time; varying vec2 ground, below; varying vec3 dye;
        void main(){vec3 p=position; float beat=time*8.1 + 52.*length(instanceMatrix[0].xyz);
          float glide=smoothstep(-.4,.7,sin(.14*beat)), wing=abs(p.x)*2.;
          p.y += wing*(.035 + .15*glide*sin(beat)); p.z -= wing*.045*glide*cos(beat);
          dye=mix(vec3(.078,.073,.061),vec3(.13,.145,.156),wing);
          vec4 world=instanceMatrix*vec4(p,1.); ground=world.xz; below=ground+groundShift.xy;
          gl_Position=projectionMatrix*viewMatrix*world;}`,
      fragmentShader: `${fogTest} varying vec2 ground, below; varying vec3 dye;
        void main(){if(!known(ground,1)||!known(below,1)) discard;
          gl_FragColor=vec4(dye,1.);${output}}` });
    this.birds = new THREE.InstancedMesh(swallowGeometry(),birdInk,8);
    this.streets = new TownStreets(scene,map,terrain,birdInk);
    this.birds.name = 'Circling swallows';

    const smokeInk = new THREE.ShaderMaterial({ uniforms, transparent:true, depthWrite:false,
      vertexShader: `attribute float puff; attribute vec3 plume; uniform float time;
        varying vec2 uvP,ground; varying float life,alpha,ember,phase;
        void main(){uvP=position.xy; ember=step(4.5,puff); phase=plume.x*6.283 + puff*1.71;
          life=fract(time*(.32 + plume.x*.048) + plume.x + puff*.193);
          float rise=life*(1.02+.18*plume.x); vec3 center=instanceMatrix[3].xyz;
          center += vec3(.48*life*life+.076*sin(phase+5.*life)*life,rise,.23*life*life+.047*cos(phase+7.*life)*life);
          float radius=mix(.082+.205*life,.014,ember);
          vec2 quad=position.xy*radius*vec2(1.14,1.); vec4 eye=viewMatrix*vec4(center,1.);
          eye.xy+=quad; ground=center.xz+vec2(viewMatrix[0][0],viewMatrix[2][0])*quad.x+vec2(viewMatrix[0][1],viewMatrix[2][1])*quad.y;
          alpha=mix(.19 + .35*plume.y,.85*plume.z*smoothstep(.42,.78,sin(.69*time+phase)),ember);
          gl_Position=projectionMatrix*eye;}`,
      fragmentShader: `${fogTest} varying vec2 uvP,ground; varying float life,alpha,ember,phase;
        void main(){if(!known(ground,2)) discard; vec2 q=uvP;
          q.x+=.14*sin(4.4*q.y+phase+2.*life); float soft=1.-smoothstep(.04,1.,dot(q,q));
          float a=alpha*soft*smoothstep(.0,.16,life)*(1.-smoothstep(.36,1.,life));
          gl_FragColor=vec4(mix(vec3(.70,.655,.56),vec3(1.65,.63,.12),ember),a);${output}}` });
    this.smoke = this.makeSmoke(plumeGeometry(),smokeInk,16);
    this.birds.frustumCulled = false;
    this.birds.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.birds.count = 0;
    this.scene.add(this.birds,this.smoke);
    // Two small resident flights. Choose actual forest and river sites, closest to the
    // starting town and central valley respectively; camera motion cannot move a flock.
    const start = map.playerStarts[0];
    this.addRoost(start?.tileX ?? map.width/2,start?.tileY ?? map.height/2,false);
    this.addRoost(map.width/2,map.height/2,true);
  }

  private addRoost(x: number, z: number, river: boolean): void {
    let best = Infinity, cx = 0, cz = 0;
    const visit = (tx: number, tz: number) => {
      const first = this.roosts[0];
      if (first && (tx-first.x)**2 + (tz-first.z)**2 < 78) return;
      const d = (tx-x)**2 + (tz-z)**2;
      if (d < best) { best = d; cx = tx; cz = tz; }
    };
    if (river) for (let i = 0; i < this.map.terrain.length; i++) {
      if (this.map.terrain[i] === 'shallow_water') visit(i % this.map.width + .5, Math.floor(i / this.map.width) + .5);
    }
    if (!Number.isFinite(best)) for (const p of this.map.placements) {
      if (isTreeResource(p.defId)) visit(p.tileX + .5, p.tileY + .5);
    }
    if (!Number.isFinite(best)) return;
    // A level flight clears the highest terrain vertex under its entire ellipse.
    let peak = 0;
    for (let dz = -3; dz <= 3; dz++) for (let dx = -4; dx <= 4; dx++) {
      peak = Math.max(peak, this.terrain.getHeightAtWorld(Math.floor(cx)+dx, Math.floor(cz)+dz));
    }
    this.roosts.push(new THREE.Vector3(cx, peak + 2.9, cz));
  }

  private makeSmoke(geo: THREE.BufferGeometry, ink: THREE.Material, count: number): THREE.InstancedMesh {
    geo.setAttribute('plume', new THREE.InstancedBufferAttribute(new Float32Array(3*count), 3).setUsage(THREE.DynamicDrawUsage));
    const mesh = new THREE.InstancedMesh(geo, ink, count);
    mesh.name = 'Chimney wisps';
    mesh.frustumCulled = false;
    mesh.renderOrder = 5;
    mesh.count = 0;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    return mesh;
  }

  syncTown(snapshot: Pick<RenderSnapshot, 'tick' | 'players' | 'events'>): void { this.streets.sync(snapshot.tick); }

  track(node: TownNode, def?: EntityDef): void {
    this.streets.track(node, def);
    this.props.track(node,def);
    const id = node.entity.defId;
    if (id === 'sakura_tree') this.petals?.track(node);
    if (!hearths.has(id)) return;
    this.nextSmokeCheck = 0;
    this.towns.set(node.root, { node, ...this.findOutlet(node), seed: phase(node.entity.id), forge: id === 'blacksmith' || id === 'arsenal' || id === 'steam_foundry' || id === 'siege_workshop' });
    if (this.towns.size <= this.smoke.instanceMatrix.count) return;
    const old = this.smoke;
    this.smoke = this.makeSmoke(plumeGeometry(), old.material as THREE.Material, old.instanceMatrix.count*2);
    this.scene.add(this.smoke);
    old.removeFromParent(); old.dispose(); old.geometry.dispose();
  }
  private findOutlet(node: TownNode): Outlet {
    const id: string | undefined = node.model.userData.assetModelId;
    const cached = id ? this.outlets.get(id) : undefined;
    if (cached) {
      let part: THREE.Object3D = node.model;
      for (const index of cached.path) part = part.children[index]!;
      part.updateWorldMatrix(true, false);
      return { source: part, local: cached.local };
    }
    const outlet = outletOf(node);
    if (id) {
      const path: number[] = [];
      for (let part = outlet.source; part !== node.model; part = part.parent!)
        path.push(part.parent!.children.indexOf(part));
      this.outlets.set(id, { path: path.reverse(), local: outlet.local });
    }
    return outlet;
  }
  untrack(root: THREE.Group): void {
    this.streets.remove(root);
    this.props.remove(root);
    if (this.towns.delete(root)) this.nextSmokeCheck = 0;
    this.petals?.remove(root);
  }

  frame(time: number, fog: Uint8Array, frustum: THREE.Frustum): void {
    this.clock.value = time;
    const ambient = hasAmbientParticles(this.scene);
    this.petals?.frame(fog,this.map.width,ambient);
    this.streets.frame(time,fog,frustum);
    this.props.frame(fog);
    const shift = this.birds.geometry.getAttribute('groundShift'), ray = frustum.planes[5]!.normal;
    let birds = 0;
    for (let i = 0; ambient && i < 8 && this.roosts.length; i++) {
      const site = this.roosts[i % this.roosts.length]!, seed = phase(this.map.seed + i*437);
      const a = time*.22 + i*.64 + seed*.72, radius = 2.6 + .8*seed;
      const x = site.x + Math.sin(a)*radius, z = site.z + Math.cos(a)*1.95;
      const y = site.y + .14*Math.sin(a*2 + seed) + seed*.19;
      this.bounds.center.set(x, y, z);
      if (x < 0 || z < 0 || x >= this.map.width || z >= this.map.height ||
          !fog[Math.floor(z)*this.map.width + Math.floor(x)] || !frustum.intersectsSphere(this.bounds)) continue;
      // Check the terrain behind the silhouette as well as the vertical footprint.
      // March near to far so an intervening hillside wins over the valley floor.
      let sx = 0, sz = 0;
      if (!this.terrain.fullyVisible.value && Math.abs(ray.y) > .01) {
        const dx = -ray.x/ray.y, dz = -ray.z/ray.y;
        const cache = this.birdGround[i]!, cellX = Math.floor(x*8), cellZ = Math.floor(z*8);
        if (cellX !== cache.x || cellZ !== cache.z || dx !== cache.dx || dz !== cache.dz) {
          let drop = 0;
          while (drop < y+1 && y-drop > this.terrain.getHeightAtWorld(x+drop*dx, z+drop*dz)) drop += .16;
          cache.x = cellX; cache.z = cellZ; cache.dx = dx; cache.dz = dz; cache.drop = drop;
        }
        sx = cache.drop*dx; sz = cache.drop*dz;
      }
      shift.setXY(birds, sx, sz);
      this.stamp.makeRotationY(Math.atan2(Math.cos(a)*radius, -1.95*Math.sin(a)));
      this.stamp.scale(this.sample.setScalar(.53+.16*seed)).setPosition(this.bounds.center);
      this.birds.setMatrixAt(birds++, this.stamp);
    }
    this.birds.count = birds;
    this.birds.visible = birds > 0;
    if (birds) { this.birds.instanceMatrix.needsUpdate = true; shift.needsUpdate = true; }

    const fogVersion = this.terrain.fogTexture.version;
    if (time < this.nextSmokeCheck && this.smokeFogVersion === fogVersion) return;
    this.smokeFogVersion = fogVersion;
    this.nextSmokeCheck = time + .10;
    let smoke = 0, moved = false, changed = false;
    const info = this.smoke.geometry.getAttribute('plume');
    const transforms = this.smoke.instanceMatrix;
    for (const h of this.towns.values()) {
      const { entity: e, root } = h.node;
      const tile = Math.floor(root.position.z)*this.map.width + Math.floor(root.position.x);
      if (!root.visible || h.node.inView === false || fog[tile] !== FogState.VISIBLE || (e.constructionProgress ?? 1) < 1 || e.hp < .75*e.maxHp) continue;
      const p = this.bounds.center.copy(h.local).applyMatrix4(h.source.matrixWorld);
      if (!frustum.intersectsSphere(this.bounds) || fog[Math.floor(p.z)*this.map.width + Math.floor(p.x)] !== FogState.VISIBLE) continue;
      const k = smoke*16 + 12, data = transforms.array;
      if (data[k] !== Math.fround(p.x) || data[k+1] !== Math.fround(p.y) || data[k+2] !== Math.fround(p.z)) {
        this.smoke.setMatrixAt(smoke, this.stamp.makeTranslation(p.x,p.y,p.z));
        transforms.addUpdateRange(smoke*16,16);
        moved = true;
      }
      const work = e.productionQueue?.length ? 1 : 0, forge = Number(h.forge);
      if (info.getX(smoke) !== Math.fround(h.seed) || info.getY(smoke) !== work || info.getZ(smoke) !== forge * work) {
        info.setXYZ(smoke, h.seed, work, forge * work);
        (info as THREE.InstancedBufferAttribute).addUpdateRange(smoke*3,3);
        changed = true;
      }
      smoke++;
    }
    this.smoke.count = smoke;
    this.smoke.visible = smoke > 0;
    if (moved) transforms.needsUpdate = true;
    if (changed) info.needsUpdate = true;
  }
  dispose(): void {
    this.streets.dispose();
    this.props.dispose();
    this.petals?.dispose();
    this.towns.clear();
    this.outlets.clear();
    for (const mesh of [this.birds, this.smoke]) {
      mesh.removeFromParent(); mesh.dispose(); mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose();
    }
  }
}

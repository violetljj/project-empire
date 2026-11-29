import * as THREE from 'three';
import { FogState, MILLI_TILE, SIM_TPS, type EntityDef, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import { isModelMesh } from '../assets/model-nodes.js';
import { VfxSystem } from './vfx-system.js';
import { isTreeResource, type Biome } from './cultural-scenery.js';
import { hasAmbientParticles } from './sunlight-atmosphere.js';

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

// The three batches share the position and pigment buffers and the exact same program.
// Separate index lists keep paving stones from submitting wings or people to the GPU.
function townGeometry() {
  const points = [0,.015,.21, -.052,0,.045, .052,0,.045,  0,0,-.16, -.075,0,-.20, .075,0,-.20,
    -.24,.025,.095, -.50,.044,-.005, -.24,.005,-.075, .24,.025,.095, .50,.044,-.005, .24,.005,-.075];
  const pigments = new Array<number>(48).fill(0);
  const birds = [0,1,2, 1,3,2, 1,4,3, 2,3,5, 1,6,8, 6,7,8, 2,11,9, 9,11,10];
  const folk: number[] = [], paving: number[] = [];
  const block = (indices: number[], x: number, y: number, z: number, w: number, h: number, d: number, color: number, kind: number) => {
    const offset = points.length / 3, ink = new THREE.Color(color);
    for (let i = 0; i < 8; i++) {
      points.push(x + ((i & 1) ? w : -w)/2, y + ((i & 2) ? h : -h)/2, z + ((i & 4) ? d : -d)/2);
      const light = i & 2 ? 1 : .72;
      pigments.push(ink.r*light, ink.g*light, ink.b*light, kind);
    }
    for (const index of [0,1,3,0,3,2, 4,6,7,4,7,5, 0,2,6,0,6,4, 1,5,7,1,7,3, 2,3,7,2,7,6]) indices.push(offset+index);
  };
  // A figure under a straw cap; baskets on a shoulder pole or a small two-wheeled cart behind it.
  block(folk,0,.11,0,.13,.22,.12,0x594432,0);
  block(folk,0,.31,0,.19,.25,.15,0x866345,0);
  block(folk,0,.49,0,.14,.13,.13,0xc49567,0);
  block(folk,0,.56,0,.24,.045,.22,0xb49a6a,0);
  block(folk,0,.40,0,.54,.03,.04,0x705533,1);
  for (const sign of [-1,1]) block(folk,sign*.23,.29,0,.11,.17,.12,0xa7834a,1);
  block(folk,0,.21,-.44,.34,.22,.35,0xa88154,2);
  block(folk,0,.35,-.44,.22,.10,.24,0xb9a679,2);
  block(folk,0,.18,-.22,.04,.04,.25,0x66513a,2);
  for (const sign of [-1,1]) block(folk,sign*.18,.12,-.44,.06,.2,.2,0x564431,2);
  block(paving,0,.5,0,1,1,1,0xb49875,3);
  const pos = new THREE.Float32BufferAttribute(points,3), dye = new THREE.Float32BufferAttribute(pigments,4);
  function view(indices: number[], slots: number) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position',pos); geo.setAttribute('pigment',dye); geo.setIndex(indices);
    geo.setAttribute('groundShift',new THREE.InstancedBufferAttribute(new Float32Array(slots*3),3).setUsage(THREE.DynamicDrawUsage));
    return geo;
  }
  return { birds:view(birds,8), folk:view(folk,48), lanes:view(paving,160) };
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
  node: TownNode; inner: boolean; ready: boolean; halfX: number; halfZ: number;
  bellSince?: number;
}
interface Street {
  a: StreetSite; b: StreetSite; ax: number; az: number; bx: number; bz: number;
  length: number; angle: number; seed: number;
  refuges?: StreetSite[]; alarmSince?: number;
  stones: { x: number; y: number; z: number; riseX: number; riseZ: number }[];
}
const innerTown = new Set(['town_center','house','market','mill','blacksmith']);
const outerTown = new Set(['farm','mining_camp','lumber_camp','siege_workshop','arsenal','steam_foundry']);
const cellKey = (x: number, z: number) => Math.floor(x/10) + 1024*Math.floor(z/10);

/** Routes change only as streets acquire or lose a completed building. Traffic uses the presentation clock. */
class TownStreets {
  private readonly sites = new Map<THREE.Group,StreetSite>();
  private readonly routes: Street[] = [];
  private readonly ringing: StreetSite[] = [];
  private readonly innerByOwner = new Map<number,StreetSite[]>();
  private dirty = true;
  private readonly tiers = new Map<number,number>();
  private readonly attacks = new Map<number,{owner:number;x:number;z:number;until:number}>();
  private readonly folk: THREE.InstancedMesh;
  private readonly lanes: THREE.InstancedMesh;
  private readonly matrix = new THREE.Matrix4();
  private readonly scale = new THREE.Vector3();
  private readonly bound = new THREE.Sphere(new THREE.Vector3(),1);
  private next = -1;
  private fogVersion = -1;
  private tick = -1;

  constructor(scene: THREE.Scene, private map: MapDocument, private terrain: TerrainRig,
    geometry: ReturnType<typeof townGeometry>, ink: THREE.ShaderMaterial) {
    this.folk = new THREE.InstancedMesh(geometry.folk,ink,48);
    this.lanes = new THREE.InstancedMesh(geometry.lanes,ink,160);
    this.folk.name='streetFolk'; this.lanes.name='townLanes';
    for (const mesh of [this.folk,this.lanes]) {
      mesh.frustumCulled=false; mesh.count=0;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      scene.add(mesh);
    }
  }

  sync(snapshot: Pick<RenderSnapshot,'tick'|'players'|'events'>, time: number): void {
    if (snapshot.tick < this.tick) {
      this.attacks.clear();
      for (const route of this.routes) route.alarmSince=undefined;
      for (const site of this.sites.values()) site.bellSince=undefined;
      this.next=-1;
    }
    this.tick=snapshot.tick;
    for (const p of snapshot.players) this.tiers.set(p.playerId,p.prosperityTier ?? 0);
    for (const event of snapshot.events) if (event.type==='under_attack') {
      const remaining = 8 - (snapshot.tick-event.tick)/SIM_TPS;
      if (remaining>0) {
        this.attacks.set(event.entityId,{owner:event.playerId,x:event.x/MILLI_TILE,z:event.y/MILLI_TILE,until:time+remaining});
        this.next = -1;
      }
    }
  }

  track(node: TownNode, def?: EntityDef): void {
    const e=node.entity;
    if (e.kind!=='building' || e.ownerId<0) return;
    const inner=innerTown.has(e.defId) || !!def?.tags.some(t=>innerTown.has(t));
    const outer=outerTown.has(e.defId) || !!def?.tags.some(t=>t==='drop_off'||t==='farm'||t==='siege_production');
    if (!inner && !outer) return;
    this.sites.set(node.root,{node,inner,ready:false,halfX:(e.footprintTilesX ?? def?.footprint.tilesX ?? 1)/2,
      halfZ:(e.footprintTilesY ?? def?.footprint.tilesY ?? 1)/2});
    this.dirty=true;
  }

  remove(root: THREE.Group): void { if (this.sites.delete(root)) this.dirty=true; }

  private rebuild(): void {
    this.routes.length=0;
    this.innerByOwner.clear();
    const buckets=new Map<number,StreetSite[]>();
    for (const site of this.sites.values()) if (site.ready) {
      const p=site.node.root.position, key=cellKey(p.x,p.z);
      const items=buckets.get(key);
      if (items) items.push(site); else buckets.set(key,[site]);
      if (site.inner) {
        const owner=site.node.entity.ownerId, inner=this.innerByOwner.get(owner);
        if (inner) inner.push(site); else this.innerByOwner.set(owner,[site]);
      }
    }
    const connected=new Set<StreetSite>(), edges=new Set<string>();
    for (const site of this.sites.values()) if (site.ready) {
      const pos=site.node.root.position, owner=site.node.entity.ownerId, key=cellKey(pos.x,pos.z);
      const nearby: {site:StreetSite;d:number}[]=[];
      for (let dz=-1;dz<=1;dz++) for (let dx=-1;dx<=1;dx++) {
        for (const other of buckets.get(key+dx+dz*1024) ?? []) {
          if (other===site || other.node.entity.ownerId!==owner) continue;
          const {x,z}=other.node.root.position, d=(x-pos.x)**2+(z-pos.z)**2;
          if (d>=9 && d<=81) nearby.push({site:other,d});
        }
      }
      nearby.sort((a,b)=>a.d-b.d || a.site.node.entity.id-b.site.node.entity.id);
      for (const other of nearby.slice(0,2)) {
        const a=site.node.entity.id,b=other.site.node.entity.id;
        const edge=Math.min(a,b)+'/'+Math.max(a,b);
        if (edges.has(edge)) continue;
        edges.add(edge);
        const destination=other.site.node.root.position, dist=Math.sqrt(other.d);
        const ux=(destination.x-pos.x)/dist, uz=(destination.z-pos.z)/dist;
        const margin=(s: StreetSite) => Math.min(s.halfX/Math.abs(ux),s.halfZ/Math.abs(uz))+.10;
        const ma=margin(site), mb=margin(other.site);
        if (ma+mb>=dist-.35) continue;
        if (this.addRoute(site,other.site,pos.x+ux*ma,pos.z+uz*ma,destination.x-ux*mb,destination.z-uz*mb,buckets)) {
          connected.add(site); connected.add(other.site);
        }
      }
    }
    for (const site of this.sites.values()) {
      if (!site.ready || !site.inner || connected.has(site)) continue;
      const p=site.node.root.position, z=p.z+site.halfZ+.28;
      this.addRoute(site,site,p.x-site.halfX,z,p.x+site.halfX,z,buckets);
    }
    this.dirty=false;
  }

  private addRoute(a: StreetSite,b: StreetSite,ax:number,az:number,bx:number,bz:number,
    buckets:ReadonlyMap<number,StreetSite[]>): boolean {
    const length=Math.hypot(bx-ax,bz-az), angle=Math.atan2(bx-ax,bz-az);
    const route:Street={a,b,ax,az,bx,bz,length,angle,seed:phase(a.node.entity.id*127+b.node.entity.id),stones:[]};
    const pieces=Math.ceil(length/.65), inner=a.inner && b.inner;
    const halfWidth=(inner ? .62 : .74)/2, halfDepth=length/pieces*(inner ? .93 : 1.02)/2;
    const rightX=Math.cos(angle)*halfWidth, rightZ=-Math.sin(angle)*halfWidth;
    const frontX=Math.sin(angle)*halfDepth, frontZ=Math.cos(angle)*halfDepth;
    const height=this.terrain.getHeightAtWorld;
    for(let i=0;i<pieces;i++) {
      const t=(i+.5)/pieces, x=ax+(bx-ax)*t,z=az+(bz-az)*t;
      const tile=this.map.terrain[Math.floor(z)*this.map.width+Math.floor(x)];
      if (x<0||z<0||x>=this.map.width||z>=this.map.height||tile==='deep_water'||tile==='shallow_water') return false;
      const key=cellKey(x,z);
      for (let dz=-1;dz<=1;dz++) for(let dx=-1;dx<=1;dx++) {
        for(const item of buckets.get(key+dx+1024*dz) ?? []) {
          const p=item.node.root.position;
          if (item!==a && item!==b && Math.abs(p.x-x)<item.halfX+.13 && Math.abs(p.z-z)<item.halfZ+.13) return false;
        }
      }
      route.stones.push({x,y:height(x,z)+.018,z,
        riseX:height(x+rightX,z+rightZ)-height(x-rightX,z-rightZ),
        riseZ:height(x+frontX,z+frontZ)-height(x-frontX,z-frontZ)});
    }
    this.routes.push(route);
    return true;
  }

  // Only an alarm needs this lookup. Cache the houses that could be nearest along the segment.
  private refuges(route: Street): StreetSite[] {
    if (route.refuges) return route.refuges;
    const inner=this.innerByOwner.get(route.a.node.entity.ownerId) ?? [];
    const mx=(route.ax+route.bx)/2, mz=(route.az+route.bz)/2;
    let nearest = Infinity;
    for (const site of inner) {
      const p = site.node.root.position;
      nearest = Math.min(nearest,(mx-p.x)**2+(mz-p.z)**2);
    }
    const reach = (Math.sqrt(nearest)+route.length)**2;
    return route.refuges = inner.filter(site => {
      const p = site.node.root.position;
      return (p.x-mx)**2+(p.z-mz)**2 <= reach;
    });
  }

  private write(mesh:THREE.InstancedMesh, slot:number, x:number,y:number,z:number, angle:number, sx:number,sy:number,sz:number, mode:number, riseX=0, riseZ=0): void {
    this.matrix.makeRotationY(angle).scale(this.scale.set(sx,sy,sz)).setPosition(x,y,z);
    this.matrix.elements[1]=riseX;
    this.matrix.elements[9]=riseZ;
    const matrices = mesh.instanceMatrix, offset = 16 * slot;
    for (let i=0;i<16;i++) {
      if (matrices.array[offset+i] === Math.fround(this.matrix.elements[i]!)) continue;
      mesh.setMatrixAt(slot,this.matrix);
      matrices.addUpdateRange(offset,16);
      matrices.needsUpdate=true;
      break;
    }
    const modes = mesh.geometry.getAttribute('groundShift') as THREE.InstancedBufferAttribute;
    if (modes.getZ(slot) !== mode) {
      modes.setZ(slot,mode);
      modes.addUpdateRange(slot*3+2,1);
      modes.needsUpdate = true;
    }
  }

  frame(time:number, fog:Uint8Array, frustum:THREE.Frustum): void {
    const version=this.terrain.fogTexture.version;
    if (time<this.next && version===this.fogVersion && !this.dirty) return;
    this.next=time+.10; this.fogVersion=version;
    this.ringing.length=0;
    for(const site of this.sites.values()) {
      const ready=(site.node.entity.constructionProgress ?? 1)>=1 && site.node.entity.action!=='dead';
      if(ready!==site.ready) {site.ready=ready; this.dirty=true;}
      if (ready && site.node.entity.townBellActive) {
        site.bellSince ??= time;
        this.ringing.push(site);
      } else site.bellSince=undefined;
    }
    if (this.dirty) this.rebuild();
    for(const [id,alarm] of this.attacks) if(time>=alarm.until) this.attacks.delete(id);
    let folk=0,lanes=0;
    for (const r of this.routes) {
      const mx=(r.ax+r.bx)/2,mz=(r.az+r.bz)/2, owner=r.a.node.entity.ownerId;
      let since = Infinity;
      for (const site of this.ringing) {
        const p=site.node.root.position;
        if (site.node.entity.ownerId===owner && (mx-p.x)**2+(mz-p.z)**2<=144) since=Math.min(since,site.bellSince!);
      }
      for (const attack of this.attacks.values()) {
        if (attack.owner===owner && (mx-attack.x)**2+(mz-attack.z)**2<=144) since=Math.min(since,attack.until-8);
      }
      r.alarmSince=since===Infinity ? undefined : Math.min(r.alarmSince ?? time,since);
      this.bound.center.set(mx,r.stones[0]!.y,mz); this.bound.radius=r.length/2+1.4;
      if(!frustum.intersectsSphere(this.bound)) continue;
      const inner=r.a.inner && r.b.inner;
      if (r.a!==r.b) for (const stone of r.stones) {
        if (lanes===160) break;
        if (!fog[Math.floor(stone.z)*this.map.width+Math.floor(stone.x)]) continue;
        const width = inner ? .62 : .74;
        const depth = r.length/r.stones.length * (inner ? .93 : 1.02);
        this.write(this.lanes,lanes++,stone.x,stone.y,stone.z,r.angle,width,.035,depth,inner?3:4,stone.riseX,stone.riseZ);
      }
      const tier=this.tiers.get(owner) ?? 0, travellers=1+tier;
      for(let i=0;i<travellers && folk<48;i++) {
        const seed=(r.seed+i*.618034)%1;
        const phaseTime=(r.alarmSince ?? time)*(.23+.09*seed)/r.length+seed*2;
        const t=1-Math.abs(phaseTime%2-1), along=phaseTime%2<1;
        let x=r.ax+(r.bx-r.ax)*t, z=r.az+(r.bz-r.az)*t, angle=r.angle+(along?0:Math.PI);
        if (r.alarmSince!==undefined) {
          let refuge = r.a, best = Infinity;
          for (const site of this.refuges(r)) {
            const p=site.node.root.position, distance=(x-p.x)**2+(z-p.z)**2;
            if (distance<best) { best=distance; refuge=site; }
          }
          const dest=refuge.node.root.position, dx=dest.x-x,dz=dest.z-z;
          const travel=(time-r.alarmSince)*1.85/Math.max(.01,Math.hypot(dx,dz));
          if (travel>=1) continue;
          angle=Math.atan2(dx,dz); x+=dx*travel; z+=dz*travel;
        }
        if (fog[Math.floor(z)*this.map.width+Math.floor(x)]!==FogState.VISIBLE) continue;
        const cart=tier>0 && i===1;
        this.write(this.folk,folk++,x,this.terrain.getHeightAtWorld(x,z)+.035,z,angle,1,1,1,cart?2:1);
      }
      if(lanes===160 && folk===48) break;
    }
    this.folk.count=folk;
    this.lanes.count=lanes;
  }

  dispose(): void {
    this.sites.clear(); this.routes.length=0; this.attacks.clear(); this.innerByOwner.clear(); this.ringing.length=0;
    for(const mesh of [this.folk,this.lanes]) { mesh.removeFromParent(); mesh.dispose(); mesh.geometry.dispose(); }
  }
}
export class LivingAmbience {
  private readonly outlets = new Map<string, { path: number[]; local: THREE.Vector3 }>();
  private readonly petals?: SakuraPetals;
  private readonly towns = new Map<THREE.Group,Hearth>();
  private readonly birds: THREE.InstancedMesh;
  private readonly streets: TownStreets;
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
    if (biome === 'japanese_sakura') this.petals = new SakuraPetals(scene,this.clock,terrain.fogTexture);
    const uniforms = { time: this.clock, vision: { value: terrain.fogTexture } };
    const birdInk = new THREE.ShaderMaterial({ uniforms, side: THREE.DoubleSide,
      vertexShader: `attribute vec3 groundShift; attribute vec4 pigment; uniform float time; varying vec2 ground, below; varying vec3 dye; varying float movingFolk;
        void main(){vec3 p=position; float beat=time*8.1 + 52.*length(instanceMatrix[0].xyz);
          float glide=smoothstep(-.4,.7,sin(.14*beat)); float mode=groundShift.z, wing=abs(p.x)*2.; movingFolk=step(.5,mode)*(1.-step(2.5,mode)); if(mode<.5){
          p.y += wing*(.035 + .15*glide*sin(beat)); p.z -= wing*.045*glide*cos(beat); dye=mix(vec3(.078,.073,.061),vec3(.13,.145,.156),wing); } else { dye=pigment.rgb; if(mode>3.5) dye*=vec3(.72,.62,.54); if(movingFolk>.5 && pigment.a>.5 && abs(pigment.a-mode)>.1) p=vec3(0.); }
          vec4 world=instanceMatrix*vec4(p,1.); ground=world.xz;
          below=ground+groundShift.xy;
          gl_Position=projectionMatrix*viewMatrix*world;}`,
      fragmentShader: `${fogTest} varying vec2 ground, below; varying vec3 dye; varying float movingFolk;
        void main(){if(!known(ground,movingFolk>.5?2:1)||!known(below,1)) discard;
          gl_FragColor=vec4(dye,1.);${output}}` });
    const geometry = townGeometry();
    this.birds = new THREE.InstancedMesh(geometry.birds,birdInk,8);
    this.streets = new TownStreets(scene,map,terrain,geometry,birdInk);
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

  syncTown(snapshot: Pick<RenderSnapshot, 'tick' | 'players' | 'events'>): void { this.streets.sync(snapshot, this.clock.value); }

  track(node: TownNode, def?: EntityDef): void {
    this.streets.track(node, def);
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
    if (this.towns.delete(root)) this.nextSmokeCheck = 0;
    this.petals?.remove(root);
  }

  frame(time: number, fog: Uint8Array, frustum: THREE.Frustum): void {
    this.clock.value = time;
    const ambient = hasAmbientParticles(this.scene);
    this.petals?.frame(fog,this.map.width,ambient);
    this.streets.frame(time,fog,frustum);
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
    this.petals?.dispose();
    this.towns.clear();
    this.outlets.clear();
    for (const mesh of [this.birds, this.smoke]) {
      mesh.removeFromParent(); mesh.dispose(); mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose();
    }
  }
}

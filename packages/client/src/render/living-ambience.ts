import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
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
const hearths = new Set(['town_center', 'house', 'blacksmith', 'arsenal', 'steam_foundry']);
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

function wings(): THREE.BufferGeometry {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    0,.015,.21, -.052,0,.045, .052,0,.045,  0,0,-.16, -.075,0,-.20, .075,0,-.20,
    -.24,.025,.095, -.50,.044,-.005, -.24,.005,-.075, .24,.025,.095, .50,.044,-.005, .24,.005,-.075,
  ],3));
  geo.setIndex([0,1,2, 1,3,2, 1,4,3, 2,3,5, 1,6,8, 6,7,8, 2,11,9, 9,11,10]);
  return geo;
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

export class LivingAmbience {
  private readonly outlets = new Map<string, { path: number[]; local: THREE.Vector3 }>();
  private readonly petals?: SakuraPetals;
  private readonly towns = new Map<THREE.Group,Hearth>();
  private readonly birds: THREE.InstancedMesh;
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
      vertexShader: `attribute vec2 groundShift; uniform float time; varying vec2 ground, below; varying float wing;
        void main(){vec3 p=position; float beat=time*8.1 + 52.*length(instanceMatrix[0].xyz);
          float glide=smoothstep(-.4,.7,sin(.14*beat)); wing=abs(p.x)*2.;
          p.y += wing*(.035 + .15*glide*sin(beat)); p.z -= wing*.045*glide*cos(beat);
          vec4 world=instanceMatrix*vec4(p,1.); ground=world.xz;
          below=ground+groundShift;
          gl_Position=projectionMatrix*viewMatrix*world;}`,
      fragmentShader: `${fogTest} varying vec2 ground, below; varying float wing;
        void main(){if(!known(ground,1)||!known(below,1)) discard;
          gl_FragColor=vec4(mix(vec3(.078,.073,.061),vec3(.13,.145,.156),wing),1.);${output}}` });
    this.birds = new THREE.InstancedMesh(wings(),birdInk,8);
    this.birds.name = 'Circling swallows';
    this.birds.geometry.setAttribute('groundShift', new THREE.InstancedBufferAttribute(new Float32Array(16), 2).setUsage(THREE.DynamicDrawUsage));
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
          alpha=mix(.31 + .16*plume.y,.85*plume.z*smoothstep(.42,.78,sin(.69*time+phase)),ember);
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

  track(node: TownNode): void {
    const id = node.entity.defId;
    if (id === 'sakura_tree') this.petals?.track(node);
    if (!hearths.has(id)) return;
    this.nextSmokeCheck = 0;
    this.towns.set(node.root, { node, ...this.findOutlet(node), seed: phase(node.entity.id), forge: id === 'blacksmith' || id === 'arsenal' || id === 'steam_foundry' });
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
    if (this.towns.delete(root)) this.nextSmokeCheck = 0;
    this.petals?.remove(root);
  }

  frame(time: number, fog: Uint8Array, frustum: THREE.Frustum): void {
    this.clock.value = time;
    const ambient = hasAmbientParticles(this.scene);
    this.petals?.frame(fog,this.map.width,ambient);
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
      if (info.getX(smoke) !== Math.fround(h.seed) || info.getY(smoke) !== work || info.getZ(smoke) !== forge) {
        info.setXYZ(smoke, h.seed, work, forge);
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
    this.petals?.dispose();
    this.towns.clear();
    this.outlets.clear();
    for (const mesh of [this.birds, this.smoke]) {
      mesh.removeFromParent(); mesh.dispose(); mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose();
    }
  }
}

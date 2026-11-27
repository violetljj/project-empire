import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import type { EntityGroup } from './render-budget.js';

export type NavalKind = 'ship' | 'fish';

export function navalKind(tags?: readonly string[]): NavalKind | undefined {
  if (tags?.includes('ship')) return 'ship';
  if (tags?.includes('fish')) return 'fish';
}

interface NavalNode {
  entity: EntityRenderState;
  root: EntityGroup;
  model: THREE.Group;
  fog: { state: number };
  inView: boolean;
  readonly currentYaw: number;
}

interface FloatRig {
  node: NavalNode;
  kind: NavalKind;
  width: number;
  length: number;
  draft: number;
  rollResponse: number;
  origin: THREE.Vector3;
  phase: number;
  lastX: number;
  lastZ: number;
  speed: number;
  inView: boolean;
}

// Red is the corner height, green the centre of the water fan (negative on dry tiles).
// Read the finished mesh so banks, fords and sloping channels have the same surface in both passes.
function waterAtlas(terrain: TerrainRig, map: MapDocument): THREE.DataTexture {
  const width = map.width + 1, height = map.height + 1;
  const data = new Float32Array(width * height * 2).fill(-1000);
  const points = terrain.waterMesh.geometry.getAttribute('position');
  for (let i = 0; i < points.count; i++) {
    const x = points.getX(i), z = points.getZ(i);
    const tile = Math.floor(z) * width + Math.floor(x);
    data[2 * tile + Number(x !== Math.floor(x))] = points.getY(i);
  }
  const texture = new THREE.DataTexture(data, width, height, THREE.RGFormat, THREE.FloatType);
  texture.name = 'Water fan heights';
  texture.needsUpdate = true;
  return texture;
}

const waterVertex = /* glsl */ `
  attribute vec4 centreYaw, shape;
  uniform highp sampler2D surface;
  varying vec2 tile, local;
  varying vec4 hull;
  float corner(ivec2 p) { return texelFetch(surface,p,0).r; }
  float surfaceY(vec2 p, float fallback) {
    ivec2 cell = clamp(ivec2(floor(p)), ivec2(0), textureSize(surface,0)-2);
    float mid = texelFetch(surface,cell,0).g;
    if (mid < -999.) return fallback;
    vec2 d = fract(p)-.5;
    float ray = 2.*max(abs(d.x),abs(d.y));
    if (ray < .0001) return mid;
    if (abs(d.x)>abs(d.y)) {
      cell.x += int(d.x>0.);
      return mix(mid,mix(corner(cell),corner(cell+ivec2(0,1)),.5+d.y/ray),ray);
    }
    cell.y += int(d.y>0.);
    return mix(mid,mix(corner(cell),corner(cell+ivec2(1,0)),.5+d.x/ray),ray);
  }
  void main() {
    hull=shape;
    float wake=clamp(shape.z,0.,1.);
    local=vec2((uv.x*2.-1.)*max(1.42,1.18+wake*1.7),
               mix(-1.44-2.6*wake,1.44,uv.y));
    // Local +Z is the bow of both the exported GLBs and procedural hulls.
    float s=sin(centreYaw.w), c=cos(centreYaw.w);
    tile=centreYaw.xz+mat2(c,-s,s,c)*(local*shape.xy);
    float y=surfaceY(tile,centreYaw.y)+.023;
    gl_Position=projectionMatrix*viewMatrix*vec4(tile.x,y,tile.y,1.);
  }`;

const waterFragment = /* glsl */ `
  uniform highp sampler2D surface, vision;
  uniform float clock;
  varying vec2 tile, local;
  varying vec4 hull;
  float line(float d,float w) {
    float aa=max(.012,min(.12,fwidth(d)));
    return 1.-smoothstep(w,w+aa,abs(d));
  }
  void main() {
    ivec2 cell=ivec2(floor(tile));
    if(any(lessThan(cell,ivec2(0))) || any(greaterThanEqual(cell,textureSize(vision,0)))) discard;
    if(texelFetch(surface,cell,0).g < -999. || texelFetch(vision,cell,0).b < .5) discard;
    float t=clock+hull.w, foam=0.;
    if(hull.z < 0.) {
      vec2 p=local-vec2(.09*sin(t*.77),.07*cos(t*.57));
      float r=length(p), wave=fract(t*.28);
      float crest=line(r-(.30+.82*wave),.011);
      foam=crest*sin(3.14159*wave)*(.16+.22*smoothstep(-.6,.7,sin(2.*p.x+3.*p.y+t)));
    } else {
      float speed=hull.z, aft=-local.y-.44, side=abs(local.x);
      float endFade=(1.-smoothstep(.25+2.05*speed,.52+2.68*speed,aft))*smoothstep(-.23,.17,aft);
      float grain=.68+.32*sin(18.*aft+t*5.+sin(8.*local.x));
      float wake=line(side-(.61+aft*.55+.034*sin(10.*aft+t*4.)),.022)*endFade*grain;
      float wash=line(side-(.42+aft*.49),.017)*endFade*(.55+.45*cos(15.*aft+t*4.5));
      float bow=line(local.y-(.97-.52*side*side),.027)
          *smoothstep(.025,.26,side)*(1.-smoothstep(.75,1.04,side));
      foam=clamp(wake*.81+wash*.29+bow*.88,0.,1.)*smoothstep(.025,.85,speed);
    }
    if(foam<.012) discard;
    gl_FragColor=vec4(vec3(.71,.91,.94),foam);
    #include <colorspace_fragment>
  }`;

/** Moving hulls and schooling fish share one instanced pass for their surface disturbance. */
export class NavalVisuals {
  private readonly rigs = new Map<THREE.Group, FloatRig>();
  private atlas?: THREE.DataTexture;
  private batch?: THREE.Mesh<THREE.InstancedBufferGeometry, THREE.ShaderMaterial>;
  private centres!: THREE.InstancedBufferAttribute;
  private shapes!: THREE.InstancedBufferAttribute;

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig,
              private readonly map: MapDocument) {}

  track(node: NavalNode, kind: NavalKind, bounds: THREE.Box3): void {
    const waterline = node.model.userData.waterline as { halfBeam: number; halfLength: number } | undefined;
    const width = waterline?.halfBeam ?? Math.max(.35,(bounds.max.x-bounds.min.x)*.5);
    const length = waterline?.halfLength ?? Math.max(.39,(bounds.max.z-bounds.min.z)*.5);
    const {x,z} = node.root.position;
    // A broad flagship displaces more water but rides the swell more steadily than a light galley.
    const displacement = kind === 'ship' ? THREE.MathUtils.smoothstep(width * length, .78, 1.72) : 0;
    this.rigs.set(node.root, { node, kind, width:width*(1+.10*displacement), length,
      rollResponse:1-.32*displacement, lastX:x, lastZ:z, speed:0, inView:false,
      origin:node.model.position.clone(), draft: kind === 'ship' ? Math.min(.13, width*.20) : .045,
      phase:(Math.imul(node.entity.id, 0x9e3779b1) >>> 0) * (6.2831853 / 0x100000000) });
    if (!this.batch || this.centres.count < this.rigs.size) this.resize();
  }

  private resize(): void {
    const capacity = Math.max(16,THREE.MathUtils.ceilPowerOfTwo(this.rigs.size));
    const attribute = () => new THREE.InstancedBufferAttribute(new Float32Array(capacity*4),4).setUsage(THREE.DynamicDrawUsage);
    const old = this.batch;
    this.atlas ??= waterAtlas(this.terrain,this.map);
    const ink = old?.material ?? new THREE.ShaderMaterial({
      name:'Bow waves and fish ripples', uniforms:{ surface:{value:this.atlas},
        vision:{value:this.terrain.fogTexture}, clock:{value:0} },
      vertexShader:waterVertex, fragmentShader:waterFragment, transparent:true, depthWrite:false, side:THREE.DoubleSide,
    });
    ink.forceSinglePass = true;
    const patch = new THREE.PlaneGeometry(1,1,5,9);
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setIndex(patch.index);
    geometry.setAttribute('position',patch.getAttribute('position'));
    geometry.setAttribute('uv',patch.getAttribute('uv'));
    geometry.setAttribute('centreYaw',this.centres=attribute());
    geometry.setAttribute('shape',this.shapes=attribute());
    geometry.instanceCount = 0;
    old?.removeFromParent();
    old?.geometry.dispose();
    this.batch = new THREE.Mesh(geometry, ink);
    this.batch.name = 'Fleet wakes and fish ripples';
    this.batch.frustumCulled = this.batch.visible = false;
    this.batch.renderOrder = 4;
    this.scene.add(this.batch);
  }

  frame(time: number, dt: number): void {
    const batch = this.batch;
    if (!batch) return;
    let count = 0;
    const damping = -Math.expm1(-dt*6.5);
    for (const rig of this.rigs.values()) {
      const {node} = rig;
      const {root, model} = node;
      const shown = node.inView && node.fog.state === FogState.VISIBLE;
      if (!shown) { rig.inView = false; continue; }
      const {x,z} = root.position;
      if (dt > 0 && rig.inView) {
        const speed = Math.min(4, Math.hypot(x-rig.lastX,z-rig.lastZ)/dt);
        rig.speed += (speed-rig.speed)*damping;
      } else if (!rig.inView) rig.speed=0;
      rig.lastX=x; rig.lastZ=z; rig.inView=true;
      const y = root.position.y = this.terrain.getWaterHeightAtWorld(x,z);
      const t = time+rig.phase, s = Math.min(1,rig.speed/1.55);
      let yaw = node.currentYaw;
      if (rig.kind === 'ship') {
        const swell = Math.sin(t*1.36+Math.cos(t*.43)*.35);
        model.position.set(rig.origin.x,rig.origin.y-rig.draft+swell*(.017+s*.011),rig.origin.z);
        model.rotation.set((swell*(.017+s*.016)-s*.019)*rig.rollResponse,yaw,
          Math.sin(t*.93)*(.026+s*.016)*rig.rollResponse,'YXZ');
      } else {
        if (node.entity.resourceRemaining === 0) continue;
        yaw = rig.phase+time*.23+.16*Math.sin(t*.74);
        model.position.set(rig.origin.x+.067*Math.cos(yaw),rig.origin.y-rig.draft+.015*Math.sin(t*1.48),
                           rig.origin.z+.067*Math.sin(yaw));
        model.rotation.set(Math.sin(t)*.024,yaw,Math.sin(t*1.42)*.037,'YXZ');
      }
      root.invalidateMatrix();
      if (rig.kind === 'ship' && s < .025) continue;
      this.centres.setXYZW(count,x,y,z,yaw);
      this.shapes.setXYZW(count,rig.width,rig.length,rig.kind==='fish' ? -1 : s,rig.phase);
      count++;
    }
    batch.material.uniforms.clock!.value = time;
    batch.geometry.instanceCount = count;
    batch.visible = count > 0;
    if (count) this.centres.needsUpdate = this.shapes.needsUpdate = true;
  }

  remove(root: THREE.Group): void { this.rigs.delete(root); }

  dispose(): void {
    this.rigs.clear();
    this.batch?.removeFromParent();
    this.batch?.geometry.dispose();
    this.batch?.material.dispose();
    this.atlas?.dispose();
  }
}

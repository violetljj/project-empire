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
  lastYaw: number;
  turnBank: number;
  recoilVel: number;
  recoilRoll: number;
  recoilLeft: number;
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
    vec3 pigment=vec3(.71,.91,.94);
    if(hull.z < -1.5) {
      // A chipped, stationary collar of ice. Normalised hull space keeps it
      // at the waterline on both narrow galleys and broad flagships.
      float a=atan(local.y,local.x);
      float rim=length(local)-1.10-.025*cos(6.*a+hull.w)-.016*cos(11.*a);
      float lip=line(rim,.023);
      float shelf=line(rim+.053,.032);
      foam=.78*lip+.28*shelf;
      pigment=mix(vec3(.17,.59,.74),vec3(.69,.93,1.),lip);
    } else if(hull.z < 0.) {
      // Organic multi-ring expanding fish surface ripples + subtle underwater shoal pool & breach glints.
      vec2 p = local - vec2(.08*sin(t*.73), .06*cos(t*.59));
      float r = length(p);
      float a = atan(p.y, p.x);
      float distort = .045*sin(3.*a + t*1.1) + .025*cos(5.*a - t*1.7);
      float w1 = fract(t*.31);
      float w2 = fract(t*.31 + .5);
      float ring1 = exp(-pow((r - (.20 + .96*w1) + distort) / .042, 2.)) * sin(3.14159*w1) * (1. - .35*w1);
      float ring2 = exp(-pow((r - (.16 + .92*w2) - distort*.8) / .048, 2.)) * sin(3.14159*w2) * (1. - .4*w2);
      float arcMod = .55 + .45*smoothstep(-.4, .6, sin(2.*a - t*1.6 + r*4.));
      float pool = smoothstep(.78, .08, r) * .18;
      // Subtle sun-glint sparkle bursts where fish backs break the surface.
      vec2 sp = local - vec2(.24*cos(t*.65), .21*sin(t*.65));
      float glint = exp(-dot(sp, sp) * 42.) * pow(max(0., sin(t*2.9 + hull.w)), 6.) * .42;
      float rippleAlpha = (ring1*.36 + ring2*.26) * arcMod + glint;
      foam = clamp(pool + rippleAlpha, 0., .68);
      pigment = mix(vec3(.11, .34, .42), vec3(.86, .97, .98), clamp(rippleAlpha / max(foam, .001), 0., 1.));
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
    gl_FragColor=vec4(pigment,foam);
    #include <colorspace_fragment>
  }`;

/** Moving hulls and schooling fish share one instanced pass for their surface disturbance. */
export class NavalVisuals {
  private readonly rigs: FloatRig[] = [];
  private readonly slots = new Map<THREE.Group, number>();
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
    this.remove(node.root);
    this.slots.set(node.root, this.rigs.length);
    this.rigs.push({ node, kind, width:width*(1+.10*displacement), length,
      rollResponse:1-.32*displacement, lastX:x, lastZ:z, speed:0, inView:false,
      lastYaw:node.currentYaw, turnBank:0, recoilVel:0, recoilRoll:0, recoilLeft:0,
      origin:node.model.position.clone(), draft: kind === 'ship' ? Math.min(.13, width*.20) : .072,
      phase:(Math.imul(node.entity.id, 0x9e3779b1) >>> 0) * (6.2831853 / 0x100000000) });
    if (!this.batch || this.centres.count < this.rigs.length) this.resize();
  }

  recoil(root: THREE.Group, intensity = 1): void {
    const slot = this.slots.get(root);
    if (slot === undefined) return;
    const rig = this.rigs[slot]!;
    if (rig.kind !== 'ship' || rig.node.entity.frozenLocked || !rig.node.inView || rig.node.fog.state !== FogState.VISIBLE) return;
    rig.recoilVel = Math.min(4, rig.recoilVel + THREE.MathUtils.clamp(intensity, 0, 2) * 2.5 * rig.rollResponse);
    rig.recoilLeft = .45;
  }

  private resize(): void {
    const capacity = Math.max(16,THREE.MathUtils.ceilPowerOfTwo(this.rigs.length));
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
    for (let i = 0; i < this.rigs.length; i++) {
      const rig = this.rigs[i]!;
      const {node} = rig;
      const {root, model} = node;
      const shown = node.inView && node.fog.state === FogState.VISIBLE;
      if (!shown) {
        rig.inView = false;
        rig.turnBank = rig.recoilRoll = rig.recoilVel = rig.recoilLeft = 0;
        continue;
      }
      const {x,z} = root.position;
      const locked = rig.kind === 'ship' && node.entity.frozenLocked === true;
      // Discard pre-freeze momentum so a stationary thaw never emits a stale wake.
      if (locked) rig.speed = 0;
      else if (dt > 0 && rig.inView) {
        const speed = Math.min(4, Math.hypot(x-rig.lastX,z-rig.lastZ)/dt);
        rig.speed += (speed-rig.speed)*damping;
      } else if (!rig.inView) rig.speed=0;
      const yawDelta = rig.inView ? node.currentYaw - rig.lastYaw : 0;
      rig.lastX=x; rig.lastZ=z; rig.lastYaw=node.currentYaw; rig.inView=true;
      const y = root.position.y = this.terrain.getWaterHeightAtWorld(x,z);
      const t = time+rig.phase, s = Math.min(1,rig.speed/1.55);
      let yaw = node.currentYaw;
      if (locked) {
        rig.turnBank = rig.recoilRoll = rig.recoilVel = rig.recoilLeft = 0;
        model.position.set(rig.origin.x, rig.origin.y-rig.draft, rig.origin.z);
        model.rotation.set(0, yaw, 0, 'YXZ');
      } else if (rig.kind === 'ship') {
        if (dt > 0) {
          const yawRate = Math.atan2(Math.sin(yawDelta), Math.cos(yawDelta)) / dt;
          const target = THREE.MathUtils.clamp(yawRate * .095 * s * rig.rollResponse, -.14, .14);
          rig.turnBank += (target - rig.turnBank) * damping;
          if (rig.recoilLeft > 0) {
            rig.recoilLeft = Math.max(0, rig.recoilLeft - dt);
            if (!rig.recoilLeft) rig.recoilVel = rig.recoilRoll = 0;
            else {
              // Exact underdamped spring step, including the small return swing.
              const decay = Math.exp(-10 * dt), c = Math.cos(14 * dt), k = Math.sin(14 * dt) / 14;
              const roll = rig.recoilRoll, vel = rig.recoilVel;
              rig.recoilRoll = decay * (roll * c + (vel + 10 * roll) * k);
              rig.recoilVel = decay * (vel * c - (296 * roll + 10 * vel) * k);
            }
          }
        }
        const swell = Math.sin(t*1.36+Math.cos(t*.43)*.35);
        model.position.set(rig.origin.x,rig.origin.y-rig.draft+swell*(.017+s*.011),rig.origin.z);
        model.rotation.set((swell*(.017+s*.016)-s*.019)*rig.rollResponse,yaw,
          Math.sin(t*.93)*(.026+s*.016)*rig.rollResponse + rig.turnBank + rig.recoilRoll,'YXZ');
      } else {
        if (node.entity.resourceRemaining === 0) continue;
        yaw = rig.phase+time*.34+.18*Math.sin(t*.82);
        const bob = .018*Math.sin(t*1.65) + .007*Math.sin(t*3.1 + 1.2);
        model.position.set(rig.origin.x+.085*Math.cos(yaw),rig.origin.y-rig.draft+bob,
                           rig.origin.z+.085*Math.sin(yaw));
        model.rotation.set(Math.sin(t*1.35)*.042,yaw,Math.sin(t*1.75)*.055,'YXZ');
      }
      root.invalidateMatrix();
      if (rig.kind === 'ship' && !locked && s < .025) continue;
      // The shader multiplexes three waterline effects in the existing fleet draw.
      let effect = s;
      if (rig.kind === 'fish') effect = -1;
      else if (locked) effect = -2;
      this.centres.setXYZW(count,x,y,z,yaw);
      this.shapes.setXYZW(count,rig.width,rig.length,effect,rig.phase);
      count++;
    }
    batch.material.uniforms.clock!.value = time;
    batch.geometry.instanceCount = count;
    batch.visible = count > 0;
    if (count) this.centres.needsUpdate = this.shapes.needsUpdate = true;
  }

  remove(root: THREE.Group): void {
    const slot = this.slots.get(root);
    if (slot === undefined) return;
    this.slots.delete(root);
    const last = this.rigs.pop()!;
    if (slot < this.rigs.length) {
      this.rigs[slot] = last;
      this.slots.set(last.node.root, slot);
    }
  }

  dispose(): void {
    this.rigs.length = 0;
    this.slots.clear();
    this.batch?.removeFromParent();
    this.batch?.geometry.dispose();
    this.batch?.material.dispose();
    this.atlas?.dispose();
  }
}

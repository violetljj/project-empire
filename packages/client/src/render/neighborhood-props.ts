import * as THREE from 'three';
import { FogState, type EntityDef, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { SceneryFog } from './scenery-fog.js';
import type { TerrainRig } from './terrain-builder.js';

// Every fitting is assembled from the same three dies. Even wheel hubs, linen,
// hoops and coals use instance paint, so no fitting opens another draw or light.
const board = 0, drum = 1, sack = 2;
const oak = 0x806044, endGrain = 0xb18a60, bark = 0x584636, iron = 0x514b42;
const linen = 0xc8b799, straw = 0xb49855, cord = 0x85704d, oxblood = 0x995f50;
const embers = [0xbe7042,0x975239] as const;
interface Piece { die: number; pose: THREE.Matrix4; color: THREE.Color }
interface Pattern { pieces: Piece[]; hx: number; hz: number; tris: number }
type Stamp = (die: number, color: number, x: number, y: number, z: number,
  w: number, h: number, d: number, rx?: number, ry?: number, rz?: number) => void;

function pattern(draw: (put: Stamp) => void): Pattern {
  const pieces: Piece[] = [], bounds = new THREE.Box3();
  const unit = new THREE.Box3(new THREE.Vector3(-.5,-.5,-.5), new THREE.Vector3(.5,.5,.5));
  draw((die, color, x,y,z, w,h,d, rx=0,ry=0,rz=0) => {
    const pose = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx,ry,rz))
      .scale(new THREE.Vector3(w,h,d)).setPosition(x,y,z);
    bounds.union(unit.clone().applyMatrix4(pose));
    const pigment = new THREE.Color(color);
    // Positive RGB is ordinary pigment. Reserve the sign bit for ember emission.
    if (color===embers[0] || color===embers[1]) pigment.r *= -1;
    pieces.push({die, pose, color:pigment});
  });
  return {pieces, hx:Math.max(-bounds.min.x,bounds.max.x), hz:Math.max(-bounds.min.z,bounds.max.z), tris:0};
}

const fence = pattern(p => {
  for (const x of [-.38,-.07,.37]) p(board,bark,x,.18,0,.066,.36,.063,.03,0,x*.08);
  for (const y of [.12,.27]) p(board,oak,0,y,.016,.83,.047,.043,0,0,.025);
});
const woodpile = pattern(p => {
  for (let row=0;row<2;row++) for (let i=0;i<3-row;i++) {
    const z=(i-(2-row)/2)*.105, y=.067+row*.096, x=(i%2)*.023;
    p(drum,bark,x,y,z,.122,.51,.122,0,0,Math.PI/2);
    p(drum,endGrain,x+.256,y,z,.097,.009,.097,0,0,Math.PI/2);
  }
});
function tub(p:Stamp,fill:number):void {
  p(drum,oak,0,.138,0,.285,.27,.285);
  for (const y of [.059,.205]) p(drum,iron,0,y,0,.297,.025,.297);
  p(drum,fill,0,.275,0,.248,.014,.248);
}
const barrel = pattern(p => tub(p,endGrain));
const dryingRack = pattern(p => {
  for (const x of [-.32,.32]) p(board,bark,x,.253,0,.043,.50,.052);
  p(board,oak,0,.494,0,.71,.037,.041);
  p(board,linen,-.128,.345,.012,.22,.285,.026,-.055,0,.03);
  p(board,0x948b70,.117,.375,.015,.17,.23,.022,.06,0,-.03);
});
const crates = pattern(p => {
  for (const [x,y,z,s] of [[-.145,.108,0,.25],[.14,.108,.027,.24],[-.11,.307,.008,.205]] as const) {
    p(board,oak,x,y,z,s,s*.83,s*.88);
    for (const sign of [-1,1]) p(board,endGrain,x+sign*s*.35,y,z,s*.075,s*.88,s*.94);
    p(board,bark,x,y,z+s*.46,s*.94,.022,.015,0,0,.50);
  }
});
const sacks = pattern(p => {
  for (const [x,y,z,c] of [[-.13,.103,0,linen],[.105,.105,.04,0xa89976],[-.045,.253,0,linen]] as const) {
    p(sack,c,x,y,z,.251,.21,.205,0,x,.09);
    p(drum,cord,x,y+.08,z,.072,.024,.056);
  }
});
const cart = pattern(p => {
  p(board,oak,-.055,.184,0,.41,.07,.26);
  for (const side of [-1,1]) {
    p(board,endGrain,-.055,.245,side*.122,.43,.125,.034);
    p(board,bark,.205,.155,side*.084,.39,.031,.034,0,0,-.17);
    p(drum,iron,-.095,.134,side*.156,.26,.031,.26,Math.PI/2);
    p(drum,oak,-.095,.134,side*.174,.208,.014,.208,Math.PI/2);
    p(drum,endGrain,-.095,.134,side*.185,.06,.025,.06,Math.PI/2);
  }
  p(sack,cord,-.07,.276,0,.24,.19,.195);
});
const stall = pattern(p => {
  for (const x of [-.31,.31]) for (const z of [-.155,.155]) p(board,bark,x,.26,z,.035,.52,.035);
  p(board,oak,0,.23,0,.73,.055,.38);
  for (let i=0;i<5;i++) {
    const c=i%2 ? oxblood : linen, x=(i-2)*.15;
    p(board,c,x,.565,0,.151,.027,.46,.21);
    p(board,c,x,.49,.215,.147,.067,.024);
  }
});
const hay = pattern(p => {
  p(sack,straw,-.07,.17,0,.58,.36,.36);
  p(sack,0xc1a465,.13,.259,.01,.30,.34,.29,0,0,-.17);
  p(board,endGrain,-.13,.333,.01,.61,.044,.05,0,.08,.04);
});
const coal = pattern(p => {
  tub(p,0x3d3731);
  for (const x of [-.058,.044]) p(sack,0x413c38,x,.285,x*.48,.114,.075,.09);
});
const arms = pattern(p => {
  for (const x of [-.27,.27]) p(board,bark,x,.20,0,.063,.40,.08);
  p(board,oak,0,.31,0,.61,.055,.06);
  for (const x of [-.17,0,.165]) {
    p(board,endGrain,x,.25,.044,.024,.50,.024,-.13,0,.095);
    p(sack,0x827e71,x-.022,.508,.012,.05,.12,.034,0,0,.095);
  }
});
const target = pattern(p => {
  p(board,bark,0,.24,0,.055,.48,.066);
  for (const [r,c,z] of [[.37,straw,.035],[.234,linen,.060],[.109,oxblood,.073]] as const)
    p(drum,c,0,.38,z,r,.035,r,Math.PI/2);
});
const brazier = pattern(p => {
  p(drum,0x706652,0,.046,0,.26,.091,.26);
  p(drum,iron,0,.15,0,.13,.20,.13);
  p(drum,iron,0,.274,0,.30,.081,.30);
  p(drum,0x4c3831,0,.319,0,.26,.016,.26);
  for (const x of [-.063,.012,.062])
    p(sack,x>0 ? embers[0] : embers[1],x,.332,x*.5,.065,.034,.044,0,x*8);
});
const homes = [fence, woodpile, dryingRack, barrel], shops = [stall, crates, cart, sacks];
const fittings: Record<string, Pattern[] | undefined> = {
  house:homes, market:shops, neutral_market:shops, mill:[sacks,hay], blacksmith:[coal,arms,woodpile],
  barracks:[arms,woodpile,coal], archery_range:[target,arms,woodpile], stable:[woodpile,hay,arms],
  stone_gate:[brazier,brazier], palisade_gate:[brazier,brazier],
};

// Pinched neck, squat belly and a slightly slumped seam; the same shape serves
// piled straw, tied sacks and a few small flecks of charcoal.
function sackDie(): THREE.BufferGeometry {
  const profile = [[0,-.5],[.50,-.25],[.46,.15],[.15,.38],[0,.50]] as const;
  const geo = new THREE.LatheGeometry(profile.map(([r,y]) => new THREE.Vector2(r,y)),7);
  const v = geo.getAttribute('position');
  for (let i=0;i<v.count;i++) v.setX(i,v.getX(i)+.055*(.5+v.getY(i))*Math.cos(v.getZ(i)*7));
  geo.computeVertexNormals();
  return geo;
}

function weatheredMaterial():THREE.MeshStandardMaterial {
  const ink=new THREE.MeshStandardMaterial({name:'Weathered street fittings',roughness:.96,vertexColors:true});
  ink.onBeforeCompile = shader => {
    shader.vertexShader = 'varying float streetEmber;\n'+shader.vertexShader.replace('#include <color_vertex>',
      `#include <color_vertex>
       streetEmber=0.;
       #ifdef USE_INSTANCING_COLOR
         streetEmber=float(instanceColor.r<0.); vColor.r=abs(vColor.r);
       #endif`);
    shader.fragmentShader = 'varying float streetEmber;\n'+shader.fragmentShader.replace('#include <emissivemap_fragment>',
      '#include <emissivemap_fragment>\n totalEmissiveRadiance+=streetEmber*vec3(.062,.015,.003);');
  };
  return ink;
}

interface Node { root:THREE.Group; model:THREE.Group; entity:EntityRenderState }
interface Site {
  node:Node; x:number; z:number; hx:number; hz:number; seed:number; facing:number;
  state:number; gate:boolean; items:readonly Pattern[];
}
interface Placement { kit:Pattern; x:number; y:number; z:number; yaw:number; hx:number; hz:number; visible:boolean }
const empty: readonly Pattern[] = [];
const triangleBudget = 12_500; // one colour pass + one directional shadow pass <= 25k
function hash(n:number):number {
  n = Math.imul(n^(n>>>16),0x21f0aaad);
  n = Math.imul(n^(n>>>15),0x735a2d97);
  return (n^(n>>>15))>>>0;
}

/** Decoration only. Repack the three shared buffers on a changed town or sight line. */
export class NeighborhoodProps {
  private readonly group = new THREE.Group();
  private readonly sites: Site[] = [];
  private readonly placements: Placement[] = [];
  private readonly occupied: Uint8Array;
  private readonly fog: SceneryFog;
  private readonly ink = weatheredMaterial();
  private readonly meshes: THREE.InstancedMesh[];
  private readonly counts = [0,0,0];
  private readonly pose = new THREE.Matrix4();
  private readonly matrix = new THREE.Matrix4();
  private readonly normal = new THREE.Vector3();
  private used = 0;
  private remaining = 0;
  private dirty = true;

  constructor(scene:THREE.Scene, private readonly map:MapDocument, private readonly terrain:TerrainRig) {
    this.occupied = new Uint8Array(map.width*map.height*16);
    this.fog = new SceneryFog(terrain.fogTexture,map.width,map.height,terrain.fullyVisible);
    const dies = [new THREE.BoxGeometry(1,1,1),new THREE.CylinderGeometry(.5,.5,1,8),sackDie()];
    const costs = dies.map(g => g.index!.count/3);
    for (const kits of Object.values(fittings)) for (const kit of kits!)
      kit.tris = kit.pieces.reduce((n,p) => n+costs[p.die]!,0);
    const cheapest = Math.min(...Object.values(fittings).flatMap(kits => kits!.map(k => k.tris)));
    for (let i=0;i<Math.floor(triangleBudget/cheapest);i++)
      this.placements.push({kit:fence,x:0,y:0,z:0,yaw:0,hx:0,hz:0,visible:false});
    this.group.name = 'Neighborhood props';
    this.meshes = dies.map((die,i) => {
      // Dust catches the shoulders. Recessed slats and sack folds stay darker,
      // with a fixed vertex wash rather than another texture fetch.
      const v=die.getAttribute('position'), wash=new Float32Array(v.count*3);
      for (let j=0;j<v.count;j++) {
        const shade=.81+.13*(v.getY(j)+.5)+.035*Math.sin(7*v.getX(j)+4*v.getZ(j));
        wash.set([shade*1.025,shade,shade*.955],3*j);
      }
      die.setAttribute('color',new THREE.BufferAttribute(wash,3));
      const capacity = Math.floor(triangleBudget/costs[i]!);
      const mesh = new THREE.InstancedMesh(die,this.ink,capacity);
      mesh.name = ['Street joinery','Turned oak and iron','Sacking and thatch'][i]!;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(capacity*3),3).setUsage(THREE.DynamicDrawUsage);
      mesh.castShadow = mesh.receiveShadow = mesh.userData.staticSunCaster = true;
      mesh.frustumCulled = false;
      mesh.count = 0; mesh.visible = false;
      this.group.add(mesh);
      return mesh;
    });
    this.fog.track(this.group,-1); // installs the shared battlefield fog and calibrated PBR material
    this.group.visible = true; scene.add(this.group);
  }

  track(node:Node, def?:EntityDef):void {
    const e=node.entity;
    if (e.kind!=='building') return;
    const {x,z}=node.root.position, hx=(e.footprintTilesX ?? def?.footprint.tilesX ?? 1)/2;
    const hz=(e.footprintTilesY ?? def?.footprint.tilesY ?? 1)/2;
    const site:Site = {node,x,z,hx,hz,seed:hash(e.id^Math.imul(Math.floor(x),7919)^Math.imul(Math.floor(z),104729)),
      gate:!!def?.footprint.isGate || e.defId.endsWith('_gate'), items:fittings[e.defId] ?? empty, state:-1, facing:0};
    // A crowded district spends the cap in rounds, one fitting per building.
    // A stable spatial lottery keeps discovery/streaming order out of the layout.
    let i=this.sites.length;
    while (i && (this.sites[i-1]!.seed>site.seed ||
      this.sites[i-1]!.seed===site.seed && this.sites[i-1]!.node.entity.id>e.id)) i--;
    this.sites.splice(i,0,site); this.dirty=true;
  }
  remove(root:THREE.Group):void {
    const i=this.sites.findIndex(s => s.node.root===root);
    if (i>=0) { this.sites.splice(i,1); this.dirty=true; }
  }

  // Quarter-tile cells conservatively cover the whole fitting, including cart handles.
  private area(x:number,z:number,hx:number,hz:number,mark:boolean):boolean {
    const stride=this.map.width*4;
    const x0=Math.max(0,Math.floor((x-hx)*4)), x1=Math.min(stride,Math.ceil((x+hx)*4));
    const z0=Math.max(0,Math.floor((z-hz)*4)), z1=Math.min(this.map.height*4,Math.ceil((z+hz)*4));
    for (let j=z0;j<z1;j++) {
      if (mark) this.occupied.fill(1,j*stride+x0,j*stride+x1);
      else for (let i=j*stride+x0;i<j*stride+x1;i++) if (this.occupied[i]) return false;
    }
    return true;
  }
  private reserve(site:Site):void {
    const {x,z,hx,hz,facing,gate}=site;
    this.area(x,z,hx,hz,true);
    if (gate) {
      this.area(x,z,hx+(facing%2 ? 1.65 : 0),hz+(facing%2 ? 0 : 1.65),true);
    } else if (site.items.length || site.node.entity.defId==='town_center') {
      const fx=facing===1 ? 1 : facing===3 ? -1 : 0, fz=facing===0 ? 1 : facing===2 ? -1 : 0;
      const width=site.node.entity.defId.includes('market') ? .8 : .50;
      this.area(x+fx*(hx+.79),z+fz*(hz+.79),fx ? .8 : width,fz ? .8 : width,true);
    }
  }
  private fit(kit:Pattern,x:number,z:number,turn:number):boolean {
    const hx=turn%2 ? kit.hz : kit.hx, hz=turn%2 ? kit.hx : kit.hz;
    if (x-hx<0 || z-hz<0 || x+hx>=this.map.width || z+hz>=this.map.height ||
        !this.area(x,z,hx,hz,false)) return false;
    for (let j=Math.floor(z-hz);j<=Math.floor(z+hz);j++) for (let i=Math.floor(x-hx);i<=Math.floor(x+hx);i++) {
      const tile=this.map.terrain[j*this.map.width+i];
      if (tile==='deep_water' || tile==='shallow_water' || tile==='dirt') return false;
    }
    const height=this.terrain.getHeightAtWorld;
    let lo=height(x,z), hi=lo;
    if (this.terrain.getNormalAtWorld?.(x,z,this.normal).y < .91) return false;
    for (let corner=0;corner<4;corner++) {
      const y=height(x+(corner&1 ? hx : -hx),z+(corner&2 ? hz : -hz));
      lo=Math.min(lo,y); hi=Math.max(hi,y);
    }
    if (hi-lo>.095) return false;
    this.area(x,z,hx,hz,true);
    const p=this.placements[this.used++]!;
    p.kit=kit; p.x=x; p.y=lo-.008; p.z=z; p.yaw=turn*Math.PI/2; p.hx=hx; p.hz=hz;
    this.remaining-=kit.tris;
    return true;
  }
  private place(site:Site,round:number):void {
    const {x,z,hx,hz,items,seed}=site, kit=items[(round+seed%items.length)%items.length]!;
    if (kit.tris>this.remaining) return;
    const roll=hash(seed+round*127);
    for (let attempt=0;attempt<8;attempt++) {
      if (site.gate) {
        const corner=(roll+attempt)%4;
        if (this.fit(kit,x+(corner&1 ? 1 : -1)*(hx+.40),z+(corner&2 ? 1 : -1)*(hz+.40),0)) return;
        if (attempt===3) return;
      } else {
        const side=(roll+attempt)%4, sideX=side%2!==0;
        const roll2=hash(roll+attempt), offset=.42+.26*(roll2%256)/255;
        const along=((roll2>>>8)%256/255-.5)*1.6*(sideX ? hz : hx);
        const px=x+(sideX ? (side===1 ? hx+offset : -hx-offset) : along);
        const pz=z+(sideX ? along : (side===0 ? hz+offset : -hz-offset));
        if (this.fit(kit,px,pz,side)) return;
      }
    }
  }
  frame(fog:Uint8Array):void {
    for (let i=0;i<this.sites.length;i++) {
      const s=this.sites[i]!, e=s.node.entity;
      const known=fog[Math.floor(s.z)*this.map.width+Math.floor(s.x)]!==FogState.UNEXPLORED;
      const state=!known || e.hp<=0 || e.action==='dead' ? 0 : (e.constructionProgress ?? 1)>=1 ? 2 : 1;
      const yaw:number = s.node.model.userData.gateFacingMilliDeg ?? e.facingMilliDeg;
      const facing=s.gate && s.hx!==s.hz ? Number(s.hx<s.hz) : (Math.round(yaw/90000)&3);
      if (state!==s.state || facing!==s.facing) { s.state=state; s.facing=facing; this.dirty=true; }
    }
    let upload=this.dirty;
    if (this.dirty) {
      this.occupied.fill(0); this.remaining=triangleBudget; this.used=0;
      for (let i=0;i<this.sites.length;i++) if (this.sites[i]!.state) this.reserve(this.sites[i]!);
      for (let round=0;round<4;round++) for (let i=0;i<this.sites.length;i++) {
        const s=this.sites[i]!;
        if (s.state===2 && round<s.items.length) this.place(s,round);
      }
      this.dirty=false;
    }
    for (let i=0;i<this.used;i++) {
      const p=this.placements[i]!;
      let known=true;
      for (let z=Math.floor(p.z-p.hz);z<=Math.floor(p.z+p.hz);z++)
        for (let x=Math.floor(p.x-p.hx);x<=Math.floor(p.x+p.hx);x++)
          if (fog[z*this.map.width+x]===FogState.UNEXPLORED) known=false;
      if (p.visible!==known) { p.visible=known; upload=true; }
    }
    if (!upload) return;
    this.counts.fill(0);
    for (let i=0;i<this.used;i++) {
      const p=this.placements[i]!;
      if (!p.visible) continue;
      this.pose.makeRotationY(p.yaw).setPosition(p.x,p.y,p.z);
      for (let k=0;k<p.kit.pieces.length;k++) {
        const bit=p.kit.pieces[k]!, mesh=this.meshes[bit.die]!, slot=this.counts[bit.die]!;
        mesh.setMatrixAt(slot,this.matrix.multiplyMatrices(this.pose,bit.pose)); mesh.setColorAt(slot,bit.color);
        this.counts[bit.die]=slot+1;
      }
    }
    for (let i=0;i<this.meshes.length;i++) {
      const m=this.meshes[i]!;
      m.count=this.counts[i]!; m.visible=m.count>0;
      if (m.visible) { m.instanceMatrix.needsUpdate=true; m.instanceColor!.needsUpdate=true; }
    }
  }
  dispose():void {
    this.group.removeFromParent();
    for (const mesh of this.meshes) { mesh.dispose(); mesh.geometry.dispose(); }
    this.group.clear(); this.sites.length=0; this.placements.length=0;
    this.fog.dispose(); this.ink.dispose();
  }
}

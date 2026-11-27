import type * as THREE from 'three';
import type { EntityDef } from '@empire/contracts';
import { PaintedParts, box, cylinder, round, type Point, type Paint } from '../assets/painted-fallback.js';

const wood = 0x915e39, oak = 0xbb8751, dark = 0x553d31, ivory = 0xe5cf9b;

function sail(yard:PaintedParts, z:number, height:number, halfWidth:number, pattern: 'hem'|'stripes'|'battens' = 'hem'): void {
  const top = height*.87, bottom = height*.43;
  yard.part(cylinder,[0,height*.5,z],[.028,height,.028],dark);
  yard.part(box,[0,top,z],[2.15*halfWidth,.036,.042],oak);
  const tiers = [bottom,bottom+.12*(top-bottom),bottom+.49*(top-bottom),top];
  for (let j=0;j<3;j++) {
    const edge=(x:number,k:number):Point => {
      const v=(tiers[k]!-bottom)/(top-bottom);
      return [x*(.80+.20*v)*halfWidth,tiers[k]!+.026*x*x,z+.105*Math.sin(v*Math.PI)+.071*(1-x*x)];
    };
    for (let i=0;i<4;i++) {
      const a=i*.5-1, b=a+.5;
      const tint = pattern === 'stripes' ? (i%2 ? ivory : 'team')
        : j===0 || (pattern==='battens' && j===2) ? 'team' : i%2 ? ivory : 0xddc08c;
      yard.quad(edge(a,j),edge(b,j),edge(b,j+1),edge(a,j+1),tint);
      if (tint==='team') yard.quad(edge(a,j+1),edge(b,j+1),edge(b,j),edge(a,j),tint);
    }
    if (pattern === 'battens') yard.part(box,[0,tiers[j]!,z+.068],[halfWidth*1.86,.030,.06],oak);
  }
  const a:Point=[0,height,z], b:Point=[0,height-.13,z], c:Point=[.24,height-.055,z-.055];
  yard.tri(a,b,c,'team'); yard.tri(c,b,a,'team');
}

function hull(yard:PaintedParts,w:number,l:number): void {
  // Bulwark, chine and keel narrow toward a raised stem, with a broad transom aft.
  const stations = [[-1,.43,.31],[-.74,.88,.27],[-.22,1,.245],[.36,.91,.25],[.77,.52,.28],[1,.025,.38]];
  let prev:Point[] = [];
  for (const [z=0,width=0,height=0] of stations) {
    const beam=width*w, at=z*l, rail=height+.045*w;
    const ring:Point[]=[[-beam,rail,at],[-beam*.97,rail-.045,at],[-beam*.83,.095,at],
      [0,.008,at],[beam*.83,.095,at],[beam*.97,rail-.045,at],[beam,rail,at]];
    if (prev.length) {
      const paint: Paint[]=[oak,wood,dark,dark,wood,oak,0xc69b65];
      for (let i=0;i<ring.length;i++) {
        const j=(i+1)%ring.length;
        yard.quad(prev[i]!,prev[j]!,ring[j]!,ring[i]!,paint[i]!);
      }
    } else {
      for (let i=1;i<ring.length-1;i++) yard.tri(ring[0]!,ring[i+1]!,ring[i]!,wood);
    }
    prev=ring;
  }
}

// Sizes are half-beam and half-length in world tiles. Forward is local +Z.
const hulls: Record<string,readonly [number,number]> = {
  fishing_boat:[.37,.74], transport_ship:[.56,.99], war_galley:[.43,1.09],
  fire_ship:[.48,1.04], demolition_raft:[.44,.81], cannon_galleon:[.64,1.31],
  viking_longboat:[.50,1.52], treasure_junk:[.92,1.91], mamluk_dhow:[.53,1.43], dromon_fire_ship:[.60,1.60],
};

function oars(yard:PaintedParts, w:number, l:number, shields = false): void {
  for (const side of [-1,1]) for (let n=0;n<5;n++) {
    const z=(n*.23-.60)*l;
    yard.part(box,[side*w*1.24,.18,z],[w*.92,.033,.051],oak,side*.31,-side*.23);
    if (shields) {
      yard.part(cylinder,[side*w*.91,.32,z],[.115,.045,.115],n%2?'team':ivory,0,Math.PI/2);
      yard.part(round,[side*(w*.91+.028),.32,z],[.032,.041,.041],dark);
    }
  }
}

function guns(yard:PaintedParts,w:number,l:number): void {
  for (const side of [-1,1]) for(const z of [-.33,.13,.49]) {
    yard.part(cylinder,[side*w*.92,.31,z*l],[.060,.25,.060],0x3c4548,0,Math.PI*.5);
  }
}

function flagship(yard:PaintedParts, skin:string,w:number,l:number): boolean {
  switch (skin) {
    case 'viking_longboat':
      sail(yard,-l*.10,1.79,w*1.18,'stripes');
      oars(yard,w,l,true);
      // High carved stem and an ochre dragon snout above the shield wall.
      yard.part(box,[0,.53,l*.93],[.11,.53,.12],wood,0,0,.27);
      yard.part(round,[0,.78,l*1.01],[.10,.13,.22],0xb68943);
      break;
    case 'treasure_junk':
      yard.part(box,[0,.48,-l*.69],[1.53*w,.40,.52*l],wood);
      yard.part(box,[0,.78,-l*.71],[1.28*w,.22,.39*l],0xb67d48);
      yard.part(box,[0,.92,-l*.71],[1.53*w,.07,.49*l],dark);
      sail(yard,-l*.53,1.97,w*.76,'battens');
      sail(yard,0,2.73,w*1.03,'battens');
      sail(yard,l*.55,2.12,w*.79,'battens');
      guns(yard,w,l);
      break;
    case 'mamluk_dhow': {
      // A raked lateen yard and a curved leech read as a triangular sail in silhouette.
      const tack:Point=[-.33,.54,l*.68], peak:Point=[.35,2.18,-l*.52], clew:Point=[.28,.64,-l*.66];
      const mid:Point=[.20,1.02,-.01], band:Point=[.12,1.68,-l*.15];
      yard.part(cylinder,[0,.93,0],[.033,1.86,.033],dark);
      yard.tri(tack,band,mid,ivory); yard.tri(tack,mid,clew,ivory);
      yard.quad(mid,band,peak,clew,'team'); yard.quad(clew,peak,band,mid,'team');
      yard.spar(tack,peak,.025,oak);
      yard.part(round,[0,.44,l*.96],[.063,.13,.077],0xcfa050);
      break;
    }
    case 'dromon_fire_ship':
      sail(yard,.14*l,1.98,w*1.05,'stripes');
      sail(yard,-.55*l,1.45,w*.74);
      oars(yard,w,l);
      yard.part(box,[0,.37,.60*l],[.48,.18,.55],wood);
      yard.part(cylinder,[0,.52,.72*l],[.115,.67,.115],0xc99442,0,0,1.44);
      yard.part(round,[0,.56,.88*l],[.17,.16,.20],0xbd8a3d);
      yard.part(cylinder,[0,.56,.98*l],[.089,.18,.089],dark,0,0,Math.PI/2);
      break;
    default: return false;
  }
  return true;
}

function ship(yard:PaintedParts,id:string,w:number,l:number): void {
  if (id==='demolition_raft') {
    for (let i=-2;i<=2;i++) yard.part(cylinder,[i*w*.39,.12,0],[w*.24,2*l,w*.24],i%2?wood:oak,0,0,Math.PI*.5);
    for (const z of [-.47,.47]) yard.part(box,[0,.23,z*l],[1.93*w,.082,.14],dark);
    for (const z of [-.34,.23]) for (const x of [-.37,.37]) {
      yard.part(cylinder,[x*w,.39,z*l],[.15,.30,.15],0x88532e);
      yard.part(cylinder,[x*w,.43,z*l],[.156,.055,.156],dark);
    }
    yard.part(box,[0,.52,-.66*l],[.033,.64,.032],wood);
    yard.part(box,[.105,.78,-.66*l],[.21,.115,.017],'team');
    return;
  }
  hull(yard,w,l);
  if (flagship(yard,id,w,l)) return;
  const tall = id==='cannon_galleon';
  sail(yard,-l*.07,tall?1.68:id==='fishing_boat'?.91:1.26,w*.89);
  if (tall) {
    sail(yard,-l*.56,1.17,w*.60);
    yard.part(box,[0,.39,-l*.61],[1.42*w,.16,.48*l],wood);
    guns(yard,w,l);
  } else if (id==='transport_ship') {
    for (const z of [-.57,-.33,.19,.46]) yard.part(box,[0,.32,z*l],[w*1.47,.047,.11],oak);
  } else if (id==='war_galley') {
    oars(yard,w,l);
  } else if (id==='fire_ship') {
    yard.part(cylinder,[0,.37,.58*l],[.12,.56,.12],0xb6883e,0,0,1.42);
    for (const x of [-.43,.43]) yard.part(round,[x*w,.38,-.48*l],[.16,.17,.17],0x885534);
  } else {
    yard.part(cylinder,[.11,.33,-.36*l],[.14,.20,.14],0x9b7545);
    yard.part(cylinder,[.11,.421,-.36*l],[.145,.023,.145],dark);
    yard.part(box,[-.17,.31,.32*l],[.21,.085,.32],0x9c9874);
  }
}

function fishSchool(yard:PaintedParts,deep:boolean): void {
  const silver = deep ? 0x80aeb6 : 0xb0ccc3;
  const swimmers = [[-.33,.18,.15],[.17,.28,-.41],[.03,-.27,.32],[.39,-.12,-.20]];
  for (const [x=0,z=0,yaw=0] of swimmers) {
    const scale = deep ? 1.17 : 1, y=.076;
    const dx=Math.sin(yaw), dz=Math.cos(yaw);
    yard.part(round,[x,y,z],[.076*scale,.068*scale,.19*scale],silver,yaw);
    yard.part(round,[x-dx*.195*scale,y,z-dz*.195*scale],[.078*scale,.064,.051],0x64959f,yaw);
    yard.part(round,[x+dx*.015,y+.053,z+dz*.015],[.023,.056,.071],0x537782,yaw);
  }
}

function landing(yard:PaintedParts): void {
  for (const x of [-.86,.86]) for (const z of [-1.08,0,1.08]) {
    yard.part(cylinder,[x,-.16,z],[.098,.98,.098],dark);
  }
  for (let i=0;i<13;i++) yard.part(box,[0,.245,(i-6)*.185],[2.02,.14,.17],i%3?wood:oak);
  yard.part(box,[0,.56,-.68],[1.42,.50,.71],oak);
  for (const sign of [-1,1]) {
    yard.part(box,[sign*.38,.92,-.68],[.84,.095,.93],0x976d42,0,-sign*.32);
  }
  yard.part(box,[.84,.89,.72],[.06,1.30,.06],dark);
  yard.part(box,[.66,1.38,.72],[.32,.20,.03],'team');
}

export function createNavalFallback(id:string,team:THREE.Material,def?: EntityDef): THREE.Group | undefined {
  let skin = def?.visualAssetKey ?? id;
  // Authored visual keys preserve each flagship's cut of sail even after conversion.
  // New content without a bespoke silhouette still gets a hull suited to its weapon.
  if (!Object.hasOwn(hulls,skin) && def?.tags.includes('ship')) {
    skin = def.tags.includes('gunpowder') ? 'cannon_galleon'
      : def.tags.includes('transport') ? 'transport_ship'
      : def.combat?.weapons.some(w => (w.damageByClass.fire ?? 0) > 0) ? 'fire_ship'
      : def.combat ? 'war_galley' : 'fishing_boat';
  }
  const dims = Object.hasOwn(hulls,skin) ? hulls[skin] : undefined;
  if (!dims && id!=='shore_fish' && id!=='deep_fish' && id!=='dock') return;
  const yard = new PaintedParts();
  if (dims) ship(yard,skin,...dims);
  else if (id==='dock') landing(yard);
  else fishSchool(yard,id==='deep_fish');
  const model = yard.finish(team);
  // The ends of the oars and lateen yards are outside the hull's actual waterline.
  if (dims) model.userData.waterline = { halfBeam: dims[0], halfLength: dims[1] };
  if (dims && (skin==='treasure_junk' || skin==='cannon_galleon')) {
    model.userData.muzzlePorts = [-1,1].flatMap(side => [-.33,.13,.49].map(station => ({
      x:side*(dims[0]*.92+.125), y:.31, z:station*dims[1], dx:side, dy:0, dz:0,
    })));
  }
  return model;
}

import type { Material } from 'three';
import { PaintedParts, box, cylinder } from './painted-fallback.js';

/** A fan of bronze barrels on a low timber carriage, built into the same two surfaces as a hull. */
export function createVolleyGunFallback(team: Material, burstCount: number) {
  const parts = new PaintedParts(), timber = 0x8e603d, iron = 0x404248, bronze = 0xb58a46;
  parts.part(box,[0,.32,-.14],[.76,.14,.89],timber);
  parts.part(box,[0,.19,-.52],[.24,.10,.79],timber,0,0,-.14);
  for (const side of [-1,1]) {
    parts.part(cylinder,[side*.44,.29,-.11],[.29,.09,.29],iron,0,Math.PI/2);
    parts.part(cylinder,[side*.49,.29,-.11],[.21,.024,.21],timber,0,Math.PI/2);
    parts.part(cylinder,[side*.51,.29,-.11],[.065,.034,.065],bronze,0,Math.PI/2);
  }
  const barrels = Math.min(7,burstCount);
  const ports = [];
  for (let i=0;i<barrels;i++) {
    const x=(i/(barrels-1)-.5)*.68;
    parts.spar([x*.8,.43,-.34],[x*1.18,.51,.61],.054,bronze);
    parts.spar([x*1.15,.503,.54],[x*1.18,.51,.63],.065,iron);
    const dx=x*.38,dy=.08,dz=.97,length=Math.hypot(dx,dy,dz);
    ports.push({x:x*1.18,y:.51,z:.63,dx:dx/length,dy:dy/length,dz:dz/length});
  }
  parts.part(box,[0,.51,-.38],[.68,.27,.055],'team',0,0,-.18);
  const model = parts.finish(team);
  model.userData.muzzlePorts = ports;
  return model;
}

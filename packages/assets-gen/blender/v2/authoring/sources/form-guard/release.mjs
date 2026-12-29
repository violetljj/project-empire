// Release sockets, not blade traces. At contact, keep both ends of the
// *disappearing* island. A raised bow, a horse's nose or a quiver can all
// extend further than a held arrow. The powder tube never disappears.
export function projectileRack(id) {
  return /^v2_(?:archer|ward_bow|royal_longbowman|standard_bearer_archer|nomad_horse_archer|steppe_mangudai|cavalry_archer|repeater_crossbowman|heavy_crossbowman|skirmisher|herd_outrider|fjord_axe|carbine_dragoon|hand_cannoneer)_/.test(id);
}

export function triangles(glb, g, end) {
  const primitive = g.meshes[0].primitives[0];
  const a = g.accessors[primitive.indices], view = g.bufferViews[a.bufferView];
  if ((primitive.mode ?? 4) !== 4 || a.count%3 !== 0 || ![5123,5125].includes(a.componentType)) {
    throw Error('Expected indexed triangles');
  }
  const start = end+8+(view.byteOffset??0)+(a.byteOffset??0);
  const size = a.componentType === 5123 ? 2 : 4;
  const stride = view.byteStride ?? size;
  return Uint32Array.from({length:a.count},(_,i)=>glb.readUIntLE(start+i*stride,size));
}

// The tube and its hull kick on separate pivots. Identify the lip once
// in the unposed GLB, then follow those exact vertices in the VAT. The
// head of a jet is free, but its tail is attached for several frames.
export function nozzleRing(id, glb, g, end) {
  const joint = g.skins[0].joints.findIndex(j=>g.nodes[j].name==='Nozzle');
  if (joint < 0) throw Error(id+': no Nozzle joint');
  const attr = g.meshes[0].primitives[0].attributes;
  const read = (which, components) => {
    const a = g.accessors[which], view = g.bufferViews[a.bufferView];
    const size = ({5121:1,5123:2,5126:4})[a.componentType];
    if (!size || (components === 3) !== (size === 4)) throw Error(id+': unknown rig format');
    const p = end+8+(view.byteOffset??0)+(a.byteOffset??0);
    return i => {
      const pos = p + i * (view.byteStride ?? size*components);
      return size === 4 ? glb.readFloatLE(pos+8) : glb.readUIntLE(pos,size);
    };
  };
  const bone = read(attr.JOINTS_0,4), z = read(attr.POSITION,3);
  const ring = [];
  let endZ = -Infinity;
  for (let i=0; i<g.accessors[attr.POSITION].count; i++) {
    if (bone(i) !== joint) continue;
    ring.push(i);
    endZ = Math.max(endZ,z(i));
  }
  const lip = ring.filter(i => endZ-z(i)<.012);
  if (lip.length<3 || !(endZ>.4 && endZ<1.5)) throw Error(id+': no rim');
  return { lip };
}

export function nozzleTrack(id, lip, at, attack, keys) {
  const path = keys(attack,f=>[0,1,2].map(k=>{
    const x = lip.map(v=>at(v,f,k));
    return Math.round(500*(Math.min(...x)+Math.max(...x)));
  }));
  if (path.length<2 || path.some(p=>!p.every(Number.isFinite)) ||
      path[0][2]-Math.min(...path.map(p=>p[2]))<100) throw Error(id+': no recoil');
  return path;
}

function bore(id, vertices, at, key, tip) {
  // A conventional contact track follows one *edge* of the barrel.
  // Centre the opening on the end ring, irrespective of triangle density.
  const low = [Infinity,Infinity,Infinity], high = low.map(x=>-x);
  let count = 0;
  for (let v=0; v<vertices; v++) {
    const p = low.map((_,axis)=>at(v,key,axis));
    const dist = p.reduce((d,x,i)=>d+(x-at(tip,key,i))**2,0);
    if (dist > .083**2 || Math.abs(p[2]-at(tip,key,2)) > .008) continue;
    for (let i=0; i<3; i++) {
      low[i] = Math.min(p[i],low[i]);
      high[i] = Math.max(p[i],high[i]);
    }
    count++;
  }
  const diameter = high.map((x,i)=>x-low[i]).slice(0,2);
  if (count<8 || diameter.some(x=>x<.020 || x>.073)) throw Error(id+': invalid bore');
  return [low.map((x,i)=>Math.round(500*(x+high[i]))), [0,0,0]];
}

export function release(id, vertices, at, attack, tip, indices) {
  const last = attack.frameCount - 1;
  const foot = /^v2_(archer|ward_bow|royal_longbowman|standard_bearer_archer)_/.test(id);
  const held = foot ? 30 : id.startsWith('v2_herd_outrider_') ? 24 : Math.round(last*.56);
  const key = attack.firstFrame + held;
  if (held+2 > last) throw Error(id+': missing empty hand');
  if (/^v2_(hand_cannoneer|carbine_dragoon)_/.test(id)) return bore(id,vertices,at,key,tip);

  const span = (i,f) => {
    let d = 0;
    for (let k=0; k<3; k++) {
      const a=at(indices[i],f,k), b=at(indices[i+1],f,k), c=at(indices[i+2],f,k);
      d = Math.max(d,Math.max(a,b,c)-Math.min(a,b,c));
    }
    return d;
  };
  const pins = new Set();
  for (let i=0; i<indices.length; i+=3) {
    const d = span(i,key);
    if (d>.0017 && span(i,key+2)<Math.min(.0015,d*.12)) {
      for (let j=i; j<i+3; j++) pins.add(indices[j]);
    }
  }
  let lead, butt;
  for (const v of pins) {
    if (lead == null || at(v,key,2)>at(lead,key,2)) lead=v;
    if (butt == null || at(v,key,2)<at(butt,key,2)) butt=v;
  }
  if (lead==null || butt==null) throw Error(id+': missing loose island');
  const point = [0,1,2].map(i=>Math.round(at(lead,key,i)*1000));
  const shaft = point.map((n,i)=>n-Math.round(at(butt,key,i)*1000));
  const spanMm = Math.hypot(...shaft);
  if (spanMm<200 || spanMm>820 || point[1]<550 || shaft[2]<185) {
    throw Error(id+': unexpected shaft '+JSON.stringify({point,shaft}));
  }
  return [point,shaft];
}

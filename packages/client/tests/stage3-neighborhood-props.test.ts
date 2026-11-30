import { FogState, MILLI_TILE, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { LivingAmbience } from '../src/render/living-ambience.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const types = ['house','market','neutral_market','mill','blacksmith','barracks','archery_range','stable','stone_gate','palisade_gate'];
const frustum = new THREE.Frustum();

function town(size = 64, height = (_x: number, _z: number) => 0) {
  const cells = size * size, scene = new THREE.Scene();
  const map: MapDocument = { id:'blocks', name:'Street blocks', templateId:'open_plains', formatVersion:1,
    seed:318, width:size, height:size, terrain:Array(cells).fill('grass'), elevation:Array(cells).fill(0),
    playerStarts:[], placements:[], triggers:[] };
  const fog = new Uint8Array(cells).fill(FogState.VISIBLE);
  const fogTexture = new THREE.DataTexture(new Uint8Array(cells*4).fill(255),size,size);
  const terrain = { fogTexture, fullyVisible:{value:false}, getHeightAtWorld:height,
    getNormalAtWorld:(x: number,z: number,out = new THREE.Vector3()) =>
      out.set(height(x-.05,z)-height(x+.05,z),.1,height(x,z-.05)-height(x,z+.05)).normalize() } as TerrainRig;
  const ambience = new LivingAmbience(scene,map,terrain);
  const nodes = new Map<number, Parameters<LivingAmbience['track']>[0]>();
  function add(id: number, defId: string, x: number, z: number, options: Partial<EntityRenderState> = {}) {
    const def = registry.getEntity(defId), model = new THREE.Group(), root = new THREE.Group();
    const entity: EntityRenderState = { id, defId, kind:'building', ownerId: defId === 'neutral_market' ? -1 : 0,
      archStyle:'west_europe', age:'castle', x:x*MILLI_TILE, y:z*MILLI_TILE, z:0, facingMilliDeg:0,
      hp:100, maxHp:100, action:'idle', footprintTilesX:def.footprint.tilesX, footprintTilesY:def.footprint.tilesY,
      ...options };
    root.position.set(x,height(x,z),z); root.add(model); model.rotation.y = entity.facingMilliDeg*Math.PI/180000;
    const node = {entity,root,model,modelHeight:2,inView:true};
    nodes.set(id,node); ambience.track(node,def);
    return node;
  }
  let tick = 0;
  function frame() {
    tick += 20;
    ambience.syncTown({tick,players:[],events:[]});
    ambience.frame(tick/20,fog,frustum);
  }
  function batches(): THREE.InstancedMesh[] {
    const group = scene.getObjectByName('Neighborhood props');
    const found: THREE.InstancedMesh[] = [];
    group?.traverse(object => { if (object instanceof THREE.InstancedMesh) found.push(object); });
    return found;
  }
  function pieces() {
    const matrix = new THREE.Matrix4();
    return batches().flatMap(mesh => {
      mesh.geometry.computeBoundingBox();
      return Array.from({length:mesh.visible ? mesh.count : 0}, (_,i) => {
        mesh.getMatrixAt(i,matrix);
        return mesh.geometry.boundingBox!.clone().applyMatrix4(matrix);
      });
    });
  }
  function remove(id: number) { ambience.untrack(nodes.get(id)!.root); nodes.delete(id); }
  function dispose() { ambience.dispose(); fogTexture.dispose(); }
  return {map,scene,fog,add,remove,frame,batches,pieces,dispose};
}

function overlaps(b: THREE.Box3, x: number,z: number,hx: number,hz: number): boolean {
  const epsilon = .001;
  return b.min.x < x+hx-epsilon && b.max.x > x-hx+epsilon && b.min.z < z+hz-epsilon && b.max.z > z-hz+epsilon;
}

it('dresses every supported building only after completion, along its outside edge, and recycles on death or removal', () => {
  const city=town();
  try {
    const buildings = types.map((type,i) => city.add(i+1,type,6+i%5*11,8+Math.floor(i/5)*14,{constructionProgress:.8}));
    city.frame();
    expect(city.pieces()).toHaveLength(0);
    buildings.forEach(node => { node.entity.constructionProgress=1; });
    city.frame();
    const pieces = city.pieces();
    for (const {entity,root} of buildings) {
      const {x,z} = root.position, hx = entity.footprintTilesX!/2, hz = entity.footprintTilesY!/2;
      const nearby = pieces.filter(b => overlaps(b,x,z,hx+1.2,hz+1.2));
      expect(nearby.length,entity.defId).toBeGreaterThan(0);
      expect(nearby.some(b => overlaps(b,x,z,hx,hz)),entity.defId).toBe(false);
      // A prop's handle or cart wheel may project beyond its anchor.
      expect(nearby.some(b => {
        const center = b.getCenter(new THREE.Vector3());
        const setback = Math.hypot(Math.max(0,Math.abs(center.x-x)-hx),Math.max(0,Math.abs(center.z-z)-hz));
        return setback >= .25-1e-4 && setback <= .85+1e-4;
      }),entity.defId).toBe(true);
    }
    buildings[0]!.entity.hp=0; buildings[0]!.entity.action='dead';
    for (const {entity} of buildings.slice(1)) city.remove(entity.id);
    city.frame();
    expect(city.pieces()).toHaveLength(0);
  } finally { city.dispose(); }
});

it('produces the same layout after reverse discovery and keeps static GPU buffers untouched on subsequent frames', () => {
  const a=town(), b=town();
  try {
    const add = (city:typeof a,i:number) => city.add(83+i,types[i]!,8+i%3*4,9+Math.floor(i/3)*5,
      {facingMilliDeg:90000*(i%4)});
    const ids=[0,1,2,3,4,5,6,7];
    ids.forEach(i => add(a,i)); ids.reverse().forEach(i => add(b,i)); a.frame(); b.frame();
    const signature = (city:typeof a) => {
      const matrix=new THREE.Matrix4(), paint=new THREE.Color();
      return city.batches().flatMap(mesh => Array.from({length:mesh.count},(_,i) => {
        mesh.getMatrixAt(i,matrix);
        if (mesh.instanceColor) mesh.getColorAt(i,paint);
        return [mesh.name,...matrix.elements,...paint.toArray()].join(',');
      })).sort();
    };
    expect(signature(a).length).toBeGreaterThan(0);
    expect(signature(a)).toEqual(signature(b));
    const buffers = a.batches().map(m => m.instanceMatrix);
    const versions = buffers.map(buffer => buffer.version);
    a.frame(); a.frame();
    expect(buffers.map(buffer => buffer.version)).toEqual(versions);
    a.fog.fill(FogState.EXPLORED); a.frame();
    expect(signature(a)).toEqual(signature(b));
    a.fog.fill(FogState.UNEXPLORED); a.frame();
    expect(a.pieces()).toHaveLength(0); // Also prevents shadows leaking out of unseen streets.
    a.fog.fill(FogState.VISIBLE); a.frame();
    expect(signature(a)).toEqual(signature(b));
  } finally { a.dispose(); b.dispose(); }
});

it('leaves the full gate span and both approaches clear in all four orientations, even with adjacent walls and houses', () => {
  const city=town();
  try {
    const gates = [1,3,5,1].map((span,i) => {
      const x=13+i%2*22, z=13+Math.floor(i/2)*22, alongX=i%2===0;
      const width=alongX ? span : 1, depth=alongX ? 1 : span;
      const id=i*10+1, defId=i<2 ? 'stone_gate' : 'palisade_gate';
      city.add(id,defId,x,z,{footprintTilesX:width,footprintTilesY:depth,facingMilliDeg:i*90000});
      for (const sign of [-1,1]) city.add(id+(sign+3)/2, i<2 ? 'stone_wall' : 'palisade_wall',
        x+(alongX ? sign*(span/2+.5) : 0), z+(alongX ? 0 : sign*(span/2+.5)));
      return {x,z,width,depth,alongX};
    });
    city.frame();
    for (const {x,z,width,depth} of gates)
      expect(city.pieces().some(b => overlaps(b,x,z,width/2+1.15,depth/2+1.15))).toBe(true);
    gates.forEach(({x,z,alongX},i) => city.add(120+i,'house',x+(alongX ? 0 : 3),z+(alongX ? 3 : 0)));
    city.frame();
    for (const {x,z,width,depth,alongX} of gates) {
      const hx=width/2+(alongX ? 0 : 1.5), hz=depth/2+(alongX ? 1.5 : 0);
      expect(city.pieces().some(b => overlaps(b,x,z,hx,hz))).toBe(false);
    }
  } finally { city.dispose(); }
});

it('reserves new building footprints immediately and avoids water, steep slopes and the entrance', () => {
  const city=town(64,(x,z) => z>30 && x<24 ? (x-14)*2 : 0);
  try {
    for (let z=3;z<16;z++) for (let x=3;x<16;x++) city.map.terrain[z*64+x]=(x+z)%2 ? 'shallow_water':'deep_water';
    for (let z=31;z<50;z++) for (let x=0;x<24;x++) city.map.elevation[z*64+x]=x%2 ? 3 : 0;
    city.add(1,'mill',10,10); city.add(2,'house',14,38);
    const home=city.add(3,'house',38,12,{facingMilliDeg:90000});
    city.frame();
    const pieces=city.pieces(), {x,z}=home.root.position;
    expect(pieces.length).toBeGreaterThan(0);
    expect(pieces.every(b => b.min.x>30)).toBe(true);
    expect(pieces.some(b => overlaps(b,x+1.75,z,.75,.38))).toBe(false);
    const sample=pieces[0]!.getCenter(new THREE.Vector3()), dx=sample.x-x, dz=sample.z-z;
    const bx=x+(Math.abs(dx)>Math.abs(dz) ? Math.sign(dx)*2 : 0);
    const bz=z+(Math.abs(dx)>Math.abs(dz) ? 0 : Math.sign(dz)*2);
    expect(pieces.some(b => overlaps(b,bx,bz,1,1))).toBe(true);
    city.add(4,'farm',bx,bz,{footprintTilesX:2,footprintTilesY:2,constructionProgress:.15});
    city.frame();
    expect(city.pieces().some(b => overlaps(b,bx,bz,1,1))).toBe(false);
    city.remove(4); city.frame();
    expect(city.pieces().some(b => overlaps(b,bx,bz,1,1))).toBe(true);
  } finally { city.dispose(); }
});

it('bounds actual color-pass draws and submitted triangles for an entire district, and releases each owned resource once', () => {
  const city=town(128);
  let disposed=false;
  try {
    for (let i=0;i<144;i++) city.add(i+1,types[i%types.length]!,5+i%12*9,5+Math.floor(i/12)*9);
    city.frame();
    const meshes=city.batches(), materials=new Set(meshes.flatMap(m => m.material)), geometries=new Set(meshes.map(m=>m.geometry));
    expect(meshes.length).toBeGreaterThan(0); expect(meshes.length).toBeLessThanOrEqual(6);
    const draws=meshes.reduce((n,m) => n+(m.visible && m.count ? (Array.isArray(m.material) ? m.geometry.groups.length : 1) : 0),0);
    expect(draws).toBeGreaterThan(0); expect(draws).toBeLessThanOrEqual(6);
    expect(meshes.every(m=>m.castShadow && m.receiveShadow)).toBe(true);
    const tris=meshes.reduce((n,m)=>n+m.count*(m.geometry.index?.count ?? m.geometry.getAttribute('position').count)/3,0);
    expect(tris).toBeGreaterThan(0); expect(tris).toBeLessThanOrEqual(25000);
    const releases=[...meshes,...geometries,...materials].map(resource => vi.spyOn(resource,'dispose'));
    city.dispose(); disposed=true;
    expect(city.scene.getObjectByName('Neighborhood props')).toBeUndefined();
    expect(releases.every(spy=>spy.mock.calls.length===1)).toBe(true);
  } finally { if (!disposed) city.dispose(); }
});

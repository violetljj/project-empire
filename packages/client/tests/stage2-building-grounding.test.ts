import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import type { EntityRenderState } from '@empire/contracts';
import { BuildingFoundations } from '../src/render/building-foundations.js';
import { FoundationSediment } from '../src/render/foundation-sediment.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

function town(height: (x: number, z: number) => number) {
  const scene = new THREE.Scene(), foundations = new BuildingFoundations();
  const tex = new THREE.DataTexture(new Uint8Array(4),1,1);
  const fog = new SceneryFog(tex,1,1,{ value: true });
  const terrain = { getHeightAtWorld: height } as TerrainRig;
  const pad = new THREE.BoxGeometry(2,.08,2).translate(0,.04,0);
  const body = new THREE.BoxGeometry(1.5,1.6,1.4).translate(0,.88,0);
  const stone = new THREE.MeshStandardMaterial();
  let nextId = 0;
  function place(defId: string, x = 10, z = 12, facingMilliDeg = 0) {
    const root = new THREE.Group(), marks = new THREE.Group(), model = new THREE.Group();
    model.userData.assetModelId = defId;
    model.add(new THREE.Mesh(pad,stone),new THREE.Mesh(body,stone)); root.add(model,marks);
    root.position.set(x,height(x,z),z);
    const e: EntityRenderState = { id: ++nextId, defId, kind: 'building', ownerId: 0,
      hp: 100, maxHp: 100, archStyle: 'generic', age: 'castle', action: 'idle',
      x: x*1000, y: z*1000, z: 0, facingMilliDeg, footprintTilesX: 2, footprintTilesY: 2 };
    const { group, base } = foundations.place(e,root,model,marks,terrain);
    const subject = fog.track(group,-1);
    scene.add(root);
    return { root, model, base, marks, subject };
  }
  function batches() {
    return scene.children.filter((node): node is THREE.InstancedMesh => node instanceof THREE.InstancedMesh && node.visible);
  }
  function dispose(afterFoundations?: () => void) {
    foundations.dispose();
    try { afterFoundations?.(); }
    finally { fog.dispose(); pad.dispose(); body.dispose(); stone.dispose(); tex.dispose(); }
  }
  return { place, batches, dispose, foundations, pad };
}

it('seats all five village pads in the turf on level and gently rolling ground', () => {
  for (const grade of [0,.035]) {
    const height = (x: number) => 2+grade*(x-10);
    const field = town(height);
    try {
      for (const [i,id] of ['market','mill','house','barracks','blacksmith'].entries()) {
        const {root,model,marks} = field.place(id,10+3*i);
        // The 8 cm authored perimeter is flush on level ground, at most 2 cm proud on a gentle grade.
        expect(root.position.y+.08-height(root.position.x-1)).toBeLessThan(.02);
        expect(root.position.y+1.68-height(root.position.x)).toBeGreaterThan(1.5);
        expect(root.children).toEqual([model,marks]);
        expect(root.position.y+marks.position.y).toBeGreaterThan(height(root.position.x));
      }
      expect(field.batches().map(mesh => mesh.name)).toEqual(['Foundation verge clusters']);
    } finally { field.dispose(); }
  }
});

it('fills only the exposed downhill side and splays its toe into the sampled terrain', () => {
  const height = (x: number) => 2+.42*(x-10);
  const field = town(height);
  try {
    const {root} = field.place('market');
    const toe = field.batches().find(mesh => mesh.name === 'Foundation slope toes')!;
    expect(toe.count).toBeGreaterThan(0);
    expect(toe.count).toBeLessThanOrEqual(32);
    expect(toe.geometry.getAttribute('position').count).toBe(3);
    const face = new THREE.Matrix4(), vertex = new THREE.Vector3();
    let lowestX = Infinity;
    for (let i = 0; i < toe.count; i++) {
      toe.getMatrixAt(i,face);
      for (let k = 0; k < 3; k++) {
        vertex.fromBufferAttribute(toe.geometry.getAttribute('position'),k).applyMatrix4(face);
        expect(vertex.x).toBeLessThan(11); // The uphill facade has no retaining wall.
        if (k === 0) expect(vertex.y).toBeCloseTo(root.position.y+.012,5);
        if (k === 2) expect(vertex.y).toBeLessThan(height(vertex.x));
        lowestX = Math.min(lowestX,vertex.x);
      }
    }
    expect(lowestX).toBeLessThan(8.9); // Beyond the nominal x=9 facade, with a battered face.
  } finally { field.dispose(); }
});

it('keeps the market cart track and house doorstep aligned with the front facade', () => {
  const field = town(() => 0);
  try {
    for (const id of ['market','house','blacksmith']) {
      const styles = [0,90000,180000,270000].map(yaw => field.place(id,10,12,yaw).base.yardStyle);
      expect(new Set(styles).size).toBe(4);
    }
    const wall = field.place('stone_wall').base;
    expect(wall.yardStyle).toBeGreaterThan(0);
    expect(wall.yardStyle).not.toBe(field.place('house').base.yardStyle);
  } finally { field.dispose(); }
});

it('chamfers the corners and breaks a two-level drop into a coursed shoulder and a short buried toe', () => {
  const height = (x: number) => .75*(x-9);
  const field = town(height);
  try {
    const {root} = field.place('stone_wall');
    const toe = field.batches().find(mesh => mesh.name === 'Foundation slope toes')!;
    const matrix = new THREE.Matrix4(), vertex = new THREE.Vector3();
    const lip = root.position.y+.012;
    let shoulder = false, buried = false, bevel = false;
    for (let i = 0; i < toe.count; i++) {
      toe.getMatrixAt(i,matrix);
      for (let j = 0; j < 3; j++) {
        vertex.fromBufferAttribute(toe.geometry.getAttribute('position'),j).applyMatrix4(matrix);
        expect(vertex.x).toBeGreaterThanOrEqual(9-.291);
        const clearance = vertex.y-height(vertex.x);
        shoulder ||= clearance > .1 && vertex.y < lip-.1;
        buried ||= clearance < -.015;
        bevel ||= Math.abs(vertex.y-lip) < .001 && vertex.x < 9.12 && vertex.z < 11.12;
        expect(toe.geometry.getAttribute('retaining').getX(j)).toBe(1);
      }
    }
    expect({shoulder,buried,bevel}).toEqual({shoulder:true,buried:true,bevel:true});
    expect(toe.count).toBeLessThan(70);
  } finally { field.dispose(); }
});

it('weathers later age-up footstones before fog tracking and keeps the two buildings in one material batch', () => {
  const tex = new THREE.DataTexture(new Uint8Array(4),1,1);
  const fog = new SceneryFog(tex,1,1,{value:true}), sediment = new FoundationSediment();
  const ground = new THREE.PlaneGeometry(1,1);
  for (const attr of ['color','aCover','aSplat'])
    ground.setAttribute(attr,new THREE.Float32BufferAttribute(new Float32Array(4*3),3));
  const terrain = {fogTexture:tex, terrainMesh:{geometry:ground}} as TerrainRig;
  const marble = new THREE.MeshStandardMaterial({name:'Evolution marble'});
  const buildings = [fog.track(new THREE.Group(),0),fog.track(new THREE.Group(),0)];
  try {
    const stones = buildings.map(building => {
      sediment.apply(building,0,terrain);
      const kit = new THREE.Group(); kit.name = 'Evolution_body';
      building.root.add(kit);
      const block = new THREE.Mesh(ground,marble); kit.add(block);
      const part = fog.track(kit,0).parts[0]!;
      kit.removeFromParent();
      const detached = new THREE.Mesh(ground,marble); kit.add(detached);
      expect(detached.material).toBe(marble);
      return part;
    });
    for (const key of ['lit','remembered'] as const) {
      const slot = stones[0]![key] as THREE.Material;
      expect(slot).toBe(stones[1]![key]);
      expect(slot.customProgramCacheKey()).toContain('/ground-silt');
    }
  } finally {
    buildings.forEach(building => sediment.release(building));
    sediment.dispose(); fog.dispose(); tex.dispose(); ground.dispose(); marble.dispose();
  }
});

it('shares two opaque draws across a hillside district, compacts removals and disposes its GPU buffers', () => {
  const field = town(x => x*.42);
  let checkDisposal: (() => void) | undefined;
  try {
    const actors = Array.from({length:24},(_,i) => field.place('house',4+i*3));
    const verges = field.batches().find(mesh => mesh.name === 'Foundation verge clusters')!;
    expect(verges.count).toBe(48);
    for (let i = 0; i < 30; i++) field.place('stone_wall',4+i,24);
    const batches = field.batches();
    expect(batches).toHaveLength(2);
    expect(verges.count).toBeGreaterThan(48);
    expect(verges.geometry.getAttribute('position').count/3).toBe(13);
    expect(batches[0]!.material).toBe(batches[1]!.material);
    expect(batches.every(b => !b.castShadow)).toBe(true);
    const before = verges.count;
    field.foundations.release(actors[8]!.subject);
    actors[8]!.root.removeFromParent();
    expect(verges.count).toBe(before-2);
    const last = actors.at(-1)!;
    last.root.removeFromParent();
    expect(verges.count).toBe(before-4);
    field.foundations.release(last.subject);

    const releases = batches.flatMap(b => [vi.spyOn(b,'dispose'),vi.spyOn(b.geometry,'dispose')]);
    const shared = vi.spyOn(verges.material as THREE.Material,'dispose');
    const authored = vi.spyOn(field.pad,'dispose');
    checkDisposal = () => {
      expect(releases.every(r => r.mock.calls.length === 1)).toBe(true);
      expect(shared).toHaveBeenCalledTimes(1);
      expect(authored).not.toHaveBeenCalled();
      expect(batches.every(b => b.parent === null)).toBe(true);
    };
  } finally { field.dispose(checkDisposal); }
});

import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { BuildingFoundations } from '../src/render/building-lifecycle-fx.js';
import { FactionPennants } from '../src/render/faction-pennants.js';
import { FoundationSediment } from '../src/render/foundation-sediment.js';
import { LivingAmbience } from '../src/render/living-ambience.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

const house: EntityRenderState = { id: 1, kind: 'building', defId: 'house', ownerId: 0, archStyle: 'generic',
  age: 'feudal', x: 0, y: 0, z: 0, hp: 100, maxHp: 100, action: 'idle', facingMilliDeg: 0,
  footprintTilesX: 5, footprintTilesY: 5 };
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const ground = { getHeightAtWorld: () => 2 } as TerrainRig;

function instance(model: THREE.Group, x: number, z: number) {
  const root = new THREE.Group();
  root.position.set(x, 2, z); root.add(model); root.updateMatrixWorld();
  return { root, model, modelHeight: 3, entity: house, inView: true, factionColorIndex: 0,
    fog: { state: FogState.VISIBLE } };
}

function batchPosition(scene: THREE.Scene, name: string, index: number) {
  const matrix = new THREE.Matrix4();
  (scene.getObjectByName(name) as THREE.InstancedMesh).getMatrixAt(index,matrix);
  return new THREE.Vector3().setFromMatrixPosition(matrix);
}

it('measures a contact outline once and projects its actual footprint under yaw, scale and translation', () => {
  const geometry = new THREE.BufferGeometry();
  const points = new THREE.Float32BufferAttribute([0,0,0, 2,0,0, 0,0,1, 8,2,8, 4,.095,0],3);
  geometry.setAttribute('position',points);
  const model = new THREE.Group();
  model.userData.assetModelId = 'asymmetric-house';
  model.add(new THREE.Mesh(geometry));
  const buildings = new BuildingFoundations();
  const base = (actor: ReturnType<typeof instance>) =>
    buildings.place(house,actor.root,actor.model,new THREE.Group(),ground).base;
  expect(base(instance(model,6,8))).toMatchObject({ x: 8, z: 8.5, halfX: 2, halfZ: .5 });
  const reads = vi.spyOn(points,'getY');
  const clone = model.clone();
  clone.rotation.y = Math.PI / 4;
  clone.scale.set(2,2,3);
  const actor = instance(clone,10,20), result = base(actor);
  // The raised ledge now clears the ground slice. The missing fourth corner
  // must not widen the rotated, triangular ground plate.
  expect(result.x).toBeCloseTo(10 + Math.SQRT2);
  expect(result.halfX).toBeCloseTo(Math.SQRT2);
  expect(result.halfZ).toBeCloseTo(3.5 * Math.SQRT1_2);
  expect(reads).not.toHaveBeenCalled();
  clone.userData.assetModelId = 'other-house';
  base(actor);
  expect(reads).toHaveBeenCalled();
  buildings.dispose(); geometry.dispose();
});

it('places a shared roof triangle on each clone and follows the individual chimney socket', () => {
  const scene = new THREE.Scene(), flags = new FactionPennants(scene);
  const map = { width: 64, height: 64, terrain: [], placements: [], playerStarts: [], seed: 1 } as unknown as MapDocument;
  const towns = new LivingAmbience(scene,map,{ ...ground, fogTexture: new THREE.DataTexture() });
  const model = new THREE.Group(), roof = new THREE.BufferGeometry();
  const points = new THREE.Float32BufferAttribute([1,3,0, 1,3,1, 2,3,0],3);
  roof.setAttribute('position',points);
  model.userData.assetModelId = 'roof-with-flue';
  const chimney = new THREE.Object3D();
  chimney.name = 'SOCKET_SMOKE'; chimney.position.set(1.4,3.1,.3);
  model.add(new THREE.Mesh(roof),chimney);
  const a = instance(model,10,10);
  flags.track(a,registry.getEntity('barracks')); towns.track(a); flags.frame(1);
  const reads = vi.spyOn(points,'getX');
  const clone = model.clone();
  clone.rotation.y = Math.PI/2; clone.scale.set(1.5,2,1);
  const b = instance(clone,26,18);
  const visits = vi.spyOn(clone,'getObjectByName');
  flags.track(b,registry.getEntity('barracks')); towns.track(b); flags.frame(2);
  expect(reads).not.toHaveBeenCalled();
  expect(visits).not.toHaveBeenCalled();
  const anchor = new THREE.Vector3(4/3,3,1/3).applyMatrix4(clone.matrixWorld);
  expect(batchPosition(scene,'Faction pennants',1).distanceTo(anchor)).toBeLessThan(1e-5);
  clone.children[1]!.position.y += .4;
  clone.updateMatrixWorld();
  const smoke = clone.children[1]!.getWorldPosition(new THREE.Vector3());
  towns.frame(2,new Uint8Array(64*64).fill(FogState.VISIBLE),new THREE.Frustum());
  expect(batchPosition(scene,'Chimney wisps',1).distanceTo(smoke)).toBeLessThan(1e-5);
  towns.dispose(); flags.dispose(); roof.dispose();
});

it('primes reusable ground-silt programs and retains their materials until battlefield teardown', () => {
  const fogTex = new THREE.DataTexture(new Uint8Array(4),1,1);
  const fog = new SceneryFog(fogTex,1,1,{ value: true });
  const geo = new THREE.PlaneGeometry();
  for (const key of ['color','aSplat','aCover']) geo.setAttribute(key,new THREE.Float32BufferAttribute(new Float32Array(12),3));
  const terrain = { fogTexture: fogTex, terrainMesh: new THREE.Mesh(geo) } as TerrainRig;
  const sediment = new FoundationSediment(), probes: THREE.Material[] = [];
  const compile = vi.fn((root: THREE.Object3D, clipped: boolean) => {
    expect(root.visible).toBe(true);
    root.traverse(part => {
      if (!(part instanceof THREE.Mesh)) return;
      const mat = part.material as THREE.Material;
      expect(part.frustumCulled).toBe(false);
      expect(mat.clippingPlanes?.length ?? 0).toBe(clipped ? 1 : 0);
      probes.push(mat);
    });
  });
  sediment.prewarm(fog,terrain,compile); sediment.prewarm(fog,terrain,compile);
  expect(compile).toHaveBeenCalledTimes(2);
  expect(probes).toHaveLength(6);
  expect(probes.slice(0,3).every(m => m.customProgramCacheKey().endsWith('/ground-silt'))).toBe(true);
  expect(probes.slice(3).every(m => m.customProgramCacheKey().endsWith('/ground-silt/construction-dust'))).toBe(true);
  const disposed = probes.map(m => vi.spyOn(m,'dispose'));
  expect(disposed.every(spy => !spy.mock.calls.length)).toBe(true);
  sediment.dispose();
  expect(disposed.every(spy => spy.mock.calls.length === 1)).toBe(true);
  fog.dispose(); fogTex.dispose(); geo.dispose();
});

import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { AtmosphereFx } from '../src/render/atmosphere-fx.js';
import type { BuildingBase } from '../src/render/building-lifecycle-fx.js';
import { markShadowGeometry } from '../src/render/shadow-geometry.js';
import { StaticShadowCache } from '../src/render/static-shadow-cache.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';

it('submits one world-space apron mesh and uploads only the damaged building slice', () => {
  const map: MapDocument = { id: 'earth', name: 'Earth', templateId: 'open_plains', width: 16, height: 16, seed: 1,
    terrain: Array(256).fill('grass'), elevation: Array(256).fill(1), placements: [], playerStarts: [] };
  const scene = new THREE.Scene(), terrain = buildTerrainRig(map);
  const fx = new AtmosphereFx(scene, map, terrain);
  const target = new THREE.Vector3(), frustum = new THREE.Frustum();
  const frame = () => fx.frame(0, target, frustum, false, null, 0);
  const first: BuildingBase = { x: 3.5, z: 3.5, halfX: 1, halfZ: 1, blend: true };
  const second: BuildingBase = { ...first, x: 11.5, groundScorch: .25 };
  const firstMarks = new THREE.Group(), secondMarks = new THREE.Group();
  firstMarks.position.set(10, 20, 30);
  secondMarks.rotation.x = .5;
  scene.add(firstMarks, secondMarks);
  try {
    fx.addBuilding(1, firstMarks, first, false);
    fx.addBuilding(2, secondMarks, second, true);
    first.onGroundScorch!(.125);
    const mesh = scene.getObjectByName('Compacted earth') as THREE.Mesh;
    expect(mesh.visible).toBe(false);
    frame();
    const draws: THREE.Object3D[] = [];
    scene.traverseVisible(obj => { if (obj instanceof THREE.Mesh && obj.name === 'Compacted earth') draws.push(obj); });
    expect(draws).toEqual([mesh]);
    expect(mesh).toMatchObject({ parent: scene, renderOrder: 1, frustumCulled: false, matrixAutoUpdate: false });
    expect(firstMarks.children).toEqual([]);
    expect(secondMarks.children).toEqual([]);
    const geometry = mesh.geometry;
    expect(geometry.groups).toEqual([]);
    expect(geometry.index!.count).toBe(2 * 5 * 5 * 6);
    const position = geometry.getAttribute('position'), count = 36;
    expect([position.getX(0), position.getY(0), position.getZ(0)]).toEqual([1, Math.fround(terrain.getHeightAtWorld(1, 1)), 1]);
    expect(position.getX(count)).toBe(9);
    const scorch = geometry.getAttribute('groundScorch') as THREE.BufferAttribute;
    expect(scorch.array.slice(0, count)).toEqual(new Float32Array(count).fill(.125));
    second.onGroundScorch!(.75);
    expect(scorch.updateRanges).toEqual([{ start: count, count }]);
    expect(scorch.version).toBe(1);
    expect(scorch.array.slice(0, count)).toEqual(new Float32Array(count).fill(.125));
    expect(scorch.array.slice(count)).toEqual(new Float32Array(count).fill(.75));
    frame();
    expect(mesh.geometry).toBe(geometry);

    const disposed = vi.spyOn(geometry, 'dispose');
    fx.removeBuilding(1);
    expect(first.onGroundScorch).toBeUndefined();
    expect(disposed).not.toHaveBeenCalled();
    frame();
    expect(disposed).toHaveBeenCalledOnce();
    const remaining = mesh.geometry.getAttribute('groundScorch') as THREE.BufferAttribute;
    expect(remaining.array).toEqual(new Float32Array(count).fill(.75));
    second.onGroundScorch!(.5);
    expect(remaining.updateRanges).toEqual([{ start: 0, count }]);
    fx.removeBuilding(2);
    frame();
    expect(mesh.visible).toBe(false);
  } finally {
    fx.dispose();
    terrain.dispose();
  }
  expect(scene.getObjectByName('Compacted earth')).toBeUndefined();
});

it('retains baked depth through uploads, quantization boundary crossings and slot swaps', () => {
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight();
  sun.position.set(0, 10, 10);
  sun.shadow.mapSize.set(32, 32);
  scene.add(sun, sun.target);
  const geometry = new THREE.BoxGeometry(), material = new THREE.MeshBasicMaterial();
  const building = new THREE.Mesh(geometry, material);
  building.position.x = -2;
  building.castShadow = true;
  markShadowGeometry(building);
  const trees = new THREE.InstancedMesh(geometry, material, 2);
  trees.name = 'Resource instances';
  trees.castShadow = true;
  scene.add(building, trees);
  const shadowMap = { enabled: true, autoUpdate: false, needsUpdate: true, type: THREE.PCFSoftShadowMap };
  const renderer = { shadowMap, clear() {}, getContext: () => ({}), properties: { get: () => undefined } };
  const cache = new StaticShadowCache(renderer as unknown as THREE.WebGLRenderer, scene, sun);
  const camera = new THREE.OrthographicCamera(), pose = new THREE.Matrix4();
  const clock = vi.spyOn(performance, 'now');
  const setTrees = (x: number, tilt = 0, swap = false) => {
    trees.setMatrixAt(swap ? 1 : 0, pose.makeRotationZ(tilt).setPosition(x, 0, 0));
    trees.setMatrixAt(swap ? 0 : 1, pose.makeTranslation(2, 0, 0));
    trees.instanceMatrix.needsUpdate = true;
  };
  const frame = (now: number) => {
    clock.mockReturnValue(now);
    shadowMap.needsUpdate = true;
    scene.updateMatrixWorld();
    cache.render(() => { sun.shadow.map ??= new THREE.WebGLRenderTarget(32, 32); }, [sun], scene, camera);
  };
  try {
    setTrees(.024);
    frame(0);
    for (let i = 1; i <= 8; i++) {
      setTrees(i % 2 ? .047 : .024, i % 2 ? Math.asin(.025) : 0, i % 2 === 0);
      frame(i * 160);
    }
    expect(cache.getStats()).toMatchObject({ rebuilds: 1, hits: 8 });

    // The small step from the previous upload exceeds the tolerance from the baked pose.
    setTrees(0);
    frame(1440);
    expect(cache.getStats()).toMatchObject({ rebuilds: 1, hits: 9 });
    setTrees(-.010);
    frame(1600);
    expect(cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-changed' });
    frame(2051);
    expect(cache.getStats()).toMatchObject({ rebuilds: 3, lastReason: 'caster-settled' });

    trees.count = 1;
    frame(2210);
    expect(cache.getStats()).toMatchObject({ rebuilds: 4, lastReason: 'caster-changed' });
  } finally {
    clock.mockRestore();
    cache.dispose();
    trees.dispose();
    sun.shadow.dispose();
    material.dispose();
    geometry.dispose();
  }
});

import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import type { AssetManager } from '../src/assets/asset-manager.js';
import type { EntitySurface } from '../src/render/entity-death-fx.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { ResourceVisual } from '../src/render/resource-visuals.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { VfxSystem } from '../src/render/vfx-system.js';
import { WallBatches } from '../src/render/wall-batches.js';

function createTreeActor(scene: THREE.Scene, fogCache: SceneryFog, geometry: THREE.BufferGeometry,
  material: THREE.MeshStandardMaterial, id: number, x: number) {
  const root = new EntityGroup(), model = new THREE.Group();
  const mesh = new THREE.Mesh(geometry, material);
  model.add(mesh);
  root.add(model);
  root.position.set(x, 0, 0);
  scene.add(root);
  root.updateMatrixWorld(true);
  const fog = fogCache.track(model, 0);
  fogCache.update(fog, Uint8Array.of(FogState.VISIBLE));
  const entity: EntityRenderState = {
    id, ownerId: -1, kind: 'resource', defId: 'oak_tree', archStyle: 'generic', age: 'dark',
    x: x * 1000, y: 0, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle',
    resourceInitial: 150, resourceRemaining: 150,
  };
  const vfx = {
    spawnWorkBurst: vi.fn(), spawnBurst: vi.fn(), spawnSmokePuff: vi.fn(),
  } as unknown as VfxSystem;
  const resource = new ResourceVisual(entity, root, model, {} as AssetManager, vfx,
    {} as EntitySurface, () => 0, new THREE.Frustum(
      new THREE.Plane(new THREE.Vector3(1, 0, 0), 100),
      new THREE.Plane(new THREE.Vector3(-1, 0, 0), 100),
      new THREE.Plane(new THREE.Vector3(0, 1, 0), 100),
      new THREE.Plane(new THREE.Vector3(0, -1, 0), 100),
      new THREE.Plane(new THREE.Vector3(0, 0, 1), 100),
      new THREE.Plane(new THREE.Vector3(0, 0, -1), 100),
    ));
  resource.sync(entity, true);
  return { root, model, mesh, fog, entity, resource, motion: { mixer: null } };
}

it('keeps standing trees batched in-place during axe chop shake without flickering geometry', () => {
  const scene = new THREE.Scene();
  const walls = new WallBatches(scene);
  const fogTex = new THREE.DataTexture();
  const fogCache = new SceneryFog(fogTex, 1, 1, { value: true });
  const geometry = new THREE.BoxGeometry(1, 3, 1);
  const material = new THREE.MeshStandardMaterial({ color: 0x3b6e35 });
  const a = createTreeActor(scene, fogCache, geometry, material, 1, 0);
  const b = createTreeActor(scene, fogCache, geometry, material, 2, 4);
  try {
    walls.track(a);
    walls.track(b);
    walls.frame(null, false, [a, b]);
    const batchMesh = scene.children.find((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh);
    expect(batchMesh).toBeDefined();
    expect(batchMesh!.count).toBe(2);
    expect(a.mesh.layers.mask).toBe(0);
    expect(a.resource.batchReady).toBe(true);
    expect(a.resource.active).toBe(false);

    a.resource.hit(new THREE.Vector3(1, 0, 0));
    expect(a.resource.batchReady).toBe(true);
    expect(a.resource.active).toBe(true);

    expect(a.resource.frame(0.05, 1, true, true)).toBe(true);
    a.root.invalidateMatrix();
    a.root.updateMatrixWorld();
    walls.frame(null, false, [a, b]);
    expect(a.mesh.layers.mask).toBe(0);
    expect(batchMesh!.count).toBe(2);
    expect(a.model.rotation.z).not.toBe(0);

    expect(a.resource.frame(0.2, 1.2, true, true)).toBe(true);
    expect(a.resource.active).toBe(false);
    expect(a.model.rotation.x).toBe(0);
    expect(a.model.rotation.z).toBe(0);
    expect(a.resource.batchReady).toBe(true);
  } finally {
    a.resource.dispose();
    b.resource.dispose();
    walls.dispose();
    fogCache.dispose();
    geometry.dispose();
    material.dispose();
    fogTex.dispose();
  }
});

it('applies compactForest hysteresis cleanly across triangle thresholds', () => {
  const scene = new THREE.Scene();
  const walls = new WallBatches(scene) as unknown as {
    compactForest: boolean;
    forestTriangles: number;
    frame(frustum: THREE.Frustum | null, viewChanged: boolean): void;
  };
  const frustum = new THREE.Frustum(
    new THREE.Plane(new THREE.Vector3(1, 0, 0), 10),
    new THREE.Plane(new THREE.Vector3(-1, 0, 0), 10),
    new THREE.Plane(new THREE.Vector3(0, 1, 0), 6),
    new THREE.Plane(new THREE.Vector3(0, -1, 0), 6),
    new THREE.Plane(new THREE.Vector3(0, 0, 1), 50),
    new THREE.Plane(new THREE.Vector3(0, 0, -1), 50),
  );
  walls.forestTriangles = 360_000;
  walls.frame(frustum, false);
  expect(walls.compactForest).toBe(true);
  walls.forestTriangles = 260_000;
  walls.frame(frustum, false);
  expect(walls.compactForest).toBe(true);
  walls.forestTriangles = 230_000;
  walls.frame(frustum, false);
  expect(walls.compactForest).toBe(false);
  (walls as unknown as WallBatches).dispose();
});

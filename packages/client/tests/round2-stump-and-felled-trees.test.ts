import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import type { AssetManager } from '../src/assets/asset-manager.js';
import { EntityDeathFx, EntitySurface } from '../src/render/entity-death-fx.js';
import { ResourceVisual } from '../src/render/resource-visuals.js';
import type { VfxSystem } from '../src/render/vfx-system.js';

const entity: EntityRenderState = {
  id: 1, ownerId: -1, defId: 'oak_tree', kind: 'resource', age: 'dark', archStyle: 'west_europe',
  x: 0, y: 0, z: 0, hp: 10, maxHp: 10, facingMilliDeg: 0, action: 'idle',
  resourceInitial: 100, resourceRemaining: 100,
};
const cut = { ...entity, resourceFelled: true, resourceRemaining: 91 };
const triangles = (geometry: THREE.BufferGeometry) =>
  (geometry.index?.count ?? geometry.getAttribute('position').count) / 3;

function forest() {
  const scene = new THREE.Scene();
  const stumpGeometry = new THREE.CylinderGeometry(.32, .43, .49, 66, 15);
  stumpGeometry.clearGroups();
  const material = new THREE.MeshStandardMaterial();
  const treeGeometry = new THREE.BoxGeometry(.2, .22, .3);
  const createPropVisual = () => {
    const group = new THREE.Group(), mesh = new THREE.Mesh(stumpGeometry, material);
    mesh.position.y = .245;
    group.add(mesh);
    return group;
  };
  const vfx = { spawnSmokePuff: vi.fn(), spawnBurst: vi.fn() } as unknown as VfxSystem;
  const actors: ResourceVisual[] = [];

  function plant(x: number, attached = true) {
    const root = new THREE.Group(), model = new THREE.Group();
    root.position.set(x + .5, 0, .5);
    const parts = Array.from({ length: 9 }, (_, i) => {
      const part = new THREE.Mesh(treeGeometry, material);
      part.position.y = .11 + i * .2;
      model.add(part);
      return part;
    });
    if (attached) scene.add(root);
    root.add(model);
    const resource = new ResourceVisual(entity, root, model, { createPropVisual } as unknown as AssetManager,
      vfx, new EntitySurface(model), () => 0, new THREE.Frustum());
    actors.push(resource);
    return { root, resource, parts };
  }
  const batches = () => scene.children.filter((part): part is THREE.InstancedMesh =>
    part instanceof THREE.InstancedMesh && part.name === 'Tree stumps' && part.visible);
  const dispose = () => {
    for (const resource of actors) resource.dispose();
    ResourceVisual.disposeShared(vfx);
    stumpGeometry.dispose();
    treeGeometry.dispose();
    material.dispose();
  };
  return { scene, material, createPropVisual, plant, batches, dispose };
}

it('draws 20 visible stumps in one simplified batch and sinks only the retired slot', () => {
  const board = forest();
  const compileFade = vi.fn(() => () => true);
  const fx = new EntityDeathFx(compileFade), cleanup = vi.fn();
  try {
    const trees = Array.from({ length: 20 }, (_, i) => board.plant(i));
    trees.forEach(({ resource }) => resource.sync(cut, true));
    const [batch] = board.batches();
    expect(board.batches()).toHaveLength(1);
    expect(batch!.count).toBe(20);
    expect(triangles(batch!.geometry)).toBeGreaterThanOrEqual(200);
    expect(triangles(batch!.geometry)).toBeLessThanOrEqual(350);
    expect(batch!.material).toBe(board.material);
    expect(batch!.castShadow).toBe(false);
    expect(batch!.receiveShadow).toBe(true);
    expect(batch!.frustumCulled).toBe(false);
    expect(batch!.instanceMatrix.usage).toBe(THREE.DynamicDrawUsage);

    const { resource } = trees[19]!;
    resource.sync(cut, false);
    expect(batch!.count).toBe(19);
    resource.sync(cut, true);
    expect(batch!.count).toBe(20);
    const stump = resource.detachStump(true)!;
    board.scene.add(stump);
    resource.dispose();
    expect(stump.children[0]!.layers.mask).toBe(0);
    fx.addStump(stump, cleanup);
    const grid = new Uint8Array(20).fill(FogState.VISIBLE);
    const initialVersion = batch!.instanceMatrix.version;
    const matrix = new THREE.Matrix4();
    const height = () => { batch!.getMatrixAt(19, matrix); return matrix.elements[13]!; };
    const initialHeight = height();
    fx.update(3, grid, 20);
    expect(batch!.instanceMatrix.version).toBe(initialVersion);
    batch!.instanceMatrix.clearUpdateRanges();

    fx.update(.5, grid, 20);
    expect(height()).toBeLessThan(initialHeight);
    expect(batch!.instanceMatrix.updateRanges).toEqual([{ start: 19 * 16, count: 16 }]);
    grid[19] = FogState.EXPLORED;
    fx.update(.1, grid, 20);
    expect(batch!.count).toBe(19);
    grid[19] = FogState.VISIBLE;
    fx.update(.3, grid, 20);
    expect(batch!.count).toBe(20);
    expect(height()).toBeLessThan(0);
    fx.update(.2, grid, 20);
    expect(batch!.count).toBe(19);
    expect(stump.parent).toBeNull();
    expect(compileFade).not.toHaveBeenCalled();
    expect(cleanup).toHaveBeenCalledTimes(1);
    trees.forEach(tree => tree.resource.dispose());
    expect(batch!.parent).toBeNull();
  } finally { fx.dispose(); board.dispose(); }
});

it('handles standalone death FX and removes its batch on disposal', () => {
  const board = forest(), fx = new EntityDeathFx();
  try {
    const stump = board.createPropVisual().children[0]!;
    board.scene.add(stump);
    fx.addStump(stump);
    fx.update(.1, Uint8Array.of(FogState.VISIBLE), 1);
    expect(board.batches().map(batch => batch.count)).toEqual([1]);
    expect(stump.layers.mask).toBe(0);
    fx.dispose();
    expect(board.scene.children).toEqual([]);
  } finally { fx.dispose(); board.dispose(); }
});

it('replaces nine authored meshes with a single log pile on the exact landing frame', () => {
  const board = forest();
  try {
    const { root, resource, parts } = board.plant(0, false);
    const logs = () => root.getObjectByName('Bucked logs') as THREE.Mesh | undefined;
    resource.sync(entity, true);
    resource.sync(cut, true);
    resource.frame(.64, 0, true);
    expect(parts.filter(part => part.visible)).toHaveLength(9);
    expect(logs()).toBeUndefined();
    resource.frame(.01, 0, true);
    expect(parts.some(part => part.visible)).toBe(false);
    const pile = logs()!;
    expect(pile.parent!.children).toEqual([pile]);
    const firstStep = triangles(pile.geometry);
    resource.sync({ ...cut, resourceRemaining: 82 }, true);
    expect(logs()).toBe(pile);
    const secondStep = triangles(pile.geometry);
    expect(secondStep).toBeLessThan(firstStep);
    resource.sync({ ...cut, resourceRemaining: 5 }, true);
    expect(triangles(pile.geometry)).toBeLessThan(secondStep);
  } finally { board.dispose(); }
});

it('uses settled logs immediately at first sight or when fog interrupts a fall', () => {
  const board = forest();
  try {
    const discovered = board.plant(0);
    discovered.resource.sync(cut, true);
    expect(discovered.root.getObjectByName('Bucked logs')?.parent?.visible).toBe(true);

    const interrupted = board.plant(1);
    interrupted.resource.sync(entity, true);
    interrupted.resource.sync(cut, true);
    interrupted.resource.sync(cut, false);
    expect(interrupted.root.getObjectByName('Bucked logs')?.parent?.visible).toBe(false);
    interrupted.resource.sync(cut, true);
    expect(interrupted.root.getObjectByName('Bucked logs')?.parent?.visible).toBe(true);
  } finally { board.dispose(); }
});

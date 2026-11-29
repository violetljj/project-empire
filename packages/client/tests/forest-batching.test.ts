import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { expect, it } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import { forestPrimitiveLod } from '../src/assets/model-prototype.js';
import { EntitySurface } from '../src/render/entity-death-fx.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { ResourceVisual } from '../src/render/resource-visuals.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { VfxSystem } from '../src/render/vfx-system.js';
import { WallBatches } from '../src/render/wall-batches.js';

function field() {
  const scene = new THREE.Scene(), walls = new WallBatches(scene);
  scene.matrixAutoUpdate = false;
  scene.matrixWorldAutoUpdate = false;
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: false });
  const vfx = new VfxSystem(scene, texture), assets = new AssetManager();
  const geometry = new THREE.BoxGeometry(.2, .25, .3);
  const solid = new THREE.MeshStandardMaterial();
  const cards = new THREE.MeshStandardMaterial({ alphaTest: .5, side: THREE.DoubleSide });
  const actors: ReturnType<typeof plant>[] = [];

  function plant(defId: string, count: number, state = FogState.VISIBLE, captureOre?: () => void) {
    const id = actors.length, root = new EntityGroup(), model = new THREE.Group(), shape = new THREE.Group();
    shape.name = 'Resource silhouette';
    root.position.set(id * .5 + 1, 0, 1);
    shape.rotation.y = id * .21;
    model.scale.set(1 + id * .001, 1.1, 1.2);
    scene.add(root);
    root.add(model);
    model.add(shape);
    const sources = Array.from({ length: count }, (_, i) => {
      const mesh = new THREE.Mesh(geometry, i % 2 === 0 ? solid : cards);
      mesh.name = defId.endsWith('_mine') ? `Ore_Tier_${i}` : defId === 'berry_bush' ? `Berry_Cluster_${i}` : `Canopy_${i}`;
      mesh.position.set(0, i * .2, 0);
      mesh.castShadow = mesh.receiveShadow = true;
      shape.add(mesh);
      return mesh;
    });
    const subject = fog.track(model, 0);
    fog.update(subject, Uint8Array.of(state));
    if (captureOre) sources[0]!.onBeforeRender = captureOre;
    const entity: EntityRenderState = { id, ownerId: -1, defId, kind: 'resource', age: 'dark',
      archStyle: 'west_europe', x: 1000, y: 1000, z: 0, hp: 10, maxHp: 10, facingMilliDeg: 0,
      action: 'idle', resourceInitial: 100, resourceRemaining: 100 };
    const surface = new EntitySurface(subject);
    const resource = new ResourceVisual(entity, root, model, assets, vfx, surface, () => 0, new THREE.Frustum());
    resource.sync(entity, state === FogState.VISIBLE);
    const node = { root, model, fog: subject, entity, motion: { mixer: null }, resource, sources, surface, shape };
    actors.push(node);
    walls.track(node);
    return node;
  }

  const frames = (recull = false) => {
    scene.updateMatrixWorld();
    walls.frame(null, false, recull ? actors : undefined);
  };
  const instances = (name: string): THREE.InstancedMesh[] => scene.children.filter(
    (child): child is THREE.InstancedMesh => child instanceof THREE.InstancedMesh && child.name === name && child.visible,
  );
  const dispose = () => {
    walls.dispose();
    for (const actor of actors) { actor.resource.dispose(); actor.surface.dispose(); }
    ResourceVisual.disposeShared(vfx);
    vfx.dispose();
    fog.dispose();
    texture.dispose();
    geometry.dispose();
    solid.dispose();
    cards.dispose();
  };
  return { scene, fog, walls, plant, frames, instances, dispose };
}

it('does not draw coincident faces created when simplifying a thin trunk', () => {
  const outer = new THREE.CylinderGeometry(.17, .28, 4, 16, 8, true);
  const inner = outer.clone().scale(.96, 1, .96);
  const trunk = mergeGeometries([outer, inner]);
  outer.dispose();
  inner.dispose();
  const lod = forestPrimitiveLod(trunk, false);
  try {
    expect(lod.index!.count).toBeLessThan(trunk.index!.count / 2);
    const positions = lod.getAttribute('position'), indices = lod.index!;
    const vertex = (i: number) => [positions.getX(i), positions.getY(i), positions.getZ(i)].join('/');
    const faces = new Set<string>();
    for (let i = 0; i < indices.count; i += 3) {
      const face = [vertex(indices.getX(i)), vertex(indices.getX(i + 1)), vertex(indices.getX(i + 2))].sort().join('|');
      expect(faces.has(face)).toBe(false);
      faces.add(face);
    }
  } finally {
    if (lod !== trunk) lod.dispose();
    trunk.dispose();
  }
});

it('submits 250 eleven-primitive trees as four draws across two fog states and two materials', () => {
  const board = field();
  try {
    const forest = Array.from({ length: 250 }, (_, i) => board.plant('oak_tree', 11,
      i % 2 === 0 ? FogState.VISIBLE : FogState.EXPLORED));
    board.frames(true);
    const live = board.instances('Resource instances'), memory = board.instances('Remembered resources');
    expect(live.map(batch => batch.count)).toEqual([125, 125]);
    expect(memory.map(batch => batch.count)).toEqual([125, 125]);
    expect(memory.every(batch => !batch.castShadow)).toBe(true);
    expect(forest.every(node => node.sources.every(source => source.layers.mask === 0))).toBe(true);
    expect(live.reduce((sum, batch) => sum + batch.geometry.index!.count, 0)).toBe(11 * 36);
    const pose = new THREE.Matrix4();
    live[0]!.getMatrixAt(1, pose);
    expect(pose.equals(new THREE.Matrix4().fromArray(Float32Array.from(forest[2]!.shape.matrixWorld.elements)))).toBe(true);
    const uploaded = [...live, ...memory].map(batch => batch.instanceMatrix.version);
    expect(forest[0]!.resource.frame(.016, 2, true)).toBe(false);
    board.frames();
    expect([...live, ...memory].map(batch => batch.instanceMatrix.version)).toEqual(uploaded);

    board.fog.update(forest[0]!.fog, Uint8Array.of(FogState.EXPLORED));
    board.fog.update(forest[1]!.fog, Uint8Array.of(FogState.UNEXPLORED));
    board.frames(true);
    expect(live.map(batch => batch.count)).toEqual([124, 124]);
    expect(memory.map(batch => batch.count)).toEqual([125, 125]);
    expect(forest[1]!.sources.every(source => source.layers.mask === 1)).toBe(true);
  } finally { board.dispose(); }
});

it.each(['oak_tree', 'gold_mine', 'rich_stone_mine', 'berry_bush'])(
  'keeps %s batched during hits and hands back to original meshes after the first harvest layer changes', (id) => {
    const board = field();
    try {
      const node = board.plant(id, 4);
      board.frames(true);
      expect(board.instances('Resource instances').map(batch => batch.count)).toEqual([1, 1]);
      node.resource.hit(new THREE.Vector3(1, 0, 0));
      expect(node.resource.frame(.04, 0, true)).toBe(true);
      node.root.invalidateMatrix();
      board.frames();
      expect(board.instances('Resource instances').map(batch => batch.count)).toEqual([1, 1]);
      expect(node.sources.every(source => source.layers.mask === 0)).toBe(true);
      expect(node.resource.frame(.2, 0, true)).toBe(true);
      node.root.invalidateMatrix();
      board.frames();
      expect(board.instances('Resource instances')).toHaveLength(2);

      const harvested = { ...node.entity, resourceRemaining: 50, resourceFelled: id === 'oak_tree' };
      board.fog.update(node.fog, Uint8Array.of(FogState.EXPLORED));
      node.resource.sync(harvested, false);
      board.frames(true);
      expect(board.instances('Remembered resources')).toHaveLength(2);
      board.fog.update(node.fog, Uint8Array.of(FogState.VISIBLE));
      if (node.resource.sync(harvested, true)) node.root.invalidateMatrix();
      board.frames(true);
      expect(board.instances('Resource instances')).toHaveLength(0);
      expect(board.instances('Remembered resources')).toHaveLength(0);
      expect(node.sources.every(source => source.layers.mask === 1)).toBe(true);
    } finally { board.dispose(); }
  },
);

it('forwards live ore to the existing selective bloom hook when the beauty pass draws the batch', () => {
  const board = field();
  try {
    let captures = 0;
    const ore = board.plant('gold_mine', 4, FogState.VISIBLE, () => { captures++; });
    board.frames(true);
    const camera = new THREE.Camera();
    for (const mesh of board.instances('Resource instances')) {
      mesh.onBeforeRender({} as THREE.WebGLRenderer, board.scene, camera, mesh.geometry, mesh.material, new THREE.Group());
    }
    expect(captures).toBe(1);
    board.fog.update(ore.fog, Uint8Array.of(FogState.EXPLORED));
    board.frames(true);
    const remembered = board.instances('Remembered resources');
    expect(remembered).toHaveLength(2);
    for (const mesh of remembered) {
      mesh.onBeforeRender({} as THREE.WebGLRenderer, board.scene, camera, mesh.geometry, mesh.material, new THREE.Group());
    }
    expect(captures).toBe(1);
  } finally { board.dispose(); }
});

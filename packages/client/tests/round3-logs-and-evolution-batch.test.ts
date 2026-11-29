import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import { batchShaderKey, isStandardInk } from '../src/render/actor-batch-materials.js';
import { EntitySurface } from '../src/render/entity-death-fx.js';
import type { Anchor } from '../src/render/evolution-anchors.js';
import type { Socket } from '../src/render/evolution-kits.js';
import { EvolutionVisuals } from '../src/render/evolution-visuals.js';
import type { PostFx } from '../src/render/post-fx.js';
import { EntityGroup, updateBattlefieldMatrices } from '../src/render/render-budget.js';
import { ResourceVisual } from '../src/render/resource-visuals.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { VfxSystem } from '../src/render/vfx-system.js';
import { WallBatches } from '../src/render/wall-batches.js';

const state: EntityRenderState = {
  id: 1, ownerId: 0, kind: 'resource', defId: 'oak_tree', archStyle: 'west_europe', age: 'castle',
  x: 0, y: 0, z: 0, facingMilliDeg: 0, action: 'idle', hp: 10, maxHp: 10,
  resourceInitial: 100, resourceRemaining: 91, resourceFelled: true,
};
const active = (scene: THREE.Scene) => scene.children.filter((node): node is THREE.InstancedMesh =>
  node instanceof THREE.InstancedMesh && node.visible && node.count > 0);

function probes(scene: THREE.Scene) {
  const warmed = new Set<string>();
  let timberDepth: THREE.MeshDepthMaterial | undefined;
  const key = (node: THREE.Mesh, ink: THREE.MeshStandardMaterial) =>
    batchShaderKey(node, ink, `${node instanceof THREE.InstancedMesh}/${node instanceof THREE.InstancedMesh && !!node.instanceColor}`);
  const compile = vi.fn((stage: THREE.Object3D) => {
    stage.traverse(node => {
      if (!(node instanceof THREE.Mesh)) return;
      if (isStandardInk(node.material)) warmed.add(key(node, node.material));
      if (node.name === 'Bucked logs' && node instanceof THREE.InstancedMesh && node.instanceColor &&
          node.material instanceof THREE.MeshDepthMaterial) timberDepth = node.material;
    });
  });
  const walls = new WallBatches(scene, compile);
  walls.prewarm();
  return { walls, compile, warmed, key, timberDepth: () => timberDepth };
}

it('keeps mixed wood and bamboo in one prewarmed draw across harvesting, fog and depletion', () => {
  const scene = new THREE.Scene();
  const { walls, compile, warmed, key, timberDepth } = probes(scene);
  const geometry = new THREE.BoxGeometry(.5, 2, .5), material = new THREE.MeshStandardMaterial();
  const assets = new AssetManager();
  const vfx = { spawnSmokePuff: vi.fn(), spawnBurst: vi.fn() } as unknown as VfxSystem;
  const actors = Array.from({ length: 20 }, (_, id) => {
    const root = new THREE.Group(), model = new THREE.Group();
    root.position.x = id * 3;
    model.add(new THREE.Mesh(geometry, material));
    scene.add(root.add(model));
    const entity = { ...state, id, defId: id % 2 ? 'bamboo_grove' : 'oak_tree' };
    const resource = new ResourceVisual(entity, root, model, assets, vfx, new EntitySurface(model), () => 0, new THREE.Frustum());
    resource.sync(entity, true);
    return { root, resource, entity };
  });
  const frame = () => { scene.updateMatrixWorld(); walls.frame(null, false); };
  const draws = () => active(scene).filter(node => node.name === 'Bucked logs');
  try {
    const warmCalls = compile.mock.calls.length;
    frame();
    expect(draws()).toHaveLength(1);
    const batch = draws()[0]!;
    expect(batch.count).toBe(220);
    expect(batch.geometry.index!.count / 3).toBe(32);
    expect(batch.geometry.groups).toEqual([]);
    expect(batch.castShadow).toBe(true);
    expect(warmed.has(key(batch, batch.material as THREE.MeshStandardMaterial))).toBe(true);
    expect(timberDepth()?.depthPacking).toBe(THREE.RGBADepthPacking);
    expect(batch.customDepthMaterial).toBe(timberDepth());
    expect(compile).toHaveBeenCalledTimes(warmCalls);
    const timber = new THREE.Color(), cane = new THREE.Color();
    batch.getColorAt(0, timber);
    batch.getColorAt(11, cane);
    expect(timber.equals(cane)).toBe(false);
    expect(actors.every(({ root }) => !(root.getObjectByName('Bucked logs') instanceof THREE.Mesh))).toBe(true);

    const actor = actors[0]!;
    const version = batch.instanceMatrix.version;
    frame();
    expect(batch.instanceMatrix.version).toBe(version);
    actor.resource.sync({ ...actor.entity, resourceRemaining: 82 }, true);
    frame();
    expect(batch.count).toBe(219);
    actor.resource.sync(actor.entity, false);
    frame();
    expect(batch.count).toBe(209);
    actor.resource.sync({ ...actor.entity, resourceRemaining: 82 }, true);
    frame();
    expect(batch.count).toBe(219);
    actor.resource.sync({ ...actor.entity, resourceRemaining: 0 }, true);
    frame();
    expect(batch.count).toBe(209);
    actors[1]!.resource.dispose();
    frame();
    expect(batch.count).toBe(198);
  } finally {
    for (const { resource } of actors) resource.dispose();
    ResourceVisual.disposeShared(vfx);
    walls.dispose();
    geometry.dispose();
    material.dispose();
  }
});

it('shares steel and leather shapes across unit tiers and tracks their posed transforms', () => {
  const scene = new THREE.Scene();
  const { walls, compile, warmed, key } = probes(scene);
  const texture = new THREE.DataTexture(), fogger = new SceneryFog(texture, 1, 1, { value: true });
  const assets = new AssetManager(), team = assets.getTeamMaterial(0);
  const kits = new EvolutionVisuals(new ContentRegistry([]), assets, fogger, {} as PostFx, {} as VfxSystem);
  const isGear = (ink: THREE.Material | THREE.Material[]) => !Array.isArray(ink) &&
    (ink.name === 'Evolution steel' || ink.name === 'Evolution leather');
  const frame = () => { updateBattlefieldMatrices(scene); walls.frame(null, false); };
  const actors = Array.from({ length: 24 }, (_, id) => {
    const entity: EntityRenderState = { ...state, id, kind: 'unit', defId: id % 2 ? 'archer' : 'militia' };
    const root = new EntityGroup(), model = new THREE.Group(), joint = new THREE.Bone();
    root.position.x = id * 2;
    scene.add(root.add(model.add(joint)));
    const binding: Anchor = { parent: joint, matrix: new THREE.Matrix4() };
    const anchors = new Map<Socket, Anchor>([['back', binding], ['head', binding], ['hand', binding]]);
    const tier = id % 2 ? 1 : id % 4 ? 2 : 1;
    kits.fit(id % 2 ? 'ranged' : 'infantry', tier, entity, team, anchors);
    const fog = fogger.track(model, 0);
    fogger.update(fog, Uint8Array.of(FogState.VISIBLE));
    walls.track({ root, model, entity, fog, motion: { mixer: null } });
    return { root, joint, fog };
  });
  const gear = actors.flatMap(actor => actor.fog.parts.filter(part => isGear(part.lit)).map(part => part.mesh));
  try {
    const warmCalls = compile.mock.calls.length;
    frame();
    const batches = active(scene).filter(mesh => isGear(mesh.material));
    expect(batches).toHaveLength(5);
    expect(batches.reduce((count, batch) => count + batch.count, 0)).toBe(gear.length);
    expect(gear.every(part => part.layers.mask === 0)).toBe(true);
    expect(batches.every(batch => warmed.has(key(batch, batch.material as THREE.MeshStandardMaterial)))).toBe(true);
    expect(compile).toHaveBeenCalledTimes(warmCalls);

    const actor = actors[0]!, source = actor.fog.parts.find(part => isGear(part.lit))!.mesh;
    const batch = batches.find(mesh => mesh.geometry === source.geometry &&
      (mesh.material as THREE.Material).name === (source.material as THREE.Material).name)!;
    const pose = new THREE.Matrix4();
    batch.getMatrixAt(0, pose);
    expect(pose.elements).toEqual(source.matrixWorld.elements.map(Math.fround));
    actor.joint.rotation.z = .3;
    actor.root.invalidatePose();
    frame();
    batch.getMatrixAt(0, pose);
    expect(pose.elements).toEqual(source.matrixWorld.elements.map(Math.fround));

    for (const hidden of actors.slice(0, -1)) fogger.update(hidden.fog, Uint8Array.of(FogState.UNEXPLORED));
    frame();
    const visible = active(scene).filter(mesh => isGear(mesh.material));
    expect(visible.map(mesh => mesh.count)).toEqual([1, 1, 1]);
    expect(actors.at(-1)!.fog.parts.every(part => part.mesh.layers.mask === 0)).toBe(true);
    walls.untrack(actors.at(-1)!.root);
    frame();
    expect(active(scene).filter(mesh => isGear(mesh.material))).toEqual([]);
  } finally {
    walls.dispose();
    fogger.dispose();
    kits.dispose();
    texture.dispose();
    team.dispose();
  }
});

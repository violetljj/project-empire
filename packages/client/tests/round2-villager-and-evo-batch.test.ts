import * as THREE from 'three';
import { FogState, VillagerRoleSchema, type EntityRenderState, type ResourceType } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import type { Anchor } from '../src/render/evolution-anchors.js';
import type { Socket } from '../src/render/evolution-kits.js';
import { EvolutionVisuals } from '../src/render/evolution-visuals.js';
import type { PostFx } from '../src/render/post-fx.js';
import { EntityGroup, updateBattlefieldMatrices } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { SelectiveBloom } from '../src/render/selective-bloom.js';
import type { VfxSystem } from '../src/render/vfx-system.js';
import { VillagerAccessoryBatch } from '../src/render/villager-accessory-batch.js';
import { VillagerRoleVisuals } from '../src/render/villager-role-visuals.js';
import { WallBatches } from '../src/render/wall-batches.js';

function entity(id: number, kind: 'unit' | 'building'): EntityRenderState {
  return { id, ownerId: 0, kind, defId: kind === 'unit' ? 'villager' : 'house', archStyle: 'west_europe',
    age: 'castle', x: 0, y: 0, z: 0, facingMilliDeg: 0, action: 'idle', hp: 10, maxHp: 10 };
}

function activeMeshes(scene: THREE.Scene): THREE.InstancedMesh[] {
  return scene.children.filter((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh && o.visible && o.count > 0);
}

it('renders 20 villagers with mixed roles and four reduced packs in five draws', () => {
  const scene = new THREE.Scene(), batch = new VillagerAccessoryBatch(scene);
  const wood = new THREE.SphereGeometry(.14, 32, 32), food = new THREE.SphereGeometry(.16, 32, 32);
  const gold = new THREE.SphereGeometry(.14, 32, 32), stone = new THREE.SphereGeometry(.045, 32, 32);
  const geometries = { wood, food, gold, stone }, types = ['wood', 'food', 'gold', 'stone'] as const;
  const material = new THREE.MeshStandardMaterial();
  const assets = {
    createPropVisual: (key: string) => {
      const mesh = new THREE.Mesh(geometries[key.slice('prop_carry_'.length) as ResourceType], material);
      mesh.position.set(.02, .04, -.01);
      mesh.rotation.y = .4;
      const bag = new THREE.Group().add(mesh);
      bag.scale.setScalar(.9);
      return bag;
    },
  } as AssetManager;
  const roles = VillagerRoleSchema.options;
  const makeVillager = (id: number, batches?: VillagerAccessoryBatch) => {
    const root = new THREE.Group(), model = new THREE.Group(), chest = new THREE.Bone(), head = new THREE.Bone();
    chest.name = 'Chest';
    chest.position.y = .31;
    head.name = 'Head';
    head.position.y = .334;
    chest.add(head);
    root.add(model.add(chest));
    root.position.set(id, 0, id * .1);
    const visuals = new VillagerRoleVisuals(model, assets, batches);
    const state: EntityRenderState = { ...entity(id, 'unit'), villagerRole: roles[id % roles.length],
      carryType: types[id % types.length], carryAmount: 5 };
    visuals.sync(state, true);
    chest.rotation.x = .2;
    return { root, model, chest, visuals, state };
  };
  const actors = Array.from({ length: 20 }, (_, i) => makeVillager(i, batch));
  const legacy = makeVillager(0);
  scene.add(...actors.map(actor => actor.root));
  const frame = () => { scene.updateMatrixWorld(); batch.frame(); };
  try {
    frame();
    const draws = activeMeshes(scene);
    expect(draws).toHaveLength(5);
    expect(draws.every(mesh => !mesh.frustumCulled && !mesh.castShadow)).toBe(true);
    const packs = draws.filter(mesh => mesh.name.startsWith('Villager carry'));
    for (const mesh of packs) {
      expect(mesh.count).toBe(5);
      expect(mesh.geometry.index!.count / 3).toBeGreaterThanOrEqual(250);
      expect(mesh.geometry.index!.count / 3).toBeLessThanOrEqual(400);
    }
    let standaloneDraws = 0;
    for (const actor of actors) actor.model.traverse(o => { if (o instanceof THREE.Mesh) standaloneDraws++; });
    expect(standaloneDraws).toBe(0);
    const woodDraw = packs.find(pack => pack.name.endsWith('wood'))!;
    legacy.root.updateMatrixWorld();
    const carryMesh = legacy.root.getObjectByProperty('geometry', wood)!;
    const matrix = new THREE.Matrix4();
    woodDraw.getMatrixAt(0, matrix);
    expect(matrix.elements).toEqual(carryMesh.matrixWorld.elements.map(Math.fround));
    const matrices = woodDraw.instanceMatrix;
    matrices.onUploadCallback.call(matrices);
    frame();
    expect(matrices.updateRanges).toEqual([]);
    actors[0]!.chest.rotation.x += .1;
    frame();
    expect(matrices.updateRanges).toEqual([{ start: 0, count: 16 }]);
    actors[0]!.model.visible = false;
    actors[4]!.root.removeFromParent();
    actors[8]!.visuals.sync(actors[8]!.state, false);
    frame();
    expect(woodDraw.count).toBe(2);
    actors[12]!.visuals.dispose();
    frame();
    expect(woodDraw.count).toBe(1);
  } finally {
    batch.dispose();
    for (const [i, { visuals }] of actors.entries()) if (i !== 12) visuals.dispose();
    legacy.visuals.dispose();
    for (const geometry of Object.values(geometries)) geometry.dispose();
    material.dispose();
  }
});

it('draws evolution lamps in one beauty batch across building kits and forwards their bloom seeds', () => {
  const scene = new THREE.Scene(), camera = new THREE.OrthographicCamera();
  const texture = new THREE.DataTexture(new Uint8Array(4).fill(255), 1, 1);
  const walls = new WallBatches(scene), fogger = new SceneryFog(texture, 1, 1, { value: true });
  const bloom = new SelectiveBloom(scene, camera, texture);
  const assets = new AssetManager();
  const kits = new EvolutionVisuals(new ContentRegistry([]), assets, fogger, {} as PostFx, {} as VfxSystem);
  const team = assets.getTeamMaterial(0);
  bloom.setActive(true);
  const lamps: THREE.Mesh[] = [];
  const buildings = [
    ['building', 'west_europe', 2], ['building', 'desert_oasis', 3], ['tower', 'east_asia', 3],
  ] as const;
  try {
    const actors = buildings.map(([family, archStyle, tier], id) => {
      const root = new EntityGroup(), model = new THREE.Group(), state = { ...entity(id, 'building'), archStyle };
      root.position.x = id * 3;
      scene.add(root.add(model));
      const anchor = { parent: model, matrix: new THREE.Matrix4() };
      const anchors = new Map<Socket, Anchor>([['body', anchor], ['roof', anchor]]);
      model.add(...kits.fit(family, tier, state, team, anchors));
      const fog = fogger.track(model, 0);
      fogger.update(fog, Uint8Array.of(FogState.VISIBLE));
      bloom.tagModel(model, state, fog);
      for (const part of fog.parts) {
        if (!Array.isArray(part.lit) && part.lit.name === 'Evolution lamp') lamps.push(part.mesh);
      }
      const actor = { root, model, entity: state, fog, motion: { mixer: null } };
      walls.track(actor);
      return actor;
    });
    updateBattlefieldMatrices(scene);
    walls.frame(null, false, actors);
    const draws = activeMeshes(scene).filter(mesh => !Array.isArray(mesh.material) && mesh.material.name === 'Evolution lamp');
    expect(draws).toHaveLength(1);
    expect(lamps.length).toBeGreaterThan(buildings.length);
    const [draw] = draws;
    expect(draw!.count).toBe(lamps.length);
    expect(lamps.every(lamp => lamp.layers.mask === 0)).toBe(true);
    draw!.onBeforeRender({} as THREE.WebGLRenderer, scene, camera, draw!.geometry, draw!.material as THREE.Material, null);
    const seeds = bloom['sources'].children;
    expect(seeds).toHaveLength(lamps.length);
    const transforms = lamps.map(lamp => lamp.matrixWorld.toArray());
    expect(seeds.map(seed => seed.matrixWorld.toArray())).toEqual(transforms);
    const matrix = new THREE.Matrix4();
    expect(lamps.map((_, i) => { draw!.getMatrixAt(i, matrix); return matrix.toArray(); })).toEqual(
      transforms.map(transform => transform.map(Math.fround)),
    );
  } finally {
    walls.dispose();
    bloom.dispose();
    fogger.dispose();
    kits.dispose();
    texture.dispose();
    team.dispose();
  }
});

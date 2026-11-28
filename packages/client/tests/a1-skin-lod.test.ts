import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { FogState, type AgeId, type EntityRenderState } from '@empire/contracts';
import { afterEach, expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import { prepareSkinIndexLayout } from '../src/assets/skin-index-layout.js';
import { getPreparedCrowdSkinGeometry, prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { InstancedSkinBatches } from '../src/render/instanced-skin-batches.js';
import { EntityGroup } from '../src/render/render-budget.js';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function geometry(radius = 1) {
  const source = new THREE.SphereGeometry(radius, 80, 60);
  const count = source.getAttribute('position').count;
  const weights = new Uint8Array(count * 4);
  for (let i = 0; i < weights.length; i += 4) weights[i] = 255;
  source.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4, true));
  source.setAttribute('skinIndex', new THREE.BufferAttribute(new Uint8Array(count * 4), 4));
  return source;
}

function skinModel(source: THREE.BufferGeometry, material: THREE.MeshStandardMaterial) {
  const skin = new THREE.SkinnedMesh(source, material), bone = new THREE.Bone();
  skin.add(bone);
  skin.bind(new THREE.Skeleton([bone]), new THREE.Matrix4());
  const model = new THREE.Group();
  model.add(skin);
  return { model, skin };
}

function unit(id: number, age: AgeId = 'dark'): EntityRenderState {
  return { id, age, ownerId: 0, defId: 'archer', kind: 'unit', archStyle: 'generic',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 10, maxHp: 10, action: 'idle' };
}

function formation() {
  const scene = new THREE.Scene(), batches = new InstancedSkinBatches(scene);
  const material = new THREE.MeshStandardMaterial();
  const skeletons: THREE.Skeleton[] = [];
  function add(source: THREE.BufferGeometry, id: number, eligible = true) {
    const { model, skin } = skinModel(source, material), root = new EntityGroup();
    skeletons.push(skin.skeleton);
    scene.add(root);
    root.add(model);
    root.contactShadowOnly = root.poseThrottled = root.farGeometryAllowed = true;
    root.fullUnitDetail = !eligible;
    batches.track({ root, model, entity: unit(id), fog: { root: model, state: FogState.VISIBLE, tileIndex: 0, parts: [] } }, skin, material);
    return { root, skin };
  }
  const visiblePages = () => scene.children.filter((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh && o.visible);
  const dispose = () => {
    batches.dispose();
    for (const skeleton of skeletons) skeleton.dispose();
    material.dispose();
  };
  return { add, batches, visiblePages, dispose };
}

it('registers cold runtime geometries off-frame and hits all 92 eligible parts across shared coat views', async () => {
  const source = geometry(), coat = new THREE.BufferGeometry();
  prepareSkinIndexLayout(source);
  const tint = new Float32Array(source.getAttribute('position').count * 3).fill(.375);
  coat.attributes = { ...source.attributes, color: new THREE.BufferAttribute(tint, 3) };
  coat.index = source.index;
  const field = formation();
  try {
    const actors = Array.from({ length: 158 }, (_, i) => field.add(i % 2 === 0 ? source : coat, i, i < 92));
    field.batches.frame();
    expect(field.batches.getStats()).toEqual({ eligible: 92, lodHits: 0, batchedInstances: 0, activePages: 0 });
    const request = prepareCrowdSkinGeometry(source);
    expect(prepareCrowdSkinGeometry(source)).toBe(request);
    const [plain, painted] = await Promise.all([request, prepareCrowdSkinGeometry(coat)]);
    expect(plain.index!.count).toBeLessThan(source.index!.count / 2);
    expect(painted.index!.array).toEqual(plain.index!.array);
    expect(painted.getAttribute('color').getX(0)).toBe(.375);
    expect(plain.getAttribute('color')).toBeUndefined();
    expect(painted.getAttribute('skinIndex')).toBeInstanceOf(THREE.Float16BufferAttribute);
    field.batches.frame();
    expect(field.batches.getStats()).toEqual({ eligible: 92, lodHits: 92, batchedInstances: 92, activePages: 2 });
    expect(field.visiblePages().map(page => page.count)).toEqual([46, 46]);
    const nativeDraws = actors.filter(actor => actor.skin.layers.mask !== 0).length;
    expect(nativeDraws).toBe(66);
    expect(nativeDraws + field.visiblePages().length).toBeLessThan(158 / 2);
  } finally {
    field.dispose();
    coat.dispose();
    source.dispose();
  }
});

it('migrates in-place geometry swaps, keeps the native fallback while pending and releases old pages on untrack', async () => {
  const first = geometry(), next = geometry(1.3);
  const field = formation();
  try {
    const actors = Array.from({ length: 4 }, (_, id) => field.add(first, id));
    const originalLod = await prepareCrowdSkinGeometry(first);
    field.batches.frame();
    expect(field.visiblePages().map(page => page.count)).toEqual([4]);

    for (const actor of actors.slice(0, 2)) actor.skin.geometry = next;
    field.batches.frame();
    expect(field.batches.getStats()).toEqual({ eligible: 4, lodHits: 2, batchedInstances: 2, activePages: 1 });
    expect(actors.map(actor => actor.skin.layers.mask)).toEqual([1, 1, 0, 0]);

    const nextLod = await prepareCrowdSkinGeometry(next);
    field.batches.frame();
    expect(field.visiblePages().map(page => page.geometry)).toEqual([originalLod, nextLod]);
    expect(field.batches.getStats()).toEqual({ eligible: 4, lodHits: 4, batchedInstances: 4, activePages: 2 });
    field.batches.untrack(actors[3]!.root);
    field.batches.frame();
    expect(field.batches.getStats()).toEqual({ eligible: 3, lodHits: 3, batchedInstances: 2, activePages: 1 });
    expect(actors[2]!.skin.layers.mask).toBe(1);
    expect(actors[3]!.skin.layers.mask).toBe(1);
  } finally {
    field.dispose();
    first.dispose();
    next.dispose();
  }
});

it('publishes opening, saved-lineup and on-demand prototypes with ready LODs shared by their clones', async () => {
  const material = new THREE.MeshStandardMaterial();
  const models = (['dark', 'castle', 'imperial'] as const).map((age, i) => {
    const id = 'archer_' + age, source = geometry(1 + i / 10);
    const { model, skin } = skinModel(source, material);
    const entry = { id, age, url: '/' + id + '.glb', category: 'infantry', logicalKey: 'archer', archStyle: 'generic',
      footprintTiles: [1, 1], scale: 1 };
    return { source, model, skin, entry };
  });
  vi.stubGlobal('fetch', async () => Response.json({ formatVersion: 1, generatedAt: 'test', models: models.map(m => m.entry) }));
  const empty = await new GLTFLoader().parseAsync(JSON.stringify({ asset: { version: '2.0' }, scenes: [{}] }), '');
  const loader = vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockImplementation(async url => {
    const { model } = models.find(m => m.entry.url === url)!;
    return { ...empty, scene: model, scenes: [model] };
  });
  const assets = new AssetManager(), field = formation();
  try {
    await assets.init({ preload: 'manifest-only' });
    await assets.ensureArchStylesLoaded([]);
    expect(loader.mock.calls.map(call => call[0])).toEqual(['/archer_dark.glb']);
    expect(getPreparedCrowdSkinGeometry(models[0]!.source)).toBeDefined();

    const saved = unit(1, 'castle');
    await assets.ensureArchStylesLoaded([], false, undefined, true,
      { entities: [saved], mapWidth: 1, fogGrid: Uint8Array.of(FogState.VISIBLE) });
    expect(assets.createEntityVisual(saved, 0).group.children[0]).toMatchObject({ geometry: models[1]!.source });
    expect(getPreparedCrowdSkinGeometry(models[1]!.source)).toBeDefined();

    const imperial = unit(2, 'imperial'), fallback = assets.createEntityVisual(imperial, 0).group;
    await vi.waitFor(() => expect(assets.isStreamReplacementReady(fallback)).toBe(true));
    const fresh = assets.createEntityVisual(imperial, 0).group.children[0] as THREE.SkinnedMesh;
    const second = assets.createEntityVisual(imperial, 0).group.children[0] as THREE.SkinnedMesh;
    expect(fresh.geometry).toBe(models[2]!.source);
    expect(second.geometry).toBe(fresh.geometry);
    const lod = getPreparedCrowdSkinGeometry(fresh.geometry);
    expect(lod).toBeDefined();
    const stage = new THREE.Group();
    field.batches.prewarmModel(fresh, material, stage);
    const probe = stage.children[0] as THREE.InstancedMesh;
    expect(probe.geometry).toBe(lod);
    probe.dispose();
    fresh.skeleton.dispose();
    second.skeleton.dispose();
  } finally {
    assets.cancelPendingModels();
    field.dispose();
    material.dispose();
    for (const { source, skin } of models) { source.dispose(); skin.skeleton.dispose(); }
  }
});

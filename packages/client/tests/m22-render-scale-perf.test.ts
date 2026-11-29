import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { AssetManager } from '../src/assets/asset-manager.js';
import { warmFarmPrograms, warmGatherPrograms } from '../src/render/gather-program-warmup.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { SurfaceMaterialPool } from '../src/render/surface-material-pool.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { PerfGovernor, resolveQualityProfile } from '../src/render/perf-governor.js';
import { EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import { summarizeFrameTimes } from '../../../tools/qa-visual/frame-timing.mjs';

afterEach(() => vi.unstubAllGlobals());

it('prewarms flat and terrain-fitted farm surfaces in both construction states', () => {
  const assets = new AssetManager(), texture = new THREE.DataTexture();
  const fog = new SceneryFog(texture, 4, 4, { value: false }), pool = new SurfaceMaterialPool();
  const geometry = new THREE.BoxGeometry(), authored = new THREE.MeshStandardMaterial();
  const farm = new THREE.Mesh(geometry, authored), probes = new THREE.Group().add(farm);
  const create = vi.spyOn(assets, 'createStaticProgramProbes').mockReturnValue(probes);
  const passes: { clipped: boolean; planes: number; key: string; material: THREE.Material }[] = [];
  try {
    warmFarmPrograms(assets, fog, pool, (object, clipped) => {
      expect(object).toBe(probes);
      expect(probes.visible).toBe(true);
      expect(farm.frustumCulled).toBe(false);
      const { material } = farm;
      const fitted = probes.children[1] as THREE.Mesh;
      expect(fitted.material).toBe(material);
      expect(fitted.geometry.morphTargetsRelative).toBe(true);
      expect(fitted.morphTargetInfluences).toHaveLength(1);
      expect(fitted.frustumCulled).toBe(false);
      passes.push({ clipped, planes: material.clippingPlanes?.length ?? 0,
        key: material.customProgramCacheKey(), material });
    });
    expect(create).toHaveBeenCalledWith(new Set(['farm']));
    expect(passes.map(({ clipped, planes }) => [clipped, planes])).toEqual([[false, 0], [true, 1]]);
    expect(passes[1]!.key).toBe(passes[0]!.key + '/construction-dust');
    expect(farm.material).toBe(passes[0]!.material);
    const reused = pool.take(farm.material, false);
    expect(reused).toBe(passes[1]!.material);
    pool.release(farm.material, reused, false);
  } finally {
    pool.dispose();
    fog.dispose();
    texture.dispose();
    geometry.dispose();
    authored.dispose();
  }
});

it('prepares the standalone fogged tree and the plain carry program without painting the preview', () => {
  const assets = new AssetManager();
  const fog = new SceneryFog(new THREE.DataTexture(), 4, 4, { value: false });
  const bark = new THREE.MeshPhysicalMaterial();
  const tree = new THREE.Mesh(new THREE.BoxGeometry(), bark);
  const bag = new THREE.Group().add(tree.clone());
  const woods = new THREE.Group().add(tree.clone());
  const trees = vi.spyOn(assets, 'createStaticProgramProbes').mockReturnValue(woods);
  vi.spyOn(assets, 'createPropVisual').mockImplementation(key => key === 'prop_carry_food' ? bag : null);
  const ghost = new THREE.Group();
  ghost.visible = false;
  const compile = vi.fn();
  try {
    warmGatherPrograms({ placements: [{ defId: 'pine_tree' }, { defId: 'pine_tree' }] } as MapDocument,
      { defId: 'villager' } as EntityRenderState, ghost, assets, fog, compile);
    expect(trees).toHaveBeenCalledWith(new Set(['pine_tree']));
    const preparedTree = woods.children[0] as typeof tree;
    expect(preparedTree.geometry).toBe(tree.geometry);
    expect(preparedTree.material.customProgramCacheKey()).toContain('/empire-scenery-fog');
    expect((bag.children[0] as typeof tree).material).toBe(bark);
    expect(compile.mock.calls[0]?.[0].children).toEqual(expect.arrayContaining([woods, bag]));
    expect(compile).toHaveBeenCalledWith(ghost);
    expect(ghost.visible).toBe(false);
  } finally {
    fog.dispose();
    tree.geometry.dispose();
    bark.dispose();
  }
});

function battlefield() {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  const camera = new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 40);
  camera.position.y = 20;
  camera.rotation.x = -Math.PI / 2;
  camera.updateMatrixWorld();
  budget.update(camera, 0);
  const terrain = { getHeightAtWorld: () => 0, getNormalAtWorld: (_x: number, _z: number, n: THREE.Vector3) => n.set(0, 1, 0) };
  return new EntityFrame(terrain as TerrainRig, budget, { width: 64 } as MapDocument);
}

function actor(id: number, x: number, z: number, countPose: () => void) {
  const root = new EntityGroup();
  root.position.set(x, 0, z);
  const motion = { animated: true, hidePose() {},
    frame(...args: Parameters<EntityVisualNode['motion']['frame']>) {
      if (args[5]) { countPose(); return false; }
    },
  };
  return { root, targetPos: root.position.clone(), prevPos: root.position.clone(), normal: new THREE.Vector3(0, 1, 0),
    groundMarks: new THREE.Group(), modelHeight: 1.5, cullRadius: .3, motion, inView: false,
    entity: { id, kind: 'unit', action: 'attacking' }, selectionRing: { visible: false },
    surface: { frame() {} }, fog: { state: FogState.VISIBLE, parts: [] } } as unknown as EntityVisualNode;
}

function sampleCrowd(side: number, tier: number) {
  const frame = battlefield(), count = side * side;
  const nodes = new Map<number, EntityVisualNode>(), samples = new Uint16Array(count);
  for (let id = 0; id < count; id++) {
    const x = (id % side / (side - 1) - .5) * 18;
    const z = (Math.floor(id / side) / (side - 1) - .5) * 18;
    const node = actor(id, x, z, () => { samples[id] = samples[id]! + 1; });
    nodes.set(id, node);
  }
  nodes.get(count - 1)!.selectionRing.visible = true;
  frame.rememberSelection(new Set([count - 1]));
  const perFrame = [];
  for (let i = 0; i < 24; i++) {
    frame.begin(1, i / 60, 1 / 60, 1 / 60, i === 0, undefined, tier);
    const before = samples.reduce((a, b) => a + b, 0);
    for (const node of frame.nodes(nodes)) frame.update(node);
    perFrame.push(samples.reduce((a, b) => a + b, 0) - before);
  }
  expect(frame.visibleUnitCount).toBe(count);
  expect(Math.min(...samples)).toBeGreaterThan(0);
  expect(samples[side * Math.floor(side / 2) + Math.floor(side / 2)]).toBe(24);
  expect(samples[count - 1]).toBe(24); // Selected corner of the formation.
  return { corner: samples[0]!, perFrame };
}

it('staggers the far poses in a 400-unit battle and keeps the selected edge unit responsive', () => {
  const small = sampleCrowd(10, 0);
  const medium = sampleCrowd(14, 0);
  const dense = sampleCrowd(20, 0);
  expect(medium.corner).toBeLessThan(small.corner);
  expect(dense.corner).toBeLessThan(medium.corner);
  expect(Math.max(...dense.perFrame)).toBeLessThan(400 / 3);
  const relief = sampleCrowd(20, 1);
  expect(relief.corner).toBeLessThanOrEqual(dense.corner);
  const total = dense.perFrame.reduce((sum, n) => sum + n, 0);
  console.info(`400 visible units, 24 frames at tier 0: ${total}/9600 scheduled poses, peak ${Math.max(...dense.perFrame)} per frame`);
});

it('skips offscreen and fog-hidden poses and accessories, and resumes them when visible again', () => {
  const frame = battlefield(), pose = vi.fn(), accessory = vi.fn();
  const node = actor(1, 0, 0, pose), nodes = new Map([[1, node]]);
  node.surface.frame = accessory;
  const step = () => {
    frame.begin(1, 0, 1 / 60, 1 / 60, true);
    for (const visible of frame.nodes(nodes)) frame.update(visible);
  };
  step();
  expect(pose).toHaveBeenCalledOnce();
  expect(accessory).toHaveBeenCalledOnce();
  node.targetPos.x = 100;
  step();
  expect(frame.visibleUnitCount).toBe(0);
  node.targetPos.x = 0;
  node.fog.state = FogState.UNEXPLORED;
  step();
  expect(node.root.visible).toBe(false);
  expect(pose).toHaveBeenCalledOnce();
  expect(accessory).toHaveBeenCalledOnce();
  node.fog.state = FogState.VISIBLE;
  step();
  expect(pose).toHaveBeenCalledTimes(2);
  expect(accessory).toHaveBeenCalledTimes(2);
});

it.each(['clip', 'procedural'] as const)('propagates the %s fall and sink, with no repeated matrices while still', kind => {
  const root = new EntityGroup(), model = new THREE.Group();
  root.add(model);
  const motion = new THREE.AnimationMixer(model);
  const death = kind === 'clip' ? motion.clipAction(new THREE.AnimationClip('death', 1, [])) : undefined;
  const propagate = vi.spyOn(model, 'updateMatrixWorld');
  root.updateMatrixWorld();
  root.updateMatrixWorld();
  expect(propagate).toHaveBeenCalledOnce();
  root.retiring = true;
  root.trackUnitFall(model, death);
  root.updateMatrixWorld();
  propagate.mockClear();
  for (let i = 0; i < 10; i++) root.updateMatrixWorld();
  expect(propagate).not.toHaveBeenCalled();
  if (death) death.time = .75;
  else model.rotation.z = .75;
  root.updateMatrixWorld();
  for (let i = 0; i < 10; i++) root.updateMatrixWorld();
  expect(propagate).toHaveBeenCalledOnce();
  root.position.y -= .2;
  root.updateMatrixWorld();
  root.updateMatrixWorld();
  expect(propagate).toHaveBeenCalledTimes(2);
});

it('ignores an isolated hitch but responds gradually to sustained battle density at full resolution', () => {
  const perf = new PerfGovernor();
  for (let i = 0; i < 90; i++) perf.sample(1 / 60, true, 0);
  expect(perf.sample(.095, true, 0)).toBe(false);
  expect(perf.tier).toBe(0);
  expect(perf.sample(1 / 60, true, 400)).toBe(false);
  for (let i = 0; i < 300; i++) {
    const before = perf.tier;
    perf.sample(1 / 60, true, 400);
    expect(Math.abs(perf.tier - before)).toBeLessThanOrEqual(1);
  }
  expect(perf.tier).toBeGreaterThan(0);
  for (let i = 0; i < 1500; i++) perf.sample(1 / 60, true, 0);
  expect(perf.tier).toBe(0);
  for (const quality of ['low', 'medium', 'high', 'ultra'] as const) {
    const base = resolveQualityProfile(quality, 0);
    for (const tier of [0, 1, 2] as const) {
      expect(resolveQualityProfile(quality, tier)).toMatchObject({ renderScale: 1,
        msaa: base.msaa, shadowSize: base.shadowSize, maxPixelRatio: base.maxPixelRatio });
    }
  }
});

it('relieves a persistent slow one-percent tail even when average FPS exceeds 150', () => {
  const perf = new PerfGovernor();
  const oneWindow = () => {
    perf.sample(.065, true);
    for (let i = 1; i < 100; i++) perf.sample(.005, true);
  };
  oneWindow();
  expect(perf.tier).toBe(0);
  oneWindow();
  oneWindow();
  expect(perf.tier).toBe(1);
});

it('reports the mean of the slowest one percent separately from nearest-rank P99 and the worst hitch', () => {
  const samples = [70, ...Array<number>(198).fill(10), 30];
  const result = summarizeFrameTimes(samples);
  expect(result.fps).toBeCloseTo(200000 / 2080, 1);
  expect(result).toMatchObject({ onePercentLowFps: 20, p99FrameMs: 10, maxFrameMs: 70 });
  expect(summarizeFrameTimes([])).toMatchObject({ fps: null, onePercentLowFps: null, p99FrameMs: null, maxFrameMs: null });
});

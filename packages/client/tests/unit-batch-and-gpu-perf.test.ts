import * as THREE from 'three';
import { FogState, TEAM_COLOR_MATERIAL_NAME, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import { prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { swatchBases } from '../src/render/entity-variety.js';
import { InstancedSkinBatches } from '../src/render/instanced-skin-batches.js';
import { QUALITY_PROFILES, resolveQualityProfile } from '../src/render/perf-governor.js';
import { PostFx } from '../src/render/post-fx.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

function field() {
  const scene = new THREE.Scene(), stage = new THREE.Group();
  const source = new THREE.BoxGeometry();
  const count = source.getAttribute('position').count;
  source.setAttribute('skinIndex', new THREE.BufferAttribute(new Uint8Array(count * 4), 4));
  const weights = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) weights[i * 4] = 1;
  source.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4));
  const batches = new InstancedSkinBatches(scene), vision = new THREE.DataTexture();
  const fogCache = new SceneryFog(vision, 1, 1, { value: true });
  const actors: { root: EntityGroup; skin: THREE.SkinnedMesh; ink: THREE.MeshStandardMaterial }[] = [];
  const add = (material: THREE.MeshStandardMaterial, ownerId: number) => {
    const root = new EntityGroup(), model = new THREE.Group(), bone = new THREE.Bone();
    const skin = new THREE.SkinnedMesh(source, material), entity: EntityRenderState = {
      id: actors.length + 1, ownerId, kind: 'unit', defId: 'archer', archStyle: 'generic', age: 'dark',
      x: 0, y: 0, z: 0, facingMilliDeg: 0, action: 'idle', hp: 10, maxHp: 10,
    };
    skin.add(bone);
    skin.bind(new THREE.Skeleton([bone]), new THREE.Matrix4());
    model.add(skin);
    root.add(model);
    root.position.x = actors.length;
    root.contactShadowOnly = root.poseThrottled = root.farGeometryAllowed = true;
    root.fullUnitDetail = false;
    scene.add(root);
    root.updateMatrixWorld();
    const fog = fogCache.track(model, 0);
    fogCache.update(fog, Uint8Array.of(FogState.VISIBLE));
    const ink = skin.material as THREE.MeshStandardMaterial;
    batches.track({ root, model, fog, entity }, skin, ink);
    batches.prewarmModel(skin, ink, stage);
    const actor = { root, skin, ink };
    actors.push(actor);
    return actor;
  };
  const pages = () => scene.children.filter((o): o is THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial> =>
    o instanceof THREE.InstancedMesh && o.visible);
  const dispose = () => {
    batches.dispose();
    for (const actor of actors) actor.skin.skeleton.dispose();
    for (const probe of stage.children) if (probe instanceof THREE.InstancedMesh) probe.dispose();
    fogCache.dispose();
    source.dispose();
    vision.dispose();
  };
  return { source, batches, stage, add, pages, dispose };
}

it('merges six faction materials into one prewarmed page and uploads only the moved matrix', async () => {
  const fixture = field(), assets = new AssetManager();
  const inks = Array.from({ length: 6 }, (_, team) => assets.getTeamMaterial(team));
  try {
    await prepareCrowdSkinGeometry(fixture.source);
    const actors = inks.map((ink, team) => fixture.add(ink, team));
    expect(new Set(actors.map(actor => actor.ink.id)).size).toBe(6);
    const [probe] = fixture.stage.children as THREE.InstancedMesh[];
    expect(fixture.stage.children).toHaveLength(1);
    expect(probe!.instanceColor?.count).toBe(1);
    fixture.batches.frame();
    const [page] = fixture.pages();
    expect(fixture.batches.getStats()).toEqual({ eligible: 6, lodHits: 6, batchedInstances: 6, activePages: 1 });
    expect(page!.material.name).toBe(TEAM_COLOR_MATERIAL_NAME);
    expect(page!.material.color.toArray()).toEqual([1, 1, 1]);
    expect(page!.material.emissive.toArray()).toEqual([1, 1, 1]);
    expect(page!.material.emissiveIntensity).toBe(inks[0]!.emissiveIntensity);
    expect(page!.material.customProgramCacheKey()).toBe((probe!.material as THREE.Material).customProgramCacheKey());
    const shader = { ...THREE.ShaderLib.standard, uniforms: {} };
    page!.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer);
    expect(shader.vertexShader).toContain('vCrowdPigment = instanceColor');
    expect(shader.fragmentShader).toContain('totalEmissiveRadiance *= vCrowdPigment');
    const colors = page!.instanceColor!, matrices = page!.instanceMatrix;
    for (const [slot, ink] of inks.entries()) {
      expect(Array.from(colors.array.slice(slot * 3, slot * 3 + 3))).toEqual(ink.color.toArray().map(Math.fround));
      expect(actors[slot]!.skin.layers.mask).toBe(0);
    }
    expect(colors.updateRanges).toHaveLength(6);
    colors.onUploadCallback.call(colors);
    matrices.onUploadCallback.call(matrices);
    const initialColorVersion = colors.version;
    const moved = actors[2]!.root;
    moved.position.x += 2;
    moved.invalidateMatrix();
    moved.updateMatrixWorld();
    fixture.batches.frame();
    expect(matrices.updateRanges).toEqual([{ start: 32, count: 16 }]);
    expect(new THREE.Matrix4().fromArray(matrices.array, 32).elements[12]).toBe(4);
    expect(colors.updateRanges).toEqual([]);
    expect(colors.version).toBe(initialColorVersion);
    matrices.onUploadCallback.call(matrices);
    const matrixVersion = matrices.version;
    fixture.batches.frame();
    expect(matrices.updateRanges).toEqual([]);
    expect(matrices.version).toBe(matrixVersion);
  } finally {
    fixture.dispose();
    for (const ink of inks) ink.dispose();
  }
});

it('merges tint-only swatches but keeps differing texture, raster and lighting state separate', async () => {
  const fixture = field(), base = new THREE.MeshStandardMaterial();
  const red = base.clone(), green = base.clone(), textured = base.clone(), bright = base.clone(), double = base.clone();
  const map = new THREE.DataTexture();
  red.color.set(0xa02010);
  green.color.set(0x00bb00);
  textured.map = map;
  bright.roughness = .35;
  double.side = THREE.DoubleSide;
  const materials = [red, green, textured, bright, double];
  try {
    await prepareCrowdSkinGeometry(fixture.source);
    for (const material of materials) {
      swatchBases.set(material, base);
      fixture.add(material, 0);
    }
    fixture.batches.frame();
    const [page] = fixture.pages();
    expect(fixture.batches.getStats()).toMatchObject({ eligible: 5, batchedInstances: 2, activePages: 1 });
    expect(page!.instanceColor?.count).toBe(2);
    expect(page!.material.emissive.equals(base.emissive)).toBe(true);
    expect(page!.material.map).toBeNull();
  } finally {
    fixture.dispose();
    for (const material of materials) material.dispose();
    base.dispose();
    map.dispose();
  }
});

it('skips captures between two shores and resumes as soon as water returns to view', () => {
  const width = 32, height = 8, westShore = 3 * width + 3, eastShore = 3 * width + 28;
  const map = { width, height, terrain: Array.from({ length: width * height }, (_, i) =>
    i === westShore || i === eastShore ? 'shallow_water' : 'grass') } as MapDocument;
  const pixels = new Uint8Array(width * height * 4).fill(255);
  const fogTexture = new THREE.DataTexture(pixels, width, height);
  const fog = new SceneryFog(fogTexture, width, height, { value: true });
  const uniforms = {
    uBankReflection: { value: null }, uReflectionProjection: { value: null }, uReflectionStrength: { value: 0 },
  };
  const terrain = {
    fogTexture, getWaterHeightAtWorld: () => 0, waterMesh: { visible: true, material: { uniforms } },
  } as unknown as TerrainRig;
  const reflections = new RiverReflections(map, terrain), render = vi.fn();
  const renderer = { render, clear() {}, getRenderTarget: () => null, setRenderTarget() {}, getActiveCubeFace: () => 0,
    getActiveMipmapLevel: () => 0, getClearColor() {}, getClearAlpha: () => 1, setClearColor() {} } as unknown as THREE.WebGLRenderer;
  const camera = new THREE.OrthographicCamera(-3, 3, 3, -3, .1, 40);
  const geometry = new THREE.BoxGeometry(1, 2, 1), material = new THREE.MeshStandardMaterial();
  const bank = new THREE.Group().add(new THREE.Mesh(geometry, material));
  bank.position.set(3.5, 1, 3.5);
  const subject = fog.track(bank, westShore);
  fog.update(subject, new Uint8Array(width * height).fill(FogState.VISIBLE));
  reflections.track(subject);
  const capture = (x: number, time: number) => {
    camera.position.set(x, 8, 9.5);
    camera.lookAt(x, 0, 3.5);
    camera.updateMatrixWorld();
    reflections.render(renderer, camera, time);
    return uniforms.uReflectionStrength.value;
  };
  try {
    expect(capture(3.5, 0)).toBe(1);
    expect(capture(16, .01)).toBe(0);
    expect(render).toHaveBeenCalledTimes(1);
    expect(capture(3.5, .02)).toBe(1);
    expect(render).toHaveBeenCalledTimes(2);
  } finally {
    reflections.dispose();
    fog.dispose();
    geometry.dispose();
    material.dispose();
    fogTexture.dispose();
  }
});

it('smooths relief edges on both adaptive tiers while reusing the single-sample beauty target', () => {
  const renderer = {
    extensions: { has: () => true }, getContext: () => ({ getInternalformatParameter: () => [2] }),
    getSize: (v: THREE.Vector2) => v.set(1280, 800), getPixelRatio: () => 1,
  } as unknown as THREE.WebGLRenderer;
  const fog = new THREE.DataTexture();
  const post = new PostFx(renderer, new THREE.Scene(), new THREE.OrthographicCamera(), new THREE.Vector3(), fog, { value: true });
  try {
    post.applyProfile(QUALITY_PROFILES.high, false);
    const composer = post['composer']!, spare = composer.writeBuffer;
    const edgeAA = post['relief']!.material.uniforms.reliefEdgeAA!;
    expect(edgeAA.value).toBe(false);
    expect(composer.readBuffer.samples).toBe(2);
    for (const tier of [1, 2] as const) {
      post.applyProfile(resolveQualityProfile('high', tier), false);
      expect(edgeAA.value).toBe(true);
      expect(post['beautyTarget']()).toBe(spare);
      expect(spare.samples).toBe(0);
    }
    post.applyProfile(QUALITY_PROFILES.high, false);
    expect(edgeAA.value).toBe(false);
    expect(post['beautyTarget']()).toBe(composer.readBuffer);
  } finally {
    post.dispose();
    fog.dispose();
  }
});

import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import { BattleLighting } from '../src/render/battle-lighting.js';
import { PerfGovernor, QUALITY_PROFILES, resolveQualityProfile } from '../src/render/perf-governor.js';
import { PostFx } from '../src/render/post-fx.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import { DeferredVisuals, RenderBudget } from '../src/render/render-budget.js';
import { fogPaletteUniforms } from '../src/render/scene-palette.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import { WorldRenderer } from '../src/render/world-renderer.js';
import type { AssetManager } from '../src/assets/asset-manager.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import type { ClientBattleSnapshot } from '../src/worker/sim.worker.js';

vi.mock('../src/app/game-state.js', () => ({ game: {} }));
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function frames(perf: PerfGovernor, count: number, dt: number): number[] {
  const changes: number[] = [];
  for (let i = 0; i < count; i++) if (perf.sample(dt, true)) changes.push(perf.tier);
  return changes;
}

it('materializes at most two offscreen visuals per frame and discards stale entries on a newer snapshot', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  vi.spyOn(performance, 'now').mockReturnValue(10);
  const budget = new RenderBudget(), queue = new DeferredVisuals(), sync = vi.fn();
  budget.update(new THREE.OrthographicCamera(-5, 5, 5, -5, .1, 30), 0);
  const entities = Array.from({ length: 4 }, (_, i) => ({ id: i + 1, defId: 'archer', archStyle: 'generic',
    age: 'dark', ownerId: 0, kind: 'unit', x: 0, y: 0, facingMilliDeg: 0, hp: 10, maxHp: 10, action: 'idle' } as const));
  const assets = {} as AssetManager, selected = new Set<number>();
  const snapshot = { entities } as unknown as ClientBattleSnapshot;
  queue.begin(snapshot, selected);
  expect(queue.defer(entities[0]!, 0, 0, -2, budget)).toBe(false);
  for (const e of entities) expect(queue.defer(e, 100, 0, -2, budget)).toBe(true);
  expect(queue.drain(assets, sync)).toBe(true);
  expect(sync.mock.calls.map(call => call[0].id)).toEqual([1, 2]);
  const fresh = { ...snapshot, entities: [entities[3]!] };
  queue.begin(fresh, selected);
  queue.defer(entities[3]!, 100, 0, -2, budget);
  expect(queue.drain(assets, sync)).toBe(true);
  expect(sync.mock.calls.map(call => call[0].id)).toEqual([1, 2, 4]);
  expect(queue.drain(assets, sync)).toBe(false);
});

it('keeps the fallback live in a paused world until the streamed model and its shaders are ready', () => {
  const node = { entity: { id: 8 }, model: new THREE.Group(), inView: true } as EntityVisualNode;
  const snapshot = { entities: [node.entity] } as ClientBattleSnapshot, selected = new Set([8]);
  const source = { modelRevision: 0, requestEntityModel: () => true, prioritizeModelTextures: vi.fn(),
    isStreamReplacementReady: vi.fn<() => boolean>().mockReturnValue(false) };
  const assets = source as unknown as AssetManager, queue = new DeferredVisuals();
  const staged = { node: { ...node }, activate: vi.fn(), cancel: vi.fn(), ready: vi.fn<() => boolean>().mockReturnValue(false) };
  const prepare = vi.fn(() => staged), sync = vi.fn(() => expect(queue.takeReplacement()).toBe(staged.node));
  queue.begin(snapshot, selected);
  queue.watch(node, assets);
  expect(source.prioritizeModelTextures).toHaveBeenCalledWith(node.model);
  expect(queue.drain(assets, sync)).toBe(false);
  expect(queue.drain(assets, sync)).toBe(false);
  expect(source.isStreamReplacementReady).toHaveBeenCalledTimes(1);
  source.modelRevision++;
  source.isStreamReplacementReady.mockReturnValue(true);
  expect(queue.drain(assets, sync, prepare)).toBe(true);
  expect(queue.drain(assets, sync, prepare)).toBe(false);
  expect(sync).not.toHaveBeenCalled();
  staged.ready.mockReturnValue(true);
  expect(queue.drain(assets, sync, prepare)).toBe(true);
  expect(staged.activate).toHaveBeenCalledOnce();
  expect(staged.cancel).not.toHaveBeenCalled();
  expect(sync).toHaveBeenCalledWith(node.entity, snapshot, selected, 1, false, true);
  expect(queue.drain(assets, sync)).toBe(false);
});

it('relieves an isolated foreground stall and ignores inactive frames', () => {
  const perf = new PerfGovernor();
  expect(frames(perf, 750, 1 / 75)).toEqual([]);
  expect(perf.sample(.35, true)).toBe(true);
  expect(frames(perf, 225, 1 / 75)).toEqual([]);
  for (let i = 0; i < 80; i++) expect(perf.sample(.20, false)).toBe(false);
  expect(perf.tier).toBe(1);
});

it('relieves sustained 30 fps in two distinct steps without waiting for a hitch', () => {
  const perf = new PerfGovernor();
  frames(perf, 240, 1 / 60);
  expect(frames(perf, 15, 1 / 30)).toEqual([1]);
  expect(frames(perf, 27, 1 / 30)).toEqual([2]);
  expect(frames(perf, 120, 1 / 30)).toEqual([]);
});

it('counts long stalls and requires eight clean seconds again after a recovery spike', () => {
  const perf = new PerfGovernor();
  frames(perf, 240, 1 / 60);
  expect(frames(perf, 1, .25)).toEqual([1]);
  expect(frames(perf, 3, .25)).toEqual([2]);
  expect(frames(perf, 580, 1 / 75)).toEqual([]);
  perf.sample(.045, true);
  expect(frames(perf, 580, 1 / 75)).toEqual([]);
  expect(frames(perf, 120, 1 / 75)).toEqual([1]);
  expect(frames(perf, 690, 1 / 75)).toEqual([0]);
});

it('detects repeated separated spikes even when the mean stays above 70 fps', () => {
  const perf = new PerfGovernor();
  frames(perf, 240, 1 / 60);
  const changes: number[] = [];
  for (let i = 0; i < 50; i++) {
    for (const dt of [.041, .005, .005, .005]) if (perf.sample(dt, true)) changes.push(perf.tier);
  }
  expect(changes).toEqual([1, 2]);
});

it('keeps preset allocations stable while reducing shadow, grass, particles and reflection work', () => {
  expect(QUALITY_PROFILES.medium).toMatchObject({ shadowSize: 1536, shadowIntervalMs: 160 });
  expect(QUALITY_PROFILES.high).toMatchObject({ maxPixelRatio: 1, shadowSize: 2048, shadowIntervalMs: 120 });
  expect(QUALITY_PROFILES.ultra).toMatchObject({ maxPixelRatio: 1.5, shadowSize: 3072, shadowIntervalMs: 66 });
  for (const tier of [1, 2] as const) {
    const base = QUALITY_PROFILES.high;
    const profile = resolveQualityProfile('high', tier);
    expect(profile).toMatchObject({ maxPixelRatio: base.maxPixelRatio, msaa: base.msaa,
      shadowSize: base.shadowSize, composer: base.composer, ssao: false, bloom: false, motes: false,
      grassScale: tier === 1 ? .55 : .2, shadowIntervalMs: tier === 1 ? 216 : 350 });
    if (tier === 2) expect(profile.reflectionsIntervalSec).toBe(0);
    else expect(profile.reflectionsIntervalSec).toBeGreaterThan(base.reflectionsIntervalSec);
  }
});

it('holds shadow coverage during a continuous four-tile pan and a long static interval', () => {
  const ctx = { createRadialGradient: () => ({ addColorStop() {} }), fillRect() {} };
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => ctx }) });
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  const renderer = { shadowMap: { enabled: true }, capabilities: { maxTextureSize: 4096 },
    extensions: { has: () => false } } as unknown as THREE.WebGLRenderer;
  const scene = new THREE.Scene();
  const lighting = new BattleLighting(scene, renderer);
  const sun = scene.children.find((n): n is THREE.DirectionalLight => n instanceof THREE.DirectionalLight && n.castShadow)!;
  const camera = new THREE.OrthographicCamera(-10, 10, 8, -8);
  camera.position.set(20, 20, 20); camera.lookAt(0, 0, 0); camera.updateMatrixWorld();
  const target = new THREE.Vector3();
  const step = (timeMs: number, x: number) => {
    now = timeMs;
    renderer.shadowMap.needsUpdate = false;
    lighting.frame(camera, target.set(x, 0, 0));
    return renderer.shadowMap.needsUpdate;
  };
  try {
    lighting.setShadowConfig(120, 3.1);
    expect(step(0, 0)).toBe(true);
    const start = sun.target.position.clone();
    for (let i = 1; i <= 11; i++) {
      expect(step(i * 16, i * .33)).toBe(false);
      expect(sun.target.position.equals(start)).toBe(true);
    }
    expect(step(192, 4)).toBe(true);
    expect(step(2000, 4)).toBe(false);
    lighting.invalidateShadows();
    expect(step(2016, 4)).toBe(true);
    expect(step(2032, 16)).toBe(true);
  } finally { lighting.dispose(); }
});

it('retains HDR, MSAA, bloom and river targets and the live shadow map across relief and recovery', () => {
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  vi.stubGlobal('document', { hidden: false, getElementById: () => null });
  const previousFogTime = fogPaletteUniforms.uFogTime.value;
  let target: THREE.WebGLRenderTarget | null = null;
  const draws: (THREE.WebGLRenderTarget | null)[] = [];
  const renderer = {
    domElement: { dataset: {} },
    shadowMap: { enabled: true, needsUpdate: false }, capabilities: { maxTextureSize: 4096 },
    extensions: { has: () => true }, getContext: () => ({ getInternalformatParameter: () => [2] }),
    info: { programs: [] }, compile: vi.fn(), getActiveCubeFace: () => 0, getActiveMipmapLevel: () => 0,
    getRenderTarget: () => target, setRenderTarget: (next: THREE.WebGLRenderTarget | null) => { target = next; },
    getSize: (v: THREE.Vector2) => v.set(1024, 768), getPixelRatio: () => 1, setPixelRatio: vi.fn(),
    render: () => { draws.push(target); }, clear: vi.fn(),
  } as unknown as THREE.WebGLRenderer;
  const scene = new THREE.Scene(), camera = new THREE.OrthographicCamera(), fog = new THREE.DataTexture();
  const sun = new THREE.DirectionalLight();
  sun.castShadow = true; scene.add(sun);
  const post = new PostFx(renderer, scene, camera, new THREE.Vector3(), fog, { value: true });
  const uniforms = { uBankReflection: { value: null }, uReflectionProjection: { value: null }, uReflectionStrength: { value: 0 } };
  const terrain = { setLowDetail() {}, stepFog() {}, updateWater() {}, updateView() {},
    waterMesh: { material: { uniforms } }, fogTexture: fog } as unknown as TerrainRig;
  const reflections = new RiverReflections({ width: 1, height: 1, terrain: ['grass'] } as MapDocument, terrain);
  const perf = new PerfGovernor();
  // Run the real frame loop on an empty field; only the GL driver and unrelated scene systems are stubs.
  const effects = { update() {}, frame() {}, applyQuality() {} };
  const warmupTextures = vi.fn(), targetPoint = new THREE.Vector3();
  const world: WorldRenderer = Object.assign(Object.create(WorldRenderer.prototype), {
    scene, renderer, activeQuality: 'high', perf, post, terrain, reflections, assets: { warmupTextures },
    cameraRig: { ...effects, camera, target: targetPoint, hasRecentManualMotion: () => false },
    budget: new RenderBudget(), deferred: new DeferredVisuals(),
    lighting: { frame() {}, setShadowConfig() {} }, entityFrame: { begin() {}, nodes: () => [] },
    index: { generation: 0 }, buildGhost: { group: { visible: false } }, playbackSpeed: 1,
    pendingFrameTime: 0, pendingGameTime: 0, elapsedSec: 0, lastSnapshotTime: 0, snapshotIntervalMs: 50,
    combatJuice: effects, atmosphere: effects, naval: effects, abilityFx: effects, vfx: effects,
    contacts: effects, unitRings: effects, pennants: effects, villagerBatch: effects, drawBattlefield: () => post.render(),
    walls: { ...effects, renderCompacted: (_nodes: unknown, draw: () => void) => draw() },
  });
  const shadow = new THREE.WebGLRenderTarget(2048, 2048);
  try {
    world['applyEffectiveQuality'](true);
    post.compileBeauty(scene);
    sun.shadow.map = shadow; // Three assigns this on the first shadow draw.
    const composer = post['composer']!;
    const initialBeauty = composer.readBuffer, initialDepth = initialBeauty.depthTexture;
    const bloom = post['selective']!;
    const seed = bloom['seeds'], mips = [...bloom['bloom'].renderTargetsVertical, ...bloom['bloom'].renderTargetsHorizontal];
    const reflection = uniforms.uBankReflection.value;
    expect(initialBeauty.samples).toBe(2);
    expect(initialDepth).toBeTruthy();
    expect(reflection).toBeInstanceOf(THREE.Texture);

    const disposed = vi.spyOn(THREE.WebGLRenderTarget.prototype, 'dispose');
    const resized = vi.spyOn(THREE.WebGLRenderTarget.prototype, 'setSize');
    vi.mocked(renderer.setPixelRatio).mockClear(); vi.mocked(renderer.compile).mockClear();
    const applied: number[] = [];
    for (const [count, dt] of [[240, 1 / 60], [180, 1 / 30], [1500, 1 / 75]] as const) {
      for (let i = 0; i < count; i++) {
        const previousTier = perf.tier;
        now += dt * 1000;
        draws.length = 0;
        world.renderFrame(dt);
        if (perf.tier === previousTier) continue;
        applied.push(perf.tier);
        expect(composer.readBuffer).toBe(initialBeauty);
        expect(initialBeauty.depthTexture).toBe(initialDepth);
        expect(initialBeauty.samples).toBe(2);
        expect(bloom['seeds']).toBe(seed);
        [...bloom['bloom'].renderTargetsVertical, ...bloom['bloom'].renderTargetsHorizontal]
          .forEach((rt, index) => expect(rt).toBe(mips[index]));
        expect(sun.shadow.map).toBe(shadow);
        expect(uniforms.uBankReflection.value).toBe(reflection);
        expect(bloom.enabled).toBe(perf.tier === 0);
        const scale = resolveQualityProfile('high', perf.tier).renderScale;
        const width = Math.round(1024 * scale), height = Math.round(768 * scale);
        expect(initialBeauty.viewport.toArray()).toEqual([0, 0, width, height]);
        if (perf.tier > 0) {
          expect(composer.writeBuffer.samples).toBe(0);
          expect(draws).toEqual([composer.writeBuffer, null]);
          const region = post['relief']!.material.uniforms.region!.value as THREE.Vector2;
          expect(region.toArray()).toEqual([width / 1024, height / 768]);
        }
      }
    }
    expect(applied).toEqual([1, 2, 1, 0]);
    expect(renderer.setPixelRatio).not.toHaveBeenCalled();
    expect(renderer.compile).not.toHaveBeenCalled();
    expect(resized).not.toHaveBeenCalled();
    expect(disposed).not.toHaveBeenCalled();
    // Feed the same frame loop fast idle frames, a slow frame, camera movement and CPU contention.
    warmupTextures.mockClear();
    now += 8; world.renderFrame(.008);
    expect(warmupTextures).toHaveBeenCalledOnce();
    const [recipient, count, deadline] = warmupTextures.mock.calls[0]!;
    expect(recipient).toBe(renderer);
    expect(count).toBe(1);
    expect(deadline - now).toBeGreaterThan(0);
    expect(deadline - now).toBeLessThan(1.5);
    now += 18; world.renderFrame(.018);
    targetPoint.x += .25;
    now += 8; world.renderFrame(.008);
    vi.spyOn(post, 'render').mockImplementationOnce(() => { now += 9; });
    now += 8; world.renderFrame(.008);
    expect(warmupTextures).toHaveBeenCalledOnce();
  } finally {
    fogPaletteUniforms.uFogTime.value = previousFogTime;
    post.dispose(); reflections.dispose(); shadow.dispose(); fog.dispose();
  }
});


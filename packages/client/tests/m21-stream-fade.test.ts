import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { FogState } from '@empire/contracts';
import { afterEach, expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import { EntityDeathFx } from '../src/render/entity-death-fx.js';
import { PostFx } from '../src/render/post-fx.js';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

it('loads a late model while every idle callback reports too little time', async () => {
  vi.useFakeTimers();
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => setTimeout(() => callback(0), 0));
  vi.stubGlobal('cancelAnimationFrame', clearTimeout);
  vi.stubGlobal('requestIdleCallback', (callback: IdleRequestCallback) => setTimeout(() => {
    callback({ didTimeout: false, timeRemaining: () => 1 });
  }, 1));
  vi.stubGlobal('cancelIdleCallback', clearTimeout);
  vi.stubGlobal('fetch', async () => Response.json({ formatVersion: 1, generatedAt: 'test',
    models: [{ id: 'keep', logicalKey: 'keep', url: '/keep.glb', age: 'imperial', archStyle: 'generic',
      category: 'building_standard', footprintTiles: [2, 2], scale: 1 }] }));
  vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockImplementation(function (this: GLTFLoader) {
    return this.parseAsync(JSON.stringify({ asset: { version: '2.0' }, scenes: [{}] }), '');
  });
  const assets = new AssetManager();
  await assets.init({ preload: 'manifest-only' });
  const progress = vi.fn();
  const loaded = assets.ensureArchStylesLoaded([], true, progress, false);
  await vi.advanceTimersByTimeAsync(1000);
  expect(progress).toHaveBeenLastCalledWith(1, 1);
  await loaded;
  expect(assets.hasModel('keep')).toBe(true);
});

it('leaves a mass death opaque until an idle slot and GPU readiness, and cancels unstarted fades', () => {
  let scheduled: IdleRequestCallback | undefined;
  vi.stubGlobal('requestIdleCallback', (callback: IdleRequestCallback) => { scheduled = callback; return 7; });
  const cancel = vi.fn();
  vi.stubGlobal('cancelIdleCallback', cancel);
  const first = new THREE.Mesh(), second = new THREE.Mesh(), source = first.material;
  const grid = Uint8Array.of(FogState.VISIBLE);
  let linked = false;
  const compile = vi.fn((root: THREE.Object3D) => {
    expect(root).toBe(first);
    expect(first.material.transparent).toBe(true);
    return () => linked;
  });
  const fx = new EntityDeathFx(compile), cleanup = vi.fn();
  fx.addStump(first, cleanup);
  fx.addStump(second, cleanup);
  fx.update(3.1, grid, 1);
  expect(compile).not.toHaveBeenCalled();
  expect(first.material).toBe(source);
  scheduled!({ didTimeout: false, timeRemaining: () => 0 });
  expect(compile).not.toHaveBeenCalled();
  fx.update(.1, grid, 1);
  scheduled!({ didTimeout: false, timeRemaining: () => 5 });
  fx.update(.1, grid, 1);
  expect(compile).toHaveBeenCalledTimes(1);
  expect(first.material.transparent).toBe(false);
  expect(first.position.y).toBeLessThan(0);
  linked = true;
  fx.update(.1, grid, 1);
  expect(first.material.transparent).toBe(true);
  expect(first.material.opacity).toBeLessThan(1);
  expect(second.material.transparent).toBe(false);
  fx.dispose();
  expect(cancel).toHaveBeenCalledWith(7);
  expect(cleanup).toHaveBeenCalledTimes(2);
  expect(first.material).toBe(source);
});

it('waits for both sides to link and skips driver compilation on devices without a completion probe', () => {
  let frame: FrameRequestCallback | undefined, idle: IdleRequestCallback | undefined;
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { frame = cb; return 1; });
  vi.stubGlobal('requestIdleCallback', (cb: IdleRequestCallback) => { idle = cb; return 2; });
  vi.stubGlobal('cancelAnimationFrame', vi.fn());
  vi.stubGlobal('cancelIdleCallback', vi.fn());
  const stepIdle = () => {
    const f = frame; frame = undefined; f?.(0);
    const i = idle; idle = undefined; i?.({ timeRemaining: () => 5, didTimeout: false });
  };
  const getProgramParameter = vi.fn((_program: object, _param: number) => true);
  const getExtension = vi.fn<() => object | null>(() => null);
  const back = {}, front = {};
  const backProg = { program: back, getUniforms: vi.fn() };
  const frontProg = { program: front, getUniforms: vi.fn() };
  const slots = new Map([['back', backProg], ['front', frontProg]]);
  const makePost = () => Object.assign(Object.create(PostFx.prototype), {
    renderer: {
      getContext: () => ({ getExtension, getProgramParameter, isContextLost: () => false }),
      properties: { get: () => ({ programs: slots }) },
      shadowMap: { enabled: false },
    },
    compileBeautyVariants: vi.fn(() => new Set([new THREE.Material()])),
  }) as PostFx;
  const root = new THREE.Group();
  const noProbe = makePost();
  expect(noProbe.prepareFade(root)()).toBe(false);
  expect(noProbe.prepareStream(root)()).toBe(true);
  expect(getProgramParameter).not.toHaveBeenCalled();
  getExtension.mockReturnValue({ COMPLETION_STATUS_KHR: 91 });
  let backReady = false;
  getProgramParameter.mockImplementation(program => program !== back || backReady);
  const post = makePost();
  const ready = post.prepareFade(root);
  expect(ready()).toBe(false);
  stepIdle();
  expect(frontProg.getUniforms).toHaveBeenCalledTimes(1);
  expect(backProg.getUniforms).not.toHaveBeenCalled();
  expect(ready()).toBe(false);
  backReady = true;
  stepIdle();
  expect(backProg.getUniforms).toHaveBeenCalledTimes(1);
  expect(ready()).toBe(true);
  expect(getProgramParameter).toHaveBeenCalledWith(front, 91);
  const checks = getProgramParameter.mock.calls.length;
  expect(ready()).toBe(true);
  expect(getProgramParameter).toHaveBeenCalledTimes(checks);
});

it('draws clipped foundation probes with real field lighting and restores the framebuffer and shadow state', () => {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(), clipStage = new THREE.Scene();
  const probe = new THREE.Mesh(), framebuffer = new THREE.WebGLRenderTarget(16, 16);
  const clipCounts: number[] = [];
  const renderer = {
    clippingPlanes: [] as THREE.Plane[],
    autoClear: true,
    info: { autoReset: true },
    render: (stage: THREE.Scene) => {
      expect(stage).toBe(clipStage);
      clipCounts.push(renderer.clippingPlanes.length);
      expect(renderer.autoClear).toBe(false);
      expect(renderer.info.autoReset).toBe(false);
    },
  };
  const compileBeauty = vi.fn();
  const compilePass = vi.fn(() => {
    expect(renderer.clippingPlanes).toHaveLength(1);
    return new Set<THREE.Material>();
  });
  const post: PostFx = Object.assign(Object.create(PostFx.prototype), {
    renderer, scene, camera, clipStage, compileBeauty, compilePass,
    composerEnabled: false,
  });
  post.prewarmFoundation(probe, false);
  expect(compileBeauty).toHaveBeenCalledWith(probe);
  post.prewarmFoundation(probe, true);
  expect(compilePass).toHaveBeenCalledWith(probe, scene, null);
  expect(clipCounts).toEqual([1, 0]);
  expect(renderer.clippingPlanes).toEqual([]);
  expect(renderer.autoClear).toBe(true);
  expect(renderer.info.autoReset).toBe(true);
  framebuffer.dispose();
});

it('stages one missing map across two upgrades per idle slot and releases the fallback after the final upload', () => {
  const assets = new AssetManager(), model = new THREE.Group();
  model.userData.assetModelId = 'keep';
  const a = new THREE.Texture(), b = new THREE.Texture(), previous = new THREE.Texture();
  Object.assign(assets, { prototypeCache: new Map([['keep', { textures: [previous, a, b] }]]) });
  const properties = new Map<THREE.Texture, { __version: number }>([[previous, { __version: previous.version }]]);
  const upload = vi.fn((tex: THREE.Texture) => { properties.set(tex, { __version: tex.version }); });
  const renderer = { properties, initTexture: upload } as unknown as THREE.WebGLRenderer;
  const first = assets.prepareStreamTextures(model, renderer), second = assets.prepareStreamTextures(model, renderer);
  vi.spyOn(performance, 'now').mockReturnValue(100);
  expect(first()).toBe(false);
  expect(second()).toBe(false);
  expect(assets.flushStreamTexture(renderer, 100.3)).toBe(true);
  expect(upload).not.toHaveBeenCalled();
  assets.flushStreamTexture(renderer, 101.4);
  expect(upload.mock.calls.flat()).toEqual([a]);
  expect(second()).toBe(false);
  expect(first()).toBe(false);
  vi.mocked(performance.now).mockReturnValue(400);
  assets.flushStreamTexture(renderer, 399);
  expect(upload.mock.calls.flat()).toEqual([a, b]);
  expect(first()).toBe(true);
  expect(second()).toBe(true);
  expect(assets.flushStreamTexture(renderer, 101.4)).toBe(false);
});

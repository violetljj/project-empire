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
  const getProgramParameter = vi.fn((_program: object, _param: number) => true);
  const getExtension = vi.fn<() => object | null>(() => null);
  const back = {}, front = {}, slots = new Map([['back', { program: back }], ['front', { program: front }]]);
  const post: PostFx = Object.assign(Object.create(PostFx.prototype), {
    renderer: { getContext: () => ({ getExtension, getProgramParameter }), properties: { get: () => ({ programs: slots }) } },
    compilePass: vi.fn(() => new Set([new THREE.Material()])),
  });
  const root = new THREE.Group();
  expect(post.prepareFade(root)()).toBe(false);
  expect(post.prepareStream(root)()).toBe(true);
  expect(getProgramParameter).not.toHaveBeenCalled();
  getExtension.mockReturnValue({ COMPLETION_STATUS_KHR: 91 });
  let backReady = false;
  getProgramParameter.mockImplementation(program => program !== back || backReady);
  const ready = post.prepareFade(root);
  expect(ready()).toBe(false);
  backReady = true;
  expect(ready()).toBe(true);
  expect(getProgramParameter).toHaveBeenCalledWith(front, 91);
  const checks = getProgramParameter.mock.calls.length;
  expect(ready()).toBe(true);
  expect(getProgramParameter).toHaveBeenCalledTimes(checks);
});

it('draws clipped foundation probes with real field lighting and restores the framebuffer and shadow state', () => {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(), sun = new THREE.DirectionalLight();
  scene.add(sun);
  const probe = new THREE.Mesh(), framebuffer = new THREE.WebGLRenderTarget(16, 16);
  const viewport = new THREE.Vector4(2, 3, 8, 9), shadowMap = { autoUpdate: true, needsUpdate: true };
  const draws: THREE.Object3D[][] = [];
  const renderer = {
    autoClear: true, shadowMap,
    getRenderTarget: () => framebuffer, getActiveCubeFace: () => 0, getActiveMipmapLevel: () => 0,
    getScissor: (v: THREE.Vector4) => v.copy(viewport), getScissorTest: () => false,
    setRenderTarget: vi.fn(), setScissor: vi.fn(), setScissorTest: vi.fn(),
    render: (stage: THREE.Scene) => {
      draws.push([...stage.children]);
      expect(shadowMap).toEqual({ autoUpdate: false, needsUpdate: false });
      expect(renderer.autoClear).toBe(false);
    },
  };
  const compileBeauty = vi.fn();
  const post: PostFx = Object.assign(Object.create(PostFx.prototype), { renderer, scene, camera, compileBeauty });
  post.prewarmFoundation(probe, false);
  expect(compileBeauty).toHaveBeenCalledWith(probe);
  post.prewarmFoundation(probe, true);
  expect(draws).toEqual([[sun, probe], []]);
  expect(sun.parent).toBe(scene);
  expect(renderer.setScissor).toHaveBeenLastCalledWith(viewport);
  expect(renderer.setScissorTest).toHaveBeenLastCalledWith(false);
  expect(renderer.setRenderTarget).toHaveBeenLastCalledWith(framebuffer, 0, 0);
  expect(renderer.autoClear).toBe(true);
  expect(shadowMap).toEqual({ autoUpdate: true, needsUpdate: true });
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

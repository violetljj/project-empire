import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { BattleLighting } from '../src/render/battle-lighting.js';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';
import { CombatJuice } from '../src/render/combat-juice.js';
import { LinkedProgramWarmup } from '../src/render/linked-program-warmup.js';
import { PostFx } from '../src/render/post-fx.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import type { FogSubject } from '../src/render/scenery-fog.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import type { VfxSystem } from '../src/render/vfx-system.js';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it('reflects both linked sides on separate idle frames without querying an unfinished shader', () => {
  let frame: FrameRequestCallback, idle: IdleRequestCallback;
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => { frame = callback; return 1; });
  vi.stubGlobal('requestIdleCallback', (callback: IdleRequestCallback) => { idle = callback; return 2; });
  const cancel = vi.fn();
  vi.stubGlobal('cancelAnimationFrame', cancel);
  const idleFrame = () => { frame(0); idle({ timeRemaining: () => 3, didTimeout: false }); };
  const shader = () => ({ program: {}, getUniforms: vi.fn() });
  const old = shader(), front = shader(), back = shader(), absent = shader();
  const ready = new Set([front.program]);
  const gl = { getExtension: () => ({ COMPLETION_STATUS_KHR: 0x91b1 }),
    getProgramParameter: (handle: object, flag: number) => flag === 0x91b1 && ready.has(handle) };
  const warmup = new LinkedProgramWarmup(gl as unknown as WebGL2RenderingContext);
  warmup.enqueue([old, back, front, absent] as unknown as THREE.WebGLProgram[], 1);
  idleFrame();
  expect(front.getUniforms).toHaveBeenCalledTimes(1);
  expect(back.getUniforms).not.toHaveBeenCalled();
  ready.add(back.program);
  ready.add(absent.program);
  idleFrame();
  expect(back.getUniforms).toHaveBeenCalledTimes(1);
  expect(absent.getUniforms).not.toHaveBeenCalled();
  expect(old.getUniforms).not.toHaveBeenCalled();
  warmup.dispose();
  expect(cancel).toHaveBeenCalledWith(1);
});

// Exercise the real composer, materials, targets and renderer callbacks without requiring a GPU.
function recordPasses() {
  let target: THREE.WebGLRenderTarget | null = null;
  const draws: string[] = [], clears: string[] = [];
  const copies: THREE.FramebufferTexture[] = [];
  const compiled: Array<{ object: THREE.Object3D; scene: THREE.Scene; target: THREE.WebGLRenderTarget | null }> = [];
  const flames: Array<{ mask: THREE.ShaderMaterial; tint: number; alpha: number; scene: THREE.Scene; target: THREE.WebGLRenderTarget | null }> = [];
  const renderer = {
    domElement: Object.assign(new EventTarget(), { dataset: {} }),
    autoClear: true, autoClearColor: true, autoClearDepth: true, autoClearStencil: true,
    shadowMap: { enabled: false, needsUpdate: false }, capabilities: { maxTextureSize: 4096 },
    extensions: { has: () => true }, getContext: () => ({ getInternalformatParameter: () => [2] }),
    getPixelRatio: () => 1, setPixelRatio: () => {}, getSize: (v: THREE.Vector2) => v.set(800, 600),
    getDrawingBufferSize: (v: THREE.Vector2) => v.set(800, 600),
    copyFramebufferToTexture: (texture: THREE.FramebufferTexture) => { copies.push(texture); },
    getRenderTarget: () => target, setRenderTarget: (next: THREE.WebGLRenderTarget | null) => { target = next; },
    getActiveCubeFace: () => 0, getActiveMipmapLevel: () => 0,
    info: { programs: [] },
    compile: (object: THREE.Object3D, _camera: THREE.Camera, scene: THREE.Scene) => { compiled.push({ object, scene, target }); },
    getClearColor: () => new THREE.Color(), getClearAlpha: () => 1, setClearColor: () => {},
    clear: () => { clears.push(target?.texture.name ?? 'screen'); },
    render: (object: THREE.Object3D, camera: THREE.Camera) => {
      draws.push(target?.texture.name ?? 'screen');
      if (!(object instanceof THREE.Scene)) return;
      object.traverseVisible(node => {
        if (!(node instanceof THREE.Mesh)) return;
        node.onBeforeRender(renderer, object, camera, node.geometry, node.material, null);
        const mask = node.material;
        if (mask instanceof THREE.ShaderMaterial && mask.defines.FLAME) {
          flames.push({ mask, tint: mask.uniforms.emission!.value.getHex(), alpha: mask.uniforms.alpha!.value, scene: object, target });
        }
      });
    },
  } as unknown as THREE.WebGLRenderer;
  return { renderer, draws, clears, compiled, flames, copies };
}

it('switches from direct low to multisampled HDR and back without copying the default framebuffer', () => {
  const { renderer, draws, compiled, copies } = recordPasses();
  const scene = new THREE.Scene();
  const post = new PostFx(renderer, scene, new THREE.PerspectiveCamera(), new THREE.Vector3(),
    new THREE.DataTexture(), { value: true });
  try {
    for (const [quality, samples] of [['low', null], ['high', 2], ['medium', 0], ['ultra', 2], ['low', null]] as const) {
      post.applyGraphicsQuality(quality);
      post.compileBeauty(scene);
      expect(compiled.at(-1)?.target?.samples ?? null).toBe(samples);
      draws.length = 0;
      post.render();
      if (quality === 'low') expect(draws).toEqual(['screen']);
    }
    expect(copies).toHaveLength(0);
  } finally { post.dispose(); }
});

it.each(['no HDR', 'HDR without multisampling'])('applies display AA only when requested on %s hardware', support => {
  const { renderer, copies, draws } = recordPasses();
  vi.spyOn(renderer.extensions, 'has').mockReturnValue(support !== 'no HDR');
  const gl = { getInternalformatParameter: () => new Int32Array([1]) };
  vi.spyOn(renderer, 'getContext').mockReturnValue(gl as unknown as WebGL2RenderingContext);
  const size = vi.spyOn(renderer, 'getDrawingBufferSize');
  const render = vi.spyOn(renderer, 'render');
  const post = new PostFx(renderer, new THREE.Scene(), new THREE.PerspectiveCamera(), new THREE.Vector3(),
    new THREE.DataTexture(), { value: true });
  try {
    post.applyGraphicsQuality('low');
    post.render();
    expect(draws).toEqual(['screen']);
    expect(copies).toHaveLength(0);
    post.applyGraphicsQuality('high');
    post.render();
    const display = (render.mock.calls.at(-1)![0] as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>).material;
    expect(display.name).toBe('Display edge AA');
    expect(display.uniforms.tDiffuse!.value).toBe(copies[0]);
    expect(copies[0]!.minFilter).toBe(THREE.LinearFilter);
    expect(display.uniforms.resolution!.value.toArray()).toEqual([1 / 800, 1 / 600]);
    const released = vi.fn();
    copies[0]!.addEventListener('dispose', released);
    size.mockImplementation(v => v.set(640, 480));
    post.resize(640, 480);
    expect(released).toHaveBeenCalledOnce();
    post.render();
    expect(copies[1]).not.toBe(copies[0]);
    expect(display.uniforms.resolution!.value.toArray()).toEqual([1 / 640, 1 / 480]);
    post.applyGraphicsQuality('low');
    draws.length = 0;
    post.render();
    expect(draws).toEqual(['screen']);
    expect(copies).toHaveLength(2);
    expect(display.uniforms.tDiffuse!.value).toBeNull();
  } finally { post.dispose(); }
});

it('prepares only an enabled flame seed pass and reuses that mask for distinctly tinted live puffs', () => {
  const { renderer, draws, compiled, flames } = recordPasses();
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(), fog = new THREE.DataTexture();
  const post = new PostFx(renderer, scene, camera, new THREE.Vector3(), fog, { value: true });
  const tint = [0xff7737, 0xf6641c], alpha = [.26, .79];
  const geometry = new THREE.IcosahedronGeometry(.15);
  const puffs = tint.map((color, i) => new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: alpha[i]! })));
  try {
    post.applyGraphicsQuality('medium');
    expect(compiled).toHaveLength(0);
    post.applyGraphicsQuality('high');
    expect(draws).toHaveLength(0);
    expect(compiled).toHaveLength(1);
    const seed = compiled[0]!;
    expect(seed.object.parent).toBeNull();
    expect(seed.scene).not.toBe(scene);
    expect(seed.scene.children).toHaveLength(0);
    scene.add(...puffs);
    post.render();
    expect(flames.map(f => f.tint)).toEqual(tint);
    expect(flames.map(f => f.alpha)).toEqual(alpha);
    expect(flames.every(f => f.mask === (seed.object as THREE.Mesh).material && f.scene === seed.scene && f.target === seed.target)).toBe(true);
    expect(seed.scene.children).toHaveLength(0);
    post.applyGraphicsQuality('medium');
    post.applyGraphicsQuality('high');
    expect(compiled).toHaveLength(1);
  } finally {
    post.dispose(); geometry.dispose(); fog.dispose();
    for (const puff of puffs) puff.material.dispose();
  }
});

it('reuses the prepared crater mesh only on visible ground and detaches it on expiration', () => {
  vi.stubGlobal('window', { matchMedia: () => ({ matches: true }) });
  vi.stubGlobal('document', { documentElement: { dataset: {} } });
  const scene = new THREE.Scene(), pixels = new Uint8Array(4), fog = new THREE.DataTexture(pixels, 1, 1);
  const camera = { camera: new THREE.OrthographicCamera(), setImpactOffset() {} } as unknown as IsometricCameraRig;
  const terrain = { fogTexture: fog, getHeightAtWorld: () => 0 } as unknown as TerrainRig;
  const map = { width: 1, height: 1, terrain: ['grass'] } as MapDocument;
  const juice = new CombatJuice(scene, terrain, camera, {} as VfxSystem, map);
  const mesh = juice.craterTemplate;
  try {
    juice.impact(.5, .5, 'siege');
    expect(mesh.parent).toBeNull();
    expect(mesh.count).toBe(0);
    pixels.fill(255);
    juice.impact(.5, .5, 'siege');
    expect(scene.children).toEqual([mesh]);
    expect(mesh.count).toBe(1);
    juice.frame(26, 26);
    expect(mesh.count).toBe(0);
    expect(mesh.parent).toBeNull();
    juice.impact(.5, .5, 'cannonball');
    expect(scene.children).toEqual([mesh]);
  } finally { juice.dispose(); fog.dispose(); }
  expect(scene.children).toHaveLength(0);
});

it('renders two bloom levels in three passes without clearing overwrite targets, and skips disabled or empty bloom', () => {
  const { renderer, draws, clears } = recordPasses();
  const scene = new THREE.Scene(), camera = new THREE.OrthographicCamera();
  const post = new PostFx(renderer, scene, camera, new THREE.Vector3(), new THREE.DataTexture(), { value: true });
  const gold = new THREE.MeshStandardMaterial();
  gold.name = 'gold hardware';
  const model = new THREE.Group().add(new THREE.Mesh(new THREE.BoxGeometry(), gold));
  scene.add(model);
  post.tagModel(model, { kind: 'resource', defId: 'gold_mine' } as EntityRenderState, { state: FogState.VISIBLE } as FogSubject);
  const bloom = () => draws.filter(name => name.startsWith('UnrealBloomPass.')).map(name => name.split('.')[1]);
  try {
    post.applyGraphicsQuality('high');
    post.render();
    expect(bloom()).toEqual(['bright', 'wide', 'halo']);
    expect(clears.some(name => name.startsWith('UnrealBloomPass.'))).toBe(false);
    post.applyGraphicsQuality('medium');
    draws.length = 0;
    post.render();
    expect(bloom()).toEqual([]);
    post.applyGraphicsQuality('high');
    model.visible = false;
    post.render();
    expect(bloom()).toEqual([]);
  } finally { post.dispose(); }
});

it('reuses guarded shadow coverage for a small pan but refreshes a jump or cadence boundary', () => {
  const ctx = { createRadialGradient: () => ({ addColorStop() {} }), fillRect() {} };
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => ctx }) });
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  const scene = new THREE.Scene(), { renderer } = recordPasses();
  vi.spyOn(renderer.extensions, 'has').mockReturnValue(false);
  const lighting = new BattleLighting(scene, renderer);
  renderer.shadowMap.enabled = true;
  const camera = new THREE.OrthographicCamera(-10, 10, 8, -8);
  camera.position.set(20, 20, 20);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld();
  const target = new THREE.Vector3();
  const step = (x: number, t: number) => {
    now = t; renderer.shadowMap.needsUpdate = false;
    lighting.frame(camera, target.set(x, 0, 0));
    return renderer.shadowMap.needsUpdate;
  };
  try {
    lighting.setShadowConfig(66, 3.1);
    expect(step(0, 0)).toBe(true);
    expect(step(.15, 8)).toBe(false);
    expect(step(.4, 66)).toBe(true);
    expect(step(10, 70)).toBe(true);
    camera.right *= 2;
    camera.updateProjectionMatrix();
    expect(step(10, 72)).toBe(true);
  } finally { lighting.dispose(); }
});

it('retains static bank captures, but never reuses an actor silhouette or a hidden shoreline', () => {
  const { renderer, draws } = recordPasses();
  const width = 6;
  const map = { width, height: width, terrain: Array(width * width).fill('shallow_water') } as MapDocument;
  const pixels = new Uint8Array(width * width * 4).fill(255);
  const fogTexture = new THREE.DataTexture(pixels, width, width);
  const strength = { value: 0 };
  const terrain = { fogTexture, getWaterHeightAtWorld: () => 0, waterMesh: { material: { uniforms: {
    uBankReflection: { value: null }, uReflectionProjection: { value: new THREE.Matrix4() }, uReflectionStrength: strength,
  } } } } as unknown as TerrainRig;
  const reflections = new RiverReflections(map, terrain);
  const camera = new THREE.OrthographicCamera(-6, 6, 6, -6, .1, 100);
  camera.position.set(3, 9, 9); camera.lookAt(3, 0, 3); camera.updateMatrixWorld();
  const makeBank = () => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 2, 1), new THREE.MeshBasicMaterial());
    const root = new THREE.Group().add(mesh);
    root.position.set(3, 1, 3); root.updateMatrix(); root.matrixAutoUpdate = false;
    return { root, state: FogState.VISIBLE, tileIndex: 3 * width + 3, parts: [{ mesh, lit: mesh.material }] } as FogSubject;
  };
  const bank = makeBank(), actor = makeBank();
  new THREE.Group().add(actor.root);
  const capture = (time: number) => {
    draws.length = 0; reflections.render(renderer, camera, time); return draws.length;
  };
  try {
    reflections.track(bank);
    expect(capture(0)).toBe(1);
    expect(capture(1)).toBe(0);
    expect(strength.value).toBe(1);
    reflections.track(actor);
    expect(capture(2)).toBe(1);
    expect(capture(3)).toBe(1);
    actor.root.visible = false;
    expect(capture(4)).toBe(1);
    expect(capture(5)).toBe(0);
    pixels.fill(0); fogTexture.needsUpdate = true;
    expect(capture(5.01)).toBe(0);
    expect(strength.value).toBe(0);
    pixels.fill(255); fogTexture.needsUpdate = true;
    expect(capture(6)).toBe(1);
    reflections.setCaptureConfig(0);
    expect(capture(7)).toBe(0);
    expect(strength.value).toBe(0);
    reflections.setCaptureConfig(.25);
    expect(capture(8)).toBe(1);
  } finally { reflections.dispose(); }
});

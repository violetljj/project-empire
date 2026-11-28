import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { LinkedProgramWarmup } from '../src/render/linked-program-warmup.js';
import { PostFx } from '../src/render/post-fx.js';
import type { FogSubject } from '../src/render/scenery-fog.js';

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
  const renderer = {
    autoClear: true, autoClearColor: true, autoClearDepth: true, autoClearStencil: true,
    shadowMap: { enabled: false, needsUpdate: false }, capabilities: { maxTextureSize: 4096 },
    extensions: { has: () => true }, getContext: () => ({ getInternalformatParameter: () => [2] }),
    getPixelRatio: () => 1, setPixelRatio: () => {}, getSize: (v: THREE.Vector2) => v.set(800, 600),
    getRenderTarget: () => target, setRenderTarget: (next: THREE.WebGLRenderTarget | null) => { target = next; },
    getActiveCubeFace: () => 0, getActiveMipmapLevel: () => 0,
    getClearColor: () => new THREE.Color(), getClearAlpha: () => 1, setClearColor: () => {},
    clear: () => { clears.push(target?.texture.name ?? 'screen'); },
    render: (object: THREE.Object3D, camera: THREE.Camera) => {
      draws.push(target?.texture.name ?? 'screen');
      if (!(object instanceof THREE.Scene)) return;
      object.traverseVisible(node => {
        if (node instanceof THREE.Mesh) node.onBeforeRender(renderer, object, camera, node.geometry, node.material, null);
      });
    },
  } as unknown as THREE.WebGLRenderer;
  return { renderer, draws, clears };
}

it('renders the five bloom mips without clearing overwrite targets, and skips bloom when disabled or empty', () => {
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
    expect(bloom()).toEqual(['bright', 'v0', 'h1', 'v1', 'h2', 'v2', 'h3', 'v3', 'h4', 'v4', 'h0']);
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

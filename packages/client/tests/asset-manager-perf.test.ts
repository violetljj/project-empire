import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { FogState, type ArchStyleId, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { AssetManager } from '../src/assets/asset-manager.js';
import { EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function texture(red: number) {
  return new THREE.DataTexture(new Uint8Array([red, 100, 120, 255]), 1, 1);
}

function model(id: string, material: THREE.Material | THREE.Material[], archStyle: ArchStyleId = 'generic', scale = 1) {
  const scene = new THREE.Group();
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(2, 4, 6), material);
  mesh.position.set(3, 4, -2);
  scene.add(mesh);
  const entry = { id, url: '/' + id + '.glb', logicalKey: id, archStyle, category: 'building_standard',
    footprintTiles: [2, 2], scale };
  return { scene, mesh, entry, embedded: new Map<THREE.Texture, Uint8Array>() };
}

async function load(...models: ReturnType<typeof model>[]) {
  const manifest = { formatVersion: 1, generatedAt: 'test', models: models.map(m => m.entry) };
  vi.stubGlobal('fetch', async () => Response.json(manifest));
  vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockImplementation(async url => {
    const { scene, embedded } = models.find(m => m.entry.url === url)!;
    const gltf = await new GLTFLoader().parseAsync(JSON.stringify({ asset: { version: '2.0' }, scenes: [{}] }), '');
    if (embedded.size) {
      const images = [...embedded.keys()];
      gltf.parser.json.images = images.map((_, bufferView) => ({ bufferView }));
      gltf.parser.json.textures = images.map((_, source) => ({ extensions: { EXT_texture_webp: { source } } }));
      images.forEach((image, textures) => gltf.parser.associations.set(image, { textures }));
      vi.spyOn(gltf.parser, 'getDependency').mockImplementation(async (type, index) => {
        expect(type).toBe('bufferView');
        return embedded.get(images[index]!)!.buffer;
      });
    }
    return { ...gltf, scene, scenes: [scene] };
  });
  const assets = new AssetManager();
  await assets.init({ preload: 'manifest-only' });
  await assets.ensureArchStylesLoaded([]);
  return assets;
}

it('shares identical PBR images across GLBs and releases the replaced ORM texture once across three slots', async () => {
  const first = texture(47), second = texture(47);
  const retained = vi.spyOn(first, 'dispose'), replaced = vi.spyOn(second, 'dispose');
  const ormMaterial = (orm: THREE.Texture) => new THREE.MeshStandardMaterial({
    roughnessMap: orm, metalnessMap: orm, aoMap: orm,
  });
  const original = ormMaterial(first), late = ormMaterial(second);
  const assets = await load(model('granary', original), model('tower', late, 'east_asia'));
  await assets.ensureArchStylesLoaded(['east_asia']);
  expect([original.aoMap, late.roughnessMap, late.metalnessMap, late.aoMap].every(t => t === first)).toBe(true);
  expect(replaced).toHaveBeenCalledTimes(1);
  expect(retained).not.toHaveBeenCalled();
});

it('preserves different pixels, colour spaces, sampler settings and UV transforms', async () => {
  const textures = [texture(0), texture(1), texture(0), texture(0), texture(0), texture(0)];
  textures[2]!.colorSpace = THREE.SRGBColorSpace;
  textures[3]!.wrapS = THREE.RepeatWrapping;
  textures[4]!.repeat.set(3, 1);
  textures[5]!.channel = 1;
  const materials = textures.map(map => new THREE.MeshStandardMaterial({ map }));
  await load(model('textures', materials));
  expect(new Set(materials.map(m => m.map)).size).toBe(textures.length);
});

it('keeps a fine detail which is invisible in the 32-pixel thumbnail of an embedded bitmap', async () => {
  class Bitmap { readonly width = 1024; readonly height = 1024; }
  const sample = { data: new Uint8ClampedArray(32 * 32 * 4) };
  const context = { drawImage: vi.fn(), getImageData: () => sample };
  const createCanvas = vi.fn();
  vi.stubGlobal('ImageBitmap', Bitmap);
  vi.stubGlobal('OffscreenCanvas', class {
    constructor(w: number, h: number) { createCanvas(w, h); }
    getContext() { return context; }
  });
  const images = Array.from({ length: 3 }, () => {
    const t = new THREE.Texture();
    t.image = new Bitmap();
    return t;
  });
  const mats = images.map(map => new THREE.MeshStandardMaterial({ map }));
  const fixture = model('embedded', mats);
  images.forEach((t, index) => fixture.embedded.set(t, new Uint8Array([1, index === 2 ? 9 : 0])));
  await load(fixture);
  expect(createCanvas.mock.calls).toEqual([[32, 32]]);
  expect(context.drawImage).toHaveBeenCalled();
  expect(mats[1]!.map).toBe(mats[0]!.map);
  expect(mats[2]!.map).not.toBe(mats[0]!.map);
});

it('precomputes model-space bounds and hands each scaled spawn an independent Box3', async () => {
  const asset = model('monastery', new THREE.MeshStandardMaterial(), 'generic', 2);
  const assets = await load(asset);
  const bounds = asset.scene.userData.cachedBounds;
  expect(bounds).toBeInstanceOf(THREE.Box3);
  expect(bounds.min.toArray()).toEqual([2, 2, -5]);
  expect(bounds.max.toArray()).toEqual([4, 6, 1]);
  expect(asset.mesh.geometry.boundingBox).toBeInstanceOf(THREE.Box3);
  expect(asset.mesh.geometry.boundingSphere).toBeInstanceOf(THREE.Sphere);
  const boxScan = vi.spyOn(asset.mesh.geometry, 'computeBoundingBox');
  const sphereScan = vi.spyOn(asset.mesh.geometry, 'computeBoundingSphere');
  const entity: EntityRenderState = {
    id: 1, defId: 'monastery', archStyle: 'generic', age: 'dark', ownerId: 0, kind: 'building',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 50, maxHp: 50, action: 'idle',
  };
  const spawn = assets.createEntityVisual(entity, 0).group;
  const prop = assets.createPropVisual('monastery')!;
  for (const clone of [spawn, prop]) {
    expect(clone.userData.cachedBounds).toBeInstanceOf(THREE.Box3);
    expect(clone.userData.cachedBounds.min.toArray()).toEqual([4, 4, -10]);
    expect(clone.userData.cachedBounds.max.toArray()).toEqual([8, 12, 2]);
  }
  spawn.rotation.y = Math.PI / 2; // Per-instance gate yaw is set after AssetManager returns.
  const rotated = new THREE.Box3().setFromObject(spawn);
  expect(spawn.userData.cachedBounds.min.distanceTo(rotated.min)).toBeLessThan(1e-9);
  expect(spawn.userData.cachedBounds.max.distanceTo(rotated.max)).toBeLessThan(1e-9);
  spawn.userData.cachedBounds.makeEmpty();
  expect(prop.userData.cachedBounds.isEmpty()).toBe(false);
  expect(bounds.isEmpty()).toBe(false);
  expect(boxScan).not.toHaveBeenCalled();
  expect(sphereScan).not.toHaveBeenCalled();
});

it('warms a bounded batch per call, accepts late assets and uploads again for a fresh renderer', async () => {
  const initial = Array.from({ length: 6 }, (_, i) => texture(i + 1));
  const late = texture(17);
  const assets = await load(model('first', initial.map(map => new THREE.MeshStandardMaterial({ map }))),
    model('later', new THREE.MeshStandardMaterial({ normalMap: late, map: texture(1) }), 'east_asia'));
  const upload = vi.fn<(t: THREE.Texture) => void>();
  const renderer = { initTexture: upload } as unknown as THREE.WebGLRenderer;
  expect(assets.warmupTextures(renderer, 4)).toBe(false);
  expect(upload).toHaveBeenCalledTimes(4);
  expect(assets.warmupTextures(renderer, 4)).toBe(true);
  expect(assets.warmupTextures(renderer, 4)).toBe(true);
  expect(upload).toHaveBeenCalledTimes(6);
  expect(new Set(upload.mock.calls.flat())).toEqual(new Set(initial));
  await assets.ensureArchStylesLoaded(['east_asia']);
  expect(assets.warmupTextures(renderer, 4)).toBe(true);
  expect(upload).toHaveBeenCalledTimes(7);
  expect(upload).toHaveBeenLastCalledWith(late);

  // The session releases WebGL handles while AssetManager keeps the CPU prototypes for the next match.
  for (const t of [...initial, late]) t.dispose();
  const nextUpload = vi.fn<(t: THREE.Texture) => void>();
  const nextRenderer = { initTexture: nextUpload } as unknown as THREE.WebGLRenderer;
  const session: AssetManager = Object.create(assets);
  const tracked = new Set<THREE.Texture>();
  session.getTexture = key => {
    const t = assets.getTexture(key);
    if (t) tracked.add(t);
    return t;
  };
  expect(session.warmupTextures(nextRenderer, 4)).toBe(false);
  expect(session.warmupTextures(nextRenderer, 4)).toBe(true);
  expect(tracked.size).toBe(7); // Even never-spawned, prewarmed textures participate in session teardown.
  expect(nextUpload).toHaveBeenCalledTimes(7);
  expect(new Set(nextUpload.mock.calls.flat())).toEqual(new Set([...initial, late]));

  // A new match that no longer includes the eastern style keeps its texture CPU-side.
  await assets.ensureArchStylesLoaded([]);
  const smallMatch = vi.fn<(t: THREE.Texture) => void>();
  expect(assets.warmupTextures({ initTexture: smallMatch } as unknown as THREE.WebGLRenderer, 6)).toBe(true);
  expect(new Set(smallMatch.mock.calls.flat())).toEqual(new Set(initial));
});

it('reduces pose frequency with projected size while keeping prominent actors at full rate', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  const camera = new THREE.OrthographicCamera();
  const strides = [16.5, 36, 56].map(height => {
    camera.top = height / 2;
    camera.bottom = -height / 2;
    camera.updateProjectionMatrix();
    budget.update(camera, 0);
    return budget.poseStride(.4, 1);
  });
  expect(strides).toEqual([1, 2, 3]);
  expect(budget.poseStride(4, 8)).toBe(1);
});

it('keeps offscreen shadow casters drawable and freezes their pose, evolution and surface updates', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  budget.update(new THREE.OrthographicCamera(-1, 1, 1, -1, .1, 20), 0);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const root = new EntityGroup();
  root.position.set(2, 0, -5);
  const motion = { animated: true, frame: vi.fn(), hidePose: vi.fn() };
  const evolution = { frame: vi.fn() }, surface = { frame: vi.fn() };
  const node = {
    root, targetPos: root.position, motion, evolution, surface, entity: { id: 1, kind: 'unit' },
    modelHeight: 1, cullRadius: .25, inView: true, fog: { state: FogState.VISIBLE },
  } as unknown as EntityVisualNode;
  frame.begin(1, 1, .016, .016, true);
  frame.update(node);
  expect(root.visible).toBe(true);
  expect(node.inView).toBe(false);
  expect(motion.hidePose).toHaveBeenCalledOnce();
  for (const effect of [motion, evolution, surface]) expect(effect.frame).not.toHaveBeenCalled();
  root.position.x = 0;
  frame.begin(1, 2, .016, .016, true);
  frame.update(node);
  expect(node.inView).toBe(true);
  for (const effect of [motion, evolution, surface]) expect(effect.frame).toHaveBeenCalledOnce();
});

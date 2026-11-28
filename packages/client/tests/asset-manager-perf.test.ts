import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { FogState, type AgeId, type ArchStyleId, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { AssetManager } from '../src/assets/asset-manager.js';
import { TextureDedup } from '../src/assets/texture-dedup.js';
import { EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import { withShadowProxies } from '../src/render/shadow-proxy.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function texture(red: number) {
  return new THREE.DataTexture(new Uint8Array([red, 100, 120, 255]), 1, 1);
}

function model(id: string, material: THREE.Material | THREE.Material[], archStyle: ArchStyleId = 'generic',
               scale = 1, logicalKey = id, age?: AgeId) {
  const scene = new THREE.Group();
  scene.name = id;
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(2, 4, 6), material);
  mesh.position.set(3, 4, -2);
  scene.add(mesh);
  const entry = { id, url: '/' + id + '.glb', logicalKey, age, archStyle, category: 'building_standard',
    footprintTiles: [2, 2], scale };
  return { scene, mesh, entry, embedded: new Map<THREE.Texture, Uint8Array>() };
}

function building(defId: string, age: AgeId): EntityRenderState {
  return { id: 1, defId, archStyle: 'generic', age, ownerId: 0, kind: 'building',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 50, maxHp: 50, action: 'idle' };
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

it('decodes matching embedded images once across GLBs and keeps Three sampler and colour variants independent', async () => {
  const dedup = new TextureDedup();
  class Bitmap { readonly width = 1024; readonly height = 1024; }
  const decode = vi.fn(async () => new Bitmap());
  const readPixels = vi.fn();
  vi.stubGlobal('createImageBitmap', decode);
  vi.stubGlobal('ImageBitmap', Bitmap);
  vi.stubGlobal('OffscreenCanvas', class { getContext() { readPixels(); } });
  vi.stubGlobal('self', globalThis);
  async function parse(lastByte = 1, mimeType = 'image/webp', extras = {}) {
    const gltf = await new GLTFLoader().register(parser => dedup.shareEmbeddedImages(parser))
      .parseAsync(JSON.stringify({ asset: { version: '2.0' }, scenes: [{}] }), '');
    gltf.parser.json.images = [{ mimeType, bufferView: 0, extras }];
    const buffer = Uint8Array.of(255, lastByte).buffer;
    vi.spyOn(gltf.parser, 'getDependency').mockResolvedValue(buffer);
    return gltf;
  }
  const [a, b, detail, mime] = await Promise.all([parse(1, 'image/webp', { id: 'a' }), parse(),
    parse(2), parse(1, 'image/png')]);
  const images = [a, b, detail, mime];
  const [first, second, differentPixels, differentMime] = await Promise.all(images.map(
    ({ parser }) => parser.loadImageSource(0, parser.textureLoader)));
  expect(decode).toHaveBeenCalledTimes(3);
  expect(first!.source).toBe(second!.source);
  expect(first!.source).not.toBe(differentPixels!.source);
  expect(first!.source).not.toBe(differentMime!.source);
  expect(first!.userData.id).toBe('a');
  expect(second!.userData.id).toBeUndefined();
  second!.colorSpace = THREE.SRGBColorSpace;
  second!.wrapS = THREE.RepeatWrapping;
  expect(first!.colorSpace).toBe(THREE.NoColorSpace);
  expect(first!.wrapS).toBe(THREE.ClampToEdgeWrapping);
  for (const [gltf, image] of [[a, first!], [b, second!]] as const) {
    const material = new THREE.MeshStandardMaterial({ map: image });
    gltf.scene.add(new THREE.Mesh(new THREE.BoxGeometry(), material));
    await dedup.prepare(gltf);
    expect(material.map).toBe(image);
  }
  expect(readPixels).not.toHaveBeenCalled();
  vi.stubGlobal('crypto', undefined);
  const fallback = await parse();
  const separate = await fallback.parser.loadImageSource(0, fallback.parser.textureLoader);
  expect(separate.source).not.toBe(first!.source);
  expect(decode).toHaveBeenCalledTimes(4);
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
  const entity = building('monastery', 'dark');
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

it('uploads at most one texture within an idle deadline and tracks late assets and new sessions', async () => {
  vi.spyOn(performance, 'now').mockReturnValue(20);
  const initial = Array.from({ length: 6 }, (_, i) => texture(i + 1));
  const late = texture(17);
  const assets = await load(model('first', initial.map(map => new THREE.MeshStandardMaterial({ map }))),
    model('later', new THREE.MeshStandardMaterial({ normalMap: late, map: texture(1) }), 'east_asia'));
  const upload = vi.fn<(t: THREE.Texture) => void>();
  const renderer = { initTexture: upload } as unknown as THREE.WebGLRenderer;
  expect(assets.warmupTextures(renderer, 4, 19)).toBe(false);
  expect(upload).not.toHaveBeenCalled();
  for (let frame = 1; frame <= initial.length; frame++) {
    assets.warmupTextures(renderer, 4);
    expect(upload).toHaveBeenCalledTimes(frame);
  }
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
  for (let frame = 1; frame <= 7; frame++) {
    session.warmupTextures(nextRenderer, 4);
    expect(nextUpload).toHaveBeenCalledTimes(frame);
  }
  expect(session.warmupTextures(nextRenderer, 4)).toBe(true);
  expect(tracked.size).toBe(7); // Even never-spawned, prewarmed textures participate in session teardown.
  expect(nextUpload).toHaveBeenCalledTimes(7);
  expect(new Set(nextUpload.mock.calls.flat())).toEqual(new Set([...initial, late]));

  // A new match that no longer includes the eastern style keeps its texture CPU-side.
  await assets.ensureArchStylesLoaded([]);
  const smallMatch = vi.fn<(t: THREE.Texture) => void>();
  const smallRenderer = { initTexture: smallMatch } as unknown as THREE.WebGLRenderer;
  for (let frame = 0; frame < initial.length; frame++) assets.warmupTextures(smallRenderer, 6);
  expect(assets.warmupTextures(smallRenderer, 6)).toBe(true);
  expect(new Set(smallMatch.mock.calls.flat())).toEqual(new Set(initial));
});

it('prioritizes visible textures while skipping large uninterruptible uploads and already resident textures', async () => {
  const atlas = new THREE.DataTexture(new Uint8Array(1024 * 1024 * 4), 1024, 1024);
  const small = texture(3), near = texture(4), resident = texture(5);
  const assets = await load(
    model('warehouse', new THREE.MeshStandardMaterial({ map: atlas, normalMap: small })),
    model('gatehouse', new THREE.MeshStandardMaterial({ map: resident, normalMap: near })),
  );
  assets.prioritizeModelTextures(assets.createEntityVisual(building('gatehouse', 'dark'), 0).group);
  vi.spyOn(performance, 'now').mockReturnValue(20);
  const initTexture = vi.fn();
  const properties = new Map([[resident, { __version: resident.version }]]);
  const renderer = { initTexture, properties } as unknown as THREE.WebGLRenderer;
  for (let frame = 0; frame < 3; frame++) assets.warmupTextures(renderer, 1);
  expect(initTexture.mock.calls.flat()).toEqual([near, small]);
});

it('blocks only on opening ages, coalesces an on-demand upgrade and identifies the fallback to replace', async () => {
  const hall = (age: AgeId) => model('hall_' + age, new THREE.MeshStandardMaterial(), 'generic', 1, 'hall', age);
  const assets = await load(hall('dark'), hall('feudal'), hall('castle'), hall('imperial'));
  const loader = vi.mocked(GLTFLoader.prototype.loadAsync);
  const urls = () => loader.mock.calls.map(call => call[0]);
  expect(urls().sort()).toEqual(['/hall_dark.glb', '/hall_feudal.glb']);
  const entity = building('hall', 'castle');
  const revision = assets.modelRevision;
  const first = assets.createEntityVisual(entity, 0).group;
  expect(['hall_dark', 'hall_feudal']).toContain(first.name);
  expect(assets.isStreamReplacementReady(first)).toBe(false);
  assets.createEntityVisual(entity, 0);
  await vi.waitFor(() => expect(assets.isStreamReplacementReady(first)).toBe(true));
  expect(assets.modelRevision).toBeGreaterThan(revision);
  const upgraded = assets.createEntityVisual(entity, 0).group;
  expect(upgraded.name).toBe('hall_castle');
  expect(assets.isStreamReplacementReady(upgraded)).toBe(false);
  expect(urls().filter(url => url === '/hall_castle.glb')).toHaveLength(1);
  expect(urls()).not.toContain('/hall_imperial.glb');
  await assets.preloadAll();
  expect(assets.createEntityVisual(building('hall', 'imperial'), 0).group.name).toBe('hall_imperial');
});

it('opens a late-age scenario with its visible authored lineup while leaving unseen models unloaded', async () => {
  const hall = (age: AgeId) => model('hall_' + age, new THREE.MeshStandardMaterial(), 'generic', 1, 'hall', age);
  const assets = await load(hall('dark'), hall('castle'), hall('imperial'));
  const visible = { ...building('hall', 'castle'), x: 0, y: 0 };
  const hidden = { ...building('hall', 'imperial'), x: 1000, y: 0 };
  await assets.ensureArchStylesLoaded([], false, undefined, true, { entities: [visible, hidden], mapWidth: 2,
    fogGrid: Uint8Array.of(FogState.VISIBLE, FogState.UNEXPLORED) });
  expect(assets.createEntityVisual(visible, 0).group.name).toBe('hall_castle');
  expect(vi.mocked(GLTFLoader.prototype.loadAsync).mock.calls.map(call => call[0])).toEqual(['/hall_dark.glb', '/hall_castle.glb']);
});

it('loads newly visible late models ahead of offscreen demand and cancels queued priorities on exit', async () => {
  const ids = ['tower', 'castle', 'mill', 'university', 'market'];
  const assets = await load(...ids.map(id => model(id, new THREE.MeshStandardMaterial(), 'generic', 1, id, 'imperial')));
  const loader = vi.mocked(GLTFLoader.prototype.loadAsync);
  const read = loader.getMockImplementation()!;
  const gates = new Map<string, () => void>();
  loader.mockImplementation(async (url, progress) => {
    await new Promise<void>(resolve => gates.set(url, resolve));
    return read(url, progress);
  });
  const groups = ids.map(id => {
    const group = new THREE.Group();
    assets.requestEntityModel(building(id, 'imperial'), group);
    return group;
  });
  expect([...gates.keys()]).toEqual(['/tower.glb', '/castle.glb']);
  for (const index of [0, 3, 3, 4]) assets.prioritizeModelTextures(groups[index]!);
  gates.get('/tower.glb')!();
  await vi.waitFor(() => expect([...gates.keys()]).toEqual(['/tower.glb', '/castle.glb', '/university.glb']));
  assets.cancelPendingModels();
  gates.get('/castle.glb')!();
  gates.get('/university.glb')!();
  await vi.waitFor(() => expect(assets.isStreamReplacementReady(groups[3]!)).toBe(true));
  expect(loader.mock.calls.map(call => call[0])).toEqual(['/tower.glb', '/castle.glb', '/university.glb']);
});

it('retains the playable opening-age model if the requested imperial model fails to load', async () => {
  const assets = await load(
    model('hall_dark', new THREE.MeshStandardMaterial(), 'generic', 1, 'hall', 'dark'),
    model('hall_imperial', new THREE.MeshStandardMaterial(), 'generic', 1, 'hall', 'imperial'),
  );
  const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
  vi.mocked(GLTFLoader.prototype.loadAsync).mockRejectedValueOnce(new Error('broken model'));
  const entity = building('hall', 'imperial');
  const fallback = assets.createEntityVisual(entity, 0).group;
  await vi.waitFor(() => expect(warn).toHaveBeenCalled());
  expect(fallback.name).toBe('hall_dark');
  expect(assets.isStreamReplacementReady(fallback)).toBe(false);
  expect(assets.createEntityVisual(entity, 0).group.name).toBe('hall_dark');
  expect(vi.mocked(GLTFLoader.prototype.loadAsync).mock.calls.filter(call => call[0] === '/hall_imperial.glb')).toHaveLength(1);
});

it('clones a shared 12–60 triangle building caster, leaves the beauty mesh intact and respects gate/farm articulation', async () => {
  const material = new THREE.MeshStandardMaterial();
  const fixtures = ['town_center', 'stone_gate', 'farm', 'house'].map(key => model(key, material));
  for (const f of fixtures.slice(0, 3)) f.mesh.geometry = new THREE.BoxGeometry(3, 2, 3, 28, 28, 28);
  const assets = await load(...fixtures);
  const prototypes = fixtures.map(f => f.scene.getObjectByName('BuildingShadowProxy'));
  expect(prototypes[0]).toBeInstanceOf(THREE.Mesh);
  expect(prototypes.slice(1)).toEqual([undefined, undefined, undefined]);
  expect(fixtures[0]!.mesh.castShadow).toBe(false);
  expect(fixtures[0]!.mesh.receiveShadow).toBe(true);
  const spawned = assets.createEntityVisual(building('town_center', 'dark'), 0).group;
  const proxy = spawned.getObjectByName('BuildingShadowProxy') as THREE.Mesh;
  expect(proxy.geometry).toBe((prototypes[0] as THREE.Mesh).geometry);
  const tris = (proxy.geometry.index?.count ?? proxy.geometry.getAttribute('position').count) / 3;
  expect(tris).toBeGreaterThanOrEqual(12);
  expect(tris).toBeLessThanOrEqual(60);
  expect(proxy.castShadow).toBe(true);
  expect(proxy.receiveShadow).toBe(false);
  const scene = new THREE.Scene();
  scene.add(spawned);
  const camera = new THREE.Camera();
  const shadowMap = { render: vi.fn((_lights: THREE.Light[], _scene: THREE.Scene, _camera: THREE.Camera) => {
    expect(proxy.visible).toBe(true);
  }) };
  withShadowProxies(shadowMap);
  expect(proxy.visible).toBe(false);
  shadowMap.render([new THREE.DirectionalLight()], scene, camera);
  expect(proxy.visible).toBe(false);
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

it('updates the nearest 24 animated units every frame, the next 46 every other frame, then every third frame', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  budget.update(new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 20), 0);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const all = new Map<number, EntityVisualNode>(), poses = new Uint8Array(81);
  for (let id = 80; id > 0; id--) {
    const root = new EntityGroup();
    root.position.set(id / 10, 0, -5);
    const motion = { animated: true, frame(...args: Parameters<EntityVisualNode['motion']['frame']>) {
      if (args[5]) poses[id]++;
    } };
    all.set(id, { root, targetPos: root.position, motion, surface: { frame() {} }, modelHeight: 1, cullRadius: .25,
      entity: { id, kind: 'unit' }, fog: { state: FogState.VISIBLE, parts: [] } } as unknown as EntityVisualNode);
  }
  for (let n = 0; n < 6; n++) {
    frame.begin(1, n / 60, 1 / 60, 1 / 60, n === 0);
    for (const node of frame.nodes(all)) frame.update(node);
  }
  expect(Array.from(poses.slice(1, 25))).toEqual(Array(24).fill(6));
  expect(Array.from(poses.slice(25, 71))).toEqual(Array(46).fill(3));
  expect(Array.from(poses.slice(71))).toEqual(Array(10).fill(2));
});

it('uses the contact shadow for small distant units and restores only previously casting parts up close', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget(), camera = new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 20);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const root = new EntityGroup(), body = new THREE.Mesh(), decoration = new THREE.Mesh(), contact = new THREE.Mesh();
  body.castShadow = true;
  root.position.z = -4;
  const node = { root, targetPos: root.position, modelHeight: 1, cullRadius: .3, contactShadow: contact,
    motion: { animated: false }, entity: { id: 1, kind: 'unit' }, surface: { frame() {} },
    fog: { state: FogState.VISIBLE, parts: [{ mesh: body, castsShadow: true }, { mesh: decoration, castsShadow: false }] },
  } as unknown as EntityVisualNode;
  for (const [height, relief, casts] of [[31, false, false], [19, false, true], [19, true, false], [19, false, true]] as const) {
    camera.top = height / 2;
    camera.bottom = -height / 2;
    camera.updateProjectionMatrix();
    budget.update(camera, 0, relief);
    frame.begin(1, 1, .016, .016, true);
    frame.update(node);
    expect(body.castShadow).toBe(casts);
    expect(decoration.castShadow).toBe(false);
    expect(contact.visible).toBe(true);
  }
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

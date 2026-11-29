import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument, type ModelAssetEntry } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';
import type { OpeningSnapshot } from '../src/assets/opening-lineup.js';
import { warmGatherPrograms } from '../src/render/gather-program-warmup.js';
import { LinkedProgramWarmup } from '../src/render/linked-program-warmup.js';
import { OpeningCombatPrograms } from '../src/render/opening-combat-programs.js';
import { PostFx } from '../src/render/post-fx.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { VfxSystem } from '../src/render/vfx-system.js';

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

function idleFrames() {
  let callback: FrameRequestCallback | undefined;
  vi.stubGlobal('requestAnimationFrame', (next: FrameRequestCallback) => { callback = next; return 1; });
  vi.stubGlobal('cancelAnimationFrame', () => { callback = undefined; });
  vi.stubGlobal('requestIdleCallback', undefined);
  return () => { const frame = callback!; callback = undefined; frame(0); };
}

function fakeProgram() {
  return { program: {}, getUniforms: vi.fn() };
}

it('keeps both transparent sides gated until KHR completion and uniform reflection', () => {
  const frame = idleFrames();
  const front = fakeProgram(), back = fakeProgram();
  const complete = new Set([front.program]);
  const gl = { getExtension: () => ({ COMPLETION_STATUS_KHR: 91 }), isContextLost: () => false,
    getProgramParameter: (handle: object, flag: number) => flag === 91 && complete.has(handle) };
  const warmup = new LinkedProgramWarmup(gl as unknown as WebGL2RenderingContext);
  const programs = new Set([back, front]) as unknown as Set<THREE.WebGLProgram>;
  warmup.enqueue(programs);
  try {
    expect(warmup.ready(programs)).toBe(false);
    frame();
    expect(front.getUniforms).toHaveBeenCalledOnce();
    expect(back.getUniforms).not.toHaveBeenCalled();
    complete.add(back.program);
    expect(warmup.ready(programs)).toBe(false);
    frame();
    expect(warmup.ready(programs)).toBe(true);
    expect(back.getUniforms).toHaveBeenCalledOnce();
    expect(front.getUniforms).toHaveBeenCalledOnce();
  } finally { warmup.dispose(); }
});

it('links the clipped beauty and colored depth layouts of a streamed model before replacing it', () => {
  const frame = idleFrames();
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera();
  const fog = new THREE.DataTexture(), geometry = new THREE.BoxGeometry();
  const ink = new THREE.MeshStandardMaterial({ clippingPlanes: [new THREE.Plane()], clipShadows: true });
  const model = new THREE.InstancedMesh(geometry, ink, 1);
  model.castShadow = true;
  model.setColorAt(0, new THREE.Color(0xffcc88));
  let target: THREE.WebGLRenderTarget | null = null;
  let planes = 0;
  const programs: ReturnType<typeof fakeProgram>[] = [];
  const props = new Map<THREE.Material, { programs: Map<string, ReturnType<typeof fakeProgram>> }>();
  const passes: string[] = [];
  const renderer = {
    extensions: { has: () => false }, shadowMap: { enabled: true }, clippingPlanes: [], autoClear: true,
    info: { programs, autoReset: true },
    getContext: () => ({ getExtension: () => ({ COMPLETION_STATUS_KHR: 91 }), isContextLost: () => false,
      getProgramParameter: () => true }),
    properties: { get: (material: THREE.Material) => props.get(material) },
    getRenderTarget: () => target, getActiveCubeFace: () => 0, getActiveMipmapLevel: () => 0,
    setRenderTarget: (value: THREE.WebGLRenderTarget | null) => { target = value; },
    render(stage: THREE.Scene) {
      expect(stage.children).toHaveLength(0);
      expect(this.autoClear).toBe(false);
      planes = this.clippingPlanes.length;
    },
    compile(stage: THREE.Object3D, _camera: THREE.Camera, lights: THREE.Scene) {
      expect(lights).toBe(scene);
      const materials = new Set<THREE.Material>();
      stage.traverse(object => {
        if (!(object instanceof THREE.InstancedMesh) || Array.isArray(object.material)) return;
        const material = object.material;
        const pass = [target ? 'depth' : 'beauty', planes, !!object.instanceColor].join('/');
        if (target) {
          expect(material).toBeInstanceOf(THREE.MeshDepthMaterial);
          expect(material.side).toBe(THREE.BackSide);
        }
        passes.push(pass);
        if (!props.has(material)) props.set(material, { programs: new Map() });
        const variants = props.get(material)!.programs;
        if (!variants.has(pass)) {
          const program = fakeProgram();
          variants.set(pass, program);
          programs.push(program);
        }
        materials.add(material);
      });
      return materials;
    },
  };
  const post = new PostFx(renderer as unknown as THREE.WebGLRenderer, scene, camera, new THREE.Vector3(), fog, { value: false });
  try {
    const ready = post.prepareStream(model);
    expect(passes).toEqual(['beauty/1/true', 'depth/1/true']);
    expect(renderer.clippingPlanes).toEqual([]);
    expect(target).toBeNull();
    expect(renderer.autoClear).toBe(true);
    expect(ready()).toBe(false);
    frame();
    expect(ready()).toBe(false);
    frame();
    expect(ready()).toBe(true);
    expect(programs.every(program => program.getUniforms.mock.calls.length === 1)).toBe(true);
    expect(model.parent).toBeNull();
    expect(model.material).toBe(ink);
  } finally { post.dispose(); model.dispose(); geometry.dispose(); ink.dispose(); fog.dispose(); }
});

it('warms projectiles, Greek fire, colored hit particles and building lifecycle programs off-scene', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), fx = new VfxSystem(scene, fog);
  const combat = new OpeningCombatPrograms();
  const original = [...scene.children];
  try {
    fx.prepareBattlePrograms(templates => combat.compile(templates, stage => {
      expect(stage.parent).toBeNull();
      const inks: THREE.Material[] = [];
      let coloredOrder = false, lock = false, yard = false, motes = false;
      stage.traverse(object => {
        if (object instanceof THREE.Points) motes = true;
        if (!(object instanceof THREE.Mesh) || Array.isArray(object.material)) return;
        inks.push(object.material);
        if (object instanceof THREE.InstancedMesh && object.instanceColor && object.material instanceof THREE.MeshBasicMaterial &&
            object.material.side === THREE.DoubleSide && object.material.customProgramCacheKey() === 'vfx-alpha-' + THREE.Material.prototype.onBeforeCompile.toString()) {
          coloredOrder = true;
        }
        if (object.geometry instanceof THREE.ExtrudeGeometry) lock = true;
        if (object.geometry instanceof THREE.PlaneGeometry && object.castShadow && object.geometry.hasAttribute('color')) yard = true;
      });
      expect(inks).toContain(fx.naval.stream.material);
      expect([coloredOrder, lock, yard, motes]).toEqual([true, true, true, true]);
    }));
    expect(scene.children).toEqual(original);
  } finally { combat.dispose(); fx.dispose(); fog.dispose(); }
});

it('streams one late roster reserve at a time and leaves a slot for actual field demand', async () => {
  const content = new ContentRegistry([BASE_CONTENT_PACK]);
  const ids = ['heavy_crossbowman', 'organ_gun', 'bombard_cannon'];
  const entities = new Map(ids.map(id => [id, content.entities.get(id)!]));
  const assets = new AssetManager({ entities, civilizations: content.civilizations });
  const models = ids.map(id => ({ id, logicalKey: id, url: `/${id}.glb`, age: entities.get(id)!.age,
    archStyle: 'generic', category: 'infantry', footprintTiles: [1, 1], scale: 1 }));
  vi.stubGlobal('fetch', async () => Response.json({ formatVersion: 1, generatedAt: 'test', models }));
  await assets.init({ preload: 'manifest-only' });
  const release = new Map<string, () => void>();
  const load = vi.spyOn(assets as unknown as { loadModel(entry: ModelAssetEntry, streamed: boolean): Promise<void> }, 'loadModel')
    .mockImplementation(entry => new Promise(resolve => release.set(entry.id, resolve)));
  try {
    const initial = { entities: [], fogGrid: Uint8Array.of(FogState.VISIBLE), mapWidth: 1,
      players: [{ civId: 'ironforge_guild', age: 'dark' }] } as OpeningSnapshot;
    await assets.ensureArchStylesLoaded(['ironforge_guild'], false, undefined, true, initial);
    expect(load.mock.calls.map(([entry, streamed]) => [entry.id, streamed])).toEqual([['organ_gun', true]]);
    expect(assets.requestEntityModel({ id: 1, defId: 'bombard_cannon', archStyle: 'ironforge_guild', age: 'imperial',
      kind: 'unit' } as EntityRenderState)).toBe(true);
    expect(load.mock.calls.map(([entry]) => entry.id)).toEqual(['organ_gun', 'bombard_cannon']);
    release.get('organ_gun')!();
    await Promise.resolve();
    expect(load).toHaveBeenCalledTimes(2);
    release.get('bombard_cannon')!();
    await Promise.resolve();
    expect(load.mock.calls.map(([entry]) => entry.id)).toEqual(['organ_gun', 'bombard_cannon', 'heavy_crossbowman']);
  } finally {
    assets.cancelPendingModels();
    for (const finish of release.values()) finish();
  }
});

it('warms fitted farm and building construction plus fogged fallbacks on the first observer snapshot', () => {
  const assets = new AssetManager(), texture = new THREE.DataTexture();
  const fog = new SceneryFog(texture, 16, 16, { value: false });
  const geometry = new THREE.PlaneGeometry(), ink = new THREE.MeshStandardMaterial({ vertexColors: true });
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(16).fill(1), 4));
  const field = new THREE.Mesh(geometry, ink), chapter = new THREE.Mesh(geometry, ink);
  const staticModels = vi.spyOn(assets, 'createStaticProgramProbes').mockImplementation(keys =>
    keys.has('farm') ? new THREE.Group().add(field) : new THREE.Group());
  vi.spyOn(assets, 'createOpeningProgramProbes').mockReturnValue(new THREE.Group().add(chapter));
  const variants: { name: string; clipped: boolean; morph: boolean; transparent: boolean }[] = [];
  try {
    warmGatherPrograms({ placements: [] } as unknown as MapDocument, { defId: 'villager' } as EntityRenderState,
      new THREE.Group(), assets, fog, stage => {
        stage.traverse(object => {
          if (!(object instanceof THREE.Mesh) || Array.isArray(object.material)) return;
          variants.push({ name: object.material.name, clipped: object.material.customProgramCacheKey().includes('/construction-dust'),
            morph: !!object.geometry.morphAttributes.position?.length, transparent: object.material.transparent });
        });
      });
    expect(staticModels).toHaveBeenCalledWith(new Set(['farm']));
    expect(variants).toEqual(expect.arrayContaining([
      expect.objectContaining({ clipped: true, morph: true }),
      expect.objectContaining({ clipped: true, morph: false }),
      expect.objectContaining({ name: 'Skin', clipped: false, transparent: true }),
    ]));
    expect(chapter.material.clippingPlanes).toBeNull();
  } finally { fog.dispose(); texture.dispose(); ink.dispose(); geometry.dispose(); }
});

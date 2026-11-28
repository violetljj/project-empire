import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { createNavalFallback } from '../render/naval-fallback.js';
import { CulturalFallbacks } from './cultural-fallbacks.js';
import { createVolleyGunFallback } from './volley-gun-fallback.js';
import { createTacticalFallback } from './tactical-fallbacks.js';
import { isModelMesh, isModelSkin } from './model-nodes.js';
import { prepareSkinIndexLayout } from './skin-index-layout.js';
import { TextureDedup } from './texture-dedup.js';
import { getGamePreferences } from '../app/game-preferences.js';
import { installShadowProxy } from '../render/shadow-proxy.js';
import type { ContentRegistry } from '@empire/data';
import {
  AGE_ORDER,
  AssetManifestSchema,
  FogState,
  GAIA_PLAYER_ID,
  MILLI_TILE,
  TEAM_COLORS,
  TEAM_COLOR_MATERIAL_NAME,
  type AgeId,
  type ArchStyleId,
  type AssetManifest,
  type EntityRenderState,
  type RenderSnapshot,
  type ModelAssetEntry,
} from '@empire/contracts';

interface CachedModel {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
  skinned: boolean;
  bounds: THREE.Box3;
  textures: THREE.Texture[];
}

interface ModelFamily {
  archStyle: ArchStyleId;
  age?: AgeId;
  variants: ModelAssetEntry[];
  firstLoaded?: ModelAssetEntry;
}

function familyVariant(family: ModelFamily, seed: number): ModelAssetEntry {
  if (family.variants.length === 1) return family.variants[0]!;
  const hash = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b);
  return family.variants[((hash ^ (hash >>> 16)) >>> 0) % family.variants.length]!;
}

export interface CreatedEntityVisual {
  group: THREE.Group;
  animations: THREE.AnimationClip[];
}

// These nodes are addressed by the gate, harvest and construction systems, even in GLBs without clips.
const articulated = /^(?:SOCKET_|Canopy_|Ore_Tier_|Rock_Tier_|Mineral_Surface_|Berry_Cluster_|gate_leaf|portcullis|Mill_Axle|Canvas_Sails)/i;

// Serialize the two downloads' parser/CPU continuations across painted frames.
let nextStreamSlice = Promise.resolve();
const maxStreamSliceWait = 120;
function yieldStreamSlice(): Promise<void> {
  nextStreamSlice = nextStreamSlice.then(() => new Promise<void>(resume => {
    if (typeof requestAnimationFrame !== 'function' || globalThis.document?.hidden) { setTimeout(resume, 0); return; }
    let frame: number | undefined;
    let idleRequest: number | undefined;
    const finish = () => {
      clearTimeout(timeout);
      if (frame !== undefined) globalThis.cancelAnimationFrame?.(frame);
      if (idleRequest !== undefined) globalThis.cancelIdleCallback?.(idleRequest);
      resume();
    };
    // The timer also covers a tab hidden between enqueueing and the next paint.
    const timeout = setTimeout(finish, maxStreamSliceWait);
    const idle = (deadline: IdleDeadline) => {
      idleRequest = undefined;
      if (deadline.timeRemaining() >= 1.4) finish();
      else idleRequest = requestIdleCallback(idle);
    };
    frame = requestAnimationFrame(() => {
      frame = undefined;
      if (typeof requestIdleCallback === 'function') idleRequest = requestIdleCallback(idle);
      else setTimeout(finish, 0);
    });
  }));
  return nextStreamSlice;
}

class StreamLoader extends GLTFLoader {
  override parse(...args: Parameters<GLTFLoader['parse']>): void {
    void yieldStreamSlice().then(() => super.parse(...args)).catch(args[3]);
  }
}

/** Bake rigid, opaque primitives with the same material into prototype space once, before any clones exist. */
async function batchStaticModel(root: THREE.Group, streamed: boolean): Promise<void> {
  const batches = new Map<string, THREE.Mesh[]>();
  const chunks = new Map<string, { index: number; vertices: number }>();
  root.updateWorldMatrix(true, true);
  const inverse = root.matrixWorld.clone().invert(), relative = new THREE.Matrix4(), identity = new THREE.Matrix4();
  function collect(node: THREE.Object3D): void {
    if (!node.visible || articulated.test(node.name)) return;
    if (isModelMesh(node) && !node.children.length && !('isInstancedMesh' in node) &&
        !Array.isArray(node.material) && !node.material.transparent && !node.morphTargetInfluences?.length &&
        node.matrixWorld.determinant() > 0 && !node.geometry.groups.length &&
        node.geometry.drawRange.start === 0 && node.geometry.drawRange.count === Infinity) {
      const geo: THREE.BufferGeometry = node.geometry;
      const layout = Object.keys(geo.attributes).sort().map(name => {
        const a = geo.getAttribute(name);
        return [name, a.itemSize, a.normalized, a.array.constructor.name].join(':');
      });
      let key = [node.material.uuid, !!geo.index, node.renderOrder, node.layers.mask, ...layout].join('/');
      if (streamed) {
        const count = geo.getAttribute('position').count;
        if (count > 8192) return; // Already one draw. Avoid transforming a whole palace in one CPU slice.
        let chunk = chunks.get(key);
        if (!chunk) chunks.set(key, chunk = { index: 0, vertices: 0 });
        if (chunk.vertices + count > 8192) { chunk.index++; chunk.vertices = 0; }
        chunk.vertices += count;
        key += '/' + chunk.index;
      }
      const list = batches.get(key);
      if (list) list.push(node); else batches.set(key, [node]);
    }
    for (const child of node.children) collect(child);
  }
  collect(root);
  let started = streamed ? performance.now() : 0;
  for (const list of batches.values()) {
    if (list.length < 2) continue;
    const bounds = new THREE.Box3();
    const parts: THREE.BufferGeometry[] = [];
    for (const mesh of list) {
      if (streamed && performance.now() - started >= 1.4) {
        await yieldStreamSlice();
        started = performance.now();
      }
      relative.multiplyMatrices(inverse, mesh.matrixWorld);
      // Authored prototype-space geometry needs no transform before merging.
      const part = relative.equals(identity) ? mesh.geometry : mesh.geometry.clone().applyMatrix4(relative);
      if (!part.boundingBox) part.computeBoundingBox();
      bounds.union(part.boundingBox!);
      parts.push(part);
    }
    const geometry = mergeGeometries(parts);
    if (!geometry) continue;
    geometry.boundingBox = bounds;
    geometry.boundingSphere = bounds.getBoundingSphere(new THREE.Sphere());
    const first = list[0]!, combined = new THREE.Mesh(geometry, first.material);
    combined.name = first.name;
    combined.renderOrder = first.renderOrder;
    combined.layers.mask = first.layers.mask;
    root.add(combined);
    for (const mesh of list) mesh.removeFromParent();
  }
}

function castsModelShadow(key: string): boolean {
  return key !== 'farm' && key !== 'prop_flowers_grass' && key !== 'prop_tree_stump' && !key.startsWith('prop_carry_');
}
async function prototypeBounds(root: THREE.Group, streamed: boolean): Promise<THREE.Box3> {
  root.updateMatrixWorld(true);
  const result = new THREE.Box3(), part = new THREE.Box3();
  const inverse = root.matrixWorld.clone().invert(), relative = new THREE.Matrix4();
  const point = new THREE.Vector3(), meshes: THREE.Mesh[] = [];
  root.traverse(mesh => { if (isModelMesh(mesh)) meshes.push(mesh); });
  let started = streamed ? performance.now() : 0;
  for (const mesh of meshes) {
    const geometry = mesh.geometry;
    if (!geometry.boundingBox) geometry.computeBoundingBox();
    if (!geometry.boundingSphere) geometry.computeBoundingSphere();
    let bounds = geometry.boundingBox!;
    if (isModelSkin(mesh)) {
      if (!mesh.boundingBox && streamed) {
        mesh.boundingBox = new THREE.Box3();
        for (let i = 0, count = geometry.getAttribute('position').count; i < count; i++) {
          if ((i & 127) === 0 && performance.now() - started >= 1.4) {
            await yieldStreamSlice();
            started = performance.now();
          }
          mesh.boundingBox.expandByPoint(mesh.getVertexPosition(i, point));
        }
      } else if (!mesh.boundingBox) mesh.computeBoundingBox();
      bounds = mesh.boundingBox!;
      mesh.boundingSphere ??= bounds.getBoundingSphere(new THREE.Sphere());
    } else if ('isInstancedMesh' in mesh) {
      const instances = mesh as THREE.InstancedMesh;
      if (!instances.boundingBox) instances.computeBoundingBox();
      bounds = instances.boundingBox!;
    }
    result.union(part.copy(bounds).applyMatrix4(relative.multiplyMatrices(inverse, mesh.matrixWorld)));
  }
  // Object3D.copy JSON-serializes enumerable userData and would turn a Box3 into a plain object.
  Object.defineProperty(root.userData, 'cachedBounds', { value: result, configurable: true });
  return result;
}

function cloneModel(proto: CachedModel, scale: number): THREE.Group {
  const clone = proto.skinned ? SkeletonUtils.clone(proto.scene) as THREE.Group : proto.scene.clone(true);
  if (scale !== 1) clone.scale.setScalar(scale);
  const bounds = new THREE.Box3();
  Object.defineProperty(clone.userData, 'cachedBounds', { configurable: true, get() {
    // Gate yaw and per-entity scale/tilt are applied after cloning. Transform just the eight
    // cached corners into parent space, keeping those variations in culling and selection bounds.
    if (clone.matrixAutoUpdate) clone.updateMatrix();
    return bounds.copy(proto.bounds).applyMatrix4(clone.matrix);
  } });
  if (!proto.skinned) return clone;
  // glTF primitives can share a skin. SkeletonUtils binds each mesh separately,
  // preserving the inverse-bind array but allocating another matrix palette.
  const palettes = new Map<THREE.Matrix4[], THREE.Skeleton>();
  clone.traverse(mesh => {
    if (!isModelSkin(mesh)) return;
    const skin = mesh.skeleton, shared = palettes.get(skin.boneInverses);
    if (shared && shared.bones.length === skin.bones.length && shared.bones.every((bone, i) => bone === skin.bones[i])) {
      mesh.skeleton = shared;
    } else palettes.set(skin.boneInverses, skin);
  });
  return clone;
}

export class AssetManager {
  constructor(private readonly registry?: Pick<ContentRegistry,'entities'>) {
    const draco = new DRACOLoader();
    draco.setDecoderPath('/assets/draco/');
    for (const loader of [this.loader, this.streamLoader]) {
      loader.setDRACOLoader(draco);
      loader.register(parser => this.modelTextures.shareEmbeddedImages(parser));
    }
  }
  private readonly culturalFallbacks = new CulturalFallbacks();
  private manifest: AssetManifest | null = null;
  private readonly loader = new GLTFLoader();
  private readonly streamLoader = new StreamLoader();
  private readonly streamUploads = new WeakMap<THREE.WebGLRenderer, {
    next?: { texture: THREE.Texture; queuedAt: number }; resumeAt: number;
  }>();
  private readonly texLoader = new THREE.TextureLoader();
  private readonly prototypeCache = new Map<string, CachedModel>();
  private readonly inFlightLoads = new Map<string, Promise<void>>();
  private readonly families = new Map<string, ModelFamily[]>();
  private readonly textureCache = new Map<string, THREE.Texture>();
  private readonly modelTextures = new TextureDedup();
  private warmupQueue: THREE.Texture[] = [];
  private priorityTextures: THREE.Texture[] = [];
  private readonly priorityModels = new Set<string>();
  // Session facades inherit the manager. Keep mutable stream state on a shared object.
  private readonly stream = { revision: 0, active: 0, demand: new Map<string, ModelAssetEntry>(),
    visible: new Set<string>(), failed: new Set<string>() };
  private readonly queuedTextures = new Set<THREE.Texture>();
  private readonly warmupModelIds = new Set<string>();
  private terrainLoad?: Promise<void[]>;
  private readonly teamMaterials = new Map<number, THREE.MeshStandardMaterial>();
  private teamClothNormal?: THREE.DataTexture;
  private readonly fallbackGeometry = new WeakMap<THREE.Group, THREE.BufferGeometry[]>();
  private readonly paintedFallbacks = new Map<string, THREE.Group>();
  private readonly fallbackStone = new THREE.MeshStandardMaterial({ name: 'Rough stone', color: 0x9b9284, roughness: 0.88, flatShading: true });
  private readonly fallbackTimber = new THREE.MeshStandardMaterial({ name: 'Timber', color: 0x6b4423, roughness: 0.85, flatShading: true });
  private readonly fallbackRoof = new THREE.MeshStandardMaterial({ name: 'Roof tile', color: 0xa44a2a, roughness: 0.75, flatShading: true });
  private readonly fallbackSkin = new THREE.MeshStandardMaterial({ name: 'Skin', color: 0xe6bfa0, roughness: 0.7, flatShading: true });

  async init(options?: { preload?: 'all' | 'textures-only' | 'manifest-only' }): Promise<void> {
    try {
      const res = await fetch('/assets/manifest.json');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      this.manifest = AssetManifestSchema.parse(json);
      this.terrainLoad = undefined;
      this.indexFamilies(this.manifest.models);

      if (options?.preload === 'manifest-only') return;
      await this.ensureTerrainTextures();
      if (options?.preload !== 'textures-only') {
        await this.preloadAll();
      }
    } catch (err) {
      console.warn('[AssetManager] Manifest load failed, running in pure fallback mode:', err);
    }
  }

  async ensureTerrainTextures(): Promise<void> {
    if (!this.manifest) return;
    this.terrainLoad ??= Promise.all(Object.entries(this.manifest.textures).map(async ([key, url]) => {
      try {
        const tex = await this.texLoader.loadAsync(url);
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.anisotropy = 4;
        this.textureCache.set(key, tex);
      } catch (err) {
        console.warn(`[AssetManager] Failed loading texture ${url}:`, err);
      }
    }));
    await this.terrainLoad;
  }

  /** Load opening and visible models for this session's architectural styles. */
  async ensureArchStylesLoaded(
    archStyles: Iterable<ArchStyleId>,
    includeAll = false,
    onProgress?: (loaded: number, total: number) => void,
    openingAgesOnly = true,
    initial?: Pick<RenderSnapshot, 'entities' | 'fogGrid' | 'mapWidth'>,
  ): Promise<void> {
    if (!this.manifest) return;
    const allowed = new Set<ArchStyleId>(['generic', 'west_europe', ...archStyles]);
    // Keep CPU prototypes across games, but never repopulate a 1v1 renderer with the last
    // eight-player game's extra atlases. Already cached members of the new lineup still warm.
    this.warmupQueue = [];
    this.priorityTextures = [];
    this.priorityModels.clear();
    this.cancelPendingModels();
    this.stream.failed.clear();
    this.queuedTextures.clear();
    this.warmupModelIds.clear();
    // A late-age start needs its real lineup on the first frame. Leave models that only
    // exist under fog (and all other late-age families) for normal gameplay streaming.
    const lineup = new Set<string>();
    if (initial) for (const e of initial.entities) {
      const tile = Math.floor(e.y / MILLI_TILE) * initial.mapWidth + Math.floor(e.x / MILLI_TILE);
      if (initial.fogGrid[tile] !== FogState.VISIBLE) continue;
      const model = this.desiredModel(e);
      if (model) lineup.add(model.id);
    }
    const queue: ModelAssetEntry[] = [];
    for (const entry of this.manifest.models) {
      if (!includeAll && !allowed.has(entry.archStyle)) continue;
      this.warmupModelIds.add(entry.id);
      const cached = this.prototypeCache.get(entry.id);
      if (cached) this.queueTextures(cached.textures);
      else if (!openingAgesOnly || !this.isLateModel(entry) || lineup.has(entry.id)) queue.push(entry);
    }
    if (!queue.length) {
      onProgress?.(1, 1);
      return;
    }
    let done = 0;
    const total = queue.length;
    onProgress?.(0, total);
    const iter = queue.values();
    await Promise.all(
      Array.from({ length: Math.min(6, queue.length) }, async () => {
        for (const entry of iter) {
          await this.loadModel(entry, !openingAgesOnly && this.isLateModel(entry));
          done++;
          onProgress?.(done, total);
        }
      }),
    );
    this.refreshFamilyAvailability();
  }

  /** Background preload remaining models (e.g. when F9 God-Mode brush is opened). */
  preloadAll(): Promise<void> {
    return this.ensureArchStylesLoaded([], true, undefined, false);
  }

  private refreshFamilyAvailability(): void {
    for (const families of this.families.values()) {
      for (const family of families) {
        family.firstLoaded = family.variants.find(entry => this.prototypeCache.has(entry.id));
      }
    }
  }

  private indexFamilies(models: ModelAssetEntry[]): void {
    this.families.clear();
    for (const model of models) {
      let families = this.families.get(model.logicalKey);
      if (!families) this.families.set(model.logicalKey, families = []);
      let family = families.find(f => f.archStyle === model.archStyle && f.age === model.age);
      if (!family) {
        family = { archStyle: model.archStyle, age: model.age, variants: [] };
        families.push(family);
      }
      family.variants.push(model);
    }
    for (const families of this.families.values()) for (const family of families) {
      // Stable ordering also puts a base ID before its _v2/_v3 additions.
      family.variants.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
      family.firstLoaded = family.variants.find(entry => this.prototypeCache.has(entry.id));
    }
  }

  private loadModel(entry: ModelAssetEntry, streamed = false): Promise<void> {
    if (this.prototypeCache.has(entry.id)) return Promise.resolve();
    const pending = this.inFlightLoads.get(entry.id);
    if (pending) return pending;
    const task = (async () => {
      try {
        const gltf = await (streamed ? this.streamLoader : this.loader).loadAsync(entry.url);
        if (streamed) await yieldStreamSlice();
        const root = gltf.scene;
        if (this.registry?.entities.get(entry.logicalKey)?.tags.includes('ship')) {
          for (const clip of gltf.animations) {
            const name = clip.name.toLowerCase();
            if (name === 'move') clip.name = 'walk';
            else if (name === 'walk' || name === 'idle' || name === 'attack' || name === 'death') clip.name = name;
          }
        }
        const skinned = !!root.getObjectByProperty('isSkinnedMesh', true);
        const staticAsset = entry.category.startsWith('building_') || entry.logicalKey.startsWith('prop_');
        if (staticAsset && !skinned && !gltf.animations.length && entry.logicalKey !== 'farm' && !entry.logicalKey.endsWith('_gate')) {
          await batchStaticModel(root, streamed);
          if (streamed) await yieldStreamSlice();
        }
        const textures = await this.modelTextures.prepare(gltf, getGamePreferences().graphicsQuality === 'ultra' ? Infinity : 4);
        const castShadow = castsModelShadow(entry.logicalKey);
        root.traverse(obj => {
          if (isModelMesh(obj)) {
            if (isModelSkin(obj)) prepareSkinIndexLayout(obj.geometry);
            obj.castShadow = castShadow;
            obj.receiveShadow = true;
            const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
            for (const m of mats) {
              if (!(m instanceof THREE.MeshStandardMaterial) || m.name === TEAM_COLOR_MATERIAL_NAME) continue;
              if (m.normalMap) m.normalScale.set(1.35, 1.35);
              if (m.aoMap) m.aoMapIntensity = Math.max(m.aoMapIntensity, 1.30);
            }
          }
        });
        if (streamed) await yieldStreamSlice();
        const bounds = await prototypeBounds(root, streamed);
        if (streamed) await yieldStreamSlice();
        installShadowProxy(root, entry, gltf.animations);
        this.prototypeCache.set(entry.id, { scene: root, animations: gltf.animations, skinned, bounds, textures });
        const family = this.families.get(entry.logicalKey)?.find(f => f.archStyle === entry.archStyle && f.age === entry.age);
        if (family) family.firstLoaded = family.variants.find(v => this.prototypeCache.has(v.id));
        this.stream.revision++;
        if (this.warmupModelIds.has(entry.id)) this.queueTextures(textures);
      } catch (err) {
        this.stream.failed.add(entry.id);
        console.warn(`[AssetManager] Failed loading ${entry.url}, using fallback:`, err);
      } finally {
        this.inFlightLoads.delete(entry.id);
      }
    })();
    this.inFlightLoads.set(entry.id, task);
    return task;
  }

  /** The session facade tracks every texture returned here, including prewarmed, off-screen GLBs. */
  getTexture(key: string | THREE.Texture): THREE.Texture | undefined {
    return typeof key === 'string' ? this.textureCache.get(key) : key;
  }

  getDedupStats() { return this.modelTextures.getStats(); }

  private queueTextures(textures: THREE.Texture[]): void {
    for (const texture of textures) {
      if (!this.queuedTextures.has(texture)) {
        this.warmupQueue.push(texture);
        this.queuedTextures.add(texture);
      }
    }
  }

  prioritizeModelTextures(model: THREE.Group): void {
    const pending: string | undefined = model.userData.pendingModelId;
    if (pending && this.stream.demand.has(pending)) this.stream.visible.add(pending);
    const id: string | undefined = model.userData.assetModelId;
    if (!id || this.priorityModels.has(id)) return;
    this.priorityModels.add(id);
    const cached = this.prototypeCache.get(id);
    if (cached) this.priorityTextures.push(...cached.textures);
  }

  /** Hold the fallback until the demanded prototype's PBR maps are resident. Each renderer
   * has one upload slot, shared even when several civilizations enter a new age together. */
  prepareStreamTextures(model: THREE.Group, renderer: THREE.WebGLRenderer): () => boolean {
    const textures = this.prototypeCache.get(model.userData.assetModelId)?.textures ?? [];
    let state = this.streamUploads.get(renderer);
    if (!state) this.streamUploads.set(renderer, state = { resumeAt: 0 });
    let index = 0;
    return () => {
      while (index < textures.length) {
        const tex = textures[index]!;
        if (!renderer.properties.has(tex) ||
            (renderer.properties.get(tex) as { __version?: number }).__version !== tex.version) {
          state.next ??= { texture: tex, queuedAt: performance.now() };
          return false;
        }
        index++;
      }
      return true;
    };
  }

  flushStreamTexture(renderer: THREE.WebGLRenderer, deadline: number): boolean {
    const state = this.streamUploads.get(renderer);
    if (!state?.next) return false;
    const now = performance.now();
    if (now >= state.resumeAt && (deadline - now >= 0.8 || now - state.next.queuedAt >= 250)) {
      renderer.initTexture(this.getTexture(state.next.texture)!);
      state.next = undefined;
      const elapsed = performance.now() - now;
      if (elapsed > 1.4) state.resumeAt = now + 16 * elapsed;
    }
    return true;
  }

  warmupTextures(renderer: THREE.WebGLRenderer, maxPerStep = 1, deadline = performance.now() + 1.4): boolean {
    return this.modelTextures.warmup(renderer, maxPerStep, deadline, this.warmupQueue, this.priorityTextures, this);
  }

  hasModel(logicalKey: string): boolean {
    return this.families.get(logicalKey)?.some(family => family.firstLoaded !== undefined) ?? false;
  }

  createPropVisual(logicalKey: string, teamIndex?: number): THREE.Group | null {
    const entry = this.resolveModelVariant(logicalKey, 'generic', 'dark', 0);
    const proto = entry ? this.prototypeCache.get(entry.id) : undefined;
    if (!entry || !proto) {
      const cultural = this.culturalFallbacks.create(logicalKey);
      if (cultural) return cultural;
      return logicalKey.startsWith('turret_') ? this.tacticalFallback(logicalKey, this.getTeamMaterial(teamIndex)) : null;
    }
    const group = cloneModel(proto, entry.scale);
    if (teamIndex !== undefined) this.paintTeam(group, teamIndex);
    return group;
  }

  getIconUrl(defId: string, archStyle: ArchStyleId = 'west_europe', age: AgeId = 'dark'): string | undefined {
    if (!this.manifest) return undefined;
    const icons = this.manifest.icons;
    let family = this.resolveFamily(defId, archStyle, age, false);
    if (family?.age && family.age !== age) {
      // Keep the family's latest available artwork when the next age has no portrait.
      const available = this.families.get(defId);
      const style = family.archStyle;
      for (let index = AGE_ORDER.indexOf(age) - 1; index >= 0; index--) {
        const earlier = available?.find(option => option.archStyle === style && option.age === AGE_ORDER[index]);
        if (earlier) {
          family = earlier;
          break;
        }
      }
    }
    const entry = family?.variants.find(variant => icons[variant.id]);
    return entry ? icons[entry.id] : icons[defId];
  }

  private getTeamClothNormal(): THREE.DataTexture {
    if (this.teamClothNormal) return this.teamClothNormal;
    const size = 128;
    const data = new Uint8Array(size * size * 4);
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        // Subtle woven linen/wool twill + faint stitched rib so team capes, surcoats & banners read as cloth.
        const u = (x / size) * Math.PI * 2;
        const v = (y / size) * Math.PI * 2;
        const gx = Math.cos(u * 24 + Math.sin(v * 6) * 0.4) * 0.35 + Math.cos((u + v) * 16) * 0.22;
        const gy = Math.cos(v * 24 + Math.sin(u * 6) * 0.4) * 0.35 - Math.cos((u - v) * 16) * 0.18;
        const inv = 1 / Math.hypot(gx, gy, 1);
        const i = (y * size + x) * 4;
        data[i] = Math.round((gx * inv * 0.5 + 0.5) * 255);
        data[i + 1] = Math.round((gy * inv * 0.5 + 0.5) * 255);
        data[i + 2] = Math.round((inv * 0.5 + 0.5) * 255);
        data[i + 3] = 255;
      }
    }
    const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 3);
    tex.magFilter = THREE.LinearFilter;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.generateMipmaps = true;
    tex.needsUpdate = true;
    this.teamClothNormal = tex;
    return tex;
  }

  getTeamMaterial(colorIndex?: number, side: THREE.Side = THREE.FrontSide, vertexColors = false, hasUv = false): THREE.MeshStandardMaterial {
    const idx = colorIndex === undefined ? -1 : ((colorIndex % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length;
    const key = (((idx + 1) * 3 + side) * 2 + (vertexColors ? 1 : 0)) * 2 + (hasUv ? 1 : 0);
    let mat = this.teamMaterials.get(key);
    if (!mat) {
      const pigment = new THREE.Color(TEAM_COLORS[idx] ?? '#cfae74');
      if (idx >= 0) {
        // Keep team dyes natural and woven into daylight rather than neon-plastic.
        const { h, s, l } = pigment.getHSL({ h: 0, s: 0, l: 0 }, THREE.SRGBColorSpace);
        pigment.setHSL(h, Math.min(0.88, s * 0.94), Math.min(0.62, l + .01), THREE.SRGBColorSpace);
      }
      mat = new THREE.MeshStandardMaterial({
        name: TEAM_COLOR_MATERIAL_NAME,
        side,
        color: pigment,
        emissive: idx >= 0 ? pigment : 0,
        emissiveIntensity: idx >= 0 ? .045 : 0,
        roughness: 0.72,
        metalness: 0.04,
        vertexColors,
        ...(hasUv ? { normalMap: this.getTeamClothNormal(), normalScale: new THREE.Vector2(0.45, 0.45) } : {}),
      });
      this.teamMaterials.set(key, mat);
    }
    return mat;
  }

  private resolveFamily(defId: string, archStyle: ArchStyleId, age: AgeId, loadedOnly: boolean): ModelFamily | undefined {
    const families = this.families.get(defId);
    if (!families) return undefined;
    let sameStyle: ModelFamily | undefined;
    let genericAge: ModelFamily | undefined;
    let westernAge: ModelFamily | undefined;
    let first: ModelFamily | undefined;
    for (const family of families) {
      if (loadedOnly && !family.firstLoaded) continue;
      if (family.archStyle === archStyle && family.age === age) return family;
      if (family.archStyle === 'generic' && family.age === age) genericAge = family;
      if (family.archStyle === archStyle) sameStyle ??= family;
      if (family.archStyle === 'west_europe' && family.age === age) westernAge ??= family;
      first ??= family;
    }
    return genericAge ?? sameStyle ?? westernAge ?? first;
  }

  resolveModelVariant(defId: string, archStyle: ArchStyleId, age: AgeId, variantSeed: number): ModelAssetEntry | undefined {
    const family = this.resolveFamily(defId, archStyle, age, true);
    if (!family || family.variants.length === 1) return family?.firstLoaded;
    const chosen = familyVariant(family, variantSeed);
    return this.prototypeCache.has(chosen.id) ? chosen : family.firstLoaded;
  }

  get modelRevision(): number { return this.stream.revision; }

  /** On world teardown only the requests already inside GLTFLoader finish into the CPU cache. */
  cancelPendingModels(): void {
    this.stream.visible.clear();
    this.stream.demand.clear();
  }

  private isLateModel(entry: ModelAssetEntry): boolean {
    // Several generic ships, siege units and defenses have no visual age variant.
    // Their gameplay unlock still puts their only model in the late streaming set.
    const age = entry.age ?? this.registry?.entities.get(entry.logicalKey)?.age;
    return age === 'castle' || age === 'imperial';
  }

  isStreamReplacementReady(model: THREE.Group): boolean {
    const id: string | undefined = model.userData.pendingModelId;
    return id !== undefined && this.prototypeCache.has(id);
  }

  private desiredModel(entity: EntityRenderState): ModelAssetEntry | undefined {
    let family = this.resolveFamily(entity.defId, entity.archStyle, entity.age, false);
    if (!family) return;
    // A civilization may reuse its castle model in Imperial. Match evolution-model's
    // earlier-age fallback before choosing the model to stream.
    if (entity.kind === 'building' && family.age !== entity.age) {
      const families = this.families.get(entity.defId)!;
      const style = family.archStyle;
      for (let i = AGE_ORDER.indexOf(entity.age) - 1; i >= 0; i--) {
        const prior = families.find(f => f.archStyle === style && f.age === AGE_ORDER[i]);
        if (prior) { family = prior; break; }
      }
    }
    return familyVariant(family, entity.id);
  }

  requestEntityModel(entity: EntityRenderState, model?: THREE.Group): boolean {
    const desired = this.desiredModel(entity);
    if (!desired) return false;
    // Only age-delayed prototypes need hot replacement. Opening variants and the
    // gendered villager model keep their existing deterministic selection.
    if (!this.isLateModel(desired) || this.stream.failed.has(desired.id)) {
      if (model) delete model.userData.pendingModelId;
      return false;
    }
    const waiting = model ? model.userData.assetModelId !== desired.id : !this.prototypeCache.has(desired.id);
    if (model) model.userData.pendingModelId = waiting ? desired.id : undefined;
    if (waiting && !this.prototypeCache.has(desired.id) && !this.inFlightLoads.has(desired.id) && !this.stream.demand.has(desired.id)) {
      this.warmupModelIds.add(desired.id);
      this.stream.demand.set(desired.id, desired);
      this.pumpDemand();
    }
    return waiting;
  }

  private pumpDemand(): void {
    // Two fetches may overlap; StreamLoader serializes their idle CPU slices.
    while (this.stream.active < 2 && this.stream.demand.size) {
      const visible = this.stream.visible.values().next().value;
      const entry = visible === undefined ? this.stream.demand.values().next().value! : this.stream.demand.get(visible)!;
      if (visible !== undefined) this.stream.visible.delete(visible);
      this.stream.demand.delete(entry.id);
      this.stream.active++;
      void this.loadModel(entry, true).finally(() => {
        this.stream.active--;
        this.pumpDemand();
      });
    }
  }

  createEntityVisual(entity: EntityRenderState, colorIndex: number): CreatedEntityVisual {
    const resolve = (id: string) => this.resolveModelVariant(id, entity.archStyle, entity.age, entity.id);
    let entry = resolve(entity.defId);
    if (!entry && (entity.defId === 'rich_gold_mine' || entity.defId === 'rich_stone_mine')) {
      entry = resolve(entity.defId.slice('rich_'.length));
    }
    const proto = entry ? this.prototypeCache.get(entry.id) : undefined;
    const controller = entity.waystationOwnerId ?? entity.sacredOwnerId ?? entity.ownerId;
    const teamIndex = controller === GAIA_PLAYER_ID ? undefined : colorIndex;

    if (entry && proto) {
      const clonedRoot = cloneModel(proto, entry.scale);
      clonedRoot.userData.assetModelId = entry.id;
      this.requestEntityModel(entity, clonedRoot);
      this.paintTeam(clonedRoot, teamIndex);
      return {
        group: clonedRoot,
        animations: proto.animations,
      };
    }

    const group = this.createFallbackMesh(entity, this.getTeamMaterial(teamIndex));
    this.requestEntityModel(entity, group);
    return { group, animations: [] };
  }

  releaseFallbackGeometry(model: THREE.Group): void {
    const geometries = this.fallbackGeometry.get(model);
    if (!geometries) return;
    for (const geometry of geometries) geometry.dispose();
    this.fallbackGeometry.delete(model);
  }

  private paintTeam(root: THREE.Group, teamIndex: number | undefined): void {
    // Pennants and sails are single sheets. Keep their authored reverse face, baked AO pigment and cloth UVs.
    root.traverse(obj => {
      if (!isModelMesh(obj)) return;
      const hasColor = obj.geometry.hasAttribute('color');
      const hasUv = obj.geometry.hasAttribute('uv');
      const paint = (mat: THREE.Material) =>
        mat.name === TEAM_COLOR_MATERIAL_NAME ? this.getTeamMaterial(teamIndex, mat.side, hasColor, hasUv) : mat;
      obj.material = Array.isArray(obj.material) ? obj.material.map(paint) : paint(obj.material);
    });
  }

  private tacticalFallback(key: string, team: THREE.Material): THREE.Group | null {
    const group = createTacticalFallback(key, team);
    if (group) this.fallbackGeometry.set(group, group.children.filter((obj): obj is THREE.Mesh => isModelMesh(obj)).map(obj => obj.geometry));
    return group;
  }

  private createFallbackMesh(entity: EntityRenderState, teamMat: THREE.MeshStandardMaterial): THREE.Group {
    if (entity.defId === 'field_stakes') return this.tacticalFallback(entity.defId, teamMat)!;
    const cultural = this.culturalFallbacks.create(entity.defId);
    if (cultural) return cultural;
    let prototype = this.paintedFallbacks.get(entity.defId);
    if (!prototype) {
      const def = this.registry?.entities.get(entity.defId);
      prototype = createNavalFallback(entity.defId, teamMat, def);
      if (!prototype && def?.tags.includes('siege') && def.tags.includes('gunpowder')) {
        const salvo = def.combat?.weapons.find(weapon => weapon.burstCount > 1);
        if (salvo) prototype = createVolleyGunFallback(teamMat,salvo.burstCount);
      }
      if (prototype) this.paintedFallbacks.set(entity.defId,prototype);
    }
    if (prototype) {
      const clone = prototype.clone();
      for (const part of clone.children) {
        if (isModelMesh(part) && !Array.isArray(part.material) && part.material.name === TEAM_COLOR_MATERIAL_NAME) part.material = teamMat;
      }
      return clone;
    }
    const group = new THREE.Group();

    if (entity.kind === 'building') {
      const w = (entity.footprintTilesX ?? 2) * 0.88;
      const d = (entity.footprintTilesY ?? 2) * 0.88;
      const h = entity.defId === 'watch_tower' ? 2.6 : entity.defId === 'barracks' ? 1.4 : 1.05;

      const base = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), this.fallbackStone);
      base.position.y = h / 2;
      base.castShadow = castsModelShadow(entity.defId);
      base.receiveShadow = true;
      group.add(base);

      const roof = new THREE.Mesh(new THREE.ConeGeometry(Math.max(w, d) * 0.72, 0.85, 4), this.fallbackRoof);
      roof.position.y = h + 0.42;
      roof.rotation.y = Math.PI / 4;
      roof.castShadow = castsModelShadow(entity.defId);
      group.add(roof);

      const banner = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.55, 0.42), teamMat);
      banner.position.set(w * 0.35, h * 0.65, d * 0.52);
      group.add(banner);
    } else if (entity.kind === 'unit') {
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 0.55, 7), teamMat);
      body.position.y = 0.28;
      body.castShadow = true;
      group.add(body);

      const head = new THREE.Mesh(
        new THREE.IcosahedronGeometry(0.13, 0),
        this.fallbackSkin,
      );
      head.position.y = 0.66;
      head.castShadow = true;
      group.add(head);
    } else {
      const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(0.42, 0),
        entity.defId.endsWith('_mine') ? this.fallbackStone : this.fallbackTimber);
      rock.position.y = 0.35;
      rock.castShadow = true;
      group.add(rock);
    }

    this.fallbackGeometry.set(group, group.children.filter((child): child is THREE.Mesh => child instanceof THREE.Mesh).map(child => child.geometry));
    return group;
  }
}

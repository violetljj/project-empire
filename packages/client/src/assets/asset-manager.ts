import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { batchStaticModel, cloneModel, prepareBuildingLod, prototypeBounds, yieldStreamSlice, type CachedModel } from './model-prototype.js';
import { createNavalFallback } from '../render/naval-fallback.js';
import { CulturalFallbacks } from './cultural-fallbacks.js';
import { createVolleyGunFallback } from './volley-gun-fallback.js';
import { createTacticalFallback } from './tactical-fallbacks.js';
import { isModelMesh, isModelSkin } from './model-nodes.js';
import { prepareSkinIndexLayout } from './skin-index-layout.js';
import { prepareCrowdSkinModels } from '../render/crowd-skin-geometry.js';
import { TextureDedup } from './texture-dedup.js';
import { openingRoster, type OpeningRegistry, type OpeningSnapshot } from './opening-lineup.js';
import { uploadOpeningTextures } from './opening-textures.js';
import { FallbackPrimitives } from './fallback-primitives.js';
import { getGamePreferences } from '../app/game-preferences.js';
import { installShadowProxy } from '../render/shadow-proxy.js';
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
  type ModelAssetEntry,
} from '@empire/contracts';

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

class StreamLoader extends GLTFLoader {
  override parse(...args: Parameters<GLTFLoader['parse']>): void {
    void yieldStreamSlice().then(() => super.parse(...args)).catch(args[3]);
  }
}

function castsModelShadow(key: string): boolean {
  return key !== 'farm' && key !== 'prop_flowers_grass' && key !== 'prop_tree_stump' && !key.startsWith('prop_carry_');
}

export class AssetManager {
  constructor(private readonly registry?: OpeningRegistry) {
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
    reserve: new Map<string, ModelAssetEntry>(),
    visible: new Set<string>(), failed: new Set<string>() };
  private readonly queuedTextures = new Set<THREE.Texture>();
  private readonly warmupModelIds = new Set<string>();
  private openingModels = new Set<string>();
  private terrainLoad?: Promise<void[]>;
  private readonly teamMaterials = new Map<number, THREE.MeshStandardMaterial>();
  private teamClothNormal?: THREE.DataTexture;
  private readonly fallbackGeometry = new WeakMap<THREE.Group, THREE.BufferGeometry[]>();
  private readonly paintedFallbacks = new Map<string, THREE.Group>();
  private readonly fallbackPrimitives = new FallbackPrimitives();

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
    initial?: OpeningSnapshot,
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
    const lineup = openingRoster(this.registry, initial,
      (key, style, age) => this.authoredFamily(key, style, age, this.registry?.entities.get(key)?.kind === 'building')?.variants[0]);
    if (initial) for (const e of initial.entities) {
      const tile = Math.floor(e.y / MILLI_TILE) * initial.mapWidth + Math.floor(e.x / MILLI_TILE);
      if (initial.fogGrid[tile] !== FogState.VISIBLE) continue;
      const model = this.desiredModel(e);
      if (!model) continue;
      lineup.add(model.id);
    }
    if (openingAgesOnly) {
      this.openingModels = lineup;
    }
    const queue: ModelAssetEntry[] = [];
    for (const entry of this.manifest.models) {
      if (!includeAll && !allowed.has(entry.archStyle) && !lineup.has(entry.id)) continue;
      this.warmupModelIds.add(entry.id);
      const cached = this.prototypeCache.get(entry.id);
      if (cached) this.queueTextures(cached.textures);
      else if (!openingAgesOnly || !this.isLateModel(entry) || lineup.has(entry.id)) queue.push(entry);
    }
    if (!queue.length) {
      onProgress?.(1, 1);
      if (openingAgesOnly) this.queueLateRoster(initial);
      return;
    }
    let done = 0;
    const total = queue.length;
    onProgress?.(0, total);
    if (initial?.players?.length) queue.sort((a, b) => Number(lineup.has(b.id)) - Number(lineup.has(a.id)));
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
    if (openingAgesOnly) this.queueLateRoster(initial);
  }

  /** The first unit per role is covered by the opening lineup. Stage alternate
   * ranged counters and extra civilization units behind real viewport demand. */
  private queueLateRoster(initial?: OpeningSnapshot): void {
    const registry = this.registry;
    if (!registry?.civilizations || !initial?.players?.length) return;
    const archers = [...registry.entities.values()].filter(def => def.kind === 'unit' &&
      (def.age === 'castle' || def.age === 'imperial') && def.tags.includes('archer') && !def.tags.includes('unique'));
    for (const player of initial.players) {
      const civ = registry.civilizations.get(player.civId);
      if (!civ) continue;
      const alternatives = archers.map(def => civ.replacesEntities[def.id] ?? def.id);
      for (const key of [...(civ.extraUniqueUnitIds ?? []), ...alternatives]) {
        const def = registry.entities.get(key);
        if (!def || civ.disabledEntityIds.includes(key)) continue;
        const family = this.authoredFamily(key, civ.archStyle, def.age, false);
        for (const entry of family?.variants ?? []) {
          if (this.isLateModel(entry) && !this.prototypeCache.has(entry.id) && !this.inFlightLoads.has(entry.id)) {
            this.stream.reserve.set(entry.id, entry);
          }
        }
      }
    }
    this.pumpDemand();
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
        const building = entry.category.startsWith('building_');
        // Farms and gates derive their runtime rig from authored parts. Natural resources
        // retain the original nodes for depletion and wind, even if a material is shared.
        const keepsSeparateParts = entry.logicalKey === 'farm' || entry.logicalKey.endsWith('_gate') ||
          entry.category === 'resource' && !entry.logicalKey.startsWith('prop_');
        if (!keepsSeparateParts) {
          await batchStaticModel(root, streamed, gltf.animations);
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
        if (skinned) await prepareCrowdSkinModels(root);
        if (streamed) await yieldStreamSlice();
        const buildingLod = building && !keepsSeparateParts ? await prepareBuildingLod(root, bounds, gltf.animations, streamed) : undefined;
        installShadowProxy(root, entry, gltf.animations);
        this.prototypeCache.set(entry.id, { scene: root, animations: gltf.animations, skinned, bounds, textures, buildingLod });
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

  /** Probe resident models for this session without starting downloads or texture uploads. */
  createOpeningProgramProbes(teamIndex = 0, scope: 'resident' | 'buildings' = 'resident'): THREE.Group {
    const group = new THREE.Group();
    for (const entry of this.manifest?.models ?? []) {
      const building = entry.category.startsWith('building_');
      if (scope === 'buildings' && !building) continue;
      if (!this.warmupModelIds.has(entry.id) && !this.openingModels.has(entry.id)) continue;
      const proto = this.prototypeCache.get(entry.id);
      if (!proto) continue;
      const clone = cloneModel(proto, entry.scale, building);
      this.paintTeam(clone, teamIndex);
      clone.userData.assetModelId = entry.id;
      clone.userData.shaderWarmupKind = this.registry?.entities.get(entry.logicalKey)?.kind;
      group.add(clone);
    }
    return group;
  }

  createFallbackProgramProbes(worker: EntityRenderState): THREE.Group {
    const team = this.getTeamMaterial(0);
    const group = this.fallbackPrimitives.create({ ...worker, kind: 'unit' }, team, true);
    // Naval and burst-siege fallbacks share their vertex-painted shader layout.
    group.add(this.createFallbackMesh({ ...worker, kind: 'unit', defId: 'fire_ship' }, team));
    return group;
  }

  prepareOpeningTextures(renderer: THREE.WebGLRenderer): () => boolean {
    const textures = new Set(this.textureCache.values());
    for (const id of this.openingModels) {
      for (const texture of this.prototypeCache.get(id)?.textures ?? []) textures.add(texture);
    }
    if (this.teamClothNormal) textures.add(this.teamClothNormal);
    return uploadOpeningTextures(renderer, textures, texture => this.getTexture(texture));
  }

  /** Borrow the resident rigid primitives. Fog may expose a single tree after its instanced batch splits. */
  createStaticProgramProbes(keys: ReadonlySet<string>): THREE.Group {
    const group = new THREE.Group();
    for (const key of keys) {
      for (const family of this.families.get(key) ?? []) for (const variant of family.variants) {
        const model = this.prototypeCache.get(variant.id);
        if (!model || model.skinned) continue;
        model.scene.traverse(part => {
          if (!isModelMesh(part)) return;
          const probe = new THREE.Mesh(part.geometry, part.material);
          probe.receiveShadow = part.receiveShadow;
          group.add(probe);
        });
      }
    }
    return group;
  }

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
        // Woven dye, not neon plastic, but saturated enough that capes, shields and surcoats
        // carry the faction at strategic zoom instead of leaving it to the ground ring.
        const { h, s, l } = pigment.getHSL({ h: 0, s: 0, l: 0 }, THREE.SRGBColorSpace);
        pigment.setHSL(h, Math.min(0.92, s * 1.02), Math.min(0.64, l + .03), THREE.SRGBColorSpace);
      }
      mat = new THREE.MeshStandardMaterial({
        name: TEAM_COLOR_MATERIAL_NAME,
        side,
        color: pigment,
        emissive: idx >= 0 ? pigment : 0,
        emissiveIntensity: idx >= 0 ? .045 : 0,
        roughness: 0.78,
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
    this.stream.reserve.clear();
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

  private authoredFamily(key: string, style: ArchStyleId, age: AgeId, building: boolean): ModelFamily | undefined {
    let family = this.resolveFamily(key, style, age, false);
    if (!family) return;
    // A civilization may reuse its castle model in Imperial. Match evolution-model's
    // earlier-age fallback before choosing the model to stream.
    if (building && family.age !== age) {
      const families = this.families.get(key)!;
      const matchedStyle = family.archStyle;
      for (let i = AGE_ORDER.indexOf(age) - 1; i >= 0; i--) {
        const prior = families.find(f => f.archStyle === matchedStyle && f.age === AGE_ORDER[i]);
        if (prior) { family = prior; break; }
      }
    }
    return family;
  }

  private desiredModel(entity: EntityRenderState): ModelAssetEntry | undefined {
    const family = this.authoredFamily(entity.defId, entity.archStyle, entity.age, entity.kind === 'building');
    return family && familyVariant(family, entity.id);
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
    while (this.stream.active < 2) {
      const visible = this.stream.visible.values().next().value;
      const demand = visible === undefined ? this.stream.demand.values().next().value : this.stream.demand.get(visible);
      // Reserve work never occupies both slots or overtakes a visible model.
      const entry = demand ?? (this.stream.active === 0 ? this.stream.reserve.values().next().value : undefined);
      if (!entry) return;
      if (visible !== undefined) this.stream.visible.delete(visible);
      this.stream.demand.delete(entry.id);
      this.stream.reserve.delete(entry.id);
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
      const clonedRoot = cloneModel(proto, entry.scale, entity.kind === 'building');
      clonedRoot.userData.assetModelId = entry.id;
      clonedRoot.userData.shaderWarmupKind = entity.kind;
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
    return this.fallbackPrimitives.create(entity, teamMat, castsModelShadow(entity.defId));
  }
}

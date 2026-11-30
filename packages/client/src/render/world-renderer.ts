import * as THREE from 'three';
import { FogState, MILLI_TILE, SIM_TICK_MS, TEAM_COLORS, type EntityId, type EntityRenderState,
  type MapDocument } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { game, overlayCtx } from '../app/game-state.js';
import { applyAutoGraphicsQuality, getGamePreferences, hasSavedGraphicsPreference, subscribeGamePreferences } from '../app/game-preferences.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelSkin } from '../assets/model-nodes.js';
import { BattlefieldFeedback, type BattlefieldFeedbackHooks } from './battlefield-feedback.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';
import { NaturalGround } from './natural-ground.js';
import type { VfxSystem, HoverBadgeInfo } from './vfx-system.js';
import { EntityVariety } from './entity-variety.js';
import { LivingAmbience, TownVfx } from './living-ambience.js';
import { AbilityFx } from './ability-fx.js';
import { BattleLighting } from './battle-lighting.js';
import { SceneryFog } from './scenery-fog.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { SelectionRings } from './selection-rings.js';
import { MapScenery } from './map-scenery.js';
import { isTreeResource } from './cultural-scenery.js';
import { warmFarmPrograms, warmGatherPrograms } from './gather-program-warmup.js';
import { warmOpeningCallouts, warmOpeningGpu } from './opening-gpu-warmup.js';
import { OpeningCombatPrograms } from './opening-combat-programs.js';
import { OpeningShadowPrograms } from './opening-shadow-programs.js';
import { RallyVisuals } from './rally-visuals.js';
import { QueuePathVisuals } from './queue-path-visuals.js';
import { RiverReflections } from './river-reflections.js';
import { ResourceVisual } from './resource-visuals.js';
import { EvolutionVisuals } from './evolution-visuals.js';
import { createEvolutionModel, needsModelSwap } from './evolution-model.js';
import { LivingMotion } from './living-motion.js';
import { NavalVisuals, navalKind } from './naval-visuals.js';
import { BuildingFoundations, BuildingLifecycleFx, prepareGateModel } from './building-lifecycle-fx.js';
import { GatePlacementGhost } from './gate-assembler.js';
import { BuildingGhost } from './build-ghost.js';
import { drawPlanningOverlay } from './battle-overlay.js';
import { LivingEconomyWorld } from './living-economy-visuals.js';
import { addMinimapEdict } from './minimap.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';
import { VillagerAccessoryBatch } from './villager-accessory-batch.js';
import { EntityDeathFx } from './entity-death-fx.js';
import { ScenerySurface } from './scenery-surface.js';
import { SurfaceMaterialPool } from './surface-material-pool.js';
import { AtmosphereFx, FieldRings } from './atmosphere-fx.js';
import { PostFx } from './post-fx.js';
import { detectHardwareQuality, PerfGovernor, readWebGlRenderer, recordPresentedFrame, resetFrameDiagnostics,
  resolveQualityProfile, shortGpuName, type GraphicsQuality } from './perf-governor.js';
import { DeferredVisuals, RenderBudget, ShadowActor, updateBattlefieldMatrices } from './render-budget.js';
import { ContactShadows } from './ground-instances.js';
import { FactionUnitRings } from './faction-readability.js';
import { FactionPennants } from './faction-pennants.js';
import { WallBatches } from './wall-batches.js';
import { SnapshotVisualIndex } from './snapshot-visual-index.js';
import type { SnapshotEntityChanges } from '../worker/snapshot-delta.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { EntityFrame, RigidUnitBatchViews } from './entity-frame.js';
import { syncWoodland } from './woodland-visuals.js';
import { SeasonVisuals } from './season-visuals.js';
import { TurretVisuals } from './turret-visuals.js';
import { BuildingPlacementFacing } from './building-placement-facing.js';
import { CombatJuice } from './combat-juice.js';
import { FormationPreview } from './formation-preview.js';
import { WallTopArchers } from './wall-top-archers.js';

export type { HoverBadgeInfo } from './vfx-system.js';

const parchment = new THREE.Color('#f9edc8');
const neutralRing = new THREE.Color('#e4c281'), unitRing = new THREE.Color('#f4d48a'), hoverRingColor = new THREE.Color(0xc4d0b0);
const teamRings = TEAM_COLORS.map(color => new THREE.Color(color).lerp(parchment, .55));

export interface WorldFrameTimings {
  entityMs: number;
  matrixMs: number;
  batchMs: number;
  webGlMs: number;
}

export class WorldRenderer {
  readonly renderer: THREE.WebGLRenderer;
  readonly gpuRenderer: string;
  readonly gpuLabel: string;
  readonly scene: THREE.Scene;
  readonly cameraRig: IsometricCameraRig;
  readonly terrain: TerrainRig;
  readonly vfx: VfxSystem;
  private readonly abilityFx: AbilityFx;
  private readonly evolution: EvolutionVisuals;

  private readonly entityNodes = new Map<EntityId, EntityVisualNode>();
  private readonly index = new SnapshotVisualIndex();
  private readonly contacts: ContactShadows;
  private readonly naturalGround: NaturalGround;
  private readonly combatJuice: CombatJuice;
  private readonly formationPreview: FormationPreview;
  private readonly wallArchers: WallTopArchers;
  private readonly naval: NavalVisuals & { recoil?(root: THREE.Group, intensity: number): void };
  private readonly walls: WallBatches;
  private readonly villagerBatch: VillagerAccessoryBatch;
  private readonly combatPrograms = new OpeningCombatPrograms();
  private readonly shadowPrograms = new OpeningShadowPrograms();
  private readonly feedback: BattlefieldFeedback;
  private readonly budget = new RenderBudget();
  private readonly deferred = new DeferredVisuals();
  private disposed = false;
  private readonly prepareStream = (old: EntityVisualNode) => {
    const e = old.entity, registration = { activate: () => {} };
    const node = this.createNode(e, old.factionColorIndex, e.x / MILLI_TILE, e.y / MILLI_TILE, registration);
    const linked = this.post.prepareStream(node.root), uploaded = this.assets.prepareStreamTextures(node.model, this.renderer);
    return { node, activate: registration.activate, ready: () => linked() && uploaded(), cancel: () => this.releaseNode(node) };
  };
  private readonly entityFrame: EntityFrame;
  private readonly rigidBatchViews = new RigidUnitBatchViews();
  private readonly lighting: BattleLighting;
  private readonly turrets: TurretVisuals;
  private seasons?: SeasonVisuals;
  private readonly atmosphere: AtmosphereFx;
  private readonly variety = new EntityVariety();
  private readonly ambience: LivingAmbience;
  private readonly post: PostFx;
  private readonly perf = new PerfGovernor();
  private activeQuality: GraphicsQuality;
  private readonly unsubscribePreferences: () => void;
  private readonly sceneryFog: SceneryFog;
  private readonly scenery: MapScenery;
  private readonly queuePaths: QueuePathVisuals;
  private readonly rings: SelectionRings;
  private readonly unitRings: FactionUnitRings;
  private readonly pennants: FactionPennants;
  private readonly fieldRings: FieldRings;
  private readonly reflections: RiverReflections;
  private readonly surfaceMaterials = new SurfaceMaterialPool();
  private readonly deaths = new EntityDeathFx(root => this.post.prepareFade(root), this.surfaceMaterials);
  private fogGrid: Uint8Array | null = null;
  private fogRevision = 0;
  private readonly rally: RallyVisuals;
  private viewerPlayerId = -1;
  private viewerChanged = true;
  private readonly foundations = new BuildingFoundations();
  private readonly buildingFacing: BuildingPlacementFacing;
  private readonly buildGhost: BuildingGhost;
  private readonly gateGhost: GatePlacementGhost;
  private readonly economy: LivingEconomyWorld;
  private wallDefId: string | null = null;
  private previewOrder: string | null = null;
  private visibilityDirty = true;
  private readonly deferredIds = new Set<EntityId>();
  private readonly syncIds = new Set<EntityId>();
  private readonly continuingActors = new Set<EntityId>();
  private hoveredEntityId: EntityId | null = null;
  private lastFrameStart?: number;
  private warming = false;
  private readonly resetFrameClock = () => { this.lastFrameStart = undefined; };
  private readonly shadowMoved = (actor: ShadowActor) => {
    if (!actor.retiring || this.playbackSpeed > 0) this.lighting.invalidateMovingShadows();
  };
  private lastSnapshotTime = performance.now();
  private snapshotIntervalMs = SIM_TICK_MS;
  private lastTick: number | null = null;
  private playbackSpeed = 1;
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly groundNormal = new THREE.Vector3();
  private elapsedSec = 0;
  private pendingGameTime = 0;
  private pendingFrameTime = 0;

  onDepositFeedback?: BattlefieldFeedbackHooks['onDepositFeedback'];
  onWorkTickFeedback?: BattlefieldFeedbackHooks['onWorkTickFeedback'];
  onCombatHitFeedback?: BattlefieldFeedbackHooks['onCombatHitFeedback'];
  onGunpowder?: BattlefieldFeedbackHooks['onGunpowder'];

  constructor(canvas: HTMLCanvasElement, private readonly map: MapDocument,
    private readonly assets: AssetManager, private readonly registry: ContentRegistry) {
    this.buildingFacing = new BuildingPlacementFacing(map.placements, registry.entities);
    // Default-framebuffer samples cannot change after context creation. Low draws here
    // directly; profiles requesting AA resolve the HDR beauty target or use display FXAA.
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    const gl = this.renderer.getContext();
    this.gpuRenderer = readWebGlRenderer(gl);
    this.gpuLabel = shortGpuName(this.gpuRenderer);
    this.renderer.info.autoReset = false;
    resetFrameDiagnostics();
    document.addEventListener('visibilitychange', this.resetFrameClock);
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    this.renderer.localClippingEnabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.04;

    this.scene = new THREE.Scene();
    this.scene.matrixWorldAutoUpdate = false;
    this.scene.matrixAutoUpdate = false;
    this.contacts = new ContactShadows(this.scene);
    this.walls = new WallBatches(this.scene, root => this.post.compileBeauty(root));
    this.villagerBatch = new VillagerAccessoryBatch(this.scene);
    this.lighting = new BattleLighting(this.scene, this.renderer);

    this.cameraRig = new IsometricCameraRig(map.width, map.height, window.innerWidth, window.innerHeight);
    const biome = registry.mapTemplates.get(map.templateId)?.biome;
    this.terrain = buildTerrainRig(map, assets, this.scene.environment, this.renderer.capabilities.getMaxAnisotropy(), biome);
    this.entityFrame = new EntityFrame(this.terrain, this.budget, map);
    this.queuePaths = new QueuePathVisuals(this.scene, this.terrain);
    this.naval = new NavalVisuals(this.scene, this.terrain, map);
    this.budget.update(this.cameraRig.camera, this.fogRevision);
    this.atmosphere = new AtmosphereFx(this.scene, map, this.terrain);
    this.ambience = new LivingAmbience(this.scene, map, this.terrain, biome);
    this.post = new PostFx(this.renderer, this.scene, this.cameraRig.camera, this.cameraRig.target, this.terrain.fogTexture, this.terrain.fullyVisible);
    this.reflections = new RiverReflections(map, this.terrain);
    this.rings = new SelectionRings(this.terrain.terrainMesh, map.width, map.height);
    this.naturalGround = new NaturalGround(this.scene, this.terrain, this.rings);
    this.wallArchers = new WallTopArchers(this.terrain, this.rings);
    this.formationPreview = new FormationPreview(this.scene, this.terrain);
    this.unitRings = new FactionUnitRings(this.scene, this.rings, this.terrain.fogTexture);
    this.pennants = new FactionPennants(this.scene);
    this.fieldRings = new FieldRings(this.scene, this.terrain, registry);
    this.cameraRig.bindTerrain(this.terrain.terrainMesh, this.terrain.getWaterHeightAtWorld, this.terrain.waterMesh);
    this.sceneryFog = new SceneryFog(this.terrain.fogTexture, map.width, map.height, this.terrain.fullyVisible);
    this.scene.add(this.terrain.group);
    this.scenery = new MapScenery(this.scene, map, assets, this.terrain, this.sceneryFog, this.reflections, biome, this.naturalGround);
    this.vfx = new TownVfx(this.scene, this.terrain.fogTexture);
    this.combatJuice = new CombatJuice(this.scene, this.terrain, this.cameraRig, this.vfx, map);
    this.turrets = new TurretVisuals(assets, this.sceneryFog, this.vfx);
    this.feedback = new BattlefieldFeedback({
      map, registry, nodes: this.entityNodes, index: this.index, terrain: this.terrain, camera: this.cameraRig.camera,
      vfx: this.vfx, turrets: this.turrets, combatJuice: this.combatJuice, readability: this.perf.readability, hooks: this,
    });
    this.abilityFx = new AbilityFx(this.scene, this.terrain, this.vfx, (x, z) => addMinimapEdict(this.map, x, z));
    this.evolution = new EvolutionVisuals(registry, assets, this.sceneryFog, this.post, this.vfx);

    this.rally = new RallyVisuals(this.scene, this.terrain, registry, map.width, this.atmosphere);

    this.buildGhost = new BuildingGhost(this.terrain, map, assets, registry);
    this.gateGhost = new GatePlacementGhost(map, this.terrain, assets, registry);
    this.scene.add(this.buildGhost.group, this.gateGhost.group);
    if (!hasSavedGraphicsPreference()) {
      applyAutoGraphicsQuality(detectHardwareQuality(gl, this.gpuRenderer));
    }
    this.activeQuality = getGamePreferences().graphicsQuality;
    this.applyEffectiveQuality(true);
    this.economy = new LivingEconomyWorld(this.scene, this.vfx, object => this.post.compileBeauty(object));
    this.foundations.prewarm(this.sceneryFog, this.terrain, (root, clipped) => this.post.prewarmFoundation(root, clipped));
    this.vfx.prepareBattlePrograms(templates => this.combatPrograms.compile(templates.add(this.combatJuice.craterTemplate),
      object => this.post.compileBeauty(object)));
    this.unsubscribePreferences = subscribeGamePreferences(prefs => {
      if (prefs.graphicsQuality === this.activeQuality) return;
      this.activeQuality = prefs.graphicsQuality;
      this.perf.reset();
      this.applyEffectiveQuality(true);
    });
  }

  get reliefTier(): 0 | 1 | 2 { return this.perf.tier; }

  private applyEffectiveQuality(allowRebuild: boolean): void {
    const profile = resolveQualityProfile(this.activeQuality, this.perf.tier);
    this.post.applyProfile(profile, allowRebuild);
    if (allowRebuild) this.terrain.setLowDetail(this.activeQuality === 'low');
    this.lighting.setShadowConfig(profile.shadowIntervalMs, profile.shadowRadius);
    this.atmosphere.applyQuality(profile.grassScale, profile.motes);
    this.reflections.setCaptureConfig(profile.reflectionsIntervalSec, this.perf.tier === 2 && this.activeQuality !== 'low');
  }

  resize(widthPx: number, heightPx: number): void {
    this.renderer.setSize(widthPx, heightPx, false);
    this.cameraRig.resize(widthPx, heightPx);
    this.post.resize(widthPx, heightPx);
  }

  setPlaybackSpeed(speed: number): void {
    if (this.playbackSpeed === speed) return;
    this.playbackSpeed = speed;
    this.lastSnapshotTime = performance.now();
    this.lastTick = null;
    this.snapshotIntervalMs = SIM_TICK_MS;
    for (const node of this.entityNodes.values()) node.prevPos.copy(node.root.position);
  }

  setHoveredEntity(id: EntityId | null): void {
    if (this.hoveredEntityId === id) return;
    const prev = this.hoveredEntityId === null ? undefined : this.entityNodes.get(this.hoveredEntityId);
    if (prev) prev.hoverRing.visible = false;
    this.hoveredEntityId = id;
    const next = id === null ? undefined : this.entityNodes.get(id);
    if (next) this.entityFrame.showHover(next, this.rings, this.viewerPlayerId, this.index.players);
    this.visibilityDirty = true;
  }

  spawnOrderPulse(wx: number, wz: number, colorHex = 0x48bb78): void {
    this.vfx.spawnOrderPulse(wx, this.terrain.getWaterHeightAtWorld(wx, wz) + 0.08, wz, colorHex);
  }

  updateBuildGhost(tileX: number, tileY: number, tilesX: number, tilesY: number,
    visible: boolean, isValid = true, defId?: string | null, label = ''): void {
    const id = defId === undefined ? game.pendingBuildDefId : defId;
    if (this.wallDefId && visible && id === this.wallDefId) return;
    if (this.wallDefId) this.updateWallGhost([]);
    this.previewOrder = visible && id === game.pendingBuildDefId ? id : null;
    const gate = visible && id && this.registry.entities.get(id)?.footprint.isGate;
    this.gateGhost.group.visible = !!gate;
    this.buildGhost.update(tileX, tileY, tilesX, tilesY, visible && !gate, isValid, id);
    if (gate && id) this.gateGhost.show(id, tileX, tileY, tilesX, tilesY, isValid, label);
    if (visible && id) this.fieldRings.influence('preview', id, tileX + tilesX / 2, tileY + tilesY / 2);
    else this.fieldRings.remove('preview');
  }

  updateWallGhost(cells: ReadonlyArray<{ tileX: number; tileY: number; valid: boolean }>, defId?: string | null): void {
    const id = defId ?? game.pendingBuildDefId ?? 'palisade_wall';
    if (cells.length) {
      this.gateGhost.group.visible = false;
      this.buildGhost.update(0, 0, 1, 1, false, true, null);
      this.fieldRings.remove('preview');
      this.previewOrder = id === game.pendingBuildDefId ? id : null;
    } else if (this.wallDefId) this.previewOrder = null;
    this.wallDefId = cells.length ? id : null;
    this.buildGhost.updateWalls(cells, id);
  }

  private updateInfluence(node: EntityVisualNode, selected: boolean): void {
    if (!node.building) return;
    const { entity, targetPos } = node;
    if (selected && node.fog.state === FogState.VISIBLE) {
      this.fieldRings.influence(entity.id, entity.defId, targetPos.x, targetPos.z);
    } else this.fieldRings.remove(entity.id);
  }

  syncSnapshot(snapshot: ClientBattleSnapshot, selectedIds: ReadonlySet<EntityId>, changes?: SnapshotEntityChanges): void {
    if (snapshot.season !== undefined) (this.seasons ??= new SeasonVisuals(this.scene, this.lighting, this.terrain, this.map)).sync(snapshot);
    else if (this.seasons) { this.seasons.dispose(); this.seasons = undefined; }
    const now = performance.now();
    const ticks = this.lastTick === null ? Math.max(1, this.playbackSpeed) : Math.max(1, snapshot.tick - this.lastTick);
    if (this.lastTick !== null && snapshot.tick > this.lastTick) {
      const arrival = THREE.MathUtils.clamp(now - this.lastSnapshotTime, 15, 200);
      this.snapshotIntervalMs = THREE.MathUtils.lerp(this.snapshotIntervalMs, arrival, 0.35);
    }
    const fresh = snapshot.tick !== this.lastTick;
    this.lastTick = snapshot.tick;
    this.lastSnapshotTime = now;
    const previousFog = this.fogGrid;
    this.fogGrid = snapshot.fogGrid;
    this.viewerChanged = this.viewerPlayerId !== snapshot.viewerPlayerId;
    if (this.viewerChanged || !previousFog) changes = undefined;
    this.viewerPlayerId = snapshot.viewerPlayerId;
    this.evolution.tiers.research(snapshot.players);
    const fogChanged = this.terrain.updateFog(snapshot.fogGrid);
    if (fogChanged) this.fogRevision++;
    this.ambience.syncTown(snapshot);
    this.buildGhost.syncSnapshot(snapshot);
    this.gateGhost.sync(snapshot);
    this.queuePaths.sync(snapshot, selectedIds);
    const playerVisualsChanged = this.index.update(snapshot, this.registry, changes);
    this.vfx.syncProjectiles(snapshot, this.feedback.projectileImpact, this.terrain.getWaterHeightAtWorld);
    this.combatJuice.sync(snapshot);

    this.deferred.begin(snapshot, selectedIds);
    if (!changes || playerVisualsChanged) {
      this.deferredIds.clear();
      for (const e of snapshot.entities) this.syncEntity(e, snapshot, selectedIds, ticks, fresh, false);
      this.visibilityDirty = true;
    } else {
      const ids = this.syncIds;
      ids.clear();
      // Moving actors need a final zero-velocity sample even if the Worker omits them.
      for (const id of this.continuingActors) ids.add(id);
      for (const e of changes.upserts) ids.add(e.id);
      for (const id of this.deferredIds) ids.add(id);
      for (const id of this.entityFrame.markedSelection) if (!selectedIds.has(id)) ids.add(id);
      for (const id of selectedIds) if (!this.entityNodes.get(id)?.selectionRing.visible) ids.add(id);
      if (this.hoveredEntityId !== null) ids.add(this.hoveredEntityId);
      if (fogChanged && previousFog) this.index.addFogChanges(ids, previousFog, snapshot.fogGrid, snapshot.mapWidth);
      for (const id of ids) {
        const e = this.index.entities.get(id);
        if (e) this.syncEntity(e, snapshot, selectedIds, ticks, fresh, false);
      }
    }
    if (this.index.generation === 1) {
      const worker = snapshot.entities.find(e => this.entityNodes.get(e.id)?.villager);
      if (worker) warmGatherPrograms(this.map, worker, this.buildGhost.group, this.assets, this.sceneryFog,
        object => this.post.compileBeauty(object));
    }

    this.feedback.events(snapshot, fresh);
    if (changes) {
      for (const id of changes.removed) this.retireEntity(id, snapshot.fogGrid);
    } else {
      for (const id of this.entityNodes.keys()) if (!this.index.entities.has(id)) this.retireEntity(id, snapshot.fogGrid);
    }
    if (fresh) this.feedback.muzzleFlashes(snapshot, this.naval);
    this.wallArchers.place(this.entityNodes);
    this.vfx.syncTactics(snapshot, this.entityNodes, this.terrain.getWaterHeightAtWorld);
    this.abilityFx.sync(snapshot, this.entityNodes);
    this.rally.sync(selectedIds, this.entityNodes, this.viewerPlayerId, this.index.players);
    this.entityFrame.rememberSelection(selectedIds);
  }

  private retireEntity(id: EntityId, fogGrid: Uint8Array): void {
    this.deferredIds.delete(id);
    this.continuingActors.delete(id);
    const node = this.entityNodes.get(id);
    if (!node) return;
    this.entityNodes.delete(id);
    this.economy?.forget(node);
    this.visibilityDirty = true;
    this.deferred.forget(node);
    this.naval.remove(node.root);
    this.unitRings.remove(node.root);
    this.pennants.remove(node.root);
    this.fieldRings.remove(id);
    this.atmosphere.removeBuilding(id);
    this.reflections.untrack(node.fog);
    const visible = fogGrid[node.fog.tileIndex] === FogState.VISIBLE;
    const reason = visible ? this.index.exits.get(id) : undefined;
    node.groundMarks.visible = false;
    node.root.retiring = true;
    this.ambience.untrack(node.root);
    this.walls.untrack(node.root);
    const death = reason === 'entity_died' && (node.entity.kind === 'unit' || node.motion.isAnimal) ? node.motion.deathClip : undefined;
    if (reason === 'entity_died' && (node.entity.kind === 'unit' || death)) {
      node.root.trackUnitFall(node.model, death);
      this.deaths.startUnit(node.root, node.model, node.motion.mixer, death, node.surface, () => this.releaseNode(node));
    } else if (reason === 'entity_died' && node.building) {
      this.deaths.startBuilding(node.root, node.building, () => this.releaseNode(node));
    } else {
      const stump = reason === 'resource_depleted' ? node.resource?.detachStump(true) : null;
      if (stump) {
        stump.traverse(part => { part.castShadow = false; });
        this.scene.add(stump);
        this.deaths.addStump(stump);
      }
      this.releaseNode(node);
    }
  }

  private readonly syncEntity = (incoming: EntityRenderState, snapshot: ClientBattleSnapshot,
    selectedIds: ReadonlySet<EntityId>, ticks: number, fresh: boolean, queued: boolean): void => {
    const wx = incoming.x / MILLI_TILE;
    const wz = incoming.y / MILLI_TILE;
    const tile = Math.floor(wz) * snapshot.mapWidth + Math.floor(wx);
    const inSight = snapshot.fogGrid[tile] === FogState.VISIBLE;
    let node = this.entityNodes.get(incoming.id);
    this.deferredIds.delete(incoming.id);
    if (!node && !queued && !inSight && !selectedIds.has(incoming.id)) {
      if (snapshot.fogGrid[tile] === FogState.UNEXPLORED) return;
      if (this.deferred.defer(incoming, wx, this.terrain.getHeightAtWorld(wx, wz), wz, this.budget)) {
        this.deferredIds.add(incoming.id);
        return;
      }
    }
    // Keep the last observed age and allegiance when a building or sacred site enters memory.
    const e = !inSight && node && (incoming.kind === 'building' || incoming.defId === 'sacred_site') && incoming.ownerId !== snapshot.viewerPlayerId
      ? node.entity : incoming;
    const owner = e.sacredOwnerId ?? e.waystationOwnerId ?? e.ownerId;
    const index = this.index.players.get(owner)?.colorIndex;
    const color = index === undefined ? undefined : THREE.MathUtils.euclideanModulo(index, TEAM_COLORS.length);
    if (node && node.entity.age !== e.age) this.deferred.watch(node, this.assets, e);
    const replaced = queued || !node || node.factionColorIndex !== color ||
      node.entity.footprintTilesX !== e.footprintTilesX || node.entity.footprintTilesY !== e.footprintTilesY ||
      needsModelSwap(this.assets, node, e);
    if (!replaced && node && node.entity === incoming && !this.viewerChanged &&
        (e.kind === 'building' || e.kind === 'resource' && !node.motion.isAnimal) &&
        node.fog.state === snapshot.fogGrid[tile] && node.selectionRing.visible === selectedIds.has(e.id) &&
        this.hoveredEntityId !== e.id) return;
    let priorTier: number | undefined;
    if (!node || replaced) {
      if (node) {
        if (node.entity.ownerId === e.ownerId && node.entity.defId === e.defId) priorTier = node.evolution?.observedTier;
        this.fieldRings.remove(e.id);
        this.atmosphere.removeBuilding(e.id);
        this.reflections.untrack(node.fog);
        this.releaseNode(node);
      }
      node = this.deferred.takeReplacement() ?? this.createNode(e, color, wx, wz);
      this.entityNodes.set(e.id, node);
      this.deferred.watch(node, this.assets);
      this.scene.add(node.root);
      this.ambience.track(node, this.registry.entities.get(e.defId));
    }
    const wy = node.building ? node.root.position.y
      : node.waterborne ? this.terrain.getWaterHeightAtWorld(wx, wz) : this.terrain.getHeightAtWorld(wx, wz);
    const previousFogState = node.fog.state;
    const wasVisible = previousFogState === FogState.VISIBLE;
    if (node.inView && wasVisible !== inSight) this.lighting.invalidateShadows();
    this.reflections.updateTile(node.fog, tile);
    this.sceneryFog.update(node.fog, snapshot.fogGrid);
    if (node.fog.state === FogState.UNEXPLORED) node.root.visible = false;

    const visible = node.fog.state === FogState.VISIBLE;
    if (visible && e.kind === 'resource') this.naturalGround.harvest(e);
    if (visible && !wasVisible && isTreeResource(e.defId) && !e.resourceFelled)
      this.atmosphere.shadeWoodland(wx, wz, Math.min(2.2, node.cullRadius));
    const previous = node.entity;
    this.feedback.entityDelta(node, e, wx, wy, wz, wasVisible, visible, this.viewerPlayerId);
    node.entity = e;
    if (node.resource) {
      const firstCut = visible && wasVisible && e.resourceFelled && !node.resource.isFelled;
      const worker = firstCut ? snapshot.entities.find(actor =>
        actor.action === 'gathering' && actor.interactTargetId === e.id) : undefined;
      if (node.resource.sync(e, visible, worker)) node.root.invalidateMatrix();
    }
    if (node.building?.sync(e, visible, this.viewerPlayerId)) node.root.invalidateMatrix();
    this.economy?.sync(node);
    if (node.inView && node.villager?.sync(e, visible)) node.root.invalidateMatrix();
    const refitted = node.evolution?.sync(e, visible, e.ownerId === snapshot.viewerPlayerId, priorTier);
    syncWoodland(node, e, snapshot, this.index.players, visible, this.vfx);
    const turretMoved = this.turrets.sync(node, e, snapshot, fresh);
    if (refitted || turretMoved || e.kind === 'resource' && (previous.facingMilliDeg !== e.facingMilliDeg || previous.resourceFelled !== e.resourceFelled)) {
      node.root.invalidateMatrix();
    }
    if (refitted || replaced) {
      if (!replaced) this.reflections.untrack(node.fog);
      this.reflections.track(node.fog);
      this.rigidBatchViews.track(node, this.walls);
    }

    const dx = e.mountedOnWallId === undefined ? wx - node.targetPos.x : 0;
    const dz = e.mountedOnWallId === undefined ? wz - node.targetPos.z : 0;
    const heightChanged = wy !== node.targetPos.y;
    const facing: number | undefined = node.model.userData.gateFacingMilliDeg;
    const pose = facing === undefined || e.facingMilliDeg === facing ? e : { ...e, facingMilliDeg: facing };
    node.motion.sync(pose, dx, dz, ticks, node.resource?.isFelled, visible && (replaced || node.inView));
    node.prevPos.copy(node.root.visible ? node.root.position : node.targetPos);
    node.targetPos.set(wx, wy, wz);
    if (!node.root.visible && !node.building && !node.root.position.equals(node.targetPos)) {
      node.root.position.copy(node.targetPos);
      node.root.invalidateMatrix();
    }
    if (this.index.actors.has(e.id) && (dx || dz || e.action === 'trading' || e.stealthed ||
        (e.mountedOnWallId === undefined && !node.prevPos.equals(node.targetPos)))) this.continuingActors.add(e.id);
    else this.continuingActors.delete(e.id);

    const isSelected = selectedIds.has(e.id);
    this.visibilityDirty ||= replaced || refitted === true || turretMoved || previousFogState !== node.fog.state ||
      node.selectionRing.visible !== isSelected || previous.mountedOnWallId !== e.mountedOnWallId ||
      previous.x !== e.x || previous.y !== e.y || heightChanged ||
      (e.mountedOnWallId === undefined && (node.prevPos.x !== wx || node.prevPos.z !== wz));
    this.wallArchers.observe(node);
    if (e.defId === 'sacred_site') {
      const index = e.sacredOwnerId === undefined ? undefined : this.index.players.get(e.sacredOwnerId)?.colorIndex;
      const color = index === undefined ? undefined : TEAM_COLORS[((index % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length];
      if (visible) this.fieldRings.sacred(e.id, wx, wz, color);
      else this.fieldRings.remove(e.id);
    } else this.updateInfluence(node, isSelected);
    node.selectionRing.visible = isSelected;
    if (this.hoveredEntityId === e.id) this.entityFrame.showHover(node, this.rings, this.viewerPlayerId, this.index.players);
  };

  private releaseNode(node: EntityVisualNode): void {
    this.economy?.forget(node);
    if (node.root.visible && node.fog.state === FogState.VISIBLE) this.lighting.invalidateShadows();
    this.deferred.forget(node);
    this.turrets.release(node);
    this.naval.remove(node.root);
    this.unitRings.remove(node.root);
    this.pennants.remove(node.root);
    this.ambience.untrack(node.root);
    this.walls.untrack(node.root);
    this.contacts.remove(node.root);
    this.naturalGround.remove(node.entity.id);
    node.motion.dispose();
    node.evolution?.dispose();
    node.villager?.dispose();
    node.resource?.dispose();
    node.building?.dispose();
    node.surface.dispose();
    this.foundations.release(node.fog);
    this.assets.releaseFallbackGeometry(node.model);
    node.model.traverse(mesh => { if (isModelSkin(mesh)) mesh.skeleton.dispose(); });
    node.root.removeFromParent();
  }

  private createNode(entity: EntityRenderState, factionColorIndex: number | undefined, wx: number, wz: number,
    registration?: { activate: () => void }): EntityVisualNode {
    const root = new ShadowActor(this.shadowMoved);
    const def = this.registry.entities.get(entity.defId);
    const kind = navalKind(def?.tags);
    const waterborne = kind !== undefined;
    root.position.set(wx, waterborne ? this.terrain.getWaterHeightAtWorld(wx, wz) : this.terrain.getHeightAtWorld(wx, wz), wz);

    const colorIndex = factionColorIndex ?? 0;
    const { group: model, animations } = createEvolutionModel(this.assets, entity, colorIndex);
    const originalChild = model.children[0];
    this.variety.apply(entity, model, def);
    const w = entity.footprintTilesX ?? 1, h = entity.footprintTilesY ?? 1;
    const placementFacing = this.buildingFacing.get(entity, def);
    if (placementFacing !== undefined) model.rotation.y = THREE.MathUtils.degToRad(placementFacing / 1000);
    prepareGateModel(entity.defId, model, w, h);
    if (def?.footprint.isGate) {
      model.rotation.y = w === h ? this.buildGhost.gateYaw(Math.floor(wx - w / 2), Math.floor(wz - h / 2), w, h, entity.ownerId)
        : h > w ? Math.PI / 2 : 0;
      model.userData.gateFacingMilliDeg = Math.round(THREE.MathUtils.radToDeg(model.rotation.y) * 1000);
    }
    const modelBounds = def?.footprint.isGate ? new THREE.Box3().setFromObject(model) : this.budget.modelBounds(model, originalChild);
    // Cull bound actors as a whole so their moving limbs and shadows stay together.
    model.traverse(part => { if (isModelSkin(part)) part.frustumCulled = false; });
    root.add(model);

    const ringRadius =
      entity.kind === 'building'
        ? Math.hypot((entity.footprintTilesX ?? 2) + 0.10, (entity.footprintTilesY ?? 2) + 0.10) * 0.55
        : kind === 'ship' ? Math.max(.65, Math.min(1.45, (modelBounds.max.z - modelBounds.min.z) * .46))
        : entity.kind === 'resource'
          ? 0.62
          : Math.max(0.45, (entity.radiusMilli ?? 300) / MILLI_TILE + 0.16);

    const color = entity.kind === 'unit' ? unitRing : entity.ownerId >= 0 ? teamRings[colorIndex] ?? neutralRing : neutralRing;
    const selectionRing = this.rings.create(ringRadius, color, false, waterborne);
    const hoverRing = this.rings.create(ringRadius, hoverRingColor, true, waterborne);
    if (def?.footprint.isGate && w !== h) {
      selectionRing.scale.set(w * .55, 1, h * .55);
      hoverRing.scale.copy(selectionRing.scale);
    }
    const groundMarks = new THREE.Group();
    const bed = entity.kind === 'resource' && this.naturalGround.add(entity.id, entity.defId, wx, wz,
      modelBounds.max.x-modelBounds.min.x, modelBounds.max.z-modelBounds.min.z);
    const contactShadow = !bed && !waterborne && entity.kind !== 'building' ? this.rings.createContactShadow(ringRadius) : undefined;
    groundMarks.add(selectionRing, hoverRing);
    root.add(groundMarks);
    if (waterborne) this.groundNormal.copy(this.up);
    else this.terrain.getNormalAtWorld(wx, wz, this.groundNormal);
    groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
    groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);

    const modelHeight = Math.max(0.6, modelBounds.max.y - modelBounds.min.y);
    const cullRadius = Math.max(ringRadius, Math.hypot(Math.max(-modelBounds.min.x, modelBounds.max.x),
      Math.max(-modelBounds.min.z, modelBounds.max.z)));
    const placement = def?.footprint.placementRule;
    const foundation = entity.kind === 'building'
      ? this.foundations.place(entity, root, model, groundMarks, this.terrain, placement, placementFacing)
      : undefined;
    const fog = this.sceneryFog.track(foundation?.group ?? model, -1);
    root.fog = fog;
    if (foundation && placement !== 'coastal') this.foundations.blend(fog, foundation.base, root.position.y, this.terrain);
    this.post.tagModel(model, entity, fog);
    const surface = new ScenerySurface(fog, this.surfaceMaterials);
    const resource = ResourceVisual.supports(entity.defId)
      ? new ResourceVisual(entity, root, model, this.assets, this.vfx, surface, this.terrain.getHeightAtWorld, this.budget.frustum) : undefined;
    const building = entity.kind === 'building'
      ? new BuildingLifecycleFx(entity, root, model, modelHeight, this.assets, this.vfx, surface, this.terrain.getHeightAtWorld) : undefined;
    const villager = entity.defId === 'villager' ? new VillagerRoleVisuals(model, this.assets, this.villagerBatch) : undefined;
    const evolution = waterborne ? undefined : this.evolution.attach(entity, model, modelBounds, colorIndex, fog);
    const motion = new LivingMotion(entity, model, animations, def);
    const node: EntityVisualNode = {
      seen: this.index.generation, entity, factionColorIndex, root, model, modelHeight, cullRadius, fog, surface, resource, building, villager, evolution, motion,
      groundMarks, contactShadow, selectionRing, hoverRing, waterborne,
      prevPos: root.position.clone(),
      targetPos: root.position.clone(), normal: this.groundNormal.clone(),
      inView: false, concealed: false,
      get isTranslating() { return motion.isTranslating; },
      get currentYaw() { return motion.currentYaw; },
      workFxTimer: 0.2 + ((entity.id * 0.23) % 0.6),
    };
    const activate = () => {
      if (foundation && placement !== 'coastal') this.atmosphere.addBuilding(entity.id, groundMarks,
        foundation.base, def?.tags.some(tag => tag === 'farm' || tag === 'wall' || tag === 'gate') ?? false);
      if (contactShadow) this.contacts.add(root, groundMarks, contactShadow);
      if (kind) this.naval.track(node, kind, modelBounds);
      if ((entity.kind === 'unit' && factionColorIndex !== undefined) || def?.wildlifeBehavior) {
        const large = def?.tags.includes('siege') || def?.tags.includes('cavalry') || def?.tags.includes('trade');
        this.unitRings.track(node, waterborne ? ringRadius : THREE.MathUtils.clamp(Math.max(ringRadius, cullRadius * .76), .44, large ? 1.18 : .61), waterborne);
      }
      this.pennants.track(node, def);
    };
    if (registration) registration.activate = activate; else activate();
    return node;
  }

  getEntityWorldPosition(id: EntityId): THREE.Vector3 | null {
    const node = this.entityNodes.get(id);
    if (!node || node.fog.state === FogState.UNEXPLORED) return null;
    return (node.root.visible ? node.root.position : node.targetPos).clone();
  }

  renderWorldOverlay(ctx: CanvasRenderingContext2D, viewportRect: DOMRect,
    selectedIds: ReadonlySet<EntityId>, hoverBadge?: HoverBadgeInfo | null): void {
    if (this.warming) return;
    // Snapshots initialize new nodes and setHoveredEntity handles cursor changes.
    // Between snapshots only selection edits can change the remaining markers.
    const previous = this.entityFrame.markedSelection;
    let selectionChanged = previous.length !== selectedIds.size;
    for (const id of previous) {
      if (selectedIds.has(id)) continue;
      selectionChanged = true;
      const node = this.entityNodes.get(id);
      if (!node) continue;
      node.selectionRing.visible = false;
      node.hoverRing.visible = this.hoveredEntityId === id;
      this.updateInfluence(node, false);
    }
    if (selectionChanged) {
      this.visibilityDirty = true;
      for (const id of selectedIds) {
        const node = this.entityNodes.get(id);
        if (!node || node.selectionRing.visible) continue;
        node.selectionRing.visible = true;
        node.hoverRing.visible = false;
        this.updateInfluence(node, true);
      }
      this.entityFrame.rememberSelection(selectedIds);
      this.rally.sync(selectedIds, this.entityNodes, this.viewerPlayerId, this.index.players);
      this.queuePaths.select(selectedIds);
    }
    const drawn = this.visibilityDirty ? this.entityNodes.values() : this.entityFrame.visibleNodes;
    const bars = this.perf.readability.overlays(drawn, selectedIds, this.hoveredEntityId, getGamePreferences().healthBars, this.cameraRig, viewportRect);
    this.vfx.drawOverlay(ctx, viewportRect, this.cameraRig, bars, selectedIds, hoverBadge,
      this.hoveredEntityId, hoverBadge && this.entityNodes.get(hoverBadge.entityId));
    drawPlanningOverlay(ctx, viewportRect, this.cameraRig, this.buildGhost, game.pendingBuildDefId,
      selectedIds, this.index.entities, this.terrain.getWaterHeightAtWorld);
    this.gateGhost.drawLabel(ctx, viewportRect, this.cameraRig);
  }

  async prepareOpening(isCurrent: () => boolean): Promise<void> {
    this.warming = true;
    try {
      warmOpeningCallouts(overlayCtx, this.cameraRig);
      warmFarmPrograms(this.assets, this.sceneryFog, this.surfaceMaterials,
        (object, clipped) => this.post.prewarmFoundation(object, clipped));
      await warmOpeningGpu(this.renderer, this.assets, this.sceneryFog, this.walls, this.shadowPrograms, this.scene,
        object => this.post.compileBeauty(object), isCurrent);
    } finally {
      this.warming = false;
      this.resetFrameClock();
    }
    // Prime real geometry, shadow targets and composer passes before the curtain starts to fade.
    if (isCurrent()) this.renderFrame(0);
  }

  renderFrame(dtSec: number, timings?: WorldFrameTimings): boolean {
    if (this.warming) return false;
    const frameStart = performance.now();
    const realDt = this.lastFrameStart === undefined ? 0 : (frameStart - this.lastFrameStart) / 1000;
    this.lastFrameStart = frameStart;
    if (this.previewOrder && this.previewOrder !== game.pendingBuildDefId) this.updateBuildGhost(0, 0, 1, 1, false);
    this.cameraRig.update(dtSec);
    this.combatJuice.frame(dtSec, dtSec * this.playbackSpeed);
    this.pendingGameTime += dtSec * this.playbackSpeed;
    this.pendingFrameTime += dtSec;
    // The dialog presents a cached field. Advance its poses and effects when that field is drawn again.
    const cachedStart = timings && this.budget.modalOpen ? performance.now() : 0;
    if (this.post.presentCached(this.budget.modalOpen)) {
      if (timings) timings.webGlMs += performance.now() - cachedStart;
      return true;
    }
    const info = this.renderer.info;
    info.reset?.();
    const qualityChanged = this.perf.sample(realDt, !document.hidden && !this.budget.modalOpen, this.entityFrame.visibleUnitCount);
    if (qualityChanged) this.applyEffectiveQuality(false);
    const gameDt = this.pendingGameTime, frameDt = this.pendingFrameTime;
    this.pendingGameTime = this.pendingFrameTime = 0;
    this.elapsedSec += gameDt;
    fogPaletteUniforms.uFogTime.value = (fogPaletteUniforms.uFogTime.value + frameDt) % 3600;
    this.terrain.stepFog(frameDt);
    // An animated fog texture needs uploading, but only a new sight grid changes culling.
    const viewChanged = this.budget.update(this.cameraRig.camera, this.fogRevision, this.perf.tier > 0);
    if (viewChanged) this.terrain.updateView(this.cameraRig.camera);
    if (viewChanged && this.fogGrid) this.scenery.update(this.fogGrid, this.budget.frustum, this.fogRevision);
    if (this.fogGrid) this.naturalGround.update(this.fogGrid, this.budget.frustum, viewChanged);
    if (this.buildGhost.group.visible) this.buildGhost.frame(performance.now() * .001);
    const added = this.deferred.drain(this.assets, this.syncEntity, this.prepareStream);
    // Speculative shader and texture work can consume a full frame during a camera drag.
    const hasBackgroundBudget = !this.cameraRig.hasRecentManualMotion(frameStart);
    const cull = added || viewChanged || qualityChanged || this.visibilityDirty;
    this.visibilityDirty = false;
    this.seasons?.frame(frameDt, this.cameraRig);
    this.terrain.updateWater(this.elapsedSec);
    this.atmosphere.frame(this.elapsedSec, this.cameraRig.target, this.budget.frustum, viewChanged, this.fogGrid, this.fogRevision);
    if (this.fogGrid) this.deaths.update(gameDt, this.fogGrid, this.map.width);
    const entityStart = performance.now();
    const alpha = THREE.MathUtils.clamp((entityStart - this.lastSnapshotTime) / this.snapshotIntervalMs, 0, 1);
    this.entityFrame.begin(alpha, this.elapsedSec, frameDt, gameDt, cull, this.seasons, this.perf.tier);
    const nodes = this.entityFrame.nodes(this.entityNodes);
    if (cull) this.scene.userData.visibleUnitCount = this.entityFrame.visibleUnitCount;
    this.perf.readability.begin(this.entityFrame.visibleUnitCount);
    for (const node of nodes) {
      const entered = !node.inView;
      const contactOnly = node.root.contactShadowOnly;
      if (this.entityFrame.update(node) && this.perf.readability.emit()) this.feedback.footstep(node, this.seasons?.iceCover ?? 0);
      if (this.rigidBatchViews.changed(node, contactOnly)) this.rigidBatchViews.track(node, this.walls);
      if (entered && node.inView) {
        this.deferred.entered(node, this.assets);
        if (node.villager || node.motion.isAnimal) this.continuingActors.add(node.entity.id);
      }
      if (gameDt > 0 && node.inView && node.fog.state === FogState.VISIBLE &&
          !node.waterborne && node.entity.kind === 'unit' && !node.isTranslating) this.feedback.work(node, gameDt, this.viewerPlayerId);
    }
    if (timings) timings.entityMs += performance.now() - entityStart;
    this.naval.frame(this.elapsedSec, gameDt);
    this.economy?.frame(gameDt);
    this.abilityFx.update(gameDt);
    this.vfx.update(gameDt, frameDt);
    // Propagate the animated bones once, before filling rigid instance transforms and any field pass.
    const matrixStart = timings ? performance.now() : 0;
    updateBattlefieldMatrices(this.scene);
    if (timings) timings.matrixMs += performance.now() - matrixStart;
    this.lighting.frame(this.cameraRig.camera, this.cameraRig.target, this.entityFrame.visibleUnitCount);
    if (this.fogGrid) this.ambience.frame(this.elapsedSec, this.fogGrid, this.budget.frustum);
    this.contacts.frame();
    this.unitRings.frame(gameDt);
    this.pennants.frame(this.elapsedSec);
    const batchStart = timings ? performance.now() : 0;
    this.villagerBatch.frame();
    this.walls.frame(this.budget.frustum, viewChanged,
      viewChanged || this.walls.needsViewRefresh ? this.entityFrame.visibleNodes : undefined);
    const webGlStart = performance.now();
    if (timings) timings.batchMs += webGlStart - batchStart;
    this.reflections.render(this.renderer, this.cameraRig.camera, webGlStart * 0.001, this.fogRevision);
    this.walls.renderCompacted(this.entityFrame.visibleNodes, this.drawBattlefield, this.renderer.shadowMap);
    if (timings) timings.webGlMs += performance.now() - webGlStart;
    const deadline = this.budget.uploadDeadline(this.cameraRig.target, frameStart, Math.max(realDt, dtSec));
    const streamPending = this.assets.flushStreamTexture?.(this.renderer,
      added ? 0 : Math.min(frameStart + 12, performance.now() + 1.4));
    if (!added && !streamPending && hasBackgroundBudget && deadline > performance.now()) {
      this.assets.warmupTextures(this.renderer, 1, deadline);
    }
    if (!document.hidden && !this.budget.modalOpen && info.render) recordPresentedFrame(realDt * 1000, info.render.calls, info.render.triangles);
    return true;
  }

  private readonly drawBattlefield = () => this.post.render();

  updateFormationPreview(start?: { x: number; z: number }, end?: { x: number; z: number }, count?: number): void {
    this.formationPreview.update(start, end, count);
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    document.removeEventListener('visibilitychange', this.resetFrameClock);
    this.assets.cancelPendingModels();
    this.unsubscribePreferences();
    this.deaths.dispose();
    this.deferred.dispose();
    for (const node of this.entityNodes.values()) this.releaseNode(node);
    this.entityNodes.clear();
    this.entityFrame.clear();
    ResourceVisual.disposeShared(this.vfx);
    const disposables = [
      this.formationPreview, this.combatJuice, this.seasons, this.queuePaths, this.rally, this.abilityFx, this.economy,
      this.surfaceMaterials, this.naval, this.evolution, this.scenery, this.reflections,
      this.villagerBatch, this.walls, this.combatPrograms, this.shadowPrograms, this.contacts, this.naturalGround, this.unitRings, this.pennants, this.turrets,
      this.atmosphere, this.post, this.sceneryFog, this.ambience, this.variety, this.buildGhost, this.gateGhost,
      this.fieldRings, this.foundations, this.rings, this.vfx, this.lighting, this.terrain, this.renderer,
    ];
    for (const item of disposables) item?.dispose();
  }
}

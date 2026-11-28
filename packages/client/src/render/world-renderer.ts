import * as THREE from 'three';
import { FogState, MILLI_TILE, SIM_TICK_MS, TEAM_COLORS, type EntityId, type EntityRenderState,
  type MapDocument, type RenderSnapshot, type ResourceType } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { game } from '../app/game-state.js';
import { applyAutoGraphicsQuality, getGamePreferences, hasSavedGraphicsPreference, subscribeGamePreferences } from '../app/game-preferences.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelSkin } from '../assets/model-nodes.js';
import type { GunpowderSound } from '../audio/sound-engine.js';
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
import { RallyVisuals } from './rally-visuals.js';
import { QueuePathVisuals } from './queue-path-visuals.js';
import { RiverReflections } from './river-reflections.js';
import { ResourceVisual } from './resource-visuals.js';
import { EvolutionVisuals } from './evolution-visuals.js';
import { createEvolutionModel, needsModelSwap } from './evolution-model.js';
import { LivingMotion } from './living-motion.js';
import { NavalVisuals, navalKind } from './naval-visuals.js';
import { BuildingFoundations, BuildingLifecycleFx, prepareGateModel } from './building-lifecycle-fx.js';
import { BuildingGhost } from './build-ghost.js';
import { addMinimapEdict, addMinimapFlare } from './minimap.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';
import { EntityDeathFx } from './entity-death-fx.js';
import { ScenerySurface } from './scenery-surface.js';
import { SurfaceMaterialPool } from './surface-material-pool.js';
import { AtmosphereFx, FieldRings } from './atmosphere-fx.js';
import { PostFx } from './post-fx.js';
import { detectHardwareQuality, PerfGovernor, recordPresentedFrame, resetFrameDiagnostics, resolveQualityProfile, type GraphicsQuality } from './perf-governor.js';
import { DeferredVisuals, RenderBudget, ShadowActor } from './render-budget.js';
import { ContactShadows } from './ground-instances.js';
import { FactionUnitRings } from './faction-readability.js';
import { FactionPennants } from './faction-pennants.js';
import { WallBatches } from './wall-batches.js';
import { SnapshotVisualIndex } from './snapshot-visual-index.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { EntityFrame } from './entity-frame.js';
import { syncWoodland } from './woodland-visuals.js';
import { SeasonVisuals } from './season-visuals.js';
import { TurretVisuals } from './turret-visuals.js';
import { CombatJuice } from './combat-juice.js';
import { FormationPreview } from './formation-preview.js';
import { WallTopArchers } from './wall-top-archers.js';

export type { HoverBadgeInfo } from './vfx-system.js';

const RESOURCE_LABEL_META: Record<ResourceType, { zh: string; color: string }> = {
  food: { zh: '食物', color: '#e2b87a' }, wood: { zh: '木材', color: '#d99b66' },
  gold: { zh: '黄金', color: '#fde047' }, stone: { zh: '石材', color: '#e2e8f0' },
};

const parchment = new THREE.Color('#f9edc8');
const neutralRing = new THREE.Color('#e4c281'), unitRing = new THREE.Color('#f4d48a'), hoverRingColor = new THREE.Color(0xc4d0b0);
const teamRings = TEAM_COLORS.map(color => new THREE.Color(color).lerp(parchment, .55));

export class WorldRenderer {
  readonly renderer: THREE.WebGLRenderer;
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
  private readonly soundPoint = new THREE.Vector3();
  private readonly flareColor = new THREE.Color();
  private readonly budget = new RenderBudget();
  private readonly deferred = new DeferredVisuals();
  private readonly prepareStream = (old: EntityVisualNode) => {
    const e = old.entity, registration = { activate: () => {} };
    const node = this.createNode(e, old.factionColorIndex, e.x / MILLI_TILE, e.y / MILLI_TILE, registration);
    const linked = this.post.prepareStream(node.root), uploaded = this.assets.prepareStreamTextures(node.model, this.renderer);
    return { node, activate: registration.activate, ready: () => linked() && uploaded(), cancel: () => this.releaseNode(node) };
  };
  private readonly entityFrame: EntityFrame;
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
  private readonly buildGhost: BuildingGhost;
  private wallDefId: string | null = null;
  private previewOrder: string | null = null;
  private culledGeneration = -1;
  private hoveredEntityId: EntityId | null = null;
  private lastFrameStart?: number;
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

  onDepositFeedback?: (resource: ResourceType, amount: number) => void;
  onWorkTickFeedback?: (kind: 'wood' | 'mine' | 'food' | 'build') => void;
  onCombatHitFeedback?: (kind: 'sword' | 'arrow' | 'siege') => void;
  onGunpowder?: (kind: GunpowderSound) => void;

  constructor(canvas: HTMLCanvasElement, private readonly map: MapDocument,
    private readonly assets: AssetManager, private readonly registry: ContentRegistry) {
    // Default-framebuffer samples cannot change after context creation. Low draws here
    // directly; profiles requesting AA resolve the HDR beauty target or use display FXAA.
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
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
    this.abilityFx = new AbilityFx(this.scene, this.terrain, this.vfx, (x, z) => addMinimapEdict(this.map, x, z));
    this.evolution = new EvolutionVisuals(registry, assets, this.sceneryFog, this.post, this.vfx);

    this.rally = new RallyVisuals(this.scene, this.terrain, registry, map.width, this.atmosphere);

    this.buildGhost = new BuildingGhost(this.terrain, map, assets, registry);
    this.scene.add(this.buildGhost.group);
    if (!hasSavedGraphicsPreference()) {
      applyAutoGraphicsQuality(detectHardwareQuality(this.renderer.getContext()));
    }
    this.activeQuality = getGamePreferences().graphicsQuality;
    this.applyEffectiveQuality(true);
    this.foundations.prewarm(this.sceneryFog, this.terrain, (root, clipped) => this.post.prewarmFoundation(root, clipped));
    this.vfx.prepareBattlePrograms(templates => this.post.compileBeauty(templates.add(this.combatJuice.craterTemplate)));
    this.unsubscribePreferences = subscribeGamePreferences(prefs => {
      if (prefs.graphicsQuality === this.activeQuality) return;
      this.activeQuality = prefs.graphicsQuality;
      this.perf.reset();
      this.applyEffectiveQuality(true);
    });
  }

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
  }

  spawnOrderPulse(wx: number, wz: number, colorHex = 0x48bb78): void {
    this.vfx.spawnOrderPulse(wx, this.terrain.getWaterHeightAtWorld(wx, wz) + 0.08, wz, colorHex);
  }

  updateBuildGhost(tileX: number, tileY: number, tilesX: number, tilesY: number,
    visible: boolean, isValid = true, defId?: string | null): void {
    const id = defId === undefined ? game.pendingBuildDefId : defId;
    if (this.wallDefId && visible && id === this.wallDefId) return;
    if (this.wallDefId) this.updateWallGhost([]);
    this.previewOrder = visible && id === game.pendingBuildDefId ? id : null;
    this.buildGhost.update(tileX, tileY, tilesX, tilesY, visible, isValid, id);
    if (visible && id) this.fieldRings.influence('preview', id, tileX + tilesX / 2, tileY + tilesY / 2);
    else this.fieldRings.remove('preview');
  }

  updateWallGhost(cells: ReadonlyArray<{ tileX: number; tileY: number; valid: boolean }>, defId?: string | null): void {
    const id = defId ?? game.pendingBuildDefId ?? 'palisade_wall';
    if (cells.length) {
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

  syncSnapshot(snapshot: ClientBattleSnapshot, selectedIds: ReadonlySet<EntityId>): void {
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
    this.fogGrid = snapshot.fogGrid;
    this.viewerChanged = this.viewerPlayerId !== snapshot.viewerPlayerId;
    this.viewerPlayerId = snapshot.viewerPlayerId;
    this.evolution.tiers.research(snapshot.players);
    if (this.terrain.updateFog(snapshot.fogGrid)) this.fogRevision++;
    this.buildGhost.syncSnapshot(snapshot);
    this.queuePaths.sync(snapshot, selectedIds);
    this.index.update(snapshot, this.registry);
    this.vfx.syncProjectiles(snapshot, this.projectileImpact, this.terrain.getWaterHeightAtWorld);
    this.combatJuice.sync(snapshot);

    this.deferred.begin(snapshot, selectedIds);
    for (const e of snapshot.entities) this.syncEntity(e, snapshot, selectedIds, ticks, fresh, false);

    for (const event of snapshot.events) {
      if (fresh && event.type === 'entity_died' && snapshot.detonatedIds?.has(event.entityId))
        this.selfDestructBlast(event);
      if (event.type === 'map_flare') {
        const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
        const color = TEAM_COLORS[this.index.players.get(event.playerId)?.colorIndex ?? 0] ?? '#e4c281';
        const y = this.terrain.getWaterHeightAtWorld(x, z);
        this.vfx.spawnMapFlare(x, y, z, this.flareColor.set(color).getHex());
        addMinimapFlare(this.map, x, z, color);
      } else if (event.type === 'tribute_sent' && (event.fromPlayerId === snapshot.viewerPlayerId || event.toPlayerId === snapshot.viewerPlayerId)) {
        const center = snapshot.entities.find(e => e.ownerId === snapshot.viewerPlayerId && e.defId === 'town_center');
        const node = center && this.entityNodes.get(center.id);
        if (node?.fog.state === FogState.VISIBLE) this.vfx.spawnTradeCoins(node.targetPos.x, node.targetPos.y + node.modelHeight * 0.7, node.targetPos.z);
      }
    }
    for (const node of this.entityNodes.values()) {
      if (node.seen === this.index.generation) continue;
      const id = node.entity.id;
      this.entityNodes.delete(id);
      this.naval.remove(node.root);
      this.unitRings.remove(node.root);
      this.pennants.remove(node.root);
      this.fieldRings.remove(id);
      this.atmosphere.removeBuilding(id);
      this.reflections.untrack(node.fog);
      const visible = snapshot.fogGrid[node.fog.tileIndex] === FogState.VISIBLE;
      const reason = visible ? this.index.exits.get(id) : undefined;
      node.groundMarks.visible = false;
      node.root.retiring = true;
      this.ambience.untrack(node.root);
      this.walls.untrack(node.root);
      const death = reason === 'entity_died' && (node.entity.kind === 'unit' || node.motion.isAnimal) ? node.motion.deathClip : undefined;
      if (reason === 'entity_died' && (node.entity.kind === 'unit' || death)) {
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
    if (fresh && snapshot.muzzleFlashes) {
      for (const flash of snapshot.muzzleFlashes) {
        const x = flash.x / MILLI_TILE, z = flash.y / MILLI_TILE;
        const source = this.entityNodes.get(flash.sourceId);
        const ship = flash.kind === 'ship', height = source?.modelHeight ?? 1;
        const surface = ship ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        const y = surface + height * (ship ? .28 : flash.kind === 'cannon' ? .52 : .67);
        if (flash.kind === 'matchlock') {
          this.vfx.spawnMatchlock(x, y, z, flash.yaw);
          this.gunpowderSound('matchlock', x, y, z);
        } else {
          this.vfx.spawnCannonVolley(x, y, z, flash.yaw, flash.rounds, source?.cullRadius ?? .8,
            ship ? source?.currentYaw : undefined, source?.model);
        }
        if (ship && source) this.naval.recoil?.(source.root, Math.min(1.4, .7 + flash.rounds * .2));
        if (source?.inView) source.motion.strike();
      }
    }
    this.wallArchers.place(this.entityNodes);
    this.vfx.syncTactics(snapshot, this.entityNodes, this.terrain.getWaterHeightAtWorld);
    this.abilityFx.sync(snapshot, this.entityNodes);
    this.rally.sync(selectedIds, this.entityNodes, this.viewerPlayerId, this.index.players);
    this.entityFrame.rememberSelection(selectedIds);
  }

  private readonly syncEntity = (incoming: EntityRenderState, snapshot: ClientBattleSnapshot,
    selectedIds: ReadonlySet<EntityId>, ticks: number, fresh: boolean, queued: boolean): void => {
    const wx = incoming.x / MILLI_TILE;
    const wz = incoming.y / MILLI_TILE;
    const tile = Math.floor(wz) * snapshot.mapWidth + Math.floor(wx);
    const inSight = snapshot.fogGrid[tile] === FogState.VISIBLE;
    let node = this.entityNodes.get(incoming.id);
    if (!node && !queued && !inSight && !selectedIds.has(incoming.id) && (snapshot.fogGrid[tile] === FogState.UNEXPLORED ||
        this.deferred.defer(incoming, wx, this.terrain.getHeightAtWorld(wx, wz), wz, this.budget))) return;
    // Keep the last observed age and allegiance when a building or sacred site enters memory.
    const e = !inSight && node && (incoming.kind === 'building' || incoming.defId === 'sacred_site') && incoming.ownerId !== snapshot.viewerPlayerId
      ? node.entity : incoming;
    const owner = e.sacredOwnerId ?? e.waystationOwnerId ?? e.ownerId;
    const index = this.index.players.get(owner)?.colorIndex;
    const color = index === undefined ? undefined : THREE.MathUtils.euclideanModulo(index, TEAM_COLORS.length);
    if (node && node.entity.age !== e.age) this.deferred.watch(node, this.assets, e);
    const replaced = queued || !node || node.factionColorIndex !== color || needsModelSwap(this.assets, node, e);
    if (!replaced && node && node.entity === incoming && !this.viewerChanged &&
        (e.kind === 'building' || e.kind === 'resource' && !node.motion.isAnimal) &&
        node.fog.state === snapshot.fogGrid[tile] && node.selectionRing.visible === selectedIds.has(e.id) &&
        this.hoveredEntityId !== e.id) {
      node.seen = this.index.generation;
      return;
    }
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
      this.ambience.track(node);
    }
    node.seen = this.index.generation;

    const wy = node.building ? node.root.position.y
      : node.waterborne ? this.terrain.getWaterHeightAtWorld(wx, wz) : this.terrain.getHeightAtWorld(wx, wz);
    const wasVisible = node.fog.state === FogState.VISIBLE;
    if (node.inView && wasVisible !== inSight) this.lighting.invalidateShadows();
    this.reflections.updateTile(node.fog, tile);
    this.sceneryFog.update(node.fog, snapshot.fogGrid);
    if (node.fog.state === FogState.UNEXPLORED) node.root.visible = false;

    const visible = node.fog.state === FogState.VISIBLE;
    if (visible && e.kind === 'resource') this.naturalGround.harvest(e);
    if (visible && !wasVisible && isTreeResource(e.defId) && !e.resourceFelled)
      this.atmosphere.shadeWoodland(wx, wz, Math.min(2.2, node.cullRadius));
    const previous = node.entity;
    const amount = previous.carryAmount ?? 0;
    if (visible && e.ownerId === this.viewerPlayerId && previous.action === 'returning' && amount > 0 && !e.carryAmount && previous.carryType) {
      const meta = RESOURCE_LABEL_META[previous.carryType];
      this.vfx.spawnFloatingLabel(wx, wy + 1.1, wz, `+${amount} ${meta.zh}`, meta.color, 'deposit');
      this.onDepositFeedback?.(previous.carryType, amount);
    }
    if (wasVisible && visible && (e.kind !== 'resource' || node.motion.isAnimal && !e.resourceFelled) && e.hp < previous.hp && e.hp > 0) {
      node.surface.hit();
      node.motion.flinch(THREE.MathUtils.clamp(.45 + 2 * (previous.hp - e.hp) / e.maxHp, .45, 1.15));
      const radius = Math.max(0.85, (e.footprintTilesX ?? 1) / 2, (e.footprintTilesY ?? 1) / 2);
      if (!this.index.hasImpact(wx, wz, radius) && this.perf.readability.emit()) {
        this.vfx.spawnCombatHit(wx, wy + Math.min(0.65, node.modelHeight / 2), wz, 'sword');
        this.onCombatHitFeedback?.('sword');
      }
    }
    if (e.action === 'trading' && visible) {
      if (this.index.tradeStop(node, e, this.registry)) this.vfx.spawnTradeCoins(wx, wy + .35, wz);
    }
    else if (previous.action === 'trading' && e.action !== 'trading') {
      node.tradeHome = undefined;
      node.tradeOnReturn = false;
    }
    node.entity = e;
    if (node.resource) {
      const firstCut = visible && wasVisible && e.resourceFelled && !node.resource.isFelled;
      const worker = firstCut ? snapshot.entities.find(actor =>
        actor.action === 'gathering' && actor.interactTargetId === e.id) : undefined;
      if (node.resource.sync(e, visible, worker)) node.root.invalidateMatrix();
    }
    if (node.building?.sync(e, visible, this.viewerPlayerId)) node.root.invalidateMatrix();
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
      this.walls.track(node);
    }

    const dx = e.mountedOnWallId === undefined ? wx - node.targetPos.x : 0;
    const dz = e.mountedOnWallId === undefined ? wz - node.targetPos.z : 0;
    node.motion.sync(e, dx, dz, ticks, node.resource?.isFelled, visible && (replaced || node.inView));
    node.prevPos.copy(node.root.visible ? node.root.position : node.targetPos);
    node.targetPos.set(wx, wy, wz);
    if (!node.root.visible && !node.building && !node.root.position.equals(node.targetPos)) {
      node.root.position.copy(node.targetPos);
      node.root.invalidateMatrix();
    }

    const isSelected = selectedIds.has(e.id);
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

  private readonly projectileImpact = (x: number, z: number, kind: 'arrow' | 'siege' | 'cannonball' | 'fire_stream'): void => {
    this.index.impacts.push(x, z);
    const tile = this.map.terrain[Math.floor(z) * this.map.width + Math.floor(x)];
    const y = this.terrain.getWaterHeightAtWorld(x, z);
    if ((kind === 'fire_stream' || kind === 'cannonball') && (tile === 'deep_water' || tile === 'shallow_water')) {
      this.vfx.naval.impact(x, y, z, kind);
      if (kind === 'cannonball') this.vfx.spawnSmokePuff(x, y + .22, z, 'powder');
      this.gunpowderSound(kind === 'fire_stream' ? 'greek_fire' : 'water_hit', x, y, z);
      return;
    }
    if (kind === 'fire_stream') {
      this.turrets.impact(x, y, z);
      this.vfx.naval.landFire(x, y, z);
      this.gunpowderSound('greek_fire', x, y, z);
      return;
    }
    if (kind === 'cannonball' || kind === 'siege') this.combatJuice.impact(x, z, kind);
    const normal = kind === 'cannonball' ? this.terrain.getNormalAtWorld(x, z, this.groundNormal) : undefined;
    this.vfx.spawnCombatHit(x, y + .21, z, kind, normal);
    this.onCombatHitFeedback?.(kind === 'cannonball' ? 'siege' : kind);
  };

  private gunpowderSound(kind: GunpowderSound, x: number, y: number, z: number): void {
    const point = this.soundPoint.set(x,y,z).project(this.cameraRig.camera);
    if (Math.abs(point.x) <= 1 && Math.abs(point.y) <= 1 && Math.abs(point.z) <= 1) this.onGunpowder?.(kind);
  }

  private selfDestructBlast(event: Extract<RenderSnapshot['events'][number], {type:'entity_died'}>): void {
    const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE, y = this.terrain.getWaterHeightAtWorld(x,z);
    if (event.defId === 'demolition_raft') {
      this.vfx.naval.raftBlast(x, y, z);
      this.gunpowderSound('raft_blast', x, y, z);
      return;
    }
    this.vfx.spawnPetardBlast(x,y,z,this.terrain.getNormalAtWorld(x,z,this.groundNormal));
    this.gunpowderSound('petard', x,y,z);
  }

  private releaseNode(node: EntityVisualNode): void {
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
    prepareGateModel(entity.defId, model);
    if (def?.footprint.isGate) {
      const w = entity.footprintTilesX ?? 1, h = entity.footprintTilesY ?? 1;
      model.rotation.y = this.buildGhost.gateYaw(Math.floor(wx - w / 2), Math.floor(wz - h / 2), w, h, entity.ownerId);
    }
    const modelBounds = this.budget.modelBounds(model, originalChild);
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
    const foundation = entity.kind === 'building' ? this.foundations.place(entity, root, model, groundMarks, this.terrain, placement) : undefined;
    const fog = this.sceneryFog.track(foundation?.group ?? model, -1);
    root.fog = fog;
    if (foundation && placement !== 'coastal') this.foundations.blend(fog, foundation.base, root.position.y, this.terrain);
    this.post.tagModel(model, entity, fog);
    const surface = new ScenerySurface(fog, this.surfaceMaterials);
    const resource = ResourceVisual.supports(entity.defId)
      ? new ResourceVisual(entity, root, model, this.assets, this.vfx, surface, this.terrain.getHeightAtWorld, this.budget.frustum) : undefined;
    const building = entity.kind === 'building'
      ? new BuildingLifecycleFx(entity, root, model, modelHeight, this.assets, this.vfx, surface) : undefined;
    const villager = entity.defId === 'villager' ? new VillagerRoleVisuals(model, this.assets) : undefined;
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
    const drawn = this.culledGeneration === this.index.generation ? this.entityFrame.visibleNodes : this.entityNodes.values();
    const bars = this.perf.readability.overlays(drawn, selectedIds, this.hoveredEntityId, getGamePreferences().healthBars, this.cameraRig, viewportRect);
    this.vfx.drawOverlay(ctx, viewportRect, this.cameraRig, bars, selectedIds, hoverBadge,
      this.hoveredEntityId, hoverBadge && this.entityNodes.get(hoverBadge.entityId));
  }

  private spawnFootstep(node: EntityVisualNode): void {
    const x = node.root.position.x - Math.sin(node.currentYaw) * 0.14;
    const z = node.root.position.z - Math.cos(node.currentYaw) * 0.14;
    const tile = Math.floor(z) * this.map.width + Math.floor(x);
    const shallow = this.map.terrain[tile] === 'shallow_water' || !!node.onIce;
    const water = shallow && (this.seasons?.iceCover ?? 0) < .6;
    const ground = shallow ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
    const heavy = node.entity.chargeReady || (node.entity.garrisonCount ?? 0) > 0;
    this.vfx.spawnFootstep(x, ground, z, water, node.currentYaw, heavy);
  }

  private updateWorkFx(node: EntityVisualNode, dt: number): void {
    const { action, interactTargetId, carryType, ownerId } = node.entity;
    if (action !== 'building' && action !== 'repairing' && action !== 'gathering') return;
    node.workFxTimer -= dt;
    if (node.workFxTimer > 0) return;
    node.workFxTimer = 0.82;
    const target = interactTargetId !== undefined ? this.entityNodes.get(interactTargetId) : undefined;
    const resource = (target && this.registry.entities.get(target.entity.defId)?.resourceNode?.resourceType) ?? carryType;
    if (action === 'gathering' && !resource && !target?.resource) return;
    node.motion.strike();
    const { x, y, z } = node.root.position;
    const reachX = Math.sin(node.currentYaw) * 0.42, reachZ = Math.cos(node.currentYaw) * 0.42;
    const kind = action === 'building' ? 'build' : action === 'repairing' ? 'repair'
      : resource === 'wood' || resource === 'food' ? resource : 'mine';
    if (action === 'gathering' && target?.resource && target.fog.state === FogState.VISIBLE) {
      target.resource.hit(node.root.position);
    } else if (this.perf.readability.emit()) {
      this.vfx.spawnWorkBurst(x + reachX, y + 0.35, z + reachZ, kind);
    }
    if (ownerId === this.viewerPlayerId) this.onWorkTickFeedback?.(kind === 'repair' ? 'build' : kind);
  }

  renderFrame(dtSec: number): void {
    const frameStart = performance.now();
    const realDt = this.lastFrameStart === undefined ? 0 : (frameStart - this.lastFrameStart) / 1000;
    this.lastFrameStart = frameStart;
    if (this.previewOrder && this.previewOrder !== game.pendingBuildDefId) this.updateBuildGhost(0, 0, 1, 1, false);
    this.cameraRig.update(dtSec);
    this.combatJuice.frame(dtSec, dtSec * this.playbackSpeed);
    this.pendingGameTime += dtSec * this.playbackSpeed;
    this.pendingFrameTime += dtSec;
    // The dialog presents a cached field. Advance its poses and effects when that field is drawn again.
    if (this.post.presentCached(this.budget.modalOpen)) return;
    const info = this.renderer.info;
    info.reset?.();
    if (this.perf.sample(realDt, !document.hidden && !this.budget.modalOpen)) this.applyEffectiveQuality(false);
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
    const cull = added || viewChanged || this.culledGeneration !== this.index.generation;
    this.culledGeneration = this.index.generation;
    this.seasons?.frame(frameDt, this.cameraRig);
    this.terrain.updateWater(this.elapsedSec);
    this.atmosphere.frame(this.elapsedSec, this.cameraRig.target, this.budget.frustum, viewChanged, this.fogGrid, this.fogRevision);
    if (this.fogGrid) this.deaths.update(gameDt, this.fogGrid, this.map.width);
    const alpha = THREE.MathUtils.clamp((performance.now() - this.lastSnapshotTime) / this.snapshotIntervalMs, 0, 1);
    this.entityFrame.begin(alpha, this.elapsedSec, frameDt, gameDt, cull, this.seasons, this.perf.tier);
    const nodes = this.entityFrame.nodes(this.entityNodes);
    this.perf.readability.begin(this.entityFrame.visibleUnitCount);
    for (const node of nodes) {
      const entered = !node.inView;
      if (this.entityFrame.update(node) && this.perf.readability.emit()) this.spawnFootstep(node);
      if (entered && node.inView) this.deferred.entered(node, this.assets);
      if (gameDt > 0 && node.inView && node.fog.state === FogState.VISIBLE &&
          !node.waterborne && node.entity.kind === 'unit' && !node.isTranslating) this.updateWorkFx(node, gameDt);
    }
    this.naval.frame(this.elapsedSec, gameDt);
    this.abilityFx.update(gameDt);
    this.vfx.update(gameDt, frameDt);
    // Propagate the animated bones once, before filling rigid instance transforms and any field pass.
    this.scene.updateMatrixWorld();
    this.lighting.frame(this.cameraRig.camera, this.cameraRig.target);
    if (this.fogGrid) this.ambience.frame(this.elapsedSec, this.fogGrid, this.budget.frustum);
    this.contacts.frame();
    this.unitRings.frame(gameDt);
    this.pennants.frame(this.elapsedSec);
    this.walls.frame(this.budget.frustum, viewChanged);
    this.reflections.render(this.renderer, this.cameraRig.camera, performance.now() * 0.001, this.fogRevision);
    this.post.render();
    const deadline = this.budget.uploadDeadline(this.cameraRig.target, frameStart, Math.max(realDt, dtSec));
    const streamPending = this.assets.flushStreamTexture?.(this.renderer,
      added ? 0 : Math.min(frameStart + 12, performance.now() + 1.4));
    if (!added && !streamPending && deadline > performance.now()) this.assets.warmupTextures(this.renderer, 1, deadline);
    if (!document.hidden && !this.budget.modalOpen && info.render) recordPresentedFrame(realDt * 1000, info.render.calls, info.render.triangles);
  }

  updateFormationPreview(start?: { x: number; z: number }, end?: { x: number; z: number }, count?: number): void {
    this.formationPreview.update(start, end, count);
  }

  dispose(): void {
    document.removeEventListener('visibilitychange', this.resetFrameClock);
    this.assets.cancelPendingModels();
    this.unsubscribePreferences();
    for (const node of this.entityNodes.values()) this.releaseNode(node);
    this.entityNodes.clear();
    this.entityFrame.clear();
    ResourceVisual.disposeShared(this.vfx);
    const disposables = [
      this.formationPreview, this.combatJuice, this.seasons, this.queuePaths, this.rally, this.abilityFx,
      this.deaths, this.surfaceMaterials, this.naval, this.evolution, this.scenery, this.reflections,
      this.walls, this.contacts, this.naturalGround, this.unitRings, this.pennants, this.turrets,
      this.atmosphere, this.post, this.sceneryFog, this.ambience, this.variety, this.buildGhost,
      this.fieldRings, this.foundations, this.rings, this.vfx, this.lighting, this.terrain, this.renderer,
    ];
    for (const item of disposables) item?.dispose();
  }
}

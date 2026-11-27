import * as THREE from 'three';
import {
  FogState,
  MILLI_TILE,
  SIM_TICK_MS,
  TEAM_COLORS,
  type EntityId,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type ResourceType,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { game } from '../app/game-state.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';
import type { VfxSystem, HoverBadgeInfo } from './vfx-system.js';
import { EntityVariety } from './entity-variety.js';
import { LivingAmbience, TownVfx } from './living-ambience.js';
import { AbilityFx } from './ability-fx.js';
import { BattleLighting } from './battle-lighting.js';
import { SceneryFog, type FogSubject } from './scenery-fog.js';
import { SelectionRings } from './selection-rings.js';
import { buildRiverbankProps } from './riverbank-props.js';
import { RiverReflections } from './river-reflections.js';
import { ResourceVisual } from './resource-visuals.js';
import { EvolutionVisuals, type EvolutionRig } from './evolution-visuals.js';
import { createEvolutionModel, needsModelSwap } from './evolution-model.js';
import { LivingMotion } from './living-motion.js';
import { BuildingFoundations, BuildingGhost, BuildingLifecycleFx, prepareGateModel } from './building-lifecycle-fx.js';
import { addMinimapEdict, addMinimapFlare } from './minimap.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';
import { EntityDeathFx } from './entity-death-fx.js';
import { ScenerySurface } from './scenery-surface.js';
import { AtmosphereFx, FieldRings } from './atmosphere-fx.js';
import { PostFx } from './post-fx.js';
import { EntityGroup, RenderBudget } from './render-budget.js';
import { ContactShadows, Wildflowers } from './ground-instances.js';
import { WallBatches } from './wall-batches.js';
import { SnapshotVisualIndex } from './snapshot-visual-index.js';

export type { HoverBadgeInfo } from './vfx-system.js';

interface EntityVisualNode {
  seen: number;
  entity: EntityRenderState;
  surface: ScenerySurface;
  normal: THREE.Vector3;
  resource?: ResourceVisual;
  building?: BuildingLifecycleFx;
  villager?: VillagerRoleVisuals;
  evolution?: EvolutionRig;
  motion: LivingMotion;
  root: THREE.Group;
  model: THREE.Group;
  fog: FogSubject;
  modelHeight: number;
  cullRadius: number;
  groundMarks: THREE.Group;
  selectionRing: THREE.Mesh;
  hoverRing: THREE.Mesh;
  prevPos: THREE.Vector3;
  targetPos: THREE.Vector3;
  readonly isTranslating: boolean;
  readonly currentYaw: number;
  workFxTimer: number;
  tradeOnReturn?: boolean;
  tradeHome?: EntityId;
}

const RESOURCE_LABEL_META: Record<ResourceType, { zh: string; color: string }> = {
  food: { zh: '食物', color: '#e2b87a' }, wood: { zh: '木材', color: '#d99b66' },
  gold: { zh: '黄金', color: '#fde047' }, stone: { zh: '石材', color: '#e2e8f0' },
};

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
  private readonly flowers = new Wildflowers();
  private readonly contacts: ContactShadows;
  private readonly walls: WallBatches;
  private readonly soundPoint = new THREE.Vector3();
  private readonly budget = new RenderBudget();
  private readonly lighting: BattleLighting;
  private readonly atmosphere: AtmosphereFx;
  private readonly variety = new EntityVariety();
  private readonly ambience: LivingAmbience;
  private readonly post: PostFx;
  private readonly sceneryFog: SceneryFog;
  private readonly staticProps: FogSubject[] = [];
  private readonly rings: SelectionRings;
  private readonly fieldRings: FieldRings;
  private readonly riverbank: ReturnType<typeof buildRiverbankProps>;
  private readonly reflections: RiverReflections;
  private readonly deaths = new EntityDeathFx();
  private fogGrid: Uint8Array | null = null;
  private readonly rallyMarker: THREE.Group;
  private readonly foundations = new BuildingFoundations();
  private readonly buildGhost: BuildingGhost;
  private previewDefId: string | null = null;
  private culledGeneration = -1;
  private hoveredEntityId: EntityId | null = null;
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
  onGunpowder?: (kind: 'matchlock' | 'petard') => void;

  constructor(
    canvas: HTMLCanvasElement,
    private readonly map: MapDocument,
    private readonly assets: AssetManager,
    private readonly registry: ContentRegistry,
  ) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    this.renderer.localClippingEnabled = true;
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.04;

    this.scene = new THREE.Scene();
    this.scene.matrixWorldAutoUpdate = false;
    this.contacts = new ContactShadows(this.scene);
    this.walls = new WallBatches(this.scene);
    this.lighting = new BattleLighting(this.scene, this.renderer);

    this.cameraRig = new IsometricCameraRig(map.width, map.height, window.innerWidth, window.innerHeight);
    this.terrain = buildTerrainRig(map, assets, this.scene.environment, this.renderer.capabilities.getMaxAnisotropy());
    this.budget.update(this.cameraRig.camera, this.terrain.fogTexture.version);
    this.atmosphere = new AtmosphereFx(this.scene, map, this.terrain);
    this.ambience = new LivingAmbience(this.scene, map, this.terrain);
    this.post = new PostFx(this.renderer, this.scene, this.cameraRig.camera, this.cameraRig.target, this.terrain.fogTexture, this.terrain.fullyVisible);
    this.reflections = new RiverReflections(map, this.terrain);
    this.rings = new SelectionRings(this.terrain.terrainMesh, map.width, map.height);
    this.fieldRings = new FieldRings(this.scene, this.terrain, registry);
    this.cameraRig.bindTerrain(this.terrain.terrainMesh, this.terrain.getHeightAtWorld);
    this.sceneryFog = new SceneryFog(this.terrain.fogTexture, map.width, map.height, this.terrain.fullyVisible);
    this.scene.add(this.terrain.group);
    this.riverbank = this.scatterSceneProps(map);
    this.vfx = new TownVfx(this.scene, this.terrain.fogTexture);
    this.abilityFx = new AbilityFx(this.scene, this.terrain, this.vfx, (x, z) => addMinimapEdict(this.map, x, z));
    this.evolution = new EvolutionVisuals(registry, assets, this.sceneryFog, this.post, this.vfx);

    this.rallyMarker = new THREE.Group();
    const pole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.03, 0.03, 1.35, 6),
      new THREE.MeshStandardMaterial({ color: 0xe2e8f0 }),
    );
    pole.position.y = 0.675;
    const flag = new THREE.Mesh(
      new THREE.BoxGeometry(0.48, 0.28, 0.04, 6, 1, 1),
      new THREE.MeshStandardMaterial({ color: 0xf6e05e, emissive: 0x5c4a08 }),
    );
    flag.position.set(0.24, 1.15, 0);
    this.atmosphere.bindPennant(flag);
    this.rallyMarker.add(pole, flag);
    this.rallyMarker.visible = false;
    this.scene.add(this.rallyMarker);

    this.buildGhost = new BuildingGhost(this.terrain);
    this.scene.add(this.buildGhost.group);
  }

  resize(widthPx: number, heightPx: number): void {
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    if (this.renderer.getPixelRatio() !== ratio) this.renderer.setPixelRatio(ratio);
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
    if (this.hoveredEntityId !== null) {
      const prev = this.entityNodes.get(this.hoveredEntityId);
      if (prev) prev.hoverRing.visible = false;
    }
    this.hoveredEntityId = id;
    if (id !== null) {
      const next = this.entityNodes.get(id);
      if (next) next.hoverRing.visible = next.root.visible && !next.selectionRing.visible;
    }
  }

  private updateRallyMarker(selected: ReadonlySet<EntityId>): void {
    this.rallyMarker.visible = false;
    for (const id of selected) {
      const node = this.entityNodes.get(id);
      if (node?.entity.rallyX === undefined || node.entity.rallyY === undefined) continue;
      const x = node.entity.rallyX / MILLI_TILE;
      const z = node.entity.rallyY / MILLI_TILE;
      this.rallyMarker.visible = true;
      this.rallyMarker.position.set(x, this.terrain.getHeightAtWorld(x, z), z);
      return;
    }
  }

  private scatterSceneProps(map: MapDocument): ReturnType<typeof buildRiverbankProps> {
    const hasGrass = this.assets.hasModel('prop_flowers_grass');
    const hasRocks = this.assets.hasModel('prop_rock_cluster');
    const hasBridge = this.assets.hasModel('prop_bridge_wood');

    const propsGroup = new THREE.Group();
    const occupied = new Set(map.placements.map(p => p.tileY * map.width + p.tileX));
    const reserve = (x: number, y: number, radius: number) => {
      for (let dz = -radius; dz <= radius; dz++) {
        for (let dx = -radius; dx <= radius; dx++) occupied.add((y + dz) * map.width + x + dx);
      }
    };
    for (const start of map.playerStarts) reserve(start.tileX, start.tileY, 4);

    // Place shallow_water ford bridges cleanly across river crossings
    if (hasBridge) {
      const bridgeSpots: Array<{ x: number; y: number; rotY: number }> = [];
      const waterAt = (x: number, y: number) => {
        const t = map.terrain[y * map.width + x];
        return t === 'shallow_water' || t === 'deep_water';
      };
      for (let y = 6; y < map.height - 6 && bridgeSpots.length < 4; y += 3) {
        for (let x = 6; x < map.width - 6; x += 3) {
          const idx = y * map.width + x;
          if (occupied.has(idx) || map.terrain[idx] !== 'shallow_water') continue;
          const north = waterAt(x, y - 2), south = waterAt(x, y + 2);
          const west = waterAt(x - 2, y), east = waterAt(x + 2, y);
          const acrossX = north && south && !west && !east;
          if (!acrossX && !(west && east && !north && !south)) continue;
          if (bridgeSpots.some((b) => Math.hypot(b.x - x, b.y - y) < 12)) continue;
          bridgeSpots.push({ x, y, rotY: acrossX ? Math.PI * 0.5 : 0 });
          if (bridgeSpots.length >= 4) break;
        }
      }
      for (const b of bridgeSpots) {
        const bridge = this.assets.createPropVisual('prop_bridge_wood');
        if (bridge) {
          const wx = b.x + 0.5;
          const wz = b.y + 0.5;
          // The model's stone abutments sit just below its curved plank deck.
          const ground = this.terrain.getHeightAtWorld(wx, wz);
          const water = this.terrain.getWaterHeightAtWorld(wx, wz);
          bridge.position.set(wx, Math.max(ground, water - 0.046), wz);
          bridge.rotation.y = b.rotY;
          propsGroup.add(bridge);
          reserve(b.x, b.y, 2);
        }
      }
    }

    const wildflowers: THREE.Group[] = [];
    let rockCount = 0;
    for (let y = 2; y < map.height - 2; y++) {
      for (let x = 2; x < map.width - 2; x++) {
        const idx = y * map.width + x;
        if (occupied.has(idx)) continue;
        const hash = Math.imul((x * 73856093) ^ (y * 19349663) ^ map.seed, 0x27d4eb2d) >>> 0;
        const t = map.terrain[idx];

        const flowers = hasGrass && (t === 'meadow' || t === 'grass') && hash % 29 === 0 && wildflowers.length < 140;
        const rocks = hasRocks && (t === 'rock' || t === 'snow') && hash % 19 === 0 && rockCount < 45;
        if (!flowers && !rocks) continue;
        const prop = this.assets.createPropVisual(flowers ? 'prop_flowers_grass' : 'prop_rock_cluster');
        if (!prop) continue;
        const wx = x + (flowers ? 0.25 + ((hash >>> 8) % 50) / 100 : 0.5);
        const wz = y + (flowers ? 0.25 + ((hash >>> 16) % 50) / 100 : 0.5);
        prop.position.set(wx, this.terrain.getHeightAtWorld(wx, wz), wz);
        prop.rotation.y = THREE.MathUtils.degToRad((hash >>> 4) % 360);
        prop.scale.setScalar(flowers ? 0.8 + ((hash >>> 24) % 45) / 100 : 0.75 + ((hash >>> 24) % 40) / 100);
        if (flowers) {
          wildflowers.push(prop);
        } else { rockCount++; propsGroup.add(prop); }
      }
    }
    this.flowers.plant(wildflowers, this.scene, this.sceneryFog, map.width);
    const bank = buildRiverbankProps(map, this.terrain, occupied);
    this.scene.add(bank.group);
    for (const prop of propsGroup.children) {
      const index = Math.floor(prop.position.z) * map.width + Math.floor(prop.position.x);
      const fog = this.sceneryFog.track(prop, index);
      this.staticProps.push(fog);
      this.budget.trackProp(fog);
      this.reflections.track(fog);
    }
    this.scene.add(propsGroup);
    return bank;
  }

  spawnOrderPulse(wx: number, wz: number, colorHex = 0x48bb78): void {
    this.vfx.spawnOrderPulse(wx, this.terrain.getHeightAtWorld(wx, wz) + 0.08, wz, colorHex);
  }

  updateBuildGhost(
    tileX: number,
    tileY: number,
    tilesX: number,
    tilesY: number,
    visible: boolean,
    isValid = true,
  ): void {
    this.buildGhost.update(tileX, tileY, tilesX, tilesY, visible, isValid);
    // Input supplies the footprint. Equal-sized buildings use the active build order to choose their radius.
    this.previewDefId = visible ? game.pendingBuildDefId : null;
    if (this.previewDefId) {
      const { x, z } = this.buildGhost.group.position;
      this.fieldRings.influence('preview', this.previewDefId, x, z);
    } else this.fieldRings.remove('preview');
  }

  private updateInfluence(node: EntityVisualNode, selected: boolean): void {
    if (!node.building) return;
    const { entity, targetPos } = node;
    if (selected && node.fog.state === FogState.VISIBLE) {
      this.fieldRings.influence(entity.id, entity.defId, targetPos.x, targetPos.z);
    } else this.fieldRings.remove(entity.id);
  }

  syncSnapshot(snapshot: ClientBattleSnapshot, selectedIds: ReadonlySet<EntityId>): void {
    this.lighting.invalidateShadows();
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
    this.evolution.tiers.research(snapshot.players);
    const oldFog = this.terrain.fogTexture.version;
    this.terrain.updateFog(snapshot.fogGrid);
    if (oldFog !== this.terrain.fogTexture.version) {
      for (const prop of this.staticProps) this.sceneryFog.update(prop, snapshot.fogGrid);
      this.riverbank.updateFog(snapshot.fogGrid);
    }
    this.index.update(snapshot, this.registry);
    this.vfx.syncProjectiles(snapshot, this.projectileImpact, this.terrain.getHeightAtWorld, snapshot.matchlockProjectileIds);

    for (const incoming of snapshot.entities) {
      const wx = incoming.x / MILLI_TILE;
      const wz = incoming.y / MILLI_TILE;
      const tile = Math.floor(wz) * snapshot.mapWidth + Math.floor(wx);
      const inSight = snapshot.fogGrid[tile] === FogState.VISIBLE;
      let node = this.entityNodes.get(incoming.id);
      // A remembered building keeps its last observed age until it comes back into view.
      const e = !inSight && node && incoming.kind === 'building' && incoming.ownerId !== snapshot.viewerPlayerId
        ? node.entity : incoming;
      const replaced = !node || needsModelSwap(this.assets, node, e);
      let priorTier: number | undefined;
      if (!node || replaced) {
        if (node) {
          if (node.entity.ownerId === e.ownerId && node.entity.defId === e.defId) priorTier = node.evolution?.observedTier;
          this.fieldRings.remove(e.id);
          this.atmosphere.removeBuilding(e.id);
          this.reflections.untrack(node.fog);
          this.releaseNode(node);
        }
        node = this.createNode(e, this.index.players.get(e.waystationOwnerId ?? e.ownerId)?.colorIndex ?? 0, wx, wz);
        this.entityNodes.set(e.id, node);
        this.scene.add(node.root);
        this.ambience.track(node);
      }
      node.seen = this.index.generation;

      const wy = node.building ? node.root.position.y : this.terrain.getHeightAtWorld(wx, wz);
      const wasVisible = node.fog.state === FogState.VISIBLE;
      node.fog.tileIndex = tile;
      this.sceneryFog.update(node.fog, snapshot.fogGrid);
      if (node.fog.state === FogState.UNEXPLORED) node.root.visible = false;

      const visible = node.fog.state === FogState.VISIBLE;
      if (visible && !wasVisible && e.defId.endsWith('_tree') && !e.resourceFelled)
        this.atmosphere.shadeWoodland(wx, wz, Math.min(2.2, node.cullRadius));
      const previous = node.entity;
      const amount = previous.carryAmount ?? 0;
      if (visible && e.ownerId === 0 && previous.action === 'returning' && amount > 0 && !e.carryAmount && previous.carryType) {
        const meta = RESOURCE_LABEL_META[previous.carryType];
        this.vfx.spawnFloatingLabel(wx, wy + 1.1, wz, `+${amount} ${meta.zh}`, meta.color);
        this.onDepositFeedback?.(previous.carryType, amount);
      }
      if (wasVisible && visible && e.kind !== 'resource' && e.hp < previous.hp && e.hp > 0) {
        node.surface.hit();
        const radius = Math.max(0.85, (e.footprintTilesX ?? 1) / 2, (e.footprintTilesY ?? 1) / 2);
        if (!this.index.hasImpact(wx, wz, radius)) {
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
        node.resource.sync(e, visible, worker);
      }
      node.building?.sync(e, visible);
      if (node.root.visible) node.villager?.sync(e, visible);
      const refitted = node.evolution?.sync(e, visible, e.ownerId === snapshot.viewerPlayerId, priorTier);
      if (refitted || replaced) {
        if (!replaced) this.reflections.untrack(node.fog);
        this.reflections.track(node.fog);
        this.walls.track(node);
      }

      const dx = wx - node.targetPos.x;
      const dz = wz - node.targetPos.z;
      node.motion.sync(e, dx, dz, ticks, node.resource?.isFelled);
      node.prevPos.copy(node.root.visible ? node.root.position : node.targetPos);
      node.targetPos.set(wx, wy, wz);
      if (!node.root.visible && !node.building) node.root.position.copy(node.targetPos);

      const isSelected = selectedIds.has(e.id);
      if (e.defId === 'sacred_site') {
        const index = e.sacredOwnerId === undefined ? undefined : this.index.players.get(e.sacredOwnerId)?.colorIndex;
        const color = index === undefined ? undefined : TEAM_COLORS[((index % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length];
        if (visible) this.fieldRings.sacred(e.id, wx, wz, color);
        else this.fieldRings.remove(e.id);
      } else this.updateInfluence(node, isSelected);
      node.selectionRing.visible = isSelected;
      node.hoverRing.visible = this.hoveredEntityId === e.id && !isSelected;
    }

    for (const event of snapshot.events) {
      if (fresh && event.type === 'entity_died' && event.defId === 'petard') this.petardBlast(event, snapshot);
      if (event.type === 'map_flare') {
        const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
        const color = TEAM_COLORS[this.index.players.get(event.playerId)?.colorIndex ?? 0] ?? '#e4c281';
        const tile = Math.floor(z) * this.map.width + Math.floor(x);
        const water = this.map.terrain[tile] === 'shallow_water' || this.map.terrain[tile] === 'deep_water';
        const y = water ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        this.vfx.spawnMapFlare(x, y, z, new THREE.Color(color).getHex());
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
      this.fieldRings.remove(id);
      this.atmosphere.removeBuilding(id);
      this.reflections.untrack(node.fog);
      const visible = snapshot.fogGrid[node.fog.tileIndex] === FogState.VISIBLE;
      const reason = visible ? this.index.exits.get(id) : undefined;
      node.groundMarks.visible = false;
      this.ambience.untrack(node.root);
      this.walls.untrack(node.root);
      if (reason === 'entity_died' && node.entity.kind === 'unit') {
        this.deaths.startUnit(node.root, node.model, node.motion.mixer, node.motion.deathClip, node.surface, () => this.releaseNode(node));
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
        const y = this.terrain.getHeightAtWorld(x,z) + .67 * (source?.modelHeight ?? 1);
        const yaw = Math.PI / 2 - THREE.MathUtils.degToRad(flash.facingMilliDeg / 1000);
        this.vfx.spawnMatchlock(x,y,z,yaw);
        source?.motion.strike();
        this.gunpowderSound('matchlock', x,y,z);
      }
    }
    this.vfx.syncTactics(snapshot, this.entityNodes, this.terrain.getHeightAtWorld);
    this.abilityFx.sync(snapshot, this.entityNodes);
    this.updateRallyMarker(selectedIds);
  }

  private readonly projectileImpact = (x: number, z: number, kind: 'arrow' | 'siege' | 'cannonball'): void => {
    this.index.impacts.push(x, z);
    const normal = kind === 'cannonball' ? this.terrain.getNormalAtWorld(x, z, this.groundNormal) : undefined;
    this.vfx.spawnCombatHit(x, this.terrain.getHeightAtWorld(x, z) + .21, z, kind, normal);
    this.onCombatHitFeedback?.(kind === 'cannonball' ? 'siege' : kind);
  };

  private gunpowderSound(kind: 'matchlock' | 'petard', x: number, y: number, z: number): void {
    const point = this.soundPoint.set(x,y,z).project(this.cameraRig.camera);
    if (Math.abs(point.x) <= 1 && Math.abs(point.y) <= 1 && Math.abs(point.z) <= 1) this.onGunpowder?.(kind);
  }

  private petardBlast(event: Extract<RenderSnapshot['events'][number], {type:'entity_died'}>, snapshot: RenderSnapshot): void {
    const owner = snapshot.players.find(p => p.playerId === event.ownerId);
    const petard = this.registry.getEntity(event.defId);
    const reach = petard.combat?.weapons.find(w => w.selfDestructOnHit)?.maxRangeMilli;
    if (!owner || reach === undefined) return;
    const tile = (x: number,y: number) => Math.floor(y / MILLI_TILE)*snapshot.mapWidth + Math.floor(x / MILLI_TILE);
    if (snapshot.fogGrid[tile(event.x,event.y)] !== FogState.VISIBLE) return;
    const nearEnemy = (e: {ownerId: number; defId: string; x: number; y: number}) => {
      const other = snapshot.players.find(p => p.playerId === e.ownerId);
      if (!other || e.ownerId === owner.playerId || snapshot.fogGrid[tile(e.x,e.y)] !== FogState.VISIBLE ||
          (owner.diplomacy?.[e.ownerId] ?? (owner.team === other.team ? 'ally' : 'enemy')) !== 'enemy') return false;
      const def = this.registry.entities.get(e.defId);
      if (!def || (def.kind !== 'building' && def.kind !== 'unit')) return false;
      const {footprint} = def;
      const dx = Math.max(0, Math.abs(e.x-event.x) - (footprint.tilesX ?? 0)*MILLI_TILE/2);
      const dz = Math.max(0, Math.abs(e.y-event.y) - (footprint.tilesY ?? 0)*MILLI_TILE/2);
      return Math.hypot(dx,dz) <= reach + (footprint.radiusMilli ?? 0);
    };
    // A single detonation can remove its target from the same snapshot.
    if (!snapshot.entities.some(nearEnemy) && !snapshot.events.some(e =>
      e.type === 'entity_died' && e.tick === event.tick && nearEnemy(e))) return;
    const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE, y = this.terrain.getHeightAtWorld(x,z);
    this.vfx.spawnPetardBlast(x,y,z,this.terrain.getNormalAtWorld(x,z,this.groundNormal));
    this.gunpowderSound('petard', x,y,z);
  }

  private releaseNode(node: EntityVisualNode): void {
    this.ambience.untrack(node.root);
    this.walls.untrack(node.root);
    this.contacts.remove(node.root);
    node.motion.dispose();
    node.evolution?.dispose();
    node.villager?.dispose();
    node.resource?.dispose();
    node.building?.dispose();
    node.surface.dispose();
    this.foundations.release(node.fog);
    this.assets.releaseFallbackGeometry(node.model);
    node.model.traverse(mesh => { if (mesh instanceof THREE.SkinnedMesh) mesh.skeleton.dispose(); });
    node.root.removeFromParent();
  }

  private createNode(
    entity: EntityRenderState,
    colorIndex: number,
    wx: number,
    wz: number,
  ): EntityVisualNode {
    const root = new EntityGroup();
    root.position.set(wx, this.terrain.getHeightAtWorld(wx, wz), wz);

    const { group: model, animations } = createEvolutionModel(this.assets, entity, colorIndex);
    const def = this.registry.entities.get(entity.defId);
    this.variety.apply(entity, model, def);
    prepareGateModel(entity.defId, model);
    const modelBounds = new THREE.Box3().setFromObject(model);
    // Cull the entire moving actor and its shadow together. The bind-pose sphere
    // still supplies the depth-sort centre and the broad phase for picking.
    model.traverse(part => { if (part instanceof THREE.SkinnedMesh) part.frustumCulled = false; });
    root.add(model);

    const ringRadius =
      entity.kind === 'building'
        ? Math.hypot((entity.footprintTilesX ?? 2) + 0.10, (entity.footprintTilesY ?? 2) + 0.10) * 0.55
        : entity.kind === 'resource'
          ? 0.62
          : Math.max(0.45, (entity.radiusMilli ?? 300) / MILLI_TILE + 0.16);

    const ringColor =
      entity.ownerId >= 0
        ? new THREE.Color(TEAM_COLORS[colorIndex] ?? '#e4c281').lerp(new THREE.Color('#f9edc8'), 0.55)
        : new THREE.Color('#e4c281');
    const selectionRing = this.rings.create(ringRadius, ringColor, false);
    const hoverColor = entity.ownerId < 0 ? '#c4d0b0' : entity.ownerId === 0 ? '#e8cc83' : '#e8a58d';
    const hoverRing = this.rings.create(ringRadius, new THREE.Color(hoverColor), true);
    const groundMarks = new THREE.Group();
    if (entity.kind !== 'building') this.contacts.add(root, groundMarks, this.rings.createContactShadow(ringRadius));
    groundMarks.add(selectionRing, hoverRing);
    root.add(groundMarks);
    this.terrain.getNormalAtWorld(wx, wz, this.groundNormal);
    groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
    groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);

    const modelHeight = Math.max(0.6, modelBounds.max.y - modelBounds.min.y);
    const cullRadius = Math.max(ringRadius, Math.hypot(Math.max(-modelBounds.min.x, modelBounds.max.x),
      Math.max(-modelBounds.min.z, modelBounds.max.z)));
    const foundation = entity.kind === 'building' ? this.foundations.place(entity, root, model, groundMarks, this.terrain) : undefined;
    const fog = this.sceneryFog.track(foundation?.group ?? model, -1);
    if (foundation) {
      this.foundations.blend(fog, foundation.base, root.position.y, this.terrain);
      const lightWear = def?.tags.some(tag => tag === 'farm' || tag === 'wall' || tag === 'gate') ?? false;
      this.atmosphere.addBuilding(entity.id, groundMarks, foundation.base, lightWear);
    }
    this.post.tagModel(model, entity, fog);
    const surface = new ScenerySurface(fog);
    const resource = ResourceVisual.supports(entity.defId)
      ? new ResourceVisual(entity, root, model, this.assets, this.vfx, surface, this.terrain.getHeightAtWorld, this.budget.frustum) : undefined;
    const building = entity.kind === 'building'
      ? new BuildingLifecycleFx(entity, root, model, modelHeight, this.assets, this.vfx, surface) : undefined;
    const villager = entity.defId === 'villager' ? new VillagerRoleVisuals(model, this.assets) : undefined;
    const evolution = this.evolution.attach(entity, model, modelBounds, colorIndex, fog);
    const motion = new LivingMotion(entity, model, animations, def);
    return {
      seen: this.index.generation, entity, root, model, modelHeight, cullRadius, fog, surface, resource, building, villager, evolution, motion,
      groundMarks, selectionRing, hoverRing,
      prevPos: root.position.clone(),
      targetPos: root.position.clone(), normal: this.groundNormal.clone(),
      get isTranslating() { return motion.isTranslating; },
      get currentYaw() { return motion.currentYaw; },
      workFxTimer: 0.2 + ((entity.id * 0.23) % 0.6),
    };
  }

  getEntityWorldPosition(id: EntityId): THREE.Vector3 | null {
    const node = this.entityNodes.get(id);
    if (!node || node.fog.state === FogState.UNEXPLORED) return null;
    return (node.root.visible ? node.root.position : node.targetPos).clone();
  }

  renderWorldOverlay(
    ctx: CanvasRenderingContext2D,
    viewportRect: DOMRect,
    selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null,
  ): void {
    let selectionChanged = false;
    for (const node of this.entityNodes.values()) {
      const id = node.entity.id;
      const selected = selectedIds.has(id);
      if (node.selectionRing.visible !== selected) {
        selectionChanged = true;
        this.updateInfluence(node, selected);
      }
      node.selectionRing.visible = selected;
      node.hoverRing.visible = !selected && this.hoveredEntityId === id;
    }
    if (selectionChanged) this.updateRallyMarker(selectedIds);
    this.vfx.drawOverlay(ctx, viewportRect, this.cameraRig, this.entityNodes, selectedIds, hoverBadge, this.hoveredEntityId);
  }

  private spawnFootstep(node: EntityVisualNode): void {
    const x = node.root.position.x - Math.sin(node.currentYaw) * 0.14;
    const z = node.root.position.z - Math.cos(node.currentYaw) * 0.14;
    const water = this.map.terrain[Math.floor(z) * this.map.width + Math.floor(x)] === 'shallow_water';
    const ground = water ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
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
    } else {
      this.vfx.spawnWorkBurst(x + reachX, y + 0.35, z + reachZ, kind);
    }
    if (ownerId === 0) this.onWorkTickFeedback?.(kind === 'repair' ? 'build' : kind);
  }

  renderFrame(dtSec: number): void {
    if (this.previewDefId && this.previewDefId !== game.pendingBuildDefId) this.updateBuildGhost(0, 0, 1, 1, false);
    this.cameraRig.update(dtSec);
    this.pendingGameTime += dtSec * this.playbackSpeed;
    this.pendingFrameTime += dtSec;
    // The dialog presents a cached field. Advance its poses and effects when that field is drawn again.
    if (this.post.presentCached(this.budget.modalOpen)) return;
    const gameDt = this.pendingGameTime, frameDt = this.pendingFrameTime;
    this.pendingGameTime = this.pendingFrameTime = 0;
    this.elapsedSec += gameDt;
    const viewChanged = this.budget.update(this.cameraRig.camera, this.terrain.fogTexture.version);
    if (viewChanged && this.fogGrid) this.flowers.update(this.fogGrid, this.budget.frustum);
    const cull = viewChanged || this.culledGeneration !== this.index.generation;
    this.culledGeneration = this.index.generation;
    this.lighting.frame(this.cameraRig.camera, this.cameraRig.target);
    this.terrain.updateWater(this.elapsedSec);
    this.atmosphere.frame(this.elapsedSec, this.cameraRig.target);
    if (this.fogGrid) this.deaths.update(gameDt, this.fogGrid, this.map.width);
    const alpha = THREE.MathUtils.clamp((performance.now() - this.lastSnapshotTime) / this.snapshotIntervalMs, 0, 1);
    for (const node of this.entityNodes.values()) {
      const wasRendered = node.root.visible;
      if (cull) node.root.visible = node.fog.state !== FogState.UNEXPLORED &&
        this.budget.contains(node.targetPos, node.cullRadius, node.modelHeight);
      if (!node.root.visible) continue;
      if (!wasRendered) {
        node.villager?.sync(node.entity, node.fog.state === FogState.VISIBLE);
        if (!node.building) node.root.position.copy(node.targetPos);
      }
      if (gameDt <= 0) continue;
      const position = node.root.position;
      let distance = 0;
      // Foundation decals are already fitted vertex by vertex. Only mobile ground marks follow the centre normal.
      if (!node.building && (!wasRendered || position.x !== node.targetPos.x || position.z !== node.targetPos.z)) {
        const x = THREE.MathUtils.lerp(node.prevPos.x, node.targetPos.x, alpha);
        const z = THREE.MathUtils.lerp(node.prevPos.z, node.targetPos.z, alpha);
        distance = Math.hypot(x - position.x, z - position.z);
        position.set(x, this.terrain.getHeightAtWorld(x, z), z);
        if (node.entity.kind === 'unit' || node.resource?.isAnimal || distance > 0) {
          this.terrain.getNormalAtWorld(x, z, node.normal);
          node.groundMarks.quaternion.setFromUnitVectors(this.up, node.normal);
          node.groundMarks.position.copy(node.normal).multiplyScalar(0.034);
        }
      }
      const visible = node.fog.state === FogState.VISIBLE;
      const step = node.motion.frame(node.entity, distance, frameDt, gameDt, node.normal);
      if (step && visible) this.spawnFootstep(node);
      node.evolution?.frame(gameDt);
      node.resource?.frame(gameDt, this.elapsedSec, visible);
      node.building?.frame(gameDt, visible);
      node.surface.frame(gameDt);

      if (visible && node.entity.kind === 'unit' && !node.isTranslating) this.updateWorkFx(node, gameDt);
    }
    this.abilityFx.update(gameDt);
    this.vfx.update(gameDt, frameDt);
    // Propagate the animated bones once, before filling rigid instance transforms and any field pass.
    this.scene.updateMatrixWorld();
    if (this.fogGrid) this.ambience.frame(this.elapsedSec, this.fogGrid, this.budget.frustum);
    this.contacts.frame();
    this.walls.frame();
    this.reflections.render(this.renderer, this.cameraRig.camera, performance.now() * 0.001);
    this.post.render();
  }

  dispose(): void {
    this.abilityFx.dispose();
    this.deaths.dispose();
    for (const node of this.entityNodes.values()) this.releaseNode(node);
    this.entityNodes.clear();
    this.evolution.dispose();
    ResourceVisual.disposeShared(this.vfx);
    this.reflections.dispose();
    this.walls.dispose();
    this.contacts.dispose();
    this.flowers.dispose();
    this.atmosphere.dispose();
    this.post.dispose();
    this.sceneryFog.dispose();
    this.ambience.dispose();
    this.variety.dispose();
    this.buildGhost.dispose();
    this.fieldRings.dispose();
    this.foundations.dispose();
    this.rings.dispose();
    this.riverbank.dispose();
    this.vfx.dispose();
    this.lighting.dispose();
    this.terrain.dispose();
    this.renderer.dispose();
  }
}

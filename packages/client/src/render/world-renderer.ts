import * as THREE from 'three';
import {
  FogState,
  MILLI_TILE,
  SIM_TICK_MS,
  SIM_TPS,
  TEAM_COLORS,
  type EntityActionState,
  type EntityId,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type ResourceType,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { game } from '../app/game-state.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';
import { VfxSystem, type HoverBadgeInfo } from './vfx-system.js';
import { AbilityFx } from './ability-fx.js';
import { BattleLighting } from './battle-lighting.js';
import { SceneryFog, type FogSubject } from './scenery-fog.js';
import { SelectionRings } from './selection-rings.js';
import { buildRiverbankProps } from './riverbank-props.js';
import { RiverReflections } from './river-reflections.js';
import { ResourceVisual } from './resource-visuals.js';
import { BuildingFoundations, BuildingGhost, BuildingLifecycleFx, prepareGateModel } from './building-lifecycle-fx.js';
import { addMinimapEdict, addMinimapFlare } from './minimap.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';
import { EntityDeathFx, EntitySurface } from './entity-death-fx.js';
import { AtmosphereFx, FieldRings } from './atmosphere-fx.js';
import { PostFx } from './post-fx.js';

export type { HoverBadgeInfo } from './vfx-system.js';

interface EntityVisualNode {
  entity: EntityRenderState;
  surface: EntitySurface;
  resource?: ResourceVisual;
  building?: BuildingLifecycleFx;
  villager?: VillagerRoleVisuals;
  root: THREE.Group;
  model: THREE.Group;
  fog: FogSubject;
  modelHeight: number;
  groundMarks: THREE.Group;
  selectionRing: THREE.Mesh;
  hoverRing: THREE.Mesh;
  mixer: THREE.AnimationMixer | null;
  clips: Map<string, THREE.AnimationAction>;
  activeClipName: string | null;
  prevPos: THREE.Vector3;
  targetPos: THREE.Vector3;
  isTranslating: boolean;
  currentYaw: number;
  targetYaw: number;
  currentPitch: number;
  leansOnSlopes: boolean;
  nominalSpeed: number;
  travelSpeed: number;
  gaitTimer: number;
  stepTravel: number;
  phaseOffset: number;
  workFxTimer: number;
  tradeOnReturn?: boolean;
  tradeHome?: EntityId;
}

const hammerClips = ['build', 'gather', 'attack', 'idle'];
const clipPriority: Partial<Record<EntityActionState, string[]>> = {
  gathering: ['gather', 'attack', 'idle'], building: hammerClips, repairing: hammerClips,
  attacking: ['attack', 'idle'], dead: ['death', 'idle'],
};
const walkClips = ['walk', 'idle'];
const idleClips = ['idle'];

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

  private readonly entityNodes = new Map<EntityId, EntityVisualNode>();
  private readonly lighting: BattleLighting;
  private readonly atmosphere: AtmosphereFx;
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

  private hoveredEntityId: EntityId | null = null;
  private lastSnapshotTime = performance.now();
  private snapshotIntervalMs = SIM_TICK_MS;
  private lastTick: number | null = null;
  private playbackSpeed = 1;
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly groundNormal = new THREE.Vector3();
  private elapsedSec = 0;

  onDepositFeedback?: (resource: ResourceType, amount: number) => void;
  onWorkTickFeedback?: (kind: 'wood' | 'mine' | 'food' | 'build') => void;
  onCombatHitFeedback?: (kind: 'sword' | 'arrow' | 'siege') => void;

  constructor(
    canvas: HTMLCanvasElement,
    private readonly map: MapDocument,
    private readonly assets: AssetManager,
    private readonly registry: ContentRegistry,
  ) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    this.renderer.localClippingEnabled = true;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.04;

    this.scene = new THREE.Scene();
    this.lighting = new BattleLighting(this.scene, this.renderer);

    this.cameraRig = new IsometricCameraRig(map.width, map.height, window.innerWidth, window.innerHeight);
    this.terrain = buildTerrainRig(map, assets, this.scene.environment, this.renderer.capabilities.getMaxAnisotropy());
    this.atmosphere = new AtmosphereFx(this.scene, map, this.terrain);
    this.post = new PostFx(this.renderer, this.scene, this.cameraRig.camera, this.terrain.fogTexture);
    this.reflections = new RiverReflections(map, this.terrain);
    this.rings = new SelectionRings(this.terrain.terrainMesh, map.width, map.height);
    this.fieldRings = new FieldRings(this.scene, this.terrain);
    this.cameraRig.bindTerrain(this.terrain.terrainMesh, this.terrain.getHeightAtWorld);
    this.sceneryFog = new SceneryFog(this.terrain.fogTexture, map.width, map.height);
    this.scene.add(this.terrain.group);
    this.riverbank = this.scatterSceneProps(map);
    this.vfx = new VfxSystem(this.scene, this.terrain.fogTexture);
    this.abilityFx = new AbilityFx(this.scene, this.terrain, this.vfx, (x, z) => addMinimapEdict(this.map, x, z));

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

    let grassCount = 0;
    let rockCount = 0;
    for (let y = 2; y < map.height - 2; y++) {
      for (let x = 2; x < map.width - 2; x++) {
        const idx = y * map.width + x;
        if (occupied.has(idx)) continue;
        const hash = Math.imul((x * 73856093) ^ (y * 19349663) ^ map.seed, 0x27d4eb2d) >>> 0;
        const t = map.terrain[idx];

        const flowers = hasGrass && (t === 'meadow' || t === 'grass') && hash % 29 === 0 && grassCount < 140;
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
          prop.name = 'Wildflowers';
          grassCount++;
        } else rockCount++;
        propsGroup.add(prop);
      }
    }
    const bank = buildRiverbankProps(map, this.assets, this.terrain, occupied);
    for (const clump of bank.props) propsGroup.add(clump);
    for (const prop of propsGroup.children) {
      const index = Math.floor(prop.position.z) * map.width + Math.floor(prop.position.x);
      const fog = this.sceneryFog.track(prop, index);
      this.staticProps.push(fog);
      if (prop.name !== 'Wildflowers') this.reflections.track(fog);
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

  private playClip(node: EntityVisualNode, action: EntityActionState, isTranslating: boolean): void {
    if (!node.mixer || node.clips.size === 0) return;
    const candidates = isTranslating && action !== 'dead' ? walkClips : clipPriority[action] ?? idleClips;
    const chosenName = candidates.find(name => node.clips.has(name));
    if (!chosenName || chosenName === node.activeClipName) return;

    const nextAct = node.clips.get(chosenName)!;
    const prevAct = node.activeClipName ? node.clips.get(node.activeClipName) : undefined;
    nextAct.reset().fadeIn(0.14).play();
    if (prevAct) prevAct.fadeOut(0.14);
    node.activeClipName = chosenName;
  }

  syncSnapshot(snapshot: RenderSnapshot, selectedIds: ReadonlySet<EntityId>): void {
    const now = performance.now();
    const ticks = this.lastTick === null ? Math.max(1, this.playbackSpeed) : Math.max(1, snapshot.tick - this.lastTick);
    if (this.lastTick !== null && snapshot.tick > this.lastTick) {
      const arrival = THREE.MathUtils.clamp(now - this.lastSnapshotTime, 15, 200);
      this.snapshotIntervalMs = THREE.MathUtils.lerp(this.snapshotIntervalMs, arrival, 0.35);
    }
    this.lastTick = snapshot.tick;
    this.lastSnapshotTime = now;
    this.fogGrid = snapshot.fogGrid;
    this.terrain.updateFog(snapshot.fogGrid);
    for (const prop of this.staticProps) this.sceneryFog.update(prop, snapshot.fogGrid);

    const colorIdxByPlayer = new Map<number, number>();
    for (const p of snapshot.players) colorIdxByPlayer.set(p.playerId, p.colorIndex);
    const impacts: Array<{ x: number; z: number }> = [];
    this.vfx.syncProjectiles(snapshot, (x, z, kind) => {
      impacts.push({ x, z });
      const normal = kind === 'cannonball' ? this.terrain.getNormalAtWorld(x, z, this.groundNormal) : undefined;
      this.vfx.spawnCombatHit(x, this.terrain.getHeightAtWorld(x, z) + 0.21, z, kind, normal);
      this.onCombatHitFeedback?.(kind === 'cannonball' ? 'siege' : kind);
    }, this.terrain.getHeightAtWorld);
    const markets = snapshot.entities.filter(e => (e.defId === 'market' || e.defId === 'neutral_market') && e.constructionProgress === 1);
    const aliveIds = new Set<EntityId>();

    for (const e of snapshot.entities) {
      aliveIds.add(e.id);
      const wx = e.x / MILLI_TILE;
      const wz = e.y / MILLI_TILE;
      const tile = Math.floor(wz) * snapshot.mapWidth + Math.floor(wx);

      let node = this.entityNodes.get(e.id);
      if (!node || node.entity.defId !== e.defId || node.entity.age !== e.age || node.entity.ownerId !== e.ownerId) {
        const upgradedAge = Boolean(node && node.entity.age !== e.age && e.kind === 'building');
        if (node) {
          this.fieldRings.remove(e.id);
          this.atmosphere.removeBuilding(e.id);
          this.reflections.untrack(node.fog);
          this.releaseNode(node);
        }
        node = this.createNode(e, colorIdxByPlayer.get(e.ownerId) ?? 0, wx, wz);
        this.entityNodes.set(e.id, node);
        this.reflections.track(node.fog);
        this.scene.add(node.root);
        if (upgradedAge && snapshot.fogGrid[tile] === FogState.VISIBLE) {
          this.spawnOrderPulse(wx, wz, 0xf4d687);
          this.vfx.spawnBurst(wx, node.root.position.y + 0.6, wz, 0xf6e05e, 10, 1.4, 0.55);
        }
      }

      const wy = node.building ? node.root.position.y : this.terrain.getHeightAtWorld(wx, wz);
      const wasVisible = node.fog.state === FogState.VISIBLE;
      node.fog.tileIndex = tile;
      this.sceneryFog.update(node.fog, snapshot.fogGrid);
      node.root.visible = node.fog.state !== FogState.UNEXPLORED;

      const visible = node.fog.state === FogState.VISIBLE;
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
        if (!impacts.some(p => Math.hypot(wx - p.x, wz - p.z) <= radius)) {
          this.vfx.spawnCombatHit(wx, wy + Math.min(0.65, node.modelHeight / 2), wz, 'sword');
          this.onCombatHitFeedback?.('sword');
        }
      }
      if (e.action === 'trading' && visible) this.updateTradeStop(node, e, markets, snapshot, wy);
      else if (previous.action === 'trading' && e.action !== 'trading') {
        node.tradeHome = undefined;
        node.tradeOnReturn = false;
      }
      node.entity = e;
      node.resource?.sync(e, visible);
      node.building?.sync(e, visible);
      node.villager?.sync(e, visible);

      const dx = wx - node.targetPos.x;
      const dz = wz - node.targetPos.z;
      node.travelSpeed = Math.hypot(dx, dz) * SIM_TPS / ticks;

      node.prevPos.copy(node.root.position);
      node.targetPos.set(wx, wy, wz);
      if (e.kind === 'unit') {
        node.targetYaw = Math.PI / 2 - THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
      } else if (node.resource?.isAnimal) {
        if (!node.resource.isFelled && node.travelSpeed > 0.01) node.targetYaw = Math.atan2(dx, dz);
      } else if (e.kind === 'resource') {
        node.model.rotation.y = THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
      }

      const isSelected = selectedIds.has(e.id);
      if (e.defId === 'sacred_site') {
        const index = e.sacredOwnerId === undefined ? undefined : colorIdxByPlayer.get(e.sacredOwnerId);
        const color = index === undefined ? undefined : TEAM_COLORS[((index % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length];
        if (visible) this.fieldRings.sacred(e.id, wx, wz, color);
        else this.fieldRings.remove(e.id);
      } else this.updateInfluence(node, isSelected);
      node.selectionRing.visible = isSelected;
      node.hoverRing.visible = this.hoveredEntityId === e.id && !isSelected;
    }

    const exits = new Map<EntityId, 'entity_died' | 'resource_depleted'>();
    for (const event of snapshot.events) {
      if (event.type === 'entity_died' || event.type === 'resource_depleted') exits.set(event.entityId, event.type);
      if (event.type === 'map_flare') {
        const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
        const color = TEAM_COLORS[colorIdxByPlayer.get(event.playerId) ?? 0] ?? '#e4c281';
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
    for (const [id, node] of this.entityNodes) {
      if (aliveIds.has(id)) continue;
      this.entityNodes.delete(id);
      this.fieldRings.remove(id);
      this.atmosphere.removeBuilding(id);
      this.reflections.untrack(node.fog);
      const visible = snapshot.fogGrid[node.fog.tileIndex] === FogState.VISIBLE;
      const reason = visible ? exits.get(id) : undefined;
      node.groundMarks.visible = false;
      if (reason === 'entity_died' && node.entity.kind === 'unit') {
        this.deaths.startUnit(node.root, node.model, node.mixer, node.clips.get('death'), node.surface, () => this.releaseNode(node));
      } else if (reason === 'entity_died' && node.building) {
        this.deaths.startBuilding(node.root, node.building, () => this.releaseNode(node));
      } else {
        const stump = reason === 'resource_depleted' ? node.resource?.detachStump(true) : null;
        if (stump) {
          this.scene.add(stump);
          this.deaths.addStump(stump);
        }
        this.releaseNode(node);
      }
    }
    this.vfx.syncTactics(snapshot, this.entityNodes, this.terrain.getHeightAtWorld);
    this.abilityFx.sync(snapshot, this.entityNodes);
    this.updateRallyMarker(selectedIds);
  }

  private updateTradeStop(node: EntityVisualNode, cart: EntityRenderState, markets: EntityRenderState[], snapshot: RenderSnapshot, ground: number): void {
    const distance = (market: EntityRenderState) => Math.hypot(market.x - cart.x, market.y - cart.y);
    const inReach = (m: EntityRenderState) => distance(m) <= MILLI_TILE * (1.25 + Math.max(m.footprintTilesX ?? 1, m.footprintTilesY ?? 1) / 2);
    // The route starts at the nearest owned market. Snapshots expose visits but omit cargo and route legs.
    if (node.tradeHome === undefined) {
      node.tradeHome = markets.filter(m => m.ownerId === cart.ownerId).sort((a, b) => distance(a) - distance(b) || a.id - b.id)[0]?.id;
    }
    if (node.tradeOnReturn) {
      if (!markets.some(m => m.id === node.tradeHome && inReach(m))) return;
      this.vfx.spawnTradeCoins(cart.x / MILLI_TILE, ground + 0.35, cart.y / MILLI_TILE);
      node.tradeOnReturn = false;
    } else {
      const owner = snapshot.players.find(p => p.playerId === cart.ownerId);
      node.tradeOnReturn = markets.some(m => inReach(m) && (m.defId === 'neutral_market' ||
        (m.ownerId !== cart.ownerId && owner?.diplomacy?.[m.ownerId] === 'ally' &&
         snapshot.players.find(p => p.playerId === m.ownerId)?.diplomacy?.[cart.ownerId] === 'ally')));
    }
  }

  private releaseNode(node: EntityVisualNode): void {
    node.mixer?.stopAllAction();
    node.mixer?.uncacheRoot(node.model);
    node.villager?.dispose();
    node.resource?.dispose();
    node.building?.dispose();
    node.surface.dispose();
    this.foundations.release(node.fog);
    node.root.removeFromParent();
  }

  private createNode(
    entity: EntityRenderState,
    colorIndex: number,
    wx: number,
    wz: number,
  ): EntityVisualNode {
    const root = new THREE.Group();
    root.position.set(wx, this.terrain.getHeightAtWorld(wx, wz), wz);

    const { group: model, animations } = this.assets.createEntityVisual(entity, colorIndex);
    prepareGateModel(entity.defId, model);
    root.add(model);

    let mixer: THREE.AnimationMixer | null = null;
    const clips = new Map<string, THREE.AnimationAction>();
    if (animations.length > 0) {
      mixer = new THREE.AnimationMixer(model);
      for (const clip of animations) {
        clips.set(clip.name, mixer.clipAction(clip));
      }
    }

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
    if (entity.kind !== 'building') groundMarks.add(this.rings.createContactShadow(ringRadius));
    groundMarks.add(selectionRing, hoverRing);
    root.add(groundMarks);
    const modelBounds = new THREE.Box3().setFromObject(model);
    const def = this.registry.entities.get(entity.defId);
    const yaw = Math.PI / 2 - THREE.MathUtils.degToRad(entity.facingMilliDeg / 1000);
    if (entity.kind === 'unit' || entity.defId === 'sheep' || entity.defId === 'deer') model.rotation.set(0, yaw, 0, 'YXZ');
    this.terrain.getNormalAtWorld(wx, wz, this.groundNormal);
    groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
    groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);

    const modelHeight = Math.max(0.6, modelBounds.max.y - modelBounds.min.y);
    const foundation = entity.kind === 'building' ? this.foundations.place(entity, root, model, groundMarks, this.terrain) : undefined;
    const fog = this.sceneryFog.track(foundation?.group ?? model, -1);
    if (foundation) {
      this.foundations.blend(fog, foundation.base, root.position.y, this.terrain);
      const lightWear = def?.tags.some(tag => tag === 'farm' || tag === 'wall' || tag === 'gate') ?? false;
      this.atmosphere.addBuilding(entity.id, groundMarks, foundation.base, lightWear);
    }
    this.post.tagModel(model, entity, fog);
    const surface = new EntitySurface(fog);
    const resource = ResourceVisual.supports(entity.defId)
      ? new ResourceVisual(entity, root, model, this.assets, this.vfx, surface) : undefined;
    const building = entity.kind === 'building'
      ? new BuildingLifecycleFx(entity, root, model, modelHeight, this.assets, this.vfx, surface) : undefined;
    const villager = entity.defId === 'villager' ? new VillagerRoleVisuals(model, this.assets) : undefined;
    const node: EntityVisualNode = {
      entity, root, model, modelHeight, fog, surface, resource, building, villager,
      groundMarks, selectionRing, hoverRing, mixer, clips,
      activeClipName: null,
      prevPos: root.position.clone(),
      targetPos: root.position.clone(),
      isTranslating: false,
      currentYaw: yaw,
      targetYaw: yaw,
      currentPitch: 0,
      leansOnSlopes: Boolean(def?.tags.some((tag) => tag === 'cavalry' || tag === 'camel' || tag === 'siege')),
      nominalSpeed: (def?.locomotion?.speedMilliPerTick ?? 85) * SIM_TPS / MILLI_TILE,
      travelSpeed: 0,
      gaitTimer: 0,
      stepTravel: (entity.id % 4) * 0.1,
      phaseOffset: (entity.id * 1.37) % (Math.PI * 2),
      workFxTimer: 0.2 + ((entity.id * 0.23) % 0.6),
    };
    this.playClip(node, entity.action, false);
    return node;
  }

  getEntityWorldPosition(id: EntityId): THREE.Vector3 | null {
    const node = this.entityNodes.get(id);
    return node?.root.visible ? node.root.position.clone() : null;
  }

  renderWorldOverlay(
    ctx: CanvasRenderingContext2D,
    viewportRect: DOMRect,
    selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null,
  ): void {
    let selectionChanged = false;
    for (const [id, node] of this.entityNodes) {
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

  private animateLocomotion(node: EntityVisualNode, distance: number, dtSec: number): void {
    const moving = node.travelSpeed > (node.isTranslating ? 0.11 : 0.20);
    if (moving !== node.isTranslating) {
      node.gaitTimer += dtSec;
      if (node.gaitTimer >= 0.12) {
        node.isTranslating = moving;
        node.gaitTimer = 0;
      }
    } else {
      node.gaitTimer = 0;
    }
    this.playClip(node, node.entity.action, node.isTranslating);

    const turn = Math.atan2(Math.sin(node.targetYaw - node.currentYaw), Math.cos(node.targetYaw - node.currentYaw));
    node.currentYaw += turn * (1 - Math.exp(-13 * dtSec));
    node.model.rotation.y = node.currentYaw;
    const forwardX = Math.sin(node.currentYaw);
    const forwardZ = Math.cos(node.currentYaw);
    if (node.leansOnSlopes) {
      const normal = this.groundNormal;
      const pitch = Math.atan2(normal.x * forwardX + normal.z * forwardZ, normal.y);
      const target = THREE.MathUtils.clamp(pitch, -0.38, 0.38);
      node.currentPitch = THREE.MathUtils.damp(node.currentPitch, target, 8, dtSec);
    }

    const gaitRate = THREE.MathUtils.clamp(node.travelSpeed / Math.max(0.1, node.nominalSpeed), 0.45, 2.8);
    const gameDt = dtSec * this.playbackSpeed;
    if (node.mixer) {
      if (node.activeClipName === 'walk') node.clips.get('walk')?.setEffectiveTimeScale(gaitRate);
      node.mixer.update(gameDt);
      node.model.rotation.x = node.currentPitch;
    } else {
      // The procedural silhouette uses the same distance clock as the authored gait.
      if (node.isTranslating) node.phaseOffset += distance * 15;
      else node.phaseOffset += gameDt * 6;
      const t = node.phaseOffset;
      const working = ['gathering', 'building', 'repairing', 'attacking'].includes(node.entity.action);
      node.model.position.y = node.isTranslating ? Math.abs(Math.sin(t)) * 0.032 : 0;
      node.model.rotation.z = node.isTranslating ? Math.sin(t) * 0.035 : 0;
      node.model.rotation.x = node.currentPitch + (working && !node.isTranslating ? Math.max(0, Math.sin(t)) * 0.22 : 0);
    }

    if (node.isTranslating && node.fog.state === FogState.VISIBLE) {
      node.stepTravel += distance;
      const laden = node.entity.kind === 'unit' && (node.entity.garrisonCount ?? 0) > 0;
      const heavySteps = node.entity.chargeReady || laden;
      const spacing = heavySteps ? 0.32 : node.leansOnSlopes ? 0.79 : 0.58;
      if (node.stepTravel >= spacing) {
        node.stepTravel %= spacing;
        const x = node.root.position.x - forwardX * 0.14;
        const z = node.root.position.z - forwardZ * 0.14;
        const tile = Math.floor(z) * this.map.width + Math.floor(x);
        const water = this.map.terrain[tile] === 'shallow_water';
        const surface = water ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        this.vfx.spawnFootstep(x, surface, z, water, node.currentYaw, heavySteps);
      }
    }
  }

  private updateWorkFx(node: EntityVisualNode, dt: number): void {
    const { action, interactTargetId, carryType, ownerId } = node.entity;
    if (action !== 'building' && action !== 'repairing' && action !== 'gathering') return;
    node.workFxTimer -= dt;
    if (node.workFxTimer > 0) return;
    node.workFxTimer = 0.82;
    const target = interactTargetId !== undefined ? this.entityNodes.get(interactTargetId) : undefined;
    if (action === 'gathering' && target?.fog.state === FogState.VISIBLE) target.resource?.hit();
    const resource = (target && this.registry.entities.get(target.entity.defId)?.resourceNode?.resourceType) ?? carryType;
    if (action === 'gathering' && !resource) return;
    const { x, y, z } = node.root.position;
    const reachX = Math.sin(node.currentYaw) * 0.42, reachZ = Math.cos(node.currentYaw) * 0.42;
    const kind = action === 'building' ? 'build' : action === 'repairing' ? 'repair'
      : resource === 'wood' || resource === 'food' ? resource : 'mine';
    this.vfx.spawnWorkBurst(x + reachX, y + 0.35, z + reachZ, kind, target?.entity.defId === 'berry_bush');
    if (ownerId === 0) this.onWorkTickFeedback?.(kind === 'repair' ? 'build' : kind);
  }

  renderFrame(dtSec: number): void {
    if (this.previewDefId && this.previewDefId !== game.pendingBuildDefId) this.updateBuildGhost(0, 0, 1, 1, false);
    const gameDt = dtSec * this.playbackSpeed;
    this.elapsedSec += gameDt;
    this.cameraRig.update(dtSec);
    this.lighting.frame(this.cameraRig.camera, this.cameraRig.target);
    this.terrain.updateWater(this.elapsedSec);
    this.atmosphere.frame(this.elapsedSec, this.cameraRig.target);
    if (this.fogGrid) this.deaths.update(gameDt, this.fogGrid, this.map.width);

    const alpha = THREE.MathUtils.clamp((performance.now() - this.lastSnapshotTime) / this.snapshotIntervalMs, 0, 1);
    for (const node of this.entityNodes.values()) {
      if (!node.root.visible) continue;
      if (this.playbackSpeed === 0) continue;
      const position = node.root.position;
      const x = THREE.MathUtils.lerp(node.prevPos.x, node.targetPos.x, alpha);
      const z = THREE.MathUtils.lerp(node.prevPos.z, node.targetPos.z, alpha);
      const distance = Math.hypot(x - position.x, z - position.z);
      if (!node.building) position.set(x, this.terrain.getHeightAtWorld(x, z), z);
      if (node.entity.kind === 'unit' || distance > 0) {
        this.terrain.getNormalAtWorld(x, z, this.groundNormal);
        node.groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
        node.groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);
      }
      const visible = node.fog.state === FogState.VISIBLE;
      if (node.entity.kind === 'unit' || (node.resource?.isAnimal && !node.resource.isFelled)) {
        this.animateLocomotion(node, distance, dtSec);
      } else if (!node.resource?.isFelled) {
        node.mixer?.update(gameDt);
      }
      node.resource?.frame(gameDt, this.elapsedSec, visible);
      node.building?.frame(gameDt, visible);
      node.surface.frame(gameDt);

      if (visible && node.entity.kind === 'unit' && !node.isTranslating) this.updateWorkFx(node, gameDt);
    }
    this.abilityFx.update(gameDt);
    this.vfx.update(gameDt, dtSec);
    this.reflections.render(this.renderer, this.cameraRig.camera, performance.now() * 0.001);
    this.post.render();
  }

  dispose(): void {
    this.abilityFx.dispose();
    this.deaths.dispose();
    for (const node of this.entityNodes.values()) this.releaseNode(node);
    this.entityNodes.clear();
    this.reflections.dispose();
    this.atmosphere.dispose();
    this.post.dispose();
    this.sceneryFog.dispose();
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

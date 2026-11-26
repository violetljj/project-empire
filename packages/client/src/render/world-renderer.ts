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
import type { AssetManager } from '../assets/asset-manager.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';
import { VfxSystem } from './vfx-system.js';
import { BattleLighting } from './battle-lighting.js';
import { SceneryFog, type FogSubject } from './scenery-fog.js';
import { SelectionRings } from './selection-rings.js';
import { buildRiverbankProps } from './riverbank-props.js';
import { RiverReflections } from './river-reflections.js';

interface EntityVisualNode {
  root: THREE.Group;
  model: THREE.Group;
  fog: FogSubject;
  modelHeight: number;
  baseYScale: number;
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
  defId: string;
  kind: EntityRenderState['kind'];
  age: string;
  ownerId: number;
  action: EntityActionState;
  hp: number;
  maxHp: number;
  carryType?: ResourceType;
  carryAmount: number;
  constructionProgress?: number;
  resourceRemaining?: number;
  footprintTilesX?: number;
  phaseOffset: number;
  workFxTimer: number;
  rallyX?: number;
  rallyY?: number;
}

interface PulseMarker {
  mesh: THREE.Mesh;
  ageSec: number;
  durationSec: number;
}

interface FloatingLabel {
  wx: number;
  wy: number;
  wz: number;
  text: string;
  color: string;
  ageSec: number;
  durationSec: number;
}

export interface HoverBadgeInfo {
  entityId: EntityId;
  title: string;
  subtitle: string;
  accentColor: string;
}

function desiredClipForState(action: EntityActionState, isTranslating: boolean): string[] {
  // Units walking toward a resource/site/enemy must play 'walk', not swing mid-stride.
  if (isTranslating && action !== 'dead') {
    return ['walk', 'idle'];
  }
  switch (action) {
    case 'moving':
    case 'returning':
      return ['idle'];
    case 'gathering':
      return ['gather', 'attack', 'idle'];
    case 'building':
      return ['build', 'gather', 'attack', 'idle'];
    case 'attacking':
      return ['attack', 'idle'];
    case 'dead':
      return ['death', 'idle'];
    default:
      return ['idle'];
  }
}

const RESOURCE_LABEL_META: Record<ResourceType, { zh: string; color: string; particleHex: number }> = {
  food: { zh: '食物', color: '#fb7185', particleHex: 0xe11d48 },
  wood: { zh: '木材', color: '#d99b66', particleHex: 0x8b5a2b },
  gold: { zh: '黄金', color: '#fde047', particleHex: 0xfacc15 },
  stone: { zh: '石材', color: '#e2e8f0', particleHex: 0xcbd5e1 },
};

export class WorldRenderer {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene: THREE.Scene;
  readonly cameraRig: IsometricCameraRig;
  readonly terrain: TerrainRig;
  readonly vfx: VfxSystem;

  private readonly entityNodes = new Map<EntityId, EntityVisualNode>();
  private readonly lighting: BattleLighting;
  private readonly sceneryFog: SceneryFog;
  private readonly staticProps: FogSubject[] = [];
  private readonly rings: SelectionRings;
  private readonly riverbank: ReturnType<typeof buildRiverbankProps>;
  private readonly reflections: RiverReflections;
  private readonly projectileMeshes = new Map<number, THREE.Mesh>();
  private readonly pulses: PulseMarker[] = [];
  private readonly floatingLabels: FloatingLabel[] = [];
  private readonly rallyMarker: THREE.Group;
  private readonly buildGhostGroup: THREE.Group;
  private readonly buildGhostFill: THREE.Mesh;
  private readonly buildGhostBorder: THREE.LineSegments;

  private hoveredEntityId: EntityId | null = null;
  private lastSnapshotTime = performance.now();
  private snapshotIntervalMs = SIM_TICK_MS;
  private lastTick: number | null = null;
  private playbackSpeed = 1;
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly groundNormal = new THREE.Vector3();
  private elapsedSec = 0;
  private smokeTimer = 0;

  onDepositFeedback?: (resource: ResourceType, amount: number) => void;
  onWorkTickFeedback?: (kind: 'wood' | 'mine' | 'food' | 'build') => void;

  constructor(
    canvas: HTMLCanvasElement,
    private readonly map: MapDocument,
    private readonly assets: AssetManager,
    private readonly registry: ContentRegistry,
  ) {
    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;

    this.scene = new THREE.Scene();
    this.lighting = new BattleLighting(this.scene);

    this.cameraRig = new IsometricCameraRig(
      map.width,
      map.height,
      window.innerWidth,
      window.innerHeight,
    );

    this.terrain = buildTerrainRig(map, assets);
    this.reflections = new RiverReflections(map, this.terrain);
    this.rings = new SelectionRings(this.terrain.terrainMesh, map.width, map.height);
    this.cameraRig.bindTerrain(this.terrain.terrainMesh, this.terrain.getHeightAtWorld);
    this.sceneryFog = new SceneryFog(this.terrain.fogTexture, map.width, map.height);
    this.scene.add(this.terrain.group);
    this.riverbank = this.scatterSceneProps(map);
    this.vfx = new VfxSystem(this.scene);

    this.rallyMarker = new THREE.Group();
    const pole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.03, 0.03, 1.35, 6),
      new THREE.MeshStandardMaterial({ color: 0xe2e8f0 }),
    );
    pole.position.y = 0.675;
    const flag = new THREE.Mesh(
      new THREE.BoxGeometry(0.48, 0.28, 0.04),
      new THREE.MeshStandardMaterial({ color: 0xf6e05e, emissive: 0x5c4a08 }),
    );
    flag.position.set(0.24, 1.15, 0);
    this.rallyMarker.add(pole, flag);
    this.rallyMarker.visible = false;
    this.scene.add(this.rallyMarker);

    this.buildGhostGroup = new THREE.Group();
    const boxGeo = new THREE.BoxGeometry(1, 1, 1);
    this.buildGhostFill = new THREE.Mesh(
      boxGeo,
      new THREE.MeshStandardMaterial({
        color: 0x38a169,
        transparent: true,
        opacity: 0.42,
      }),
    );
    this.buildGhostFill.position.y = 0.5;
    const edgesGeo = new THREE.EdgesGeometry(boxGeo);
    this.buildGhostBorder = new THREE.LineSegments(
      edgesGeo,
      new THREE.LineBasicMaterial({ color: 0x68d391 }),
    );
    this.buildGhostBorder.position.y = 0.5;
    this.buildGhostGroup.add(this.buildGhostFill, this.buildGhostBorder);
    this.buildGhostGroup.visible = false;
    this.scene.add(this.buildGhostGroup);
  }

  resize(widthPx: number, heightPx: number): void {
    this.renderer.setSize(widthPx, heightPx, false);
    this.cameraRig.resize(widthPx, heightPx);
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
      if (node?.rallyX === undefined || node.rallyY === undefined) continue;
      const x = node.rallyX / MILLI_TILE;
      const z = node.rallyY / MILLI_TILE;
      this.rallyMarker.visible = true;
      this.rallyMarker.position.set(x, this.terrain.getHeightAtWorld(x, z), z);
      return;
    }
  }

  spawnFloatingLabel(wx: number, wz: number, text: string, color = '#fde047'): void {
    const wy = this.terrain.getHeightAtWorld(wx, wz) + 1.1;
    this.floatingLabels.push({
      wx,
      wy,
      wz,
      text,
      color,
      ageSec: 0,
      durationSec: 1.35,
    });
  }

  private scatterSceneProps(map: MapDocument): ReturnType<typeof buildRiverbankProps> {
    const hasGrass = this.assets.hasModel('prop_flowers_grass');
    const hasRocks = this.assets.hasModel('prop_rock_cluster');
    const hasBridge = this.assets.hasModel('prop_bridge_wood');

    const propsGroup = new THREE.Group();
    const occupied = new Set<number>();
    for (const p of map.placements) {
      occupied.add(p.tileY * map.width + p.tileX);
    }
    for (const s of map.playerStarts) {
      for (let dy = -4; dy <= 4; dy++) {
        for (let dx = -4; dx <= 4; dx++) {
          occupied.add((s.tileY + dy) * map.width + (s.tileX + dx));
        }
      }
    }

    // Place shallow_water ford bridges cleanly across river crossings
    if (hasBridge) {
      const bridgeSpots: Array<{ x: number; y: number; rotY: number }> = [];
      const isWater = (t: string | undefined) => t === 'shallow_water' || t === 'deep_water';
      for (let y = 6; y < map.height - 6; y += 3) {
        for (let x = 6; x < map.width - 6; x += 3) {
          const idx = y * map.width + x;
          if (occupied.has(idx) || map.terrain[idx] !== 'shallow_water') continue;
          const upDownWater =
            isWater(map.terrain[(y - 2) * map.width + x]) && isWater(map.terrain[(y + 2) * map.width + x]);
          const leftRightLand =
            !isWater(map.terrain[y * map.width + (x - 2)]) && !isWater(map.terrain[y * map.width + (x + 2)]);
          const leftRightWater =
            isWater(map.terrain[y * map.width + (x - 2)]) && isWater(map.terrain[y * map.width + (x + 2)]);
          const upDownLand =
            !isWater(map.terrain[(y - 2) * map.width + x]) && !isWater(map.terrain[(y + 2) * map.width + x]);

          let rotY: number | null = null;
          if (upDownWater && leftRightLand) rotY = Math.PI * 0.5;
          else if (leftRightWater && upDownLand) rotY = 0;
          if (rotY === null) continue;
          if (bridgeSpots.some((b) => Math.hypot(b.x - x, b.y - y) < 12)) continue;
          bridgeSpots.push({ x, y, rotY });
          if (bridgeSpots.length >= 4) break;
        }
        if (bridgeSpots.length >= 4) break;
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
          for (let dz = -2; dz <= 2; dz++) {
            for (let dx = -2; dx <= 2; dx++) occupied.add((b.y + dz) * map.width + b.x + dx);
          }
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

        if (hasGrass && (t === 'meadow' || t === 'grass') && hash % 29 === 0 && grassCount < 140) {
          const prop = this.assets.createPropVisual('prop_flowers_grass');
          if (prop) {
            const wx = x + 0.25 + ((hash >>> 8) % 50) / 100;
            const wz = y + 0.25 + ((hash >>> 16) % 50) / 100;
            prop.position.set(wx, this.terrain.getHeightAtWorld(wx, wz), wz);
            prop.rotation.y = ((hash >>> 4) % 360) * (Math.PI / 180);
            prop.scale.setScalar(0.8 + ((hash >>> 24) % 45) / 100);
            prop.name = 'Wildflowers';
            propsGroup.add(prop);
            grassCount++;
          }
        } else if (hasRocks && (t === 'rock' || t === 'snow') && hash % 19 === 0 && rockCount < 45) {
          const prop = this.assets.createPropVisual('prop_rock_cluster');
          if (prop) {
            const wx = x + 0.5;
            const wz = y + 0.5;
            prop.position.set(wx, this.terrain.getHeightAtWorld(wx, wz), wz);
            prop.rotation.y = ((hash >>> 4) % 360) * (Math.PI / 180);
            prop.scale.setScalar(0.75 + ((hash >>> 24) % 40) / 100);
            propsGroup.add(prop);
            rockCount++;
          }
        }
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
    const geo = new THREE.RingGeometry(0.18, 0.34, 20);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(wx, this.terrain.getHeightAtWorld(wx, wz) + 0.08, wz);
    this.scene.add(mesh);
    this.pulses.push({ mesh, ageSec: 0, durationSec: 0.55 });
  }

  updateBuildGhost(
    tileX: number,
    tileY: number,
    tilesX: number,
    tilesY: number,
    visible: boolean,
    isValid = true,
  ): void {
    this.buildGhostGroup.visible = visible;
    if (!visible) return;
    this.buildGhostGroup.scale.set(tilesX * 0.96, 1.15, tilesY * 0.96);
    const cx = tileX + tilesX * 0.5;
    const cz = tileY + tilesY * 0.5;
    const y = this.terrain.getHeightAtWorld(cx, cz);
    this.buildGhostGroup.position.set(cx, y + 0.04, cz);

    const fillMat = this.buildGhostFill.material as THREE.MeshStandardMaterial;
    const lineMat = this.buildGhostBorder.material as THREE.LineBasicMaterial;
    fillMat.color.setHex(isValid ? 0x2f855a : 0xc53030);
    lineMat.color.setHex(isValid ? 0x68d391 : 0xfc8181);
  }

  private playClip(node: EntityVisualNode, action: EntityActionState, isTranslating: boolean): void {
    if (!node.mixer || node.clips.size === 0) return;
    const candidates = desiredClipForState(action, isTranslating);
    let chosenName: string | null = null;
    for (const c of candidates) {
      if (node.clips.has(c)) {
        chosenName = c;
        break;
      }
    }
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
    this.terrain.updateFog(snapshot.fogGrid);
    for (const prop of this.staticProps) this.sceneryFog.update(prop, snapshot.fogGrid);

    const colorIdxByPlayer = new Map<number, number>();
    for (const p of snapshot.players) colorIdxByPlayer.set(p.playerId, p.colorIndex);

    const aliveIds = new Set<EntityId>();

    for (const e of snapshot.entities) {
      aliveIds.add(e.id);
      const wx = e.x / MILLI_TILE;
      const wz = e.y / MILLI_TILE;
      const wy = this.terrain.getHeightAtWorld(wx, wz);
      const tile = Math.floor(wz) * snapshot.mapWidth + Math.floor(wx);

      let node = this.entityNodes.get(e.id);
      if (!node || node.defId !== e.defId || node.age !== e.age) {
        const upgradedAge = Boolean(node && node.age !== e.age && e.kind === 'building');
        if (node) {
          node.mixer?.stopAllAction();
          this.reflections.untrack(node.fog);
          this.scene.remove(node.root);
        }
        node = this.createNode(e, colorIdxByPlayer.get(e.ownerId) ?? 0, wx, wy, wz);
        this.entityNodes.set(e.id, node);
        this.reflections.track(node.fog);
        this.scene.add(node.root);
        if (upgradedAge && snapshot.fogGrid[tile] === FogState.VISIBLE) {
          this.spawnOrderPulse(wx, wz, 0xf4d687);
          this.vfx.spawnBurst(wx, wy + 0.6, wz, 0xf6e05e, 10, 1.4, 0.55);
        }
      }

      node.fog.tileIndex = tile;
      this.sceneryFog.update(node.fog, snapshot.fogGrid);
      node.root.visible = node.fog.state !== FogState.UNEXPLORED;

      // Detect player villager resource drop-off for floating "+10 木/食/金/石" feedback
      const newCarry = e.carryAmount ?? 0;
      if (
        e.ownerId === 0 &&
        node.action === 'returning' &&
        node.carryAmount > 0 &&
        newCarry === 0 &&
        node.carryType
      ) {
        const meta = RESOURCE_LABEL_META[node.carryType];
        this.spawnFloatingLabel(wx, wz, `+${node.carryAmount} ${meta.zh}`, meta.color);
        this.onDepositFeedback?.(node.carryType, node.carryAmount);
      }

      const dx = wx - node.targetPos.x;
      const dz = wz - node.targetPos.z;
      node.travelSpeed = Math.hypot(dx, dz) * SIM_TPS / ticks;

      node.prevPos.copy(node.root.position);
      node.targetPos.set(wx, wy, wz);
      node.action = e.action;
      node.hp = e.hp;
      node.maxHp = e.maxHp;
      node.carryType = e.carryType;
      node.carryAmount = newCarry;
      node.constructionProgress = e.constructionProgress;
      node.resourceRemaining = e.resourceRemaining;
      node.footprintTilesX = e.footprintTilesX;
      node.rallyX = e.rallyX;
      node.rallyY = e.rallyY;

      if (e.kind === 'unit') {
        const rad = (e.facingMilliDeg / 1000) * (Math.PI / 180);
        node.targetYaw = Math.PI / 2 - rad;
      } else if (e.kind === 'resource') {
        node.model.rotation.y = (e.facingMilliDeg / 1000) * (Math.PI / 180);
      }

      if (e.kind === 'building' && e.constructionProgress !== undefined) {
        const p = Math.max(0.18, e.constructionProgress);
        node.model.scale.y = node.baseYScale * p;
      } else {
        node.model.scale.y = node.baseYScale;
      }

      const isSelected = selectedIds.has(e.id);
      node.selectionRing.visible = isSelected;
      node.hoverRing.visible = this.hoveredEntityId === e.id && !isSelected;
    }

    for (const [id, node] of this.entityNodes.entries()) {
      if (!aliveIds.has(id)) {
        node.mixer?.stopAllAction();
        this.reflections.untrack(node.fog);
        this.scene.remove(node.root);
        this.entityNodes.delete(id);
      }
    }

    this.updateRallyMarker(selectedIds);

    const aliveProj = new Set<number>();
    for (const p of snapshot.projectiles) {
      const tile = Math.floor(p.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(p.x / MILLI_TILE);
      if (snapshot.fogGrid[tile] !== FogState.VISIBLE) continue;
      aliveProj.add(p.id);
      let mesh = this.projectileMeshes.get(p.id);
      if (!mesh) {
        const geo =
          p.kind === 'boulder'
            ? new THREE.DodecahedronGeometry(0.18, 0)
            : new THREE.CylinderGeometry(0.02, 0.02, 0.45, 5);
        const mat = new THREE.MeshStandardMaterial({
          color: p.kind === 'boulder' ? 0x6b7280 : 0xfde047,
          emissive: p.kind === 'boulder' ? 0x000000 : 0x4a3b00,
        });
        mesh = new THREE.Mesh(geo, mat);
        this.scene.add(mesh);
        this.projectileMeshes.set(p.id, mesh);
      }
      mesh.position.set(p.x / MILLI_TILE, p.z / MILLI_TILE, p.y / MILLI_TILE);
    }
    for (const [pid, mesh] of this.projectileMeshes.entries()) {
      if (!aliveProj.has(pid)) {
        this.scene.remove(mesh);
        mesh.geometry.dispose();
        (mesh.material as THREE.Material).dispose();
        this.projectileMeshes.delete(pid);
      }
    }
  }

  private createNode(
    entity: EntityRenderState,
    colorIndex: number,
    wx: number,
    wy: number,
    wz: number,
  ): EntityVisualNode {
    const root = new THREE.Group();
    root.position.set(wx, wy, wz);

    const { group: model, animations } = this.assets.createEntityVisual(entity, colorIndex);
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
        ? Math.max(entity.footprintTilesX ?? 2, entity.footprintTilesY ?? 2) * 0.62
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
    groundMarks.add(this.rings.createContactShadow(ringRadius), selectionRing, hoverRing);
    root.add(groundMarks);
    const modelBounds = new THREE.Box3().setFromObject(model);
    const def = this.registry.entities.get(entity.defId);
    const yaw = Math.PI / 2 - THREE.MathUtils.degToRad(entity.facingMilliDeg / 1000);
    if (entity.kind === 'unit') model.rotation.set(0, yaw, 0, 'YXZ');
    this.terrain.getNormalAtWorld(wx, wz, this.groundNormal);
    groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
    groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);

    const node: EntityVisualNode = {
      root,
      model,
      fog: this.sceneryFog.track(model, -1),
      modelHeight: Math.max(0.6, modelBounds.max.y - modelBounds.min.y),
      baseYScale: model.scale.y,
      groundMarks,
      selectionRing,
      hoverRing,
      mixer,
      clips,
      activeClipName: null,
      prevPos: new THREE.Vector3(wx, wy, wz),
      targetPos: new THREE.Vector3(wx, wy, wz),
      isTranslating: false,
      currentYaw: yaw,
      targetYaw: yaw,
      currentPitch: 0,
      leansOnSlopes: Boolean(def?.tags.some((tag) => tag === 'cavalry' || tag === 'camel' || tag === 'siege')),
      nominalSpeed: (def?.locomotion?.speedMilliPerTick ?? 85) * SIM_TPS / MILLI_TILE,
      travelSpeed: 0,
      gaitTimer: 0,
      stepTravel: (entity.id % 4) * 0.1,
      defId: entity.defId,
      kind: entity.kind,
      age: entity.age,
      ownerId: entity.ownerId,
      action: entity.action,
      hp: entity.hp,
      maxHp: entity.maxHp,
      carryType: entity.carryType,
      carryAmount: entity.carryAmount ?? 0,
      constructionProgress: entity.constructionProgress,
      resourceRemaining: entity.resourceRemaining,
      footprintTilesX: entity.footprintTilesX,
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
    const { width, height, left, top } = viewportRect;
    const dpr = ctx.canvas.width / Math.max(1, width);
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.scale(dpr, dpr);
    const tmp = new THREE.Vector3();
    let selectionChanged = false;

    for (const [id, node] of this.entityNodes) {
      const isSelected = selectedIds.has(id);
      if (node.selectionRing.visible !== isSelected) selectionChanged = true;
      node.selectionRing.visible = isSelected;
      node.hoverRing.visible = this.hoveredEntityId === id && !isSelected;
      if (node.fog.state !== FogState.VISIBLE || node.kind === 'resource') continue;

      const progress = node.constructionProgress ?? 1;
      const underBuild = node.kind === 'building' && progress < 1;
      if (!isSelected && !underBuild && node.hp >= node.maxHp) continue;

      tmp.copy(node.root.position);
      tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
      const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
      const w = node.kind === 'building' ? 51 : 27;
      const h = node.kind === 'building' ? 4 : 3;
      const x = Math.round(sp.x - left - w * 0.5);
      const y = Math.round(sp.y - top);
      if (x < -w || x > width || y < 0 || y > height) continue;

      const ratio = underBuild ? progress : Math.max(0, Math.min(1, node.hp / Math.max(1, node.maxHp)));
      ctx.fillStyle = 'rgba(25, 33, 28, 0.94)';
      ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
      ctx.fillStyle = underBuild ? '#e5bc6c' : ratio < 0.28 ? '#df8065'
        : ratio < 0.55 ? '#dfbc65' : node.ownerId === 0 ? '#b5d29c' : '#d98d79';
      ctx.fillRect(x, y, Math.round(w * ratio), h);
      ctx.fillStyle = 'rgba(255, 244, 201, 0.42)';
      ctx.fillRect(x, y, Math.round(w * ratio), 1);
      if (node.kind === 'building') {
        ctx.fillStyle = 'rgba(34, 42, 34, 0.58)';
        for (let j = 1; j < 4; j++) ctx.fillRect(x + Math.round(w * j / 4), y + 1, 1, h - 1);
      }
      ctx.fillStyle = '#beab7d';
      ctx.fillRect(x - 2, y, 1, h);
      ctx.fillRect(x + w + 1, y, 1, h);
    }
    if (selectionChanged) this.updateRallyMarker(selectedIds);

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 13px Georgia, "Microsoft YaHei", sans-serif';
    for (const lbl of this.floatingLabels) {
      const t = lbl.ageSec / lbl.durationSec;
      tmp.set(lbl.wx, lbl.wy + t * 1.15, lbl.wz);
      const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.globalAlpha = Math.max(0, 1 - t * t);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = '#273027';
      ctx.strokeText(lbl.text, sp.x - left, sp.y - top);
      ctx.fillStyle = lbl.color;
      ctx.fillText(lbl.text, sp.x - left, sp.y - top);
    }
    ctx.globalAlpha = 1;

    const hovered = hoverBadge && this.entityNodes.get(hoverBadge.entityId);
    if (hoverBadge && hovered?.root.visible) {
      tmp.copy(hovered.root.position);
      tmp.y += hovered.modelHeight * Math.max(0.18, hovered.constructionProgress ?? 1) + 0.18;
      const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      const titleWidth = ctx.measureText(hoverBadge.title).width;
      const subtitle = hoverBadge.subtitle;
      ctx.font = '11px "Microsoft YaHei", sans-serif';
      const detailWidth = subtitle ? ctx.measureText(subtitle).width + 9 : 0;
      const w = Math.ceil(titleWidth + detailWidth + 25);
      const x = Math.round(Math.max(6, Math.min(width - w - 6, sp.x - left - w / 2)));
      const y = Math.round(Math.max(42, Math.min(height - 32, sp.y - top - 32)));
      ctx.fillStyle = 'rgba(19, 34, 30, 0.96)';
      ctx.fillRect(x, y, w, 23);
      ctx.strokeStyle = '#8f805e';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, 22);
      ctx.fillStyle = hoverBadge.accentColor;
      ctx.fillRect(x + 3, y + 4, 2, 15);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#f7eac5';
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      ctx.fillText(hoverBadge.title, x + 11, y + 12);
      if (subtitle) {
        ctx.font = '11px "Microsoft YaHei", sans-serif';
        ctx.fillStyle = '#c8cbb6';
        ctx.fillText(subtitle, x + 20 + titleWidth, y + 12);
      }
    }
    ctx.restore();
  }

  private animateUnit(node: EntityVisualNode, distance: number, dtSec: number): void {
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
    this.playClip(node, node.action, node.isTranslating);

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
      const working = ['gathering', 'building', 'attacking'].includes(node.action);
      node.model.position.y = node.isTranslating ? Math.abs(Math.sin(t)) * 0.032 : 0;
      node.model.rotation.z = node.isTranslating ? Math.sin(t) * 0.035 : 0;
      node.model.rotation.x = node.currentPitch + (working && !node.isTranslating ? Math.max(0, Math.sin(t)) * 0.22 : 0);
    }

    if (node.isTranslating && node.fog.state === FogState.VISIBLE) {
      node.stepTravel += distance;
      const spacing = node.leansOnSlopes ? 0.79 : 0.58;
      if (node.stepTravel >= spacing) {
        node.stepTravel %= spacing;
        const x = node.root.position.x - forwardX * 0.14;
        const z = node.root.position.z - forwardZ * 0.14;
        const tile = Math.floor(z) * this.map.width + Math.floor(x);
        const water = this.map.terrain[tile] === 'shallow_water';
        const surface = water ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        this.vfx.spawnFootstep(x, surface, z, water, node.currentYaw);
      }
    }
  }

  renderFrame(dtSec: number): void {
    const gameDt = dtSec * this.playbackSpeed;
    this.elapsedSec += gameDt;
    this.smokeTimer += gameDt;
    this.cameraRig.update(dtSec);
    this.lighting.frame(this.cameraRig.camera, this.cameraRig.target);
    this.terrain.updateWater(this.elapsedSec);
    this.vfx.update(gameDt);

    const alpha = Math.max(0, Math.min(1, (performance.now() - this.lastSnapshotTime) / this.snapshotIntervalMs));
    const emitSmoke = this.smokeTimer >= 0.22;
    if (emitSmoke) this.smokeTimer = 0;

    for (const node of this.entityNodes.values()) {
      if (!node.root.visible) continue;
      if (this.playbackSpeed === 0) continue;
      const position = node.root.position;
      const x = THREE.MathUtils.lerp(node.prevPos.x, node.targetPos.x, alpha);
      const z = THREE.MathUtils.lerp(node.prevPos.z, node.targetPos.z, alpha);
      const distance = Math.hypot(x - position.x, z - position.z);
      position.set(x, this.terrain.getHeightAtWorld(x, z), z);
      if (node.kind === 'unit' || distance > 0) {
        this.terrain.getNormalAtWorld(x, z, this.groundNormal);
        node.groundMarks.quaternion.setFromUnitVectors(this.up, this.groundNormal);
        node.groundMarks.position.copy(this.groundNormal).multiplyScalar(0.034);
      }
      if (node.kind === 'unit') this.animateUnit(node, distance, dtSec);
      else node.mixer?.update(gameDt);

      if (node.kind === 'unit' && !node.isTranslating && (node.action === 'gathering' || node.action === 'building')) {
        node.workFxTimer -= gameDt;
        if (node.workFxTimer <= 0) {
          node.workFxTimer = 0.82;
          const fwdX = Math.sin(node.model.rotation.y) * 0.42;
          const fwdZ = Math.cos(node.model.rotation.y) * 0.42;
          const fx = node.root.position.x + fwdX;
          const fy = node.root.position.y + 0.35;
          const fz = node.root.position.z + fwdZ;

          if (node.action === 'building') {
            this.vfx.spawnBurst(fx, fy, fz, 0xd4af5f, 4, 1.0, 0.42);
            if (node.ownerId === 0) this.onWorkTickFeedback?.('build');
          } else if (node.carryType) {
            const meta = RESOURCE_LABEL_META[node.carryType];
            this.vfx.spawnBurst(fx, fy, fz, meta.particleHex, 4, 0.95, 0.42);
            if (node.ownerId === 0) {
              const kind =
                node.carryType === 'wood'
                  ? 'wood'
                  : node.carryType === 'food'
                    ? 'food'
                    : 'mine';
              this.onWorkTickFeedback?.(kind);
            }
          }
        }
      }

      if (emitSmoke && node.kind === 'building' && node.fog.state === FogState.VISIBLE) {
        const hpRatio = node.hp / Math.max(1, node.maxHp);
        const complete = (node.constructionProgress ?? 1) >= 1;
        if (complete && hpRatio < 0.65) {
          this.vfx.spawnDamageSmoke(
            node.root.position.x,
            node.root.position.y,
            node.root.position.z,
            hpRatio < 0.35,
          );
        }
      }
    }

    for (let i = this.floatingLabels.length - 1; i >= 0; i--) {
      const l = this.floatingLabels[i]!;
      l.ageSec += dtSec;
      if (l.ageSec >= l.durationSec) {
        this.floatingLabels.splice(i, 1);
      }
    }

    for (let i = this.pulses.length - 1; i >= 0; i--) {
      const p = this.pulses[i]!;
      p.ageSec += dtSec;
      const t = p.ageSec / p.durationSec;
      if (t >= 1) {
        this.scene.remove(p.mesh);
        p.mesh.geometry.dispose();
        (p.mesh.material as THREE.Material).dispose();
        this.pulses.splice(i, 1);
      } else {
        p.mesh.scale.setScalar(1 + t * 2.1);
        (p.mesh.material as THREE.MeshBasicMaterial).opacity = 0.9 * (1 - t);
      }
    }

    this.reflections.render(this.renderer, this.cameraRig.camera, performance.now() * 0.001);
    this.renderer.render(this.scene, this.cameraRig.camera);
  }

  dispose(): void {
    this.reflections.dispose();
    this.sceneryFog.dispose();
    this.rings.dispose();
    this.riverbank.dispose();
    this.vfx.dispose();
    this.lighting.dispose();
    this.terrain.dispose();
    this.renderer.dispose();
  }
}

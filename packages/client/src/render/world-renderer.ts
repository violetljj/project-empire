import * as THREE from 'three';
import {
  MILLI_TILE,
  TEAM_COLORS,
  type EntityActionState,
  type EntityId,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type ResourceType,
} from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';
import { VfxSystem } from './vfx-system.js';

interface EntityVisualNode {
  root: THREE.Group;
  model: THREE.Group;
  selectionRing: THREE.Mesh;
  hoverRing: THREE.Mesh;
  mixer: THREE.AnimationMixer | null;
  clips: Map<string, THREE.AnimationAction>;
  activeClipName: string | null;
  prevPos: THREE.Vector3;
  targetPos: THREE.Vector3;
  isTranslating: boolean;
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
  if (isTranslating && (action === 'gathering' || action === 'building' || action === 'attacking')) {
    return ['walk', 'idle'];
  }
  switch (action) {
    case 'moving':
    case 'returning':
      return ['walk', 'idle'];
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
  private readonly projectileMeshes = new Map<number, THREE.Mesh>();
  private readonly pulses: PulseMarker[] = [];
  private readonly floatingLabels: FloatingLabel[] = [];
  private readonly rallyMarker: THREE.Group;
  private readonly buildGhostGroup: THREE.Group;
  private readonly buildGhostFill: THREE.Mesh;
  private readonly buildGhostBorder: THREE.LineSegments;

  private hoveredEntityId: EntityId | null = null;
  private lastSnapshotTime = performance.now();
  private elapsedSec = 0;
  private smokeTimer = 0;

  onDepositFeedback?: (resource: ResourceType, amount: number) => void;
  onWorkTickFeedback?: (kind: 'wood' | 'mine' | 'food' | 'build') => void;

  constructor(
    canvas: HTMLCanvasElement,
    map: MapDocument,
    private readonly assets: AssetManager,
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
    this.renderer.toneMappingExposure = 1.08;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x111720);

    this.cameraRig = new IsometricCameraRig(
      map.width,
      map.height,
      window.innerWidth,
      window.innerHeight,
    );

    const hemi = new THREE.HemisphereLight(0xfff4d6, 0x3b4d63, 0.85);
    this.scene.add(hemi);

    const sun = new THREE.DirectionalLight(0xffe7ba, 1.85);
    sun.position.set(map.width * 0.85, 52, map.height * 0.2);
    sun.target.position.set(map.width * 0.5, 0, map.height * 0.5);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    const d = Math.max(map.width, map.height) * 0.65;
    sun.shadow.camera.left = -d;
    sun.shadow.camera.right = d;
    sun.shadow.camera.top = d;
    sun.shadow.camera.bottom = -d;
    sun.shadow.camera.near = 5;
    sun.shadow.camera.far = 180;
    sun.shadow.bias = -0.0005;
    this.scene.add(sun);
    this.scene.add(sun.target);

    this.terrain = buildTerrainRig(map, assets);
    this.scene.add(this.terrain.group);
    this.scatterSceneProps(map);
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

  setHoveredEntity(id: EntityId | null): void {
    if (this.hoveredEntityId === id) return;
    if (this.hoveredEntityId !== null) {
      const prev = this.entityNodes.get(this.hoveredEntityId);
      if (prev) prev.hoverRing.visible = false;
    }
    this.hoveredEntityId = id;
    if (id !== null) {
      const next = this.entityNodes.get(id);
      if (next) next.hoverRing.visible = true;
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

  private scatterSceneProps(map: MapDocument): void {
    const hasGrass = this.assets.hasModel('prop_flowers_grass');
    const hasRocks = this.assets.hasModel('prop_rock_cluster');
    if (!hasGrass && !hasRocks) return;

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
            propsGroup.add(prop);
            grassCount++;
          }
        } else if (hasRocks && t === 'rock' && hash % 19 === 0 && rockCount < 45) {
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
    this.scene.add(propsGroup);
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
    this.lastSnapshotTime = performance.now();
    this.terrain.updateFog(snapshot.fogGrid);

    const colorIdxByPlayer = new Map<number, number>();
    for (const p of snapshot.players) colorIdxByPlayer.set(p.playerId, p.colorIndex);

    const aliveIds = new Set<EntityId>();
    let showRally: { x: number; z: number } | null = null;

    for (const e of snapshot.entities) {
      aliveIds.add(e.id);
      const wx = e.x / MILLI_TILE;
      const wz = e.y / MILLI_TILE;
      const wy = this.terrain.getHeightAtWorld(wx, wz);

      let node = this.entityNodes.get(e.id);
      if (!node || node.defId !== e.defId || node.age !== e.age) {
        if (node) this.scene.remove(node.root);
        node = this.createNode(e, colorIdxByPlayer.get(e.ownerId) ?? 0, wx, wy, wz);
        this.entityNodes.set(e.id, node);
        this.scene.add(node.root);
      }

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
      const isTranslating = dx * dx + dz * dz > 0.00018;

      node.prevPos.copy(node.root.position);
      node.targetPos.set(wx, wy, wz);
      node.isTranslating = isTranslating;
      node.action = e.action;
      node.hp = e.hp;
      node.maxHp = e.maxHp;
      node.carryType = e.carryType;
      node.carryAmount = newCarry;
      node.constructionProgress = e.constructionProgress;
      node.resourceRemaining = e.resourceRemaining;
      node.footprintTilesX = e.footprintTilesX;

      this.playClip(node, e.action, isTranslating);

      if (e.kind === 'unit') {
        const rad = (e.facingMilliDeg / 1000) * (Math.PI / 180);
        node.model.rotation.y = Math.PI / 2 - rad;
      } else if (e.kind === 'resource') {
        node.model.rotation.y = (e.facingMilliDeg / 1000) * (Math.PI / 180);
      }

      if (e.kind === 'building' && e.constructionProgress !== undefined) {
        const p = Math.max(0.18, e.constructionProgress);
        node.model.scale.y = p;
      } else {
        node.model.scale.y = 1;
      }

      const isSelected = selectedIds.has(e.id);
      node.selectionRing.visible = isSelected;
      node.hoverRing.visible = this.hoveredEntityId === e.id && !isSelected;
      if (isSelected && e.rallyX !== undefined && e.rallyY !== undefined) {
        showRally = { x: e.rallyX / MILLI_TILE, z: e.rallyY / MILLI_TILE };
      }
    }

    for (const [id, node] of this.entityNodes.entries()) {
      if (!aliveIds.has(id)) {
        node.mixer?.stopAllAction();
        this.scene.remove(node.root);
        this.entityNodes.delete(id);
      }
    }

    if (showRally) {
      this.rallyMarker.visible = true;
      this.rallyMarker.position.set(
        showRally.x,
        this.terrain.getHeightAtWorld(showRally.x, showRally.z),
        showRally.z,
      );
    } else {
      this.rallyMarker.visible = false;
    }

    const aliveProj = new Set<number>();
    for (const p of snapshot.projectiles) {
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

    const ringGeo = new THREE.RingGeometry(ringRadius * 0.84, ringRadius, 24);
    ringGeo.rotateX(-Math.PI / 2);
    const ringColor =
      entity.ownerId >= 0
        ? new THREE.Color(TEAM_COLORS[colorIndex] ?? '#f6e05e')
        : new THREE.Color(0xf6e05e);
    const ringMat = new THREE.MeshBasicMaterial({
      color: ringColor.lerp(new THREE.Color(0xffffff), 0.35),
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
    });
    const selectionRing = new THREE.Mesh(ringGeo, ringMat);
    selectionRing.position.y = 0.06;
    selectionRing.visible = false;
    root.add(selectionRing);

    const hoverGeo = new THREE.RingGeometry(ringRadius * 0.88, ringRadius * 1.05, 24);
    hoverGeo.rotateX(-Math.PI / 2);
    const hoverMat = new THREE.MeshBasicMaterial({
      color: entity.kind === 'resource' ? 0x38bdf8 : entity.ownerId === 0 ? 0xf6e05e : 0xf87171,
      transparent: true,
      opacity: 0.78,
      side: THREE.DoubleSide,
    });
    const hoverRing = new THREE.Mesh(hoverGeo, hoverMat);
    hoverRing.position.y = 0.07;
    hoverRing.visible = false;
    root.add(hoverRing);

    const node: EntityVisualNode = {
      root,
      model,
      selectionRing,
      hoverRing,
      mixer,
      clips,
      activeClipName: null,
      prevPos: new THREE.Vector3(wx, wy, wz),
      targetPos: new THREE.Vector3(wx, wy, wz),
      isTranslating: false,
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
    return this.entityNodes.get(id)?.root.position.clone() ?? null;
  }

  renderWorldOverlay(
    ctx: CanvasRenderingContext2D,
    viewportRect: DOMRect,
    selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null,
  ): void {
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    const dpr = ctx.canvas.width / Math.max(1, viewportRect.width);
    const tmp = new THREE.Vector3();

    for (const [id, node] of this.entityNodes.entries()) {
      if (node.kind === 'resource') continue;
      const isSelected = selectedIds.has(id);
      const damaged = node.hp < node.maxHp;
      const underBuild =
        node.kind === 'building' &&
        node.constructionProgress !== undefined &&
        node.constructionProgress < 1;

      if (!isSelected && !damaged && !underBuild) continue;

      tmp.copy(node.root.position);
      tmp.y += node.kind === 'building' ? 2.6 : 1.15;
      const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
      if (
        sp.x < -40 ||
        sp.x > viewportRect.width + 40 ||
        sp.y < 42 ||
        sp.y > viewportRect.height - 190
      ) {
        continue;
      }

      const barW = (node.kind === 'building' ? 54 : 30) * dpr;
      const barH = (node.kind === 'building' ? 5.5 : 4) * dpr;
      const x = (sp.x - viewportRect.left) * dpr - barW * 0.5;
      const y = (sp.y - viewportRect.top) * dpr;

      const ratio = underBuild
        ? Math.max(0.02, Math.min(1, node.constructionProgress ?? 0))
        : Math.max(0, Math.min(1, node.hp / Math.max(1, node.maxHp)));

      ctx.fillStyle = 'rgba(10, 12, 16, 0.78)';
      ctx.fillRect(x - 1, y - 1, barW + 2, barH + 2);

      if (underBuild) {
        ctx.fillStyle = '#f6e05e';
      } else if (ratio > 0.55) {
        ctx.fillStyle = node.ownerId === 0 ? '#48bb78' : '#ef4444';
      } else if (ratio > 0.28) {
        ctx.fillStyle = '#ecc94b';
      } else {
        ctx.fillStyle = '#f56565';
      }
      ctx.fillRect(x, y, barW * ratio, barH);
    }

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = `700 ${Math.round(12.5 * dpr)}px "Segoe UI", "Microsoft YaHei", sans-serif`;
    for (const lbl of this.floatingLabels) {
      const t = lbl.ageSec / lbl.durationSec;
      tmp.set(lbl.wx, lbl.wy + t * 1.15, lbl.wz);
      const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
      const x = (sp.x - viewportRect.left) * dpr;
      const y = (sp.y - viewportRect.top) * dpr;
      ctx.save();
      ctx.globalAlpha = Math.max(0, 1 - t * t);
      ctx.fillStyle = 'rgba(8, 10, 14, 0.82)';
      ctx.fillText(lbl.text, x + 1 * dpr, y + 1 * dpr);
      ctx.fillStyle = lbl.color;
      ctx.fillText(lbl.text, x, y);
      ctx.restore();
    }

    if (hoverBadge) {
      const node = this.entityNodes.get(hoverBadge.entityId);
      if (node) {
        tmp.copy(node.root.position);
        tmp.y += node.kind === 'building' ? 2.8 : node.defId.includes('tree') ? 2.1 : 1.1;
        const sp = this.cameraRig.projectWorldToScreen(tmp, viewportRect);
        const cx = (sp.x - viewportRect.left) * dpr;
        const cy = (sp.y - viewportRect.top) * dpr;
        const label = hoverBadge.subtitle ? `${hoverBadge.title} · ${hoverBadge.subtitle}` : hoverBadge.title;
        ctx.font = `600 ${Math.round(11.5 * dpr)}px "Segoe UI", "Microsoft YaHei", sans-serif`;
        const padX = 8 * dpr;
        const textW = ctx.measureText(label).width;
        const boxW = textW + padX * 2;
        const boxH = 22 * dpr;
        const clampedCx = Math.max(
          boxW * 0.5 + 8 * dpr,
          Math.min(ctx.canvas.width - boxW * 0.5 - 8 * dpr, cx),
        );
        const clampedCy = Math.max(48 * dpr, cy);

        ctx.fillStyle = 'rgba(16, 14, 11, 0.90)';
        ctx.strokeStyle = hoverBadge.accentColor;
        ctx.lineWidth = 1.2 * dpr;
        ctx.beginPath();
        ctx.roundRect(clampedCx - boxW * 0.5, clampedCy - boxH * 0.5, boxW, boxH, 4 * dpr);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = '#f8f0dc';
        ctx.fillText(label, clampedCx, clampedCy);
      }
    }
  }

  renderFrame(dtSec: number): void {
    this.elapsedSec += dtSec;
    this.smokeTimer += dtSec;
    this.cameraRig.update(dtSec);
    this.terrain.updateWater(this.elapsedSec);
    this.vfx.update(dtSec);

    const alpha = Math.max(0, Math.min(1, (performance.now() - this.lastSnapshotTime) / 50));
    const emitSmoke = this.smokeTimer >= 0.22;
    if (emitSmoke) this.smokeTimer = 0;

    for (const node of this.entityNodes.values()) {
      node.root.position.lerpVectors(node.prevPos, node.targetPos, alpha);

      if (node.mixer) {
        node.mixer.update(dtSec);
      } else if (node.kind === 'unit') {
        const t = this.elapsedSec * 10 + node.phaseOffset;
        if (node.isTranslating || node.action === 'moving' || node.action === 'returning') {
          node.model.position.y = Math.abs(Math.sin(t)) * 0.085;
          node.model.rotation.z = Math.sin(t) * 0.07;
          node.model.rotation.x = 0.06;
        } else if (
          node.action === 'gathering' ||
          node.action === 'building' ||
          node.action === 'attacking'
        ) {
          node.model.position.y = 0;
          node.model.rotation.z = 0;
          node.model.rotation.x = Math.max(0, Math.sin(t * 0.85)) * 0.34;
        } else {
          node.model.position.y = 0;
          node.model.rotation.x = 0;
          node.model.rotation.z = 0;
        }
      }

      if (node.kind === 'unit' && !node.isTranslating && (node.action === 'gathering' || node.action === 'building')) {
        node.workFxTimer -= dtSec;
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

      if (emitSmoke && node.kind === 'building') {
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

    this.renderer.render(this.scene, this.cameraRig.camera);
  }

  dispose(): void {
    this.renderer.dispose();
  }
}

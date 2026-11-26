import * as THREE from 'three';
import {
  MILLI_TILE,
  TEAM_COLORS,
  type EntityId,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
} from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { IsometricCameraRig } from './camera-rig.js';
import { buildTerrainRig, type TerrainRig } from './terrain-builder.js';

interface EntityVisualNode {
  root: THREE.Group;
  model: THREE.Group;
  selectionRing: THREE.Mesh;
  prevPos: THREE.Vector3;
  targetPos: THREE.Vector3;
  defId: string;
  age: string;
  ownerId: number;
}

interface PulseMarker {
  mesh: THREE.Mesh;
  ageSec: number;
  durationSec: number;
}

export class WorldRenderer {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene: THREE.Scene;
  readonly cameraRig: IsometricCameraRig;
  readonly terrain: TerrainRig;

  private readonly entityNodes = new Map<EntityId, EntityVisualNode>();
  private readonly projectileMeshes = new Map<number, THREE.Mesh>();
  private readonly pulses: PulseMarker[] = [];
  private readonly rallyMarker: THREE.Group;
  private readonly buildGhost: THREE.Mesh;

  private lastSnapshotTime = performance.now();
  private elapsedSec = 0;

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

    // Warm medieval daylight lighting rig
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

    // Terrain + Water + GPU Fog of War
    this.terrain = buildTerrainRig(map);
    this.scene.add(this.terrain.group);

    // Rally flag marker
    this.rallyMarker = new THREE.Group();
    const pole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.03, 0.03, 1.3, 6),
      new THREE.MeshStandardMaterial({ color: 0xdddddd }),
    );
    pole.position.y = 0.65;
    const flag = new THREE.Mesh(
      new THREE.BoxGeometry(0.45, 0.28, 0.04),
      new THREE.MeshStandardMaterial({ color: 0xf6e05e, emissive: 0x5c4a08 }),
    );
    flag.position.set(0.22, 1.12, 0);
    this.rallyMarker.add(pole, flag);
    this.rallyMarker.visible = false;
    this.scene.add(this.rallyMarker);

    // Building placement preview ghost
    this.buildGhost = new THREE.Mesh(
      new THREE.BoxGeometry(2, 1.2, 2),
      new THREE.MeshStandardMaterial({
        color: 0x38a169,
        transparent: true,
        opacity: 0.48,
      }),
    );
    this.buildGhost.visible = false;
    this.scene.add(this.buildGhost);
  }

  resize(widthPx: number, heightPx: number): void {
    this.renderer.setSize(widthPx, heightPx, false);
    this.cameraRig.resize(widthPx, heightPx);
  }

  spawnOrderPulse(wx: number, wz: number, colorHex = 0x48bb78): void {
    const geo = new THREE.RingGeometry(0.18, 0.34, 20);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.9,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(wx, this.terrain.getHeightAtWorld(wx, wz) + 0.08, wz);
    this.scene.add(mesh);
    this.pulses.push({ mesh, ageSec: 0, durationSec: 0.55 });
  }

  updateBuildGhost(tileX: number, tileY: number, tilesX: number, tilesY: number, visible: boolean): void {
    this.buildGhost.visible = visible;
    if (!visible) return;
    this.buildGhost.scale.set(tilesX * 0.48, 1, tilesY * 0.48);
    const cx = tileX + tilesX * 0.5;
    const cz = tileY + tilesY * 0.5;
    const y = this.terrain.getHeightAtWorld(cx, cz);
    this.buildGhost.position.set(cx, y + 0.6, cz);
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

      node.prevPos.copy(node.root.position);
      node.targetPos.set(wx, wy, wz);

      // Rotate unit toward facing direction (sim +X is 0 deg, +Z is 90 deg; model forward is +Z)
      if (e.kind === 'unit') {
        const rad = (e.facingMilliDeg / 1000) * (Math.PI / 180);
        node.model.rotation.y = Math.PI / 2 - rad;
      } else if (e.kind === 'resource') {
        node.model.rotation.y = (e.facingMilliDeg / 1000) * (Math.PI / 180);
      }

      // Scale buildings vertically during construction
      if (e.kind === 'building' && e.constructionProgress !== undefined) {
        const p = Math.max(0.18, e.constructionProgress);
        node.model.scale.y = p;
      } else {
        node.model.scale.y = 1;
      }

      const isSelected = selectedIds.has(e.id);
      node.selectionRing.visible = isSelected;
      if (isSelected && e.rallyX !== undefined && e.rallyY !== undefined) {
        showRally = { x: e.rallyX / MILLI_TILE, z: e.rallyY / MILLI_TILE };
      }
    }

    // Remove dead/hidden entities
    for (const [id, node] of this.entityNodes.entries()) {
      if (!aliveIds.has(id)) {
        this.scene.remove(node.root);
        this.entityNodes.delete(id);
      }
    }

    // Sync rally flag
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

    // Sync projectiles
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

    const model = this.assets.createEntityVisual(entity, colorIndex);
    root.add(model);

    const ringRadius =
      entity.kind === 'building'
        ? Math.max(entity.footprintTilesX ?? 2, entity.footprintTilesY ?? 2) * 0.62
        : entity.kind === 'resource'
          ? 0.58
          : Math.max(0.45, (entity.radiusMilli ?? 300) / MILLI_TILE + 0.16);

    const ringGeo = new THREE.RingGeometry(ringRadius * 0.84, ringRadius, 24);
    ringGeo.rotateX(-Math.PI / 2);
    const ringColor =
      entity.ownerId >= 0 ? new THREE.Color(TEAM_COLORS[colorIndex] ?? '#f6e05e') : new THREE.Color(0xf6e05e);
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

    return {
      root,
      model,
      selectionRing,
      prevPos: new THREE.Vector3(wx, wy, wz),
      targetPos: new THREE.Vector3(wx, wy, wz),
      defId: entity.defId,
      age: entity.age,
      ownerId: entity.ownerId,
    };
  }

  getEntityWorldPosition(id: EntityId): THREE.Vector3 | null {
    return this.entityNodes.get(id)?.root.position.clone() ?? null;
  }

  renderFrame(dtSec: number): void {
    this.elapsedSec += dtSec;
    this.cameraRig.update(dtSec);
    this.terrain.updateWater(this.elapsedSec);

    // Smooth 20 TPS -> 60-144 FPS interpolation
    const alpha = Math.max(0, Math.min(1, (performance.now() - this.lastSnapshotTime) / 50));
    for (const node of this.entityNodes.values()) {
      node.root.position.lerpVectors(node.prevPos, node.targetPos, alpha);
    }

    // Animate order pulses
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

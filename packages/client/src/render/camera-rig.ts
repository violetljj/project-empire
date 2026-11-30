import * as THREE from 'three';
import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { getGamePreferences, getPanKeys } from '../app/game-preferences.js';

const NEAR = 4;
const DEFAULT_AZIMUTH = Math.PI / 4;
const DEFAULT_PITCH = Math.atan2(30, Math.hypot(28, 28));
const MIN_PITCH = 0.42; // ~24 deg cinematic low battle angle
const MAX_PITCH = 1.08; // ~62 deg high tactical overview
const SHOWCASE_SPEED = .065;
const CAMERA_INPUT_SETTLE_MS = 100;
const MAX_ZOOM = 24; // Frustum height in tiles. Keep the same tactical scale on large maps.

/**
 * Orthographic Isometric 2.5D/3D Camera Rig (AoE2/AoE4 hybrid golden angle).
 * Default Azimuth 45 deg, Pitch ~37 deg; supports smooth 360 deg middle-mouse orbit & pitch tilt.
 */
export class IsometricCameraRig {
  readonly camera: THREE.OrthographicCamera;
  readonly target = new THREE.Vector3(16, 0.75, 48);

  private readonly mapWidth: number;
  private readonly mapHeight: number;
  private readonly raycaster = new THREE.Raycaster();
  private readonly screenPoint = new THREE.Vector2();
  private readonly projected = new THREE.Vector3();
  private readonly triangle = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()] as const;
  private readonly hit = new THREE.Vector3();
  private readonly groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.75);
  private terrainMesh: THREE.Mesh | null = null;
  private terrainGrid: THREE.BufferGeometry | null = null;
  private waterGrid: THREE.BufferGeometry | null = null;
  private waterOffsets?: Int32Array;
  private sampleGround?: (x: number, z: number) => number;
  private boundsCache: [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] | null = null;

  frustumHeight = 16.5;
  azimuth = DEFAULT_AZIMUTH;
  pitch = DEFAULT_PITCH;
  private readonly minZoom = 9;
  private readonly orbitDistance: number;
  private showcasePitch: number | null = null;
  private readonly keysPressed = new Set<string>();
  private manualMotionUntil = 0;
  private aspect = 16 / 9;

  // At maximum zoom-out the near edge can hold a highland tower. Centre the depth budget
  // around the target; translation along this axis preserves orthographic framing and picking.
  private readonly viewOffset = new THREE.Vector3();
  private impactRight = 0;
  private impactUp = 0;

  /** A view-space impulse leaves the player's focus, orbit and orders untouched. */
  setImpactOffset(right: number, up: number): void {
    if (right === this.impactRight && up === this.impactUp) return;
    this.impactRight = right;
    this.impactUp = up;
    this.syncCameraTransform();
  }

  constructor(mapWidth: number, mapHeight: number, widthPx: number, heightPx: number) {
    this.mapWidth = mapWidth;
    this.mapHeight = mapHeight;
    this.aspect = Math.max(0.5, widthPx / Math.max(1, heightPx));
    // At the lowest pitch, a corner is halfHeight*cot(pitch) deeper than the focus.
    // Keep another twelve world units of vertical clearance for highland roofs and the map skirt.
    const depth = MAX_ZOOM * .5 / Math.tan(MIN_PITCH) + 12 / Math.sin(MIN_PITCH);
    const far = Math.max(155, NEAR + 2 * Math.ceil(depth));
    this.orbitDistance = (NEAR + far) * .5;

    const halfH = this.frustumHeight / 2;
    const halfW = halfH * this.aspect;
    this.camera = new THREE.OrthographicCamera(-halfW, halfW, halfH, -halfH, NEAR, far);
    this.updateViewOffset();
    this.syncCameraTransform();
  }

  private updateViewOffset(): void {
    const horiz = Math.cos(this.pitch) * this.orbitDistance;
    this.viewOffset.set(
      Math.sin(this.azimuth) * horiz,
      Math.sin(this.pitch) * this.orbitDistance,
      Math.cos(this.azimuth) * horiz,
    );
  }

  /** Start touring the current focus; switching back keeps the exact last view. */
  setShowcaseOrbit(enabled: boolean): void {
    if (enabled && this.showcasePitch === null) this.showcasePitch = Math.min(this.pitch, DEFAULT_PITCH - .12);
    if (!enabled) this.showcasePitch = null;
  }

  orbitByScreenDelta(dxPx: number, dyPx: number): void {
    if (this.showcasePitch !== null || (!dxPx && !dyPx)) return;
    this.markManualMotion();
    this.azimuth -= dxPx * 0.0065;
    this.pitch = Math.max(MIN_PITCH, Math.min(MAX_PITCH, this.pitch + dyPx * 0.0045));
    this.updateViewOffset();
    this.syncCameraTransform();
  }

  resetOrbit(): void {
    if (this.showcasePitch !== null) return;
    this.azimuth = DEFAULT_AZIMUTH;
    this.pitch = DEFAULT_PITCH;
    this.updateViewOffset();
    this.syncCameraTransform();
  }

  resize(widthPx: number, heightPx: number): void {
    this.aspect = Math.max(0.5, widthPx / Math.max(1, heightPx));
    this.updateProjection();
  }

  private updateProjection(): void {
    const halfH = this.frustumHeight / 2;
    const halfW = halfH * this.aspect;
    this.camera.left = -halfW;
    this.camera.right = halfW;
    this.camera.top = halfH;
    this.camera.bottom = -halfH;
    this.camera.updateProjectionMatrix();
    this.boundsCache = null;
  }

  zoomBy(delta: number): void {
    if (this.showcasePitch !== null) return;
    this.frustumHeight = Math.max(
      this.minZoom,
      Math.min(MAX_ZOOM, this.frustumHeight + delta * 1.8 * (getGamePreferences().zoomSensitivity / 100)),
    );
    this.updateProjection();
  }

  focusOnTile(tx: number, ty: number): void {
    this.target.x = Math.max(2, Math.min(this.mapWidth - 2, tx));
    this.target.z = Math.max(2, Math.min(this.mapHeight - 2, ty));
    if (this.sampleGround) this.target.y = this.sampleGround(this.target.x, this.target.z);
    this.syncCameraTransform();
  }

  panByScreenDelta(dxPx: number, dyPx: number, viewportHeightPx: number): void {
    if (this.showcasePitch !== null || (!dxPx && !dyPx)) return;
    this.markManualMotion();
    const worldPerPx = this.frustumHeight / Math.max(1, viewportHeightPx) * (getGamePreferences().panSpeed / 100);
    const cosA = Math.cos(this.azimuth);
    const sinA = Math.sin(this.azimuth);
    const rightX = cosA;
    const rightZ = -sinA;
    const downX = sinA;
    const downZ = cosA;

    const moveRight = -dxPx * worldPerPx;
    const moveDown = -dyPx * worldPerPx / Math.max(0.45, Math.sin(this.pitch));

    this.target.x += moveRight * rightX + moveDown * downX;
    this.target.z += moveRight * rightZ + moveDown * downZ;
    this.clampTarget();
    this.syncCameraTransform();
  }

  hasRecentManualMotion(now: number): boolean { return now < this.manualMotionUntil; }

  private markManualMotion(): void { this.manualMotionUntil = performance.now() + CAMERA_INPUT_SETTLE_MS; }

  setKey(code: string, down: boolean): void {
    if (down && (code.startsWith('Arrow') || (getPanKeys() === 'wasd' && ['KeyA', 'KeyD', 'KeyW', 'KeyS'].includes(code)))) this.keysPressed.add(code);
    else this.keysPressed.delete(code);
  }

  clearKeys(): void { this.keysPressed.clear(); }

  update(dtSec: number): void {
    if (this.showcasePitch !== null) {
      this.azimuth += SHOWCASE_SPEED * dtSec;
      this.pitch = THREE.MathUtils.damp(this.pitch, this.showcasePitch, 1.4, dtSec);
      this.updateViewOffset();
      this.syncCameraTransform();
      return;
    }
    let sx = 0;
    let sy = 0;
    const wasd = getPanKeys() === 'wasd';
    if (this.keysPressed.has('ArrowLeft') || (wasd && this.keysPressed.has('KeyA'))) sx -= 1;
    if (this.keysPressed.has('ArrowRight') || (wasd && this.keysPressed.has('KeyD'))) sx += 1;
    if (this.keysPressed.has('ArrowUp') || (wasd && this.keysPressed.has('KeyW'))) sy -= 1;
    if (this.keysPressed.has('ArrowDown') || (wasd && this.keysPressed.has('KeyS'))) sy += 1;

    if (sx !== 0 || sy !== 0) {
      this.markManualMotion();
      const speed = this.frustumHeight * 1.15 * dtSec * (getGamePreferences().panSpeed / 100);
      const cosA = Math.cos(this.azimuth);
      const sinA = Math.sin(this.azimuth);
      const rightX = cosA;
      const rightZ = -sinA;
      const downX = sinA;
      const downZ = cosA;

      this.target.x += (sx * rightX + sy * downX) * speed;
      this.target.z += (sx * rightZ + sy * downZ) * speed;
      this.clampTarget();
      this.syncCameraTransform();
    }
  }

  private clampTarget(): void {
    this.target.x = Math.max(0, Math.min(this.mapWidth, this.target.x));
    this.target.z = Math.max(0, Math.min(this.mapHeight, this.target.z));
  }

  private syncCameraTransform(): void {
    this.boundsCache = null;
    this.camera.position.copy(this.target).add(this.viewOffset);
    this.camera.lookAt(this.target);
    if (this.impactRight || this.impactUp) {
      this.camera.translateX(this.impactRight);
      this.camera.translateY(this.impactUp);
    }
    this.camera.updateMatrixWorld();
  }

  bindTerrain(mesh: THREE.Mesh, sampleGround?: (x: number, z: number) => number, water?: THREE.Mesh): void {
    this.terrainMesh = mesh;
    this.sampleGround = sampleGround;
    mesh.updateWorldMatrix(true, false);
    const geometry = mesh.geometry;
    this.terrainGrid = geometry.hasAttribute('aSplat') && geometry.index?.count === this.mapWidth * this.mapHeight * 6
      && mesh.matrixWorld.equals(new THREE.Matrix4()) ? geometry : null;
    if (this.terrainGrid && !geometry.boundingBox) geometry.computeBoundingBox();
    this.waterGrid = water?.visible ? water.geometry : null;
    if (this.waterGrid) {
      this.waterGrid.computeBoundingBox();
      // Each wet tile has a four-triangle fan starting at its centre (terrain-builder).
      const positions = this.waterGrid.getAttribute('position');
      this.waterOffsets = new Int32Array(this.mapWidth * this.mapHeight).fill(-1);
      for (let i = 0; i < positions.count; i += 5) {
        const tile = Math.floor(positions.getZ(i)) * this.mapWidth + Math.floor(positions.getX(i));
        this.waterOffsets[tile] = i / 5 * 12;
      }
    }
    this.boundsCache = null;
  }

  screenToWorld(clientX: number, clientY: number, rect: DOMRect): THREE.Vector3 | null {
    const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
    return this.cast(ndcX, ndcY);
  }

  private cast(ndcX: number, ndcY: number): THREE.Vector3 | null {
    this.raycaster.setFromCamera(this.screenPoint.set(ndcX, ndcY), this.camera);
    if (this.terrainGrid) {
      const surface = this.hitTerrainGrid(this.terrainGrid);
      if (surface) return surface;
    } else if (this.terrainMesh) {
      const surface = this.raycaster.intersectObject(this.terrainMesh, false)[0];
      if (surface) return surface.point;
    }
    // Outside the board the continuation of the view still has a minimap footprint.
    const hit = new THREE.Vector3();
    return this.raycaster.ray.intersectPlane(this.groundPlane, hit) ? hit : null;
  }

  /** The ray can only hit tiles between the highest and lowest terrain vertices.
   * Test their actual indexed triangles, including the near face of a steep ridge. */
  private hitTerrainGrid(geometry: THREE.BufferGeometry): THREE.Vector3 | null {
    const ray = this.raycaster.ray;
    const { origin, direction } = ray;
    const bounds = geometry.boundingBox!;
    const wetBounds = this.waterGrid?.boundingBox;
    const start = (Math.max(bounds.max.y, wetBounds?.max.y ?? -Infinity) - origin.y) / direction.y;
    const end = (Math.min(bounds.min.y, wetBounds?.min.y ?? Infinity) - origin.y) / direction.y;
    const x1 = origin.x + start * direction.x, x2 = origin.x + end * direction.x;
    const z1 = origin.z + start * direction.z, z2 = origin.z + end * direction.z;
    const left = Math.max(0, Math.ceil(Math.min(x1, x2)) - 1), right = Math.min(this.mapWidth - 1, Math.floor(Math.max(x1, x2)));
    const top = Math.max(0, Math.ceil(Math.min(z1, z2)) - 1), bottom = Math.min(this.mapHeight - 1, Math.floor(Math.max(z1, z2)));
    let highest = -Infinity;
    for (let z = top; z <= bottom; z++) for (let x = left; x <= right; x++) {
      const tile = z * this.mapWidth + x;
      highest = Math.max(highest, this.hitTriangles(geometry, tile * 6, 6));
      const wet = this.waterOffsets?.[tile] ?? -1;
      if (wet >= 0 && this.waterGrid) highest = Math.max(highest, this.hitTriangles(this.waterGrid, wet, 12));
    }
    return highest === -Infinity ? null : ray.at((highest - origin.y) / direction.y, new THREE.Vector3());
  }

  private hitTriangles(geometry: THREE.BufferGeometry, start: number, count: number): number {
    const positions = geometry.getAttribute('position'), indices = geometry.index!;
    const [a, b, c] = this.triangle;
    let highest = -Infinity;
    for (let i = start; i < start + count; i += 3) {
      a.fromBufferAttribute(positions, indices.getX(i));
      b.fromBufferAttribute(positions, indices.getX(i + 1));
      c.fromBufferAttribute(positions, indices.getX(i + 2));
      if (this.raycaster.ray.intersectTriangle(a, b, c, true, this.hit)) highest = Math.max(highest, this.hit.y);
    }
    return highest;
  }

  screenToMilli(clientX: number, clientY: number, rect: DOMRect): Vec2i | null {
    const p = this.screenToWorld(clientX, clientY, rect);
    if (!p) return null;
    return {
      x: Math.round(p.x * MILLI_TILE),
      y: Math.round(p.z * MILLI_TILE),
    };
  }

  projectWorldToScreen(pos: THREE.Vector3, rect: DOMRect, out = { x: 0, y: 0 }): { x: number; y: number } {
    const v = this.projected.copy(pos).project(this.camera);
    out.x = rect.left + (v.x * 0.5 + 0.5) * rect.width;
    out.y = rect.top + (-v.y * 0.5 + 0.5) * rect.height;
    return out;
  }

  getVisibleWorldBounds(_rect: DOMRect): [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] | null {
    if (this.boundsCache) return this.boundsCache;
    const tl = this.cast(-1, 1), tr = this.cast(1, 1);
    const br = this.cast(1, -1), bl = this.cast(-1, -1);
    if (!tl || !tr || !br || !bl) return null;
    return this.boundsCache = [tl, tr, br, bl];
  }
}

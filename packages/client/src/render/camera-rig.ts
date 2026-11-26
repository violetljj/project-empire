import * as THREE from 'three';
import { MILLI_TILE, type Vec2i } from '@empire/contracts';

const NEAR = 4, FAR = 155;

/**
 * Locked Orthographic Isometric 2.5D/3D Camera Rig (AoE2/AoE4 hybrid golden angle).
 * Azimuth 45 deg, Pitch ~38 deg for crisp 2.5D readability + genuine 3D elevation depth.
 */
export class IsometricCameraRig {
  readonly camera: THREE.OrthographicCamera;
  readonly target = new THREE.Vector3(16, 0.75, 48);

  private readonly mapWidth: number;
  private readonly mapHeight: number;
  private readonly raycaster = new THREE.Raycaster();
  private readonly groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.75);
  private terrainMesh: THREE.Mesh | null = null;
  private sampleGround?: (x: number, z: number) => number;
  private boundsCache: {
    key: string;
    corners: [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3];
  } | null = null;

  frustumHeight = 16.5;
  private readonly minZoom = 9;
  private readonly maxZoom = 44;
  private readonly keysPressed = new Set<string>();
  private aspect = 16 / 9;

  // At maximum zoom-out the near edge can hold a highland tower. Centre the depth budget
  // around the target; translation along this axis preserves orthographic framing and picking.
  private readonly viewOffset = new THREE.Vector3(28, 30, 28).setLength((NEAR + FAR) * 0.5);

  constructor(mapWidth: number, mapHeight: number, widthPx: number, heightPx: number) {
    this.mapWidth = mapWidth;
    this.mapHeight = mapHeight;
    this.aspect = Math.max(0.5, widthPx / Math.max(1, heightPx));

    const halfH = this.frustumHeight / 2;
    const halfW = halfH * this.aspect;
    this.camera = new THREE.OrthographicCamera(-halfW, halfW, halfH, -halfH, NEAR, FAR);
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
  }

  zoomBy(delta: number): void {
    this.frustumHeight = Math.max(
      this.minZoom,
      Math.min(this.maxZoom, this.frustumHeight + delta * 1.8),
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
    const worldPerPx = this.frustumHeight / Math.max(1, viewportHeightPx);
    // Screen right in isometric 45° view is (+X, -Z); screen down is (+X, +Z)
    const rightX = 0.7071;
    const rightZ = -0.7071;
    const downX = 0.7071;
    const downZ = 0.7071;

    const moveRight = -dxPx * worldPerPx;
    const moveDown = -dyPx * worldPerPx * 1.4;

    this.target.x += moveRight * rightX + moveDown * downX;
    this.target.z += moveRight * rightZ + moveDown * downZ;
    this.clampTarget();
    this.syncCameraTransform();
  }

  setKey(code: string, down: boolean): void {
    if (down) this.keysPressed.add(code);
    else this.keysPressed.delete(code);
  }

  update(dtSec: number): void {
    let sx = 0;
    let sy = 0;
    if (this.keysPressed.has('KeyA') || this.keysPressed.has('ArrowLeft')) sx -= 1;
    if (this.keysPressed.has('KeyD') || this.keysPressed.has('ArrowRight')) sx += 1;
    if (this.keysPressed.has('KeyW') || this.keysPressed.has('ArrowUp')) sy -= 1;
    if (this.keysPressed.has('KeyS') || this.keysPressed.has('ArrowDown')) sy += 1;

    if (sx !== 0 || sy !== 0) {
      const speed = this.frustumHeight * 1.15 * dtSec;
      const rightX = 0.7071;
      const rightZ = -0.7071;
      const downX = 0.7071;
      const downZ = 0.7071;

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
    this.camera.position.copy(this.target).add(this.viewOffset);
    this.camera.lookAt(this.target);
    this.camera.updateMatrixWorld();
  }

  bindTerrain(mesh: THREE.Mesh, sampleGround?: (x: number, z: number) => number): void {
    this.terrainMesh = mesh;
    this.sampleGround = sampleGround;
    mesh.updateWorldMatrix(true, false);
    this.boundsCache = null;
  }

  screenToWorld(clientX: number, clientY: number, rect: DOMRect): THREE.Vector3 | null {
    const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), this.camera);
    if (this.terrainMesh) {
      const surface = this.raycaster.intersectObject(this.terrainMesh, false)[0];
      if (surface) return surface.point;
    }
    // Outside the board the continuation of the view still has a minimap footprint.
    const hit = new THREE.Vector3();
    return this.raycaster.ray.intersectPlane(this.groundPlane, hit) ? hit : null;
  }

  screenToMilli(clientX: number, clientY: number, rect: DOMRect): Vec2i | null {
    const p = this.screenToWorld(clientX, clientY, rect);
    if (!p) return null;
    return {
      x: Math.round(p.x * MILLI_TILE),
      y: Math.round(p.z * MILLI_TILE),
    };
  }

  projectWorldToScreen(pos: THREE.Vector3, rect: DOMRect): { x: number; y: number } {
    const v = pos.clone().project(this.camera);
    return {
      x: rect.left + (v.x * 0.5 + 0.5) * rect.width,
      y: rect.top + (-v.y * 0.5 + 0.5) * rect.height,
    };
  }

  getVisibleWorldBounds(rect: DOMRect): [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] | null {
    const key = [this.target.x, this.target.y, this.target.z, this.frustumHeight, this.aspect,
      rect.width, rect.height].join('/');
    if (this.boundsCache?.key === key) return this.boundsCache.corners;
    const tl = this.screenToWorld(rect.left, rect.top, rect);
    const tr = this.screenToWorld(rect.right, rect.top, rect);
    const br = this.screenToWorld(rect.right, rect.bottom, rect);
    const bl = this.screenToWorld(rect.left, rect.bottom, rect);
    if (!tl || !tr || !br || !bl) return null;
    const corners: [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3] = [tl, tr, br, bl];
    this.boundsCache = { key, corners };
    return corners;
  }
}

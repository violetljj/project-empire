import * as THREE from 'three';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';

// The world scene has a fixed identity transform. Only a changed actor needs
// to propagate its matrices to its meshes, sockets and bones.
export class EntityGroup extends THREE.Group {
  private matrixDirty = true;
  matrixVersion = 0;
  retiring = false;

  invalidateMatrix(): void { this.matrixDirty = true; }

  override updateMatrixWorld(force?: boolean): void {
    if (!this.visible || (!force && !this.matrixDirty && !this.retiring)) return;
    super.updateMatrixWorld(true);
    this.matrixVersion++;
    this.matrixDirty = false;
  }
}

export const enum EntityVisibility { Hidden, ShadowOnly, InView }

/** Orthographic camera planes expanded by the model cylinder, its cast shadow and a four-tile margin. */
export class RenderBudget {
  private readonly clip = new THREE.Matrix4();
  private readonly lastClip = new THREE.Matrix4();
  readonly frustum = new THREE.Frustum();
  private readonly reach = Array.from({ length: 6 }, () => ({ across: 0, up: 0, shadow: 0 }));
  private frustumHeight = 0;
  private lastFogVersion = -1;
  distant = false;
  private readonly lobby = document.getElementById('skirmish-lobby-modal') as HTMLDialogElement | null;
  private readonly tree = document.getElementById('tech-tree-modal') as HTMLDialogElement | null;

  get modalOpen(): boolean { return !!(this.lobby?.open || this.tree?.open); }

  update(camera: THREE.OrthographicCamera, fogVersion: number): boolean {
    this.frustumHeight = (camera.top - camera.bottom) / camera.zoom;
    this.distant = this.frustumHeight >= 28;
    this.clip.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    if (this.clip.equals(this.lastClip) && this.lastFogVersion === fogVersion) return false;
    this.lastClip.copy(this.clip);
    this.lastFogVersion = fogVersion;
    this.frustum.setFromProjectionMatrix(this.clip);
    const sun = BATTLE_SUN_OFFSET;
    for (let index = 0; index < 6; index++) {
      const { normal } = this.frustum.planes[index]!;
      const reach = this.reach[index]!;
      reach.across = Math.hypot(normal.x, normal.z);
      // The top of the object and its ground shadow are the two extremes along each plane normal.
      reach.up = Math.max(0, normal.y);
      reach.shadow = Math.max(reach.up, -(normal.x * sun.x + normal.z * sun.z) / sun.y);
    }
    return true;
  }

  /** Use the cylinder's screen height: the camera is orthographic, so depth alone is irrelevant. */
  poseStride(radius: number, height: number): 1 | 2 | 3 {
    if (!this.distant) return 1;
    const vertical = this.frustum.planes[2]!.normal;
    const span = height * Math.abs(vertical.y) + 2 * radius * this.reach[2]!.across;
    if (this.frustumHeight >= 42 && span < this.frustumHeight * .035) return 3;
    return span < this.frustumHeight * .065 ? 2 : 1;
  }

  visibility(foot: THREE.Vector3, radius: number, height: number): EntityVisibility {
    let visible = EntityVisibility.InView;
    for (let i = 0; i < 6; i++) {
      const reach = this.reach[i]!;
      const extent = this.frustum.planes[i]!.distanceToPoint(foot) + radius * reach.across;
      if (extent + height * reach.up < 0) {
        if (extent + height * reach.shadow < -4) return EntityVisibility.Hidden;
        visible = EntityVisibility.ShadowOnly;
      }
    }
    return visible;
  }
}

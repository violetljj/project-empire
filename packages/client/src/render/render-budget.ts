import * as THREE from 'three';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';
import { FogState } from '@empire/contracts';
import type { FogSubject } from './scenery-fog.js';

// Scene.updateMatrixWorld normally walks even invisible subtrees, including every bone.
export class EntityGroup extends THREE.Group {
  override updateMatrixWorld(force?: boolean): void {
    if (this.visible) super.updateMatrixWorld(force);
  }
}

/** Orthographic camera planes expanded by the model cylinder, its cast shadow and a four-tile margin. */
export class RenderBudget {
  private readonly clip = new THREE.Matrix4();
  private readonly lastClip = new THREE.Matrix4();
  readonly frustum = new THREE.Frustum();
  private readonly reach = Array.from({ length: 6 }, () => ({ across: 0, vertical: 0 }));
  private readonly props: Array<{ fog: FogSubject; radius: number; height: number }> = [];
  private lastFogVersion = -1;
  private readonly lobby = document.getElementById('skirmish-lobby-modal') as HTMLDialogElement | null;
  private readonly tree = document.getElementById('tech-tree-modal') as HTMLDialogElement | null;

  get modalOpen(): boolean { return !!(this.lobby?.open || this.tree?.open); }

  trackProp(fog: FogSubject): void {
    const bounds = new THREE.Box3().setFromObject(fog.root);
    const size = bounds.getSize(new THREE.Vector3());
    this.props.push({ fog, radius: Math.hypot(size.x, size.z), height: size.y });
    this.lastFogVersion = -1;
  }

  update(camera: THREE.OrthographicCamera, fogVersion: number): boolean {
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
      reach.vertical = Math.max(0, normal.y, -(normal.x * sun.x + normal.z * sun.z) / sun.y);
    }
    for (const { fog, radius, height } of this.props) {
      fog.root.visible = fog.state !== FogState.UNEXPLORED && this.contains(fog.root.position, radius, height);
    }
    return true;
  }

  contains(foot: THREE.Vector3, radius: number, height: number): boolean {
    for (let i = 0; i < 6; i++) {
      const reach = this.reach[i]!;
      if (this.frustum.planes[i]!.distanceToPoint(foot) + radius * reach.across + height * reach.vertical < -4) return false;
    }
    return true;
  }
}

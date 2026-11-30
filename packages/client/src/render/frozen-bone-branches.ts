import type { Bone, BufferGeometry, Object3D, Scene, Skeleton, SkinnedMesh } from 'three';
import type { EntityGroup } from './render-budget.js';

interface Branch {
  pure: boolean;
  hiddenByLod: boolean;
}

/** Retired units leave the crowd pages before their native death clip finishes.
 * Keep the same skeleton, pose and private fade material. A zoom during the fall
 * must still restore the original silhouette before the scene gathers its draws. */
export class FallingSkinDetail {
  private readonly actors = new Map<EntityGroup, { mesh: SkinnedMesh; full: BufferGeometry; far: BufferGeometry }[]>();
  private previous?: Scene['onBeforeRender'];
  constructor(private readonly scene: Scene) {}

  track(root: EntityGroup, mesh: SkinnedMesh, full: BufferGeometry, far: BufferGeometry): void {
    if (far === full) return;
    if (!this.actors.size) {
      this.previous = this.scene.onBeforeRender;
      this.scene.onBeforeRender = this.before;
    }
    let parts = this.actors.get(root);
    if (!parts) this.actors.set(root, parts = []);
    parts.push({ mesh, full, far });
    mesh.geometry = far;
  }

  private readonly before: Scene['onBeforeRender'] = (...args) => {
    this.previous?.apply(this.scene, args);
    const projection = args[2].projectionMatrix.elements;
    const overview = projection[15] === 1 && projection[5]! <= 2 / 17;
    for (const parts of this.actors.values()) for (const part of parts) {
      part.mesh.geometry = overview ? part.far : part.full;
    }
  };

  release(root: EntityGroup): void {
    const parts = this.actors.get(root);
    if (!parts) return;
    for (const part of parts) part.mesh.geometry = part.full;
    this.actors.delete(root);
    if (!this.actors.size && this.scene.onBeforeRender === this.before) this.scene.onBeforeRender = this.previous!;
  }

  dispose(): void { for (const root of this.actors.keys()) this.release(root); }
}

/** A bare joint hierarchy contributes skin matrices, but contains nothing to draw.
 * Keep every path to an attached seat, weapon or other Object3D live. */
export class FrozenBoneBranches {
  private readonly bones = new Map<Object3D, Branch>();
  private readonly roots: Bone[] = [];
  private skippedPose = -1;

  constructor(private readonly root: EntityGroup) {}

  register(skeleton: Skeleton): void {
    let added = false;
    for (const bone of skeleton.bones) {
      if (this.bones.has(bone)) continue;
      added = true;
      const state: Branch = { pure: false, hiddenByLod: false };
      this.bones.set(bone, state);
      let composed = -1, propagated = -1;
      const compose = bone.updateMatrix, propagate = bone.updateMatrixWorld;
      bone.updateMatrix = () => {
        if (this.root.poseThrottled && composed === this.root.poseVersion) return;
        compose.call(bone);
        composed = this.root.poseVersion;
      };
      bone.updateMatrixWorld = force => {
        if (this.root.poseThrottled && state.pure) {
          if (bone.visible) { bone.visible = false; state.hiddenByLod = true; }
          if (propagated === this.root.poseVersion) {
            this.skippedPose = propagated;
            return;
          }
        } else if (state.hiddenByLod) { bone.visible = true; state.hiddenByLod = false; }
        propagate.call(bone, force);
        propagated = this.root.poseVersion;
      };
      bone.addEventListener('childadded', this.reclassify);
      bone.addEventListener('childremoved', this.reclassify);
    }
    if (added) this.reclassify();
  }

  // Equipment changes are rare. Reclassify once at attach/detach time, so the
  // render, shadow and reflection passes never search children to test eligibility.
  private readonly reclassify = (): void => {
    this.roots.length = 0;
    for (const bone of this.bones.keys()) {
      if (bone.parent && this.bones.has(bone.parent)) continue;
      this.roots.push(bone as Bone);
      this.classify(bone);
    }
    this.root.invalidatePose();
  };

  private classify(bone: Object3D): boolean {
    const state = this.bones.get(bone);
    if (!state) return false;
    let pure = true;
    for (const child of bone.children) if (!this.classify(child)) pure = false;
    state.pure = pure;
    if (!pure && state.hiddenByLod) { bone.visible = true; state.hiddenByLod = false; }
    return pure;
  }

  /** A first draw after a skipped pose, or CPU picking, needs current world-space
   * bones. Native updateWorldMatrix bypasses the render traversal shortcut. */
  ensureWorld(): void {
    if (this.skippedPose !== this.root.poseVersion) return;
    for (const bone of this.roots) bone.updateWorldMatrix(true, true);
    this.skippedPose = -1;
  }
}

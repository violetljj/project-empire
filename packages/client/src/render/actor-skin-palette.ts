import { AttachedBindMode, Matrix4, type Object3D, type Skeleton, type SkinnedMesh } from 'three';
import type { EntityGroup } from './render-budget.js';
import { FrozenBoneBranches } from './frozen-bone-branches.js';

const cachedSkeletons = new WeakSet<Skeleton>();
const installedSkins = new WeakSet<SkinnedMesh>();
const actors = new WeakMap<EntityGroup, FrozenBoneBranches>();
const spaceInverse = new Matrix4();
const relativeBone = new Matrix4();
const offset = new Matrix4();

/** Attached GLTF skins normally encode the actor's world position in every bone.
 * Move throttled palettes into the model's space so the root can travel between samples. */
export function cacheActorSkin(root: EntityGroup, mesh: SkinnedMesh, space: Object3D = root): void {
  if (mesh.bindMode !== AttachedBindMode || installedSkins.has(mesh)) return;
  installedSkins.add(mesh);
  const skeleton = mesh.skeleton;
  let branches = actors.get(root);
  if (!branches) actors.set(root, branches = new FrozenBoneBranches(root));
  const rig = branches;
  if (!cachedSkeletons.has(skeleton)) {
    cachedSkeletons.add(skeleton);
    rig.register(skeleton);
    const nativeUpdate = skeleton.update;
    let version = -1, local = false;
    skeleton.update = function () {
      const useLocal = root.poseThrottled;
      const stamp = useLocal ? root.poseVersion : root.matrixVersion;
      if (local === useLocal && version === stamp) return;
      version = stamp;
      local = useLocal;
      if (!useLocal) { nativeUpdate.call(this); return; }
      rig.ensureWorld();
      spaceInverse.copy(space.matrixWorld).invert();
      for (let i = 0; i < this.bones.length; i++) {
        relativeBone.multiplyMatrices(spaceInverse, this.bones[i]!.matrixWorld);
        offset.multiplyMatrices(relativeBone, this.boneInverses[i]!).toArray(this.boneMatrices, 16 * i);
      }
      if (this.boneTexture) this.boneTexture.needsUpdate = true;
    };
  }

  // Every primitive sharing the skeleton has its own mesh transform. The product
  // meshWorld * bindInverse now places the cached actor-space pose at its CURRENT root.
  const worldBindInverse = new Matrix4();
  const updateWorld = mesh.updateMatrixWorld, applyBone = mesh.applyBoneTransform;
  mesh.updateMatrixWorld = function (force) {
    updateWorld.call(this, force);
    if (root.poseThrottled) {
      worldBindInverse.copy(this.bindMatrixInverse);
      this.bindMatrixInverse.multiply(space.matrixWorld);
    }
  };
  // CPU picking / animated bounds use actual bone.matrixWorld rather than the GPU palette.
  mesh.applyBoneTransform = function (index, target) {
    if (!root.poseThrottled) return applyBone.call(this, index, target);
    rig.ensureWorld();
    const localBindInverse = this.bindMatrixInverse;
    this.bindMatrixInverse = worldBindInverse;
    try { return applyBone.call(this, index, target); }
    finally { this.bindMatrixInverse = localBindInverse; }
  };
}

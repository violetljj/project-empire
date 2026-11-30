import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { AssetManager } from '../assets/asset-manager.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';
import type { FogSubject } from './scenery-fog.js';
import { cacheActorSkin } from './actor-skin-palette.js';
import { getGamePreferences, type GamePreferences } from '../app/game-preferences.js';

export const enum EntityVisibility { Hidden, ShadowOnly, InView }
type PoseStride = 1 | 2 | 3 | 4 | 6 | 8;
interface PoseBudget { near: number; middle: number; middleStride: PoseStride; farStride: PoseStride }
// Cutoffs are ranks from the centre of the orthographic view.
const normalCrowds: readonly [PoseBudget, PoseBudget, PoseBudget] = [
  { near: 24, middle: 70, middleStride: 2, farStride: 3 },
  { near: 18, middle: 56, middleStride: 3, farStride: 4 },
  { near: 12, middle: 44, middleStride: 3, farStride: 6 },
];
const largeCrowdRelief: PoseBudget = { near: 12, middle: 44, middleStride: 4, farStride: 8 };
const strongRelief: PoseBudget = { near: 8, middle: 32, middleStride: 3, farStride: 6 };
const strongCrowdRelief: PoseBudget = { near: 8, middle: 32, middleStride: 4, farStride: 8 };
const buildingDetail: Record<GamePreferences['graphicsQuality'], readonly [frustumHeight: number, fraction: number]> = {
  ultra: [32, .20], high: [23, .27], medium: [16, .38], low: [14, .48],
};
const tacticalZoom = 21;
const closeUpZoom = 14;
const smallUnitFraction = [.09, .105, .12] as const;
const identityMatrix = new THREE.Matrix4();
const nativeWorld = THREE.Object3D.prototype.updateMatrixWorld;
const frozenBoneWorld = new WeakMap<THREE.Object3D, THREE.Object3D['updateMatrixWorld']>();
interface LocalSkinBind { update: THREE.Object3D['updateMatrixWorld']; moved: boolean }
const localSkinBinds = new WeakMap<THREE.Object3D, LocalSkinBind>();

/** The GPU bind inverse lives in model space. CPU picking also needs the absolute inverse. */
export function cacheCrowdSkin(root: EntityGroup, skin: THREE.SkinnedMesh, model: THREE.Object3D): void {
  const native = skin.bindMode === THREE.AttachedBindMode &&
    skin.updateMatrixWorld === THREE.SkinnedMesh.prototype.updateMatrixWorld &&
    skin.applyBoneTransform === THREE.SkinnedMesh.prototype.applyBoneTransform &&
    skin.updateMatrix === THREE.Object3D.prototype.updateMatrix;
  cacheActorSkin(root, skin, model);
  if (!native || localSkinBinds.has(skin)) return;
  const world = skin.updateMatrixWorld, pick = skin.applyBoneTransform;
  const bind = { moved: false, update(force?: boolean) { world.call(skin, force); bind.moved = false; } };
  localSkinBinds.set(skin, bind);
  skin.updateMatrixWorld = bind.update;
  skin.applyBoneTransform = function (index, target) {
    if (bind.moved) this.updateMatrixWorld(true);
    return pick.call(this, index, target);
  };
}

// Imported TRS transforms are affine. Their bottom row stays [0, 0, 0, 1],
// and an unrotated, unscaled grouping node can inherit its entire parent basis.
function updateActorWorld(this: THREE.Object3D, force?: boolean): void {
  const parent = this.parent;
  if (!parent || !this.matrixWorldAutoUpdate || !this.matrixAutoUpdate) {
    nativeWorld.call(this, force);
    return;
  }
  const p = parent.matrixWorld.elements, world = this.matrixWorld.elements;
  if (p[3] || p[7] || p[11] || p[15] !== 1) {
    nativeWorld.call(this, force);
    return;
  }
  let { x, y, z } = this.position;
  if (this.updateMatrix === THREE.Object3D.prototype.updateMatrix &&
      !this.quaternion.x && !this.quaternion.y && !this.quaternion.z &&
      this.scale.x === 1 && this.scale.y === 1 && this.scale.z === 1) {
    this.matrix.makeTranslation(x, y, z);
    this.matrixWorld.copy(parent.matrixWorld);
  } else {
    this.updateMatrix();
    const local = this.matrix.elements;
    for (let col = 0; col < 12; col += 4) {
      const a = local[col]!, b = local[col + 1]!, c = local[col + 2]!;
      world[col] = p[0]*a + p[4]*b + p[8]*c;
      world[col + 1] = p[1]*a + p[5]*b + p[9]*c;
      world[col + 2] = p[2]*a + p[6]*b + p[10]*c;
      world[col + 3] = 0;
    }
    world[15] = 1;
    x = local[12]; y = local[13]; z = local[14];
  }
  world[12] = p[0]*x + p[4]*y + p[8]*z + p[12];
  world[13] = p[1]*x + p[5]*y + p[9]*z + p[13];
  world[14] = p[2]*x + p[6]*y + p[10]*z + p[14];
  this.matrixWorldNeedsUpdate = false;
  for (let i = 0; i < this.children.length; i++) this.children[i]!.updateMatrixWorld(true);
}

export function prepareActorTransforms(model: THREE.Object3D, bindSkins: () => void): void {
  const nativeBones: THREE.Object3D[] = [];
  model.traverse(node => {
    if (node.updateMatrixWorld !== nativeWorld || node.updateMatrix !== THREE.Object3D.prototype.updateMatrix ||
        !node.matrixWorldAutoUpdate || !node.matrixAutoUpdate) return;
    if (node instanceof THREE.Bone) nativeBones.push(node);
    node.updateMatrixWorld = updateActorWorld;
  });
  bindSkins();
  // Only bypass our own frozen-pose wrapper, and only between pose samples.
  // The native CPU picker still sees every bone translated together with its mesh.
  for (const bone of nativeBones) {
    if (bone.updateMatrixWorld !== updateActorWorld) frozenBoneWorld.set(bone, bone.updateMatrixWorld);
  }
}

const enum TranslationKind { Rigid, FrozenBone, LocalSkin, Custom }
interface TranslationPart {
  node: THREE.Object3D;
  update: THREE.Object3D['updateMatrixWorld'];
  kind: TranslationKind;
  bind?: LocalSkinBind;
  end: number;
}

/** A root displacement applies to every descendant between poses. Index the
 * rig once, including the end of each subtree so custom updates run exactly once. */
class ActorTranslation {
  private readonly parts: TranslationPart[] = [];
  constructor(private readonly root: EntityGroup) {
    root.addEventListener('childadded', this.clear);
    root.addEventListener('childremoved', this.clear);
    root.addEventListener('removed', this.clear);
  }

  private index(node: THREE.Object3D): void {
    const update = node.updateMatrixWorld, bind = localSkinBinds.get(node);
    const kind = update === nativeWorld || update === updateActorWorld ? TranslationKind.Rigid :
      update === frozenBoneWorld.get(node) ? TranslationKind.FrozenBone :
      update === bind?.update ? TranslationKind.LocalSkin : TranslationKind.Custom;
    const part = { node, update, kind, bind, end: 0 };
    this.parts.push(part);
    node.addEventListener('childadded', this.clear);
    node.addEventListener('childremoved', this.clear);
    for (const child of node.children) this.index(child);
    part.end = this.parts.length;
  }

  private readonly clear = () => {
    for (const { node } of this.parts) {
      node.removeEventListener('childadded', this.clear);
      node.removeEventListener('childremoved', this.clear);
    }
    this.parts.length = 0;
    this.root.invalidateMatrix(); // Newly attached weapons need their full parent transform first.
  };

  apply(dx: number, dy: number, dz: number): void {
    const parts = this.parts;
    if (!parts.length) for (const child of this.root.children) this.index(child);
    for (let i = 0; i < parts.length;) {
      const part = parts[i++]!, node = part.node;
      if (!node.matrixWorldAutoUpdate || node.matrixWorldNeedsUpdate || node.updateMatrixWorld !== part.update ||
          part.kind === TranslationKind.Custom ||
          part.kind === TranslationKind.FrozenBone && !node.visible ||
          part.kind === TranslationKind.LocalSkin && (node as THREE.SkinnedMesh).bindMode !== THREE.AttachedBindMode) {
        node.updateMatrixWorld(true);
        i = part.end;
        continue;
      }
      // inverse(T * skinWorld) * (T * modelWorld) cancels the root translation.
      if (part.bind) part.bind.moved = true;
      const world = node.matrixWorld.elements;
      world[12] += dx; world[13] += dy; world[14] += dz;
    }
  }
}

// The world scene has a fixed identity transform. Only a changed actor needs
// to propagate its matrices to its meshes, sockets and bones.
export class EntityGroup extends THREE.Group {
  private matrixDirty = true;
  private translationOnly = false;
  private translation?: ActorTranslation;
  private staticBatchMatrices = false;
  matrixVersion = 0;
  poseVersion = 0;
  poseThrottled = false;
  retiring = false;
  frameVisibility = EntityVisibility.Hidden;
  crowdStride: 0 | PoseStride = 0;
  projectedStride: PoseStride = 1;
  farGeometryAllowed = false;
  tacticalSkinAllowed = false;
  fullUnitDetail = true;
  centerDistanceSq = 0;
  viewInterior?: { x: number; y: number; z: number; radiusSq: number; revision: number };
  excludedPlane = -1;
  contactShadowOnly = false;
  normalPending = false;
  private fall?: { model: THREE.Group; clip?: THREE.AnimationAction; pose: number; height: number };

  invalidateMatrix(): void { this.matrixDirty = true; this.translationOnly = false; }

  invalidateTranslation(): void {
    if (!this.matrixDirty) this.translationOnly = true;
    this.matrixDirty = true;
  }

  get needsMatrixUpdate(): boolean {
    return this.visible && (this.matrixDirty || this.retiring || !!this.fall);
  }

  get canSkipBatchMatrixUpdate(): boolean {
    return this.staticBatchMatrices && !this.matrixDirty && !this.retiring;
  }

  setStaticBatchMatrices(reusable: boolean): void {
    if (this.staticBatchMatrices && !reusable) this.invalidateMatrix();
    this.staticBatchMatrices = reusable;
  }

  invalidatePose(): void {
    this.poseVersion++;
    this.invalidateMatrix();
  }

  setPoseThrottled(value: boolean): void {
    if (value === this.poseThrottled) return;
    this.poseThrottled = value;
    // The draw switches between Three's world palette and the actor-local palette.
    this.invalidatePose();
  }

  trackUnitFall(model: THREE.Group, clip?: THREE.AnimationAction): void {
    this.fall = { model, clip, pose: NaN, height: NaN };
    this.invalidateMatrix();
  }

  override updateMatrixWorld(force?: boolean): void {
    if (!this.visible) return;
    // Unit deaths linger at the final pose, then sink. Buildings still animate their collapsing parts.
    const fall = this.fall;
    if (fall) {
      const pose = fall.clip?.time ?? fall.model.rotation.z;
      if (fall.pose !== pose) this.invalidatePose();
      else if (fall.height !== this.position.y) this.invalidateMatrix();
      fall.pose = pose;
      fall.height = this.position.y;
    }
    if (!force && !this.matrixDirty && (!this.retiring || fall)) return;
    // Actor roots are direct children of the fixed battlefield, with an identity parent.
    if (this.translationOnly && this.poseThrottled && this.contactShadowOnly && !force &&
        !this.retiring && !this.fall && this.parent?.type === 'Scene' &&
        !this.parent.matrixWorldAutoUpdate && !this.parent.matrixAutoUpdate &&
        this.parent.matrixWorld.equals(identityMatrix) && this.matrixAutoUpdate && this.matrixWorldAutoUpdate) {
      const old = this.matrixWorld.elements, { x, y, z } = this.position;
      const dx = x - old[12], dy = y - old[13], dz = z - old[14];
      this.matrix.setPosition(x, y, z);
      this.matrixWorld.setPosition(x, y, z);
      this.matrixWorldNeedsUpdate = false;
      (this.translation ??= new ActorTranslation(this)).apply(dx, dy, dz);
    } else super.updateMatrixWorld(true);
    this.matrixVersion++;
    this.matrixDirty = false;
    this.translationOnly = false;
  }
}

/** Skip settled batch roots in the fixed battlefield scene. Explicit updates
 * and scenes with a changing transform still follow Three's normal path. */
export function updateBattlefieldMatrices(scene: THREE.Scene): void {
  if (scene.matrixAutoUpdate || scene.matrixWorldAutoUpdate || scene.matrixWorldNeedsUpdate) {
    scene.updateMatrixWorld();
    return;
  }
  for (const child of scene.children) {
    if (!child.visible || (child instanceof EntityGroup && (!child.needsMatrixUpdate || child.canSkipBatchMatrixUpdate))) continue;
    child.updateMatrixWorld();
  }
}

/** Contact-only actors don't dirty the directional shadow map on every pose change. */
export class ShadowActor extends EntityGroup {
  fog?: FogSubject;
  private lastContactOnly = false;
  constructor(private readonly moved: (actor: ShadowActor) => void) { super(); }

  override updateMatrixWorld(force?: boolean): void {
    const previous = this.matrixVersion;
    super.updateMatrixWorld(force);
    const changedCaster = this.lastContactOnly !== this.contactShadowOnly;
    if (this.fog?.state === FogState.VISIBLE && (changedCaster || !this.contactShadowOnly && previous !== this.matrixVersion)) {
      this.moved(this);
    }
    this.lastContactOnly = this.contactShadowOnly;
  }
}

/** Orthographic camera planes expanded by the model cylinder, its cast shadow and a four-tile margin. */
export class RenderBudget {
  private readonly clip = new THREE.Matrix4();
  private readonly lastClip = new THREE.Matrix4();
  private readonly wrapperTransform = new THREE.Matrix4();
  readonly frustum = new THREE.Frustum();
  private readonly reach = Array.from({ length: 6 }, () => ({ across: 0, up: 0, shadow: 0 }));
  private viewRevision = 0;
  private frustumHeight = 0;
  private lastFogVersion = -1;
  private previousTargetX = NaN;
  private previousTargetZ = NaN;
  distant = false;
  contactOnly = false;
  private quality = getGamePreferences().graphicsQuality;
  private density: 0 | 1 | 2 = 0;
  private readonly lobby = document.getElementById('skirmish-lobby-modal') as HTMLDialogElement | null;
  private readonly tree = document.getElementById('tech-tree-modal') as HTMLDialogElement | null;

  get modalOpen(): boolean { return !!(this.lobby?.open || this.tree?.open); }
  get projectionRevision(): number { return this.viewRevision; }

  /** Protect the screen centre; hysteresis keeps actors at the edge from flipping the whole crowd's cadence. */
  poseBudget(visibleUnits: number, tier: number): Readonly<PoseBudget> {
    if (visibleUnits > 240 || (this.density === 2 && visibleUnits >= 216)) this.density = 2;
    else if (visibleUnits > 120 || (this.density > 0 && visibleUnits >= 108)) this.density = 1;
    else this.density = 0;
    if (tier === 2) return this.density === 2 ? strongCrowdRelief : strongRelief;
    if (tier === 1 && this.density === 2) return largeCrowdRelief;
    return normalCrowds[this.density];
  }

  uploadDeadline(target: THREE.Vector3, frameStart: number, dt: number): number {
    const still = target.x === this.previousTargetX && target.z === this.previousTargetZ;
    this.previousTargetX = target.x;
    this.previousTargetZ = target.z;
    if (!still || !(dt > 0 && dt <= .014)) return 0;
    const now = performance.now();
    return Math.min(frameStart + dt * 1000, now + 1.4);
  }

  update(camera: THREE.OrthographicCamera, fogVersion: number, underPressure = false): boolean {
    const quality = getGamePreferences().graphicsQuality, qualityChanged = this.quality !== quality;
    this.quality = quality;
    this.frustumHeight = (camera.top - camera.bottom) / camera.zoom;
    this.distant = this.frustumHeight >= tacticalZoom;
    this.contactOnly = this.distant || underPressure;
    this.clip.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const fogChanged = this.lastFogVersion !== fogVersion;
    this.lastFogVersion = fogVersion;
    if (this.clip.equals(this.lastClip) && this.viewRevision) {
      if (qualityChanged) this.viewRevision++;
      return qualityChanged || fogChanged;
    }
    this.lastClip.copy(this.clip);
    this.viewRevision++;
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

  modelBounds(model: THREE.Group, originalChild?: THREE.Object3D): THREE.Box3 {
    const cached: THREE.Box3 | undefined = model.userData.cachedBounds;
    // EvolutionRig retains the box, including when a fallback has no prototype bounds.
    if (!cached) return new THREE.Box3().setFromObject(model);
    const wrapper = originalChild?.parent;
    if (!wrapper || wrapper === model || wrapper.parent !== model) return cached;
    wrapper.updateMatrix();
    return cached.clone().applyMatrix4(this.wrapperTransform.copy(model.matrix).invert()
      .premultiply(wrapper.matrix).premultiply(model.matrix));
  }

  /** Horizontal and vertical distances from the orthographic view centre in world units. */
  screenDistanceSq(foot: THREE.Vector3, height: number): number {
    const left = this.frustum.planes[0]!, right = this.frustum.planes[1]!;
    const bottom = this.frustum.planes[2]!, top = this.frustum.planes[3]!;
    const dx = left.distanceToPoint(foot) - right.distanceToPoint(foot) + height * left.normal.y;
    const dy = bottom.distanceToPoint(foot) - top.distanceToPoint(foot) + height * bottom.normal.y;
    return (dx * dx + dy * dy) * .25;
  }

  /** Use the cylinder's screen height: the camera is orthographic, so depth alone is irrelevant. */
  screenHeightFraction(radius: number, height: number): number {
    const vertical = this.frustum.planes[2]!.normal;
    return (height * Math.abs(vertical.y) + 2 * radius * this.reach[2]!.across) / this.frustumHeight;
  }

  useBuildingLod(radius: number, height: number, tier: number, reduced: boolean): boolean {
    const setting = buildingDetail[this.quality];
    const zoom = tier === 2 ? Math.min(setting[0], 14) : tier === 1 ? Math.min(setting[0], 16) : setting[0];
    const size = tier === 2 ? Math.max(setting[1], .48) : tier === 1 ? Math.max(setting[1], .40) : setting[1];
    // Reserve the close-up zoom range in every preset. Hysteresis keeps slow
    // wheel movement around a threshold from re-enrolling masonry every frame.
    return this.frustumHeight >= zoom - (reduced ? 1.5 : 0) &&
      this.screenHeightFraction(radius, height) <= size + (reduced ? .035 : 0);
  }

  keepFullUnitDetail(fraction: number): boolean {
    return this.frustumHeight < closeUpZoom || fraction >= .14;
  }

  useFarUnitGeometry(fraction: number, tier: number, reduced: boolean, crowded = false): boolean {
    const zoom = tier === 2 ? closeUpZoom : tier === 1 ? 15 : crowded ? 17 : tacticalZoom;
    const size = tier === 2 ? smallUnitFraction[2] : tier === 1 ? smallUnitFraction[1] : smallUnitFraction[0];
    return this.frustumHeight >= zoom && fraction <= size + (reduced ? .01 : 0);
  }

  /** At gameplay zoom a long spear or bow can inflate the actor cylinder
   * enough to miss the small-unit gate. Batch these poses at their existing cadence. */
  useTacticalSkin(fraction: number, tier: number, batched: boolean): boolean {
    if (tier === 0) return false;
    const zoom = tier === 2 ? 16.5 : 19;
    const size = tier === 2 ? .23 : .18;
    return this.frustumHeight >= zoom - (batched ? .65 : 0) &&
      fraction <= size + (batched ? .02 : 0);
  }

  poseStride(radius: number, height: number, fraction = this.screenHeightFraction(radius, height)): PoseStride {
    if (!this.distant) return 1;
    if (fraction < .010) return 6;
    if (fraction < .015) return 4;
    if (fraction < .024) return 3;
    return fraction < .065 ? 2 : 1;
  }

  visibility(foot: THREE.Vector3, radius: number, height: number, from?: THREE.Vector3,
    castsShadow = true, root?: EntityGroup): EntityVisibility {
    const interior = root?.viewInterior;
    if (interior?.revision === this.viewRevision) {
      const dx = foot.x - interior.x, dy = foot.y - interior.y, dz = foot.z - interior.z;
      if (dx * dx + dy * dy + dz * dz < interior.radiusSq) return EntityVisibility.InView;
    }
    // Re-test last frame's separating plane first; its current projection also
    // accounts for camera movement, a changing footprint and a swept shadow.
    if (root && root.excludedPlane >= 0) {
      const plane = this.frustum.planes[root.excludedPlane]!, reach = this.reach[root.excludedPlane]!;
      const end = plane.distanceToPoint(foot);
      const extent = (from ? Math.max(end, plane.distanceToPoint(from)) : end) + radius * reach.across;
      if (extent + height * reach.up < 0 && (!castsShadow || extent + height * reach.shadow < -4))
        return EntityVisibility.Hidden;
      root.excludedPlane = -1;
    }
    let clearance = Infinity;
    let visible = EntityVisibility.InView;
    for (let i = 0; i < 6; i++) {
      const reach = this.reach[i]!;
      const plane = this.frustum.planes[i]!;
      // Bound the interpolated path until the next snapshot, including a unit crossing a screen edge.
      const distance = plane.distanceToPoint(foot);
      clearance = Math.min(clearance, distance);
      const extent = (from ? Math.max(distance, plane.distanceToPoint(from)) : distance) + radius * reach.across;
      if (extent + height * reach.up < 0) {
        if (!castsShadow || extent + height * reach.shadow < -4) {
          if (root) root.excludedPlane = i;
          return EntityVisibility.Hidden;
        }
        visible = EntityVisibility.ShadowOnly;
      }
    }
    // A new target anywhere in this sphere is itself in view. Sweeping to it from a
    // previous snapshot can only expand the bound. Edge and shadow-only actors use the full test.
    if (root && clearance > 0) {
      const sphere = root.viewInterior ??= { x: 0, y: 0, z: 0, radiusSq: 0, revision: 0 };
      sphere.x = foot.x; sphere.y = foot.y; sphere.z = foot.z;
      sphere.radiusSq = clearance * clearance;
      sphere.revision = this.viewRevision;
    }
    return visible;
  }
}

interface LinkedActor {
  node: EntityVisualNode;
  ready: () => boolean;
  activate: () => void;
  cancel: () => void;
}

/** Rebuild only current snapshot references; never replay stale events when a streamed visual arrives. */
export class DeferredVisuals {
  private readonly offscreen: EntityRenderState[] = [];
  private readonly waiting = new Set<EntityVisualNode>();
  private checkedRevision = -1;
  private readonly linking = new Map<EntityVisualNode, LinkedActor>();
  private replacement?: LinkedActor;
  private readonly foot = new THREE.Vector3();
  private next = 0;
  private snapshot?: ClientBattleSnapshot;
  private selected?: ReadonlySet<number>;

  begin(snapshot: ClientBattleSnapshot, selected: ReadonlySet<number>): void {
    this.snapshot = snapshot;
    this.selected = selected;
    this.offscreen.length = this.next = 0;
  }

  defer(entity: EntityRenderState, x: number, y: number, z: number, budget: RenderBudget): boolean {
    const radius = Math.max(entity.footprintTilesX ?? 1, entity.footprintTilesY ?? 1);
    if (budget.visibility(this.foot.set(x, y, z), radius, 2 * radius + 2) !== EntityVisibility.Hidden) return false;
    this.offscreen.push(entity);
    return true;
  }

  watch(node: EntityVisualNode, assets: AssetManager, requested = node.entity): void {
    this.forget(node);
    if (assets.requestEntityModel(requested, node.model)) {
      this.waiting.add(node);
      this.checkedRevision = -1;
      if (node.inView) assets.prioritizeModelTextures(node.model);
    } else this.waiting.delete(node);
  }

  forget(node: EntityVisualNode): void {
    this.waiting.delete(node);
    const staged = this.linking.get(node);
    if (staged) { this.linking.delete(node); staged.cancel(); }
  }

  entered(node: EntityVisualNode, assets: AssetManager): void {
    assets.prioritizeModelTextures(node.model);
    if (this.waiting.has(node)) this.checkedRevision = -1;
  }

  takeReplacement(): EntityVisualNode | undefined {
    const staged = this.replacement;
    this.replacement = undefined;
    staged?.activate();
    return staged?.node;
  }

  drain(assets: AssetManager, sync: (e: EntityRenderState, snapshot: ClientBattleSnapshot,
        selected: ReadonlySet<number>, ticks: number, fresh: boolean, queued: boolean) => void,
        prepare?: (node: EntityVisualNode) => LinkedActor): boolean {
    if (!this.snapshot || !this.selected) return false;
    let count = 0;
    const deadline = performance.now() + 1;
    for (const [node, staged] of this.linking) {
      if (!staged.ready()) continue;
      this.linking.delete(node);
      this.replacement = staged;
      try { sync(node.entity, this.snapshot, this.selected, 1, false, true); }
      finally {
        this.replacement?.cancel(); // sync may exit before taking ownership.
        this.replacement = undefined;
      }
      // The first real draw also uploads the new model's demanded textures.
      return true;
    }
    if (this.checkedRevision !== assets.modelRevision) {
      for (const node of this.waiting) {
        if (prepare && !node.inView) continue;
        if (!assets.isStreamReplacementReady(node.model)) continue;
        this.waiting.delete(node);
        if (prepare && node.entity.kind !== 'resource') {
          this.linking.set(node, prepare(node));
          return true;
        }
        sync(node.entity, this.snapshot, this.selected, 1, false, true);
        if (++count === 2 || performance.now() >= deadline) return true;
      }
      this.checkedRevision = assets.modelRevision;
    }
    while (this.next < this.offscreen.length && count < 2 && performance.now() < deadline) {
      sync(this.offscreen[this.next++]!, this.snapshot, this.selected, 1, false, true);
      count++;
    }
    return count > 0;
  }

  dispose(): void {
    this.snapshot = this.selected = undefined;
    this.offscreen.length = this.next = 0;
    this.checkedRevision = -1;
    for (const node of this.linking.keys()) this.forget(node);
    this.waiting.clear();
    const staged = this.replacement;
    this.replacement = undefined;
    staged?.cancel();
  }
}

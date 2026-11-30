import * as THREE from 'three';
import { FogState, type MapDocument, type PlayerHudState } from '@empire/contracts';
import { isModelSkin } from '../assets/model-nodes.js';
import { buildingLodState, setBuildingLod } from '../assets/model-prototype.js';
import { cacheActorSkin } from './actor-skin-palette.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { EntityVisibility, prepareActorTransforms, type RenderBudget } from './render-budget.js';
import type { TerrainRig } from './terrain-builder.js';
import type { SeasonVisuals } from './season-visuals.js';
import type { SelectionRings } from './selection-rings.js';
import type { WallBatches } from './wall-batches.js';

const up = new THREE.Vector3(0, 1, 0);
type PlayerRelations = ReadonlyMap<number, Pick<PlayerHudState, 'team' | 'diplomacy'>>;

function unitInFocus(node: EntityVisualNode): boolean {
  return !!node.selectionRing?.visible || !!node.hoverRing?.visible ||
    node.entity.mountedOnWallId !== undefined || node.entity.action === 'dead';
}

/** Register rigid moving parts under the same shadow state used for this frame's beauty pass.
 * Fog keeps the original cast flags so focus/reveal can restore directional shadows. */
export class RigidUnitBatchViews {
  private readonly tracked = new WeakSet<EntityVisualNode>();

  track(node: EntityVisualNode, batches: Pick<WallBatches, 'track'>): void {
    if (node.entity.kind !== 'unit' || !node.motion.mixer ||
        !node.fog.parts.some(part => part.castsShadow && !isModelSkin(part.mesh))) {
      batches.track(node);
      return;
    }
    this.tracked.add(node);
    if (!node.root.contactShadowOnly) {
      batches.track(node);
      return;
    }
    // Only registration reads this list. Keep the real actor in the per-frame batch loops.
    const parts = node.fog.parts;
    node.fog.parts = parts.map(part => part.castsShadow && !isModelSkin(part.mesh)
      ? Object.create(part, { castsShadow: { value: false } }) : part);
    try { batches.track(node); }
    finally { node.fog.parts = parts; }
  }

  changed(node: EntityVisualNode, previous: boolean): boolean {
    return node.root.contactShadowOnly !== previous && this.tracked.has(node);
  }
}

function nearer(a: EntityVisualNode, b: EntityVisualNode): boolean {
  return a.root.centerDistanceSq < b.root.centerDistanceSq ||
    a.root.centerDistanceSq === b.root.centerDistanceSq && a.entity.id < b.entity.id;
}

/** Neighbours in a skin page share one texture upload. Rotate small groups
 * across frame phases so an overview pose sample does not dirty every page. */
export class CrowdPoseCohorts {
  private readonly geometryGroups = new WeakMap<THREE.BufferGeometry, { count: number; phase: number }>();
  private next = 0;

  phase(geometry: THREE.BufferGeometry): number {
    let group = this.geometryGroups.get(geometry);
    if (!group || group.count === 12) {
      group = { count: 0, phase: this.next };
      this.geometryGroups.set(geometry, group);
      this.next = (this.next + 1) % 24;
    }
    group.count++;
    return group.phase;
  }
}

// Partition at a rank in place. The mixer needs only the two cutoffs, never a full sorted crowd.
function partitionAt(nodes: EntityVisualNode[], lo: number, hi: number, rank: number): void {
  while (lo < hi) {
    const pivot = nodes[(lo + hi) >>> 1]!;
    let left = lo, right = hi;
    while (left <= right) {
      while (nearer(nodes[left]!, pivot)) ++left;
      while (nearer(pivot, nodes[right]!)) --right;
      if (left <= right) {
        const temp = nodes[left]!;
        nodes[left++] = nodes[right]!;
        nodes[right--] = temp;
      }
    }
    if (rank <= right) hi = right;
    else if (rank >= left) lo = left;
    else break;
  }
}

export function hoverColor(ownerId: number, viewerPlayerId: number, players: PlayerRelations): number {
  if (ownerId < 0 || viewerPlayerId < 0) return 0xc4d0b0;
  if (ownerId === viewerPlayerId) return 0xe8cc83;
  const viewer = players.get(viewerPlayerId), owner = players.get(ownerId);
  const stance = viewer?.diplomacy?.[ownerId] ?? (viewer && owner && viewer.team === owner.team ? 'ally' : 'enemy');
  return stance === 'ally' ? 0x67d4c8 : stance === 'neutral' ? 0xc4d0b0 : 0xe8a58d;
}

/** Interpolate moving shadow casters every frame and sample visible poses by screen size. */
export class EntityFrame {
  readonly markedSelection: number[] = [];
  private readonly rendered: EntityVisualNode[] = [];
  private readonly candidates: EntityVisualNode[] = [];
  private readonly visit: EntityVisualNode[] = [];
  private renderedCount = 0;
  private candidateCount = 0;
  private visitCount = 0;
  private prepared = false;
  private visibleUnits = 0;
  private crowded = false;
  private cohortCrowd = false;
  private tier = 0;
  private readonly trackedModels = new WeakMap<EntityVisualNode, { parts: EntityVisualNode['fog']['parts']; count: number }>();
  private readonly detailVersions = new WeakMap<EntityVisualNode, number>();
  private readonly cohorts = new CrowdPoseCohorts();
  private readonly posePhases = new WeakMap<EntityVisualNode, number>();
  private readonly hoverMaterials = new Map<number, THREE.Mesh['material']>();
  private readonly suppressed = new WeakMap<EntityVisualNode, {
    parts: EntityVisualNode['fog']['parts']; count: number; caster?: THREE.Mesh;
  }>();
  private phase = 0;
  private alpha = 0;
  private elapsed = 0;
  private frameDt = 0;
  private gameDt = 0;
  private fastPlayback = false;
  private cull = true;
  private seasons?: SeasonVisuals;
  private ice = 0;
  private iceChanged = false;

  get visibleUnitCount(): number { return this.visibleUnits; }

  constructor(private readonly terrain: TerrainRig, private readonly budget: RenderBudget, private readonly map: MapDocument) {}

  rememberSelection(ids: ReadonlySet<number>): void {
    let i = 0;
    for (const id of ids) this.markedSelection[i++] = id;
    this.markedSelection.length = i;
  }

  private visibility(node: EntityVisualNode): EntityVisibility {
    if (node.fog.state === FogState.UNEXPLORED) return EntityVisibility.Hidden;
    const armed = node.entity.turretUpgrade || node.entity.pendingTurretUpgrade;
    const height = node.modelHeight + (armed ? 1.6 : node.building ? .9 : 0);
    const from = this.alpha < 1 && node.prevPos && !node.targetPos.equals(node.prevPos) ? node.prevPos : undefined;
    const tierTwoContact = this.tier === 2 && node.entity.kind === 'unit' &&
      (!!node.contactShadow || node.waterborne) && !unitInFocus(node);
    const casts = node.fog.state === FogState.VISIBLE && !tierTwoContact &&
      (!node.root.contactShadowOnly || !(this.budget.contactOnly || this.crowded));
    return this.budget.visibility(node.targetPos, node.cullRadius, height, from, casts, node.root);
  }

  private readonly collect = (node: EntityVisualNode) => {
    const { root, entity } = node;
    root.frameVisibility = this.visibility(node);
    // Include departures so update() releases their pose and hides the old shadow.
    if (root.frameVisibility === EntityVisibility.Hidden && !root.visible && !node.inView) return;
    root.crowdStride = 0;
    this.visit[this.visitCount++] = node;
    if (root.frameVisibility !== EntityVisibility.Hidden) this.cacheBoneUploads(node);
    if (root.frameVisibility !== EntityVisibility.InView || node.fog.state !== FogState.VISIBLE || entity.kind !== 'unit') return;
    this.visibleUnits++;
    if (node.motion.animated) this.candidates[this.candidateCount++] = node;
  };

  private cacheBoneUploads(node: EntityVisualNode): void {
    const parts = node.fog.parts, known = this.trackedModels.get(node);
    if (known?.parts === parts && known.count === parts.length) return;
    this.trackedModels.set(node, { parts, count: parts.length });
    this.detailVersions.delete(node);
    const bindSkins = () => {
      for (const part of parts) if (isModelSkin(part.mesh)) {
        cacheActorSkin(node.root, part.mesh, node.model);
        if (node.entity.kind === 'unit' && !this.posePhases.has(node))
          this.posePhases.set(node, this.cohorts.phase(part.mesh.geometry));
      }
    };
    if (node.entity.kind === 'unit' && node.model) prepareActorTransforms(node.model, bindSkins);
    else bindSkins();
  }

  begin(alpha: number, elapsed: number, frameDt: number, gameDt: number, cull: boolean, seasons?: SeasonVisuals, tier = 0): void {
    this.alpha = alpha;
    this.elapsed = elapsed;
    this.frameDt = frameDt;
    this.gameDt = gameDt;
    this.fastPlayback = frameDt > 0 && gameDt > frameDt * 3;
    this.cull = cull || this.tier !== tier;
    this.tier = tier;
    this.prepared = false;
    if (this.cull) this.renderedCount = this.candidateCount = this.visitCount = this.visibleUnits = 0;
    this.phase = (this.phase + 1) % 24; // All pose strides divide this cycle.
    this.seasons = seasons;
    const ice = seasons?.iceCover ?? 0;
    this.iceChanged = this.ice !== ice;
    this.ice = ice;
  }

  nodes(all: ReadonlyMap<number, EntityVisualNode>): readonly EntityVisualNode[] {
    if (!this.cull) return this.visibleNodes;
    all.forEach(this.collect);
    this.crowded = this.visibleUnits >= (this.crowded ? 36 : 48);
    this.cohortCrowd = this.visibleUnits >= (this.cohortCrowd ? 280 : 300);
    const crowd = this.candidates;
    crowd.length = this.candidateCount;
    this.visit.length = this.visitCount;
    const { near, middle, middleStride, farStride } = this.budget.poseBudget(this.visibleUnits, this.tier);
    if (crowd.length > near) {
      for (const node of crowd) node.root.centerDistanceSq = this.budget.screenDistanceSq(node.targetPos, node.modelHeight);
      partitionAt(crowd, 0, crowd.length - 1, near);
      if (crowd.length > middle) partitionAt(crowd, near, crowd.length - 1, middle);
      for (let i = 0; i < crowd.length; ++i) {
        const node = crowd[i]!;
        node.root.crowdStride = i < near ? 1 : i < middle ? middleStride : farStride;
      }
    }
    this.prepared = true;
    return this.visit;
  }

  clear(): void {
    this.renderedCount = this.candidateCount = this.visitCount = this.visibleUnits = 0;
    this.crowded = this.cohortCrowd = false;
    this.rendered.length = this.candidates.length = this.visit.length = 0;
  }

  get visibleNodes(): readonly EntityVisualNode[] {
    this.rendered.length = this.renderedCount;
    return this.rendered;
  }

  showHover(node: EntityVisualNode, rings: SelectionRings, viewerId: number, players: PlayerRelations): void {
    const e = node.entity;
    const color = hoverColor(e.sacredOwnerId ?? e.waystationOwnerId ?? e.ownerId, viewerId, players);
    const elevated = node.waterborne || e.mountedOnWallId !== undefined;
    const key = color * 2 + Number(elevated);
    let material = this.hoverMaterials.get(key);
    if (!material) {
      material = rings.create(1, new THREE.Color(color), true, elevated).material;
      this.hoverMaterials.set(key, material);
    }
    node.hoverRing.material = material;
    node.hoverRing.visible = !node.selectionRing.visible;
  }

  update(node: EntityVisualNode): boolean {
    const { root, targetPos, prevPos, motion, entity, groundMarks, normal } = node;
    const wasRendered = root.visible, wasInView = node.inView;
    const visible = node.fog.state === FogState.VISIBLE;
    const unit = entity.kind === 'unit';
    if (this.cull) {
      const visibility = this.prepared ? root.frameVisibility : this.visibility(node);
      root.visible = visibility !== EntityVisibility.Hidden;
      node.inView = visibility === EntityVisibility.InView;
      if (root.visible) this.rendered[this.renderedCount++] = node;
      // Projected size in an orthographic view is independent of a moving actor's position.
      // Movement and fog still require culling, but neither changes the view's detail cutoffs.
      const detailVersion = this.budget.projectionRevision * 6 + this.tier * 2 + Number(this.crowded);
      const refreshDetail = node.inView && (!wasInView || detailVersion !== this.detailVersions.get(node));
      if (refreshDetail) this.detailVersions.set(node, detailVersion);
      if (refreshDetail && entity.kind === 'building') {
        const lod = buildingLodState(node.model);
        if (lod) setBuildingLod(lod, this.budget.useBuildingLod(node.cullRadius, node.modelHeight, this.tier, lod.reduced));
      }
      if (refreshDetail && (unit || this.budget.distant)) {
        const fraction = this.budget.screenHeightFraction(node.cullRadius, node.modelHeight);
        root.fullUnitDetail = unit && this.budget.keepFullUnitDetail(fraction);
        root.farGeometryAllowed = unit && !root.fullUnitDetail &&
          this.budget.useFarUnitGeometry(fraction, this.tier, root.farGeometryAllowed, this.crowded);
        root.tacticalSkinAllowed = unit && !node.waterborne && motion.animated &&
          this.budget.useTacticalSkin(fraction, this.tier, root.tacticalSkinAllowed);
        root.projectedStride = this.budget.poseStride(node.cullRadius, node.modelHeight, fraction);
        if (root.farGeometryAllowed && root.projectedStride === 1) root.projectedStride = 2;
      } else if (refreshDetail || !node.inView) {
        root.projectedStride = 1;
        root.farGeometryAllowed = false;
        root.tacticalSkinAllowed = false;
        root.fullUnitDetail = true;
      }
    }
    if (!node.inView && wasInView) motion.hidePose();
    if (!root.visible) return false;
    if (!unit && node.inView && wasRendered && wasInView && !motion.animated && !motion.isAnimal && !root.normalPending &&
        (node.building || root.position.x === targetPos.x && root.position.z === targetPos.z) &&
        !node.surface.active && (!visible || (!node.building?.active &&
          (!node.resource || (!node.resource.active && root.canSkipBatchMatrixUpdate && node.resource.batchReady))))) {
      // A tier-up sweep owns its own clock, even when the building's pose is settled.
      if (this.gameDt > 0) node.evolution?.frame(this.gameDt);
      return false;
    }
    const focused = unit && unitInFocus(node);
    const smallUnit = unit && !focused && root.farGeometryAllowed;
    // On water the existing waterline batch anchors the hull instead of a terrain stamp.
    const usesGrounding = unit && (!!node.contactShadow || node.waterborne);
    const tacticalSkin = !!usesGrounding && !focused && root.tacticalSkinAllowed;
    const suppress = usesGrounding && !focused && (smallUnit || tacticalSkin || this.tier === 2 || root.crowdStride >= 4 ||
      !!node.contactShadow && (this.budget.contactOnly || this.crowded) && node.cullRadius <= 1.65 && node.modelHeight <= 2.8);
    if (usesGrounding && (this.cull || root.contactShadowOnly !== suppress)) {
      const parts = node.fog.parts;
      if (suppress) {
        const saved = this.suppressed.get(node);
        // Fog reveal restores all authored cast flags together. Inspect one caster until a refit or reveal.
        if (!saved || saved.parts !== parts || saved.count !== parts.length || saved.caster?.castShadow) {
          let caster: THREE.Mesh | undefined;
          for (const part of parts) {
            if (!caster && part.castsShadow) caster = part.mesh;
            part.mesh.castShadow = false;
          }
          this.suppressed.set(node, { parts, count: parts.length, caster });
        }
      } else if (root.contactShadowOnly) {
        for (const part of parts) part.mesh.castShadow = visible && part.castsShadow;
        this.suppressed.delete(node);
      }
      if (root.contactShadowOnly !== suppress) {
        root.invalidateMatrix();
        root.contactShadowOnly = suppress;
      }
    }
    if (!wasRendered && !node.building) {
      root.position.copy(targetPos);
      root.invalidateMatrix();
    }
    if (node.inView && !wasInView) {
      node.villager?.sync(entity, visible);
      root.invalidateMatrix();
    }
    let stride: number = root.crowdStride || root.projectedStride;
    const crowdedFlank = this.budget.distant && this.visibleUnits > 240 && root.crowdStride > 1 &&
      root.contactShadowOnly && !focused;
    const distantCrowd = crowdedFlank && !root.fullUnitDetail;
    const fastFlank = crowdedFlank && this.fastPlayback && this.visibleUnits >= 300 && root.crowdStride >= 6;
    if (unit) {
      if (focused || root.fullUnitDetail) stride = fastFlank && tacticalSkin ? 2 : 1;
      else if (distantCrowd) stride = fastFlank && entity.action === 'idle' && motion.relaxedIdle ? 12 :
        Math.max(4, stride === 6 ? 8 : stride);
      else if (!root.crowdStride && this.tier === 2 && stride > 1) stride = stride === 2 ? 3 : 6;
    }
    const offset = this.cohortCrowd && distantCrowd && stride > 1 ?
      this.posePhases.get(node) ?? entity.id : entity.id;
    const due = stride === 1 || (offset + this.phase) % stride === 0;
    // The local palette also serves batched actors sampled at full cadence.
    root.setPoseThrottled((unit || motion.isAnimal) && !focused &&
      (!node.inView || stride > 1 || tacticalSkin || smallUnit && root.contactShadowOnly));
    if (this.gameDt <= 0) return false;

    const position = root.position;
    let distance = 0;
    const canWalkOnIce = (this.ice > 0 || this.iceChanged) && !node.waterborne && entity.mountedOnWallId === undefined &&
      (unit || motion.isAnimal);
    const refreshIce = canWalkOnIce && (this.iceChanged || this.ice > 0 && node.inView && !wasInView);
    if (!node.building && (!wasRendered || position.x !== targetPos.x || position.z !== targetPos.z ||
        refreshIce)) {
      const x = THREE.MathUtils.lerp(prevPos.x, targetPos.x, this.alpha);
      const z = THREE.MathUtils.lerp(prevPos.z, targetPos.z, this.alpha);
      const dx = x - position.x, dz = z - position.z;
      // At overview zoom a .02-tile step is under one pixel in the native 1080p view.
      // Keep larger corrections, ice transitions, pose samples and the final position immediate.
      const hold = distantCrowd && !due && ((this.phase + entity.id) & 1) !== 0 &&
        this.alpha < 1 && wasInView && !canWalkOnIce && dx * dx + dz * dz < .0004;
      distance = hold ? 0 : Math.sqrt(dx * dx + dz * dz);
      const onIce = this.ice > 0 && canWalkOnIce &&
        this.seasons?.isIceTile(Math.floor(z) * this.map.width + Math.floor(x)) === true;
      if (distance || !wasRendered || (onIce || node.onIce) && refreshIce) {
        let y = node.waterborne ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        if (onIce) y = THREE.MathUtils.lerp(y, this.terrain.getWaterHeightAtWorld(x, z), this.ice);
        position.set(x, y, z);
        root.normalPending = !node.waterborne;
        root.invalidateTranslation();
      }
      node.onIce = onIce;
    }
    // Feet follow the exact triangle height at the displayed position. Tiny stamps and the
    // tilt of a distant rider can share their pose cadence, including the final stopped tile.
    if (root.normalPending && node.inView && (due || !wasInView || refreshIce)) {
      this.terrain.getNormalAtWorld(position.x, position.z, normal);
      if (node.onIce) normal.lerp(up, this.ice).normalize();
      const mark = groundMarks.position;
      if (mark.x !== normal.x * .034 || mark.y !== normal.y * .034 || mark.z !== normal.z * .034) {
        groundMarks.quaternion.setFromUnitVectors(up, normal);
        mark.copy(normal).multiplyScalar(.034);
        root.invalidateMatrix();
      }
      root.normalPending = false;
    }
    if (!node.inView) return false;
    const footstep = motion.animated ? motion.frame(entity, distance, this.frameDt, this.gameDt, normal, due) : undefined;
    // Keep stationary foliage transforms and shadow buffers reusable under load.
    // ResourceVisual still advances chopping, impact shake and collapse.
    const windDue = this.tier !== 2 && due;
    const resourceMoved = node.resource?.frame(this.gameDt, this.elapsed, visible, windDue);
    const buildingMoved = node.building?.frame(this.gameDt, visible);
    if (footstep !== undefined) root.invalidatePose();
    else if (resourceMoved || buildingMoved) root.invalidateMatrix();
    node.evolution?.frame(this.gameDt);
    node.surface.frame(this.gameDt);
    return footstep === true && visible && !node.waterborne;
  }
}

import * as THREE from 'three';
import { FogState, type MapDocument, type PlayerHudState } from '@empire/contracts';
import { isModelSkin } from '../assets/model-nodes.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { EntityVisibility, type RenderBudget } from './render-budget.js';
import type { TerrainRig } from './terrain-builder.js';
import type { SeasonVisuals } from './season-visuals.js';
import type { SelectionRings } from './selection-rings.js';

const up = new THREE.Vector3(0, 1, 0);
type PlayerRelations = ReadonlyMap<number, Pick<PlayerHudState, 'team' | 'diplomacy'>>;

function nearer(a: EntityVisualNode, b: EntityVisualNode): boolean {
  return a.root.centerDistanceSq < b.root.centerDistanceSq ||
    a.root.centerDistanceSq === b.root.centerDistanceSq && a.entity.id < b.entity.id;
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
  private readonly trackedPalettes = new WeakSet<THREE.Skeleton>();
  private readonly trackedModels = new WeakSet<EntityVisualNode>();
  private readonly hoverMaterials = new Map<number, THREE.Mesh['material']>();
  private phase = 0;
  private alpha = 0;
  private elapsed = 0;
  private frameDt = 0;
  private gameDt = 0;
  private cull = true;
  private seasons?: SeasonVisuals;
  private ice = 0;
  private iceChanged = false;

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
    return this.budget.visibility(node.targetPos, node.cullRadius, height);
  }

  private readonly collect = (node: EntityVisualNode) => {
    const { root, entity } = node;
    root.frameVisibility = this.visibility(node);
    root.crowdStride = 0;
    // Include departures so update() releases their pose and hides the old shadow.
    if (root.frameVisibility !== EntityVisibility.Hidden || root.visible || node.inView) this.visit[this.visitCount++] = node;
    if (root.frameVisibility !== EntityVisibility.InView || node.fog.state !== FogState.VISIBLE ||
        entity.kind !== 'unit' || !node.motion.animated) return;
    this.candidates[this.candidateCount++] = node;
  };

  private cacheBoneUploads(node: EntityVisualNode): void {
    if (!node.motion.mixer || this.trackedModels.has(node)) return;
    this.trackedModels.add(node);
    for (const part of node.fog.parts) {
      if (!isModelSkin(part.mesh)) continue;
      const skeleton = part.mesh.skeleton;
      if (this.trackedPalettes.has(skeleton)) continue;
      this.trackedPalettes.add(skeleton);
      // Three updates drawn skeletons once per renderer frame, even if a skipped mixer pose
      // left every bone unchanged. A moving actor still gets a fresh world-space palette.
      const root = node.root, update = skeleton.update;
      let uploaded = -1;
      skeleton.update = function () {
        if (uploaded === root.matrixVersion) return;
        update.call(this);
        uploaded = root.matrixVersion;
      };
    }
  }

  begin(alpha: number, elapsed: number, frameDt: number, gameDt: number, cull: boolean, seasons?: SeasonVisuals): void {
    this.alpha = alpha;
    this.elapsed = elapsed;
    this.frameDt = frameDt;
    this.gameDt = gameDt;
    this.cull = cull;
    this.prepared = false;
    if (cull) this.renderedCount = this.candidateCount = this.visitCount = 0;
    this.phase = (this.phase + 1) % 6; // Both two-frame and three-frame cohorts repeat here.
    this.seasons = seasons;
    const ice = seasons?.iceCover ?? 0;
    this.iceChanged = this.ice !== ice;
    this.ice = ice;
  }

  nodes(all: ReadonlyMap<number, EntityVisualNode>): readonly EntityVisualNode[] {
    if (!this.cull) return this.visibleNodes;
    all.forEach(this.collect);
    const crowd = this.candidates;
    crowd.length = this.candidateCount;
    this.visit.length = this.visitCount;
    if (crowd.length > 24) {
      for (const node of crowd) node.root.centerDistanceSq = this.budget.screenDistanceSq(node.targetPos, node.modelHeight);
      partitionAt(crowd, 0, crowd.length - 1, 24);
      if (crowd.length > 70) partitionAt(crowd, 24, crowd.length - 1, 70);
      for (let i = 0; i < crowd.length; ++i) {
        const node = crowd[i]!;
        node.root.crowdStride = i < 24 ? 1 : i < 70 ? 2 : 3;
        if (i >= 24) this.cacheBoneUploads(node);
      }
    }
    this.prepared = true;
    return this.visit;
  }

  clear(): void {
    this.renderedCount = this.candidateCount = this.visitCount = 0;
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
    if (this.cull) {
      const visibility = this.prepared ? root.frameVisibility : this.visibility(node);
      root.visible = visibility !== EntityVisibility.Hidden;
      node.inView = visibility === EntityVisibility.InView;
      if (root.visible) this.rendered[this.renderedCount++] = node;
    }
    if (!node.inView && wasInView) motion.hidePose();
    if (!root.visible) return false;
    if (node.contactShadow && entity.kind === 'unit') {
      const suppress = this.budget.contactOnly && node.cullRadius <= 1.2 && node.modelHeight <= 2.4 &&
        entity.mountedOnWallId === undefined;
      if (root.contactShadowOnly !== suppress || suppress && this.cull) {
        // SceneryFog restores authored cast flags on reveal. Re-apply the LOD after that transition.
        for (const part of node.fog.parts) part.mesh.castShadow = !suppress && visible && part.castsShadow;
        if (root.contactShadowOnly !== suppress) root.invalidateMatrix();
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
    if (this.gameDt <= 0) return false;

    const position = root.position;
    let distance = 0;
    const canWalkOnIce = (this.ice > 0 || this.iceChanged) && !node.waterborne && entity.mountedOnWallId === undefined &&
      (entity.kind === 'unit' || motion.isAnimal);
    const refreshIce = canWalkOnIce && (this.iceChanged || this.ice > 0 && node.inView && !wasInView);
    if (!node.building && (!wasRendered || position.x !== targetPos.x || position.z !== targetPos.z ||
        refreshIce)) {
      const x = THREE.MathUtils.lerp(prevPos.x, targetPos.x, this.alpha);
      const z = THREE.MathUtils.lerp(prevPos.z, targetPos.z, this.alpha);
      distance = Math.hypot(x - position.x, z - position.z);
      const onIce = this.ice > 0 && canWalkOnIce &&
        this.seasons?.isIceTile(Math.floor(z) * this.map.width + Math.floor(x)) === true;
      if (distance || !wasRendered || (onIce || node.onIce) && refreshIce) {
        let y = node.waterborne ? this.terrain.getWaterHeightAtWorld(x, z) : this.terrain.getHeightAtWorld(x, z);
        if (onIce) y = THREE.MathUtils.lerp(y, this.terrain.getWaterHeightAtWorld(x, z), this.ice);
        position.set(x, y, z);
        if (!node.waterborne) {
          this.terrain.getNormalAtWorld(x, z, normal);
          if (onIce) normal.lerp(up, this.ice).normalize();
          groundMarks.quaternion.setFromUnitVectors(up, normal);
          groundMarks.position.copy(normal).multiplyScalar(.034);
        }
        root.invalidateMatrix();
      }
      node.onIce = onIce;
    }
    if (!node.inView) return false;
    const stride = root.crowdStride || (this.budget.distant ? this.budget.poseStride(node.cullRadius, node.modelHeight) : 1);
    const due = stride === 1 || (entity.id + this.phase) % stride === 0;
    const footstep = motion.animated ? motion.frame(entity, distance, this.frameDt, this.gameDt, normal, due) : undefined;
    const resourceMoved = node.resource?.frame(this.gameDt, this.elapsed, visible, due);
    const buildingMoved = node.building?.frame(this.gameDt, visible);
    if (footstep !== undefined || resourceMoved || buildingMoved) root.invalidateMatrix();
    node.evolution?.frame(this.gameDt);
    node.surface.frame(this.gameDt);
    return footstep === true && visible && !node.waterborne;
  }
}

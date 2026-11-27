import * as THREE from 'three';
import { FogState, type MapDocument, type PlayerHudState } from '@empire/contracts';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { RenderBudget } from './render-budget.js';
import type { TerrainRig } from './terrain-builder.js';
import type { SeasonVisuals } from './season-visuals.js';
import type { SelectionRings } from './selection-rings.js';

const up = new THREE.Vector3(0, 1, 0);
type PlayerRelations = ReadonlyMap<number, Pick<PlayerHudState, 'team' | 'diplomacy'>>;

export function hoverColor(ownerId: number, viewerPlayerId: number, players: PlayerRelations): number {
  if (ownerId < 0 || viewerPlayerId < 0) return 0xc4d0b0;
  if (ownerId === viewerPlayerId) return 0xe8cc83;
  const viewer = players.get(viewerPlayerId), owner = players.get(ownerId);
  const stance = viewer?.diplomacy?.[ownerId] ?? (viewer && owner && viewer.team === owner.team ? 'ally' : 'enemy');
  return stance === 'ally' ? 0x67d4c8 : stance === 'neutral' ? 0xc4d0b0 : 0xe8a58d;
}

/** Interpolate world position every frame; sample distant skeletal poses at half rate. */
export class EntityFrame {
  private readonly rendered: EntityVisualNode[] = [];
  private readonly hoverMaterials = new Map<number, THREE.Mesh['material']>();
  private parity = 0;
  private alpha = 0;
  private elapsed = 0;
  private frameDt = 0;
  private gameDt = 0;
  private cull = true;
  private seasons?: SeasonVisuals;
  private ice = 0;
  private iceChanged = false;

  constructor(private readonly terrain: TerrainRig, private readonly budget: RenderBudget, private readonly map: MapDocument) {}

  begin(alpha: number, elapsed: number, frameDt: number, gameDt: number, cull: boolean, seasons?: SeasonVisuals): void {
    this.alpha = alpha;
    this.elapsed = elapsed;
    this.frameDt = frameDt;
    this.gameDt = gameDt;
    this.cull = cull;
    if (cull) this.clear();
    this.parity ^= 1;
    this.seasons = seasons;
    const ice = seasons?.iceCover ?? 0;
    this.iceChanged = this.ice !== ice;
    this.ice = ice;
  }

  nodes(all: ReadonlyMap<number, EntityVisualNode>): Iterable<EntityVisualNode> {
    return this.cull ? all.values() : this.rendered;
  }

  clear(): void { this.rendered.length = 0; }

  get visibleNodes(): readonly EntityVisualNode[] { return this.rendered; }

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
      const armed = entity.turretUpgrade || entity.pendingTurretUpgrade;
      const height = node.modelHeight + (armed ? 1.6 : node.building ? .9 : 0);
      root.visible = node.fog.state !== FogState.UNEXPLORED && this.budget.contains(targetPos, node.cullRadius, height);
      node.inView = root.visible && this.budget.containsPose(targetPos, node.cullRadius, height);
      if (root.visible) this.rendered.push(node);
    }
    if (!node.inView && wasInView) motion.hidePose();
    if (!root.visible) return false;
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
    let footstep: boolean | undefined;
    if (node.inView) {
      const due = !this.budget.distant || (entity.id & 1) === this.parity;
      if (motion.animated) footstep = motion.frame(entity, distance, this.frameDt, this.gameDt, normal, due);
      const resourceMoved = node.resource?.frame(this.gameDt, this.elapsed, visible, due);
      const buildingMoved = node.building?.frame(this.gameDt, visible);
      if (footstep !== undefined || resourceMoved || buildingMoved) root.invalidateMatrix();
    }
    node.evolution?.frame(this.gameDt);
    node.surface.frame(this.gameDt);
    return footstep === true && visible && !node.waterborne;
  }
}

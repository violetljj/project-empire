import { GAIA_PLAYER_ID, type EntityDef, type EntityId, type PlayerId } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import type { SimEntity, SimPlayerState } from '../types.js';
import type { CombatContext } from './combat.js';
import { isInsideGarrison } from './wall-battlements.js';
import { isHostile } from './diplomacy.js';
import { canHideInForest, forestGrid, updateConcealment } from './tactics-m10b.js';

const byId = (a: SimEntity, b: SimEntity): number => a.id - b.id;

/** Broad phase for automatic acquisition. Death only makes these bounds conservative. */
interface TargetGroup {
  player: SimPlayerState;
  targets: SimEntity[];
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

/** Positions between production and movement, including units trained this tick. */
export class CombatFrame {
  private impactGrid?: SpatialHashGrid;
  private readonly exposed: SimEntity[] = [];
  readonly targetGroups = new Map<PlayerId, TargetGroup>();
  private readonly hostileGroups = new Map<PlayerId, TargetGroup[]>();
  readonly actors: SimEntity[] = [];
  readonly wildlife: SimEntity[] = [];
  readonly commanders: SimEntity[] = [];
  private readonly occupants = new Map<EntityId, SimEntity[]>();
  readonly forest: Uint8Array | undefined;

  constructor(private readonly ctx: CombatContext, trackMomentum: (e: SimEntity, def: EntityDef) => void) {
    this.forest = forestGrid(ctx.nav);
    for (const e of ctx.candidates ?? [...ctx.entities.values()].sort(byId)) {
      if (e.action === 'dead') continue;
      const def = ctx.registry.entities.get(e.defId)!;
      if (def.health) {
        if (!isInsideGarrison(e)) this.expose(e);
        if (e.garrisonedInId !== undefined) {
          const host = e.garrisonedInId;
          let units = this.occupants.get(host);
          if (!units) this.occupants.set(host, units = []);
          units.push(e);
        }
      }
      if (e.ownerId === GAIA_PLAYER_ID && !def.combat && !e.commandQueue.length) continue;
      this.actors.push(e);
      if (e.veteranRank === 3 && e.isComplete && e.garrisonedInId === undefined) this.commanders.push(e);
      if (e.ownerId === GAIA_PLAYER_ID) {
        if (e.hp > 0 && def.wildlifeBehavior) this.wildlife.push(e);
      } else if (def.kind === 'unit' && def.combat && ctx.players.has(e.ownerId)) {
        trackMomentum(e, ctx.getDef(e));
      }
    }
    if (this.forest) {
      if (ctx.concealableUnits) {
        for (const unit of ctx.concealableUnits) updateConcealment(ctx.nav, this.forest, unit, ctx.tick);
      } else {
        for (const unit of this.actors) {
          if (canHideInForest(ctx.getDef(unit))) updateConcealment(ctx.nav, this.forest, unit, ctx.tick);
        }
      }
    }
  }

  private expose(entity: SimEntity, reposition = false): void {
    const { ownerId, x, y } = entity;
    if (!reposition) this.exposed.push(entity);
    this.impactGrid?.insertOrUpdate(entity.id, x, y);
    const player = this.ctx.players.get(ownerId);
    if (!player) return;
    const group = this.targetGroups.get(ownerId);
    if (!group) {
      this.targetGroups.set(ownerId, { player, targets: [entity], minX: x, maxX: x, minY: y, maxY: y });
      if (this.hostileGroups.size) this.hostileGroups.clear();
      return;
    }
    if (!reposition) group.targets.push(entity);
    group.minX = Math.min(group.minX, x);
    group.maxX = Math.max(group.maxX, x);
    group.minY = Math.min(group.minY, y);
    group.maxY = Math.max(group.maxY, y);
  }

  enemiesOf(owner: SimPlayerState): readonly TargetGroup[] {
    let groups = this.hostileGroups.get(owner.playerId);
    if (!groups) {
      groups = [];
      for (const group of this.targetGroups.values()) if (isHostile(owner, group.player)) groups.push(group);
      this.hostileGroups.set(owner.playerId, groups);
    }
    return groups;
  }

  get spatial(): SpatialHashGrid {
    if (!this.impactGrid) {
      this.impactGrid = this.ctx.spatial ?? new SpatialHashGrid(4000);
      this.impactGrid.clear();
      for (const e of this.exposed) this.impactGrid.insertOrUpdate(e.id, e.x, e.y);
    }
    return this.impactGrid;
  }

  impactCandidates(x: number, y: number, radius: number): EntityId[] {
    const ids = this.spatial.queryRadius(x, y, radius);
    if (!this.occupants.size) return ids;
    // A lethal impact can eject higher-ID occupants before this same blast reaches them.
    const originalSize = ids.length;
    for (let i = 0; i < ids.length; i++) {
      const units = this.occupants.get(ids[i]!);
      if (units) for (const unit of units) if (isInsideGarrison(unit)) ids.push(unit.id);
    }
    return ids.length === originalSize ? ids : ids.sort((a, b) => a - b);
  }

  died(entity: SimEntity): void {
    const units = this.occupants.get(entity.id);
    const onWall = units?.some(u => u.mountedOnWallId === entity.id) ?? false;
    this.ctx.onEntityDied(entity);
    if (!units) return;
    this.occupants.delete(entity.id);
    for (const unit of units) {
      if (unit.garrisonedInId !== undefined || unit.action === 'dead') continue;
      this.expose(unit, onWall);
      if (unit.veteranRank === 3) this.promoted(unit);
    }
  }

  promoted(unit: SimEntity): void {
    if (!unit.isComplete || unit.garrisonedInId !== undefined) return;
    this.commanders.push(unit);
    this.commanders.sort(byId);
  }
}

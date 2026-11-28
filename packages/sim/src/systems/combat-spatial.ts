import { GAIA_PLAYER_ID, type EntityDef, type EntityId, type PlayerId } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import { hullSeparationRadius } from '../nav/clearance.js';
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
  count: number;
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

/** Positions between production and movement, including units trained this tick. */
export class CombatFrame {
  private static readonly byContext = new WeakMap<CombatContext, CombatFrame>();
  private impactGrid?: SpatialHashGrid;
  private readonly exposed: SimEntity[] = [];
  private exposedCount = 0;
  private readonly groupPool = new Map<PlayerId, TargetGroup>();
  readonly targetGroups = new Map<PlayerId, TargetGroup>();
  private readonly hostileGroups = new Map<PlayerId, TargetGroup[]>();
  private readonly hiddenSight = new Map<PlayerId, Map<EntityId, boolean>>();
  private stealthQuery?: CombatContext['isStealthVisible'];
  private maxTargetExtent?: number;
  private readonly localIds: EntityId[] = [];
  readonly impactIds: EntityId[] = [];
  private readonly localEnemies: SimEntity[] = [];
  readonly blastVictims: SimEntity[] = [];
  readonly actors: SimEntity[] = [];
  readonly actorDefs: EntityDef[] = [];
  readonly wildlife: SimEntity[] = [];
  readonly wildlifeThreats: SimEntity[] = [];
  readonly commanders: SimEntity[] = [];
  private readonly occupants = new Map<EntityId, SimEntity[]>();
  forest: Uint8Array | undefined;

  constructor(private readonly ctx: CombatContext, trackMomentum: (e: SimEntity, def: EntityDef) => void) {
    this.begin(trackMomentum);
  }

  static forTick(ctx: CombatContext, trackMomentum: (e: SimEntity, def: EntityDef) => void): CombatFrame {
    let frame = this.byContext.get(ctx);
    if (frame) frame.begin(trackMomentum);
    else this.byContext.set(ctx, frame = new CombatFrame(ctx, trackMomentum));
    return frame;
  }

  private begin(trackMomentum: (e: SimEntity, def: EntityDef) => void): void {
    const ctx = this.ctx;
    this.impactGrid = undefined;
    this.maxTargetExtent = undefined;
    this.stealthQuery = undefined;
    let actorCount = 0;
    this.exposedCount = 0;
    this.commanders.length = this.wildlife.length = this.wildlifeThreats.length = 0;
    for (const group of this.targetGroups.values()) group.count = 0;
    this.targetGroups.clear();
    this.hostileGroups.clear();
    this.occupants.clear();
    for (const seen of this.hiddenSight.values()) seen.clear();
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
      if (e.ownerId === GAIA_PLAYER_ID && !def.combat && !def.health?.regenPerMinute && !e.commandQueue.length) continue;
      // Research and ownership changes precede combat. Both momentum and the
      // firing pass therefore consume the same resolved definition for this tick.
      const resolved = ctx.getDef(e);
      this.actors[actorCount] = e;
      this.actorDefs[actorCount++] = resolved;
      if (e.veteranRank === 3 && e.isComplete && e.garrisonedInId === undefined) this.commanders.push(e);
      if (e.ownerId === GAIA_PLAYER_ID) {
        if (e.hp > 0 && def.wildlifeBehavior) {
          this.wildlife.push(e);
          if (e.wildlifeEnraged || def.wildlifeBehavior.temperament === 'aggressive') this.wildlifeThreats.push(e);
        }
      } else if (def.kind === 'unit' && def.combat && ctx.players.has(e.ownerId)) {
        trackMomentum(e, resolved);
      }
    }
    this.actors.length = this.actorDefs.length = actorCount;
    this.exposed.length = this.exposedCount;
    for (const group of this.groupPool.values()) group.targets.length = group.count;
    if (this.forest) {
      if (ctx.concealableUnits) {
        for (const unit of ctx.concealableUnits) updateConcealment(ctx.nav, this.forest, unit, ctx.tick);
      } else {
        for (let i = 0; i < this.actors.length; i++) {
          if (canHideInForest(this.actorDefs[i]!)) updateConcealment(ctx.nav, this.forest, this.actors[i]!, ctx.tick);
        }
      }
    }
  }

  private expose(entity: SimEntity, reposition = false): void {
    const { ownerId, x, y } = entity;
    if (!reposition) this.exposed[this.exposedCount++] = entity;
    this.impactGrid?.insertOrUpdate(entity.id, x, y);
    const player = this.ctx.players.get(ownerId);
    if (!player) return;
    let group = this.targetGroups.get(ownerId);
    if (!group) {
      group = this.groupPool.get(ownerId);
      if (!group) {
        group = { player, targets: [], count: 0, minX: x, maxX: x, minY: y, maxY: y };
        this.groupPool.set(ownerId, group);
      }
      group.player = player;
      group.minX = group.maxX = x;
      group.minY = group.maxY = y;
      group.count = 1;
      group.targets[0] = entity;
      this.targetGroups.set(ownerId, group);
      if (this.hostileGroups.size) this.hostileGroups.clear();
      return;
    }
    if (!reposition) group.targets[group.count++] = entity;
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

  /** Whole factions are cheaper to reject by bounds. For several large intersecting
   * armies, visit the local grid only once across all hostile players. */
  nearbyEnemies(owner: SimPlayerState, x: number, y: number, radius: number): readonly SimEntity[] {
    const local = this.localEnemies;
    local.length = 0;
    if (this.ctx.treatyRemainingTicks) return local;
    const groups = this.enemiesOf(owner);
    let first: TargetGroup | undefined;
    let count = 0;
    for (const group of groups) {
      const dx = Math.max(0, group.minX - x, x - group.maxX);
      const dy = Math.max(0, group.minY - y, y - group.maxY);
      if (dx * dx + dy * dy > radius * radius) continue;
      count += group.targets.length;
      if (count > 96) {
        local.length = 0;
        for (const id of this.queryIds(x, y, radius)) {
          const entity = this.ctx.entities.get(id)!;
          const other = this.ctx.players.get(entity.ownerId);
          if (other && isHostile(owner, other)) local.push(entity);
        }
        return local;
      }
      if (!first) { first = group; continue; }
      if (!local.length) for (const entity of first.targets) local.push(entity);
      for (const entity of group.targets) local.push(entity);
    }
    return !local.length && first ? first.targets : local;
  }

  canSeeStealth(owner: PlayerId, target: SimEntity): boolean {
    let seen = this.hiddenSight.get(owner);
    if (!seen) this.hiddenSight.set(owner, seen = new Map());
    let visible = seen.get(target.id);
    if (visible === undefined) {
      this.stealthQuery ??= this.ctx.createStealthQuery?.() ?? this.ctx.isStealthVisible;
      visible = this.stealthQuery?.(owner, target) ?? false;
      seen.set(target.id, visible);
    }
    return visible;
  }

  get spatial(): SpatialHashGrid {
    if (!this.impactGrid) {
      this.impactGrid = this.ctx.spatial ?? new SpatialHashGrid(4000);
      this.impactGrid.clear();
      for (const e of this.exposed) this.impactGrid.insertOrUpdate(e.id, e.x, e.y);
    }
    return this.impactGrid;
  }

  queryIds(x: number, y: number, radius: number): EntityId[] {
    return this.spatial.queryRadiusInto(x, y, radius, this.localIds);
  }

  turretCandidates(x: number, y: number, range: number): readonly EntityId[] {
    if (this.maxTargetExtent === undefined) {
      let extent = 0;
      // The broad phase searches a square. Its padding must include a grid building's
      // near face even when the building centre lies outside the firing radius.
      for (const def of this.actorDefs) {
        const fp = def.footprint;
        extent = Math.max(extent, fp.shape === 'grid'
          ? Math.max(fp.tilesX ?? 1, fp.tilesY ?? 1) * 500 : hullSeparationRadius(def));
      }
      this.maxTargetExtent = extent;
    }
    return this.queryIds(x, y, range + this.maxTargetExtent);
  }

  impactCandidates(x: number, y: number, radius: number, ids: EntityId[] = []): EntityId[] {
    this.spatial.queryRadiusInto(x, y, radius, ids);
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
    // The casualty or its ejected garrison may be the only spotter for a hidden target.
    for (const seen of this.hiddenSight.values()) seen.clear();
    const units = this.occupants.get(entity.id);
    this.stealthQuery = undefined;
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

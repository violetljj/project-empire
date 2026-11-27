import { GAIA_PLAYER_ID, type EntityId } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import type { SimEntity } from '../types.js';
import type { CombatContext } from './combat.js';

const byId = (a: SimEntity, b: SimEntity): number => a.id - b.id;

/** Positions between production and movement, including units trained this tick. */
export class CombatFrame {
  readonly spatial: SpatialHashGrid;
  readonly actors: SimEntity[] = [];
  readonly commanders: SimEntity[] = [];
  private readonly occupants = new Map<EntityId, SimEntity[]>();

  constructor(private readonly ctx: CombatContext) {
    this.spatial = ctx.spatial ?? new SpatialHashGrid(4000);
    this.spatial.clear();
    for (const e of ctx.candidates ?? [...ctx.entities.values()].sort(byId)) {
      if (e.action === 'dead') continue;
      const def = ctx.registry.entities.get(e.defId)!;
      if (def.health) {
        if (e.garrisonedInId === undefined) this.spatial.insertOrUpdate(e.id, e.x, e.y);
        else {
          const host = e.garrisonedInId;
          let units = this.occupants.get(host);
          if (!units) this.occupants.set(host, units = []);
          units.push(e);
        }
      }
      if (e.ownerId !== GAIA_PLAYER_ID || def.combat || e.commandQueue.length) this.actors.push(e);
    }
    for (const e of this.actors) {
      if (e.veteranRank === 3 && e.isComplete && e.garrisonedInId === undefined) this.commanders.push(e);
    }
  }

  impactCandidates(x: number, y: number, radius: number): EntityId[] {
    const ids = this.spatial.queryRadius(x, y, radius);
    if (!this.occupants.size) return ids;
    // A lethal impact can eject higher-ID occupants before this same blast reaches them.
    const originalSize = ids.length;
    for (let i = 0; i < ids.length; i++) {
      const units = this.occupants.get(ids[i]!);
      if (units) for (const unit of units) ids.push(unit.id);
    }
    return ids.length === originalSize ? ids : ids.sort((a, b) => a - b);
  }

  died(entity: SimEntity): void {
    this.ctx.onEntityDied(entity);
    const units = this.occupants.get(entity.id);
    if (!units) return;
    this.occupants.delete(entity.id);
    for (const unit of units) {
      if (unit.garrisonedInId !== undefined || unit.action === 'dead') continue;
      this.spatial.insertOrUpdate(unit.id, unit.x, unit.y);
      if (unit.veteranRank === 3) this.promoted(unit);
    }
  }

  promoted(unit: SimEntity): void {
    if (!unit.isComplete || unit.garrisonedInId !== undefined) return;
    this.commanders.push(unit);
    this.commanders.sort(byId);
  }
}

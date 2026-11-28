import type { EntityId } from '@empire/contracts';
import { MovementSystem, type MovementContext } from '../systems/movement.js';

/** Finish explicit orders after economy, combat and the last movement of this tick. */
export class MovementPhase extends MovementSystem {
  private readonly pending = new Map<EntityId, () => boolean>();
  private readonly orderedIds: EntityId[] = [];
  private orderDirty = false;

  watchQueue(id: EntityId, advance: () => boolean): void {
    if (!this.pending.has(id)) this.orderDirty = true;
    this.pending.set(id, advance);
  }

  override step(ctx: MovementContext): void {
    super.step(ctx);
    if (!this.pending.size) return;
    if (this.orderDirty) {
      this.orderedIds.length = 0;
      for (const id of this.pending.keys()) this.orderedIds.push(id);
      this.orderedIds.sort((a, b) => a - b);
      this.orderDirty = false;
    }
    for (const id of this.orderedIds) {
      if (!this.pending.get(id)!()) {
        this.pending.delete(id);
        this.orderDirty = true;
      }
    }
  }
}

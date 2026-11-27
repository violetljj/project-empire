import type { EntityId } from '@empire/contracts';
import { MovementSystem, type MovementContext } from '../systems/movement.js';

/** Finish explicit orders after economy, combat and the last movement of this tick. */
export class MovementPhase extends MovementSystem {
  private readonly pending = new Map<EntityId, () => boolean>();

  watchQueue(id: EntityId, advance: () => boolean): void {
    this.pending.set(id, advance);
  }

  override step(ctx: MovementContext): void {
    super.step(ctx);
    if (!this.pending.size) return;
    for (const id of [...this.pending.keys()].sort((a, b) => a - b)) {
      if (!this.pending.get(id)!()) this.pending.delete(id);
    }
  }
}

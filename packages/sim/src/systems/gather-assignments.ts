import type { EntityId } from '@empire/contracts';
import type { SimEntity } from '../types.js';

const empty: readonly SimEntity[] = [];
const assignment = Symbol('gather assignment');
interface Reservation { target?: EntityId; index?: GatherAssignments }
type TrackedWorker = SimEntity & { [assignment]: Reservation };

/** Units keep their resource ID across delivery, combat and some queued orders.
 * Index the ID itself, then inspect the live action/garrison when counting slots. */
export class GatherAssignments {
  private readonly groups = new Map<EntityId, SimEntity[]>();
  private static readonly descriptor = {
    configurable: true, enumerable: true,
    get(this: TrackedWorker) { return this[assignment].target; },
    set(this: TrackedWorker, next: EntityId | undefined) {
      const state = this[assignment];
      if (next === state.target) return;
      if (state.target !== undefined) state.index?.leave(this, state.target);
      state.target = next;
      if (next !== undefined) state.index?.join(this, next);
    },
  };

  workersAt(target: EntityId): readonly SimEntity[] { return this.groups.get(target) ?? empty; }

  countAt(target: EntityId, excludeId?: EntityId): number {
    let count = 0;
    for (const worker of this.workersAt(target)) {
      if (worker.id !== excludeId && worker.garrisonedInId === undefined &&
          (worker.action === 'gathering' || worker.action === 'returning')) count++;
    }
    return count;
  }

  private leave(worker: SimEntity, target: EntityId): void {
    const group = this.groups.get(target)!;
    group.splice(group.indexOf(worker), 1);
    if (!group.length) this.groups.delete(target);
  }

  private join(worker: SimEntity, target: EntityId): void {
    let group = this.groups.get(target);
    if (!group) this.groups.set(target, group = []);
    let at = group.length;
    while (at > 0 && group[at - 1]!.id > worker.id) at--;
    group.splice(at, 0, worker);
  }

  track(worker: SimEntity): void {
    let state: Reservation | undefined = (worker as TrackedWorker)[assignment];
    if (!state) {
      state = { target: worker.gatherTargetId, index: this };
      Object.defineProperty(worker, assignment, { value: state });
      Object.defineProperty(worker, 'gatherTargetId', GatherAssignments.descriptor);
    } else state.index = this;
    if (state.target !== undefined) this.join(worker, state.target);
  }

  untrack(worker: SimEntity): void {
    const state = (worker as TrackedWorker)[assignment];
    if (state.target !== undefined) this.leave(worker, state.target);
    state.index = undefined;
  }
}

import type { AgeDef, AgeId, PlayerView, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

/** Age construction and TC research pay the same price, but only the latter
 * occupies the production queue. Only our own foundations confirm a placement. */
export class AgeAdvancement {
  private placement?: { age: AgeId; defId: string; orderedAt: number };
  private useQueueFor?: AgeId;

  observe(view: PlayerView): void {
    const order = this.placement;
    if (!order || view.tick <= order.orderedAt) return;
    if (order.age === view.age) {
      this.placement = undefined;
    } else if (!view.ownEntities.some(e => e.defId === order.defId)) {
      // A hidden obstruction can reject the placement. Enemy action can also
      // destroy an accepted site. Reassess affordability before the TC fallback.
      this.useQueueFor = order.age;
      this.placement = undefined;
    }
  }

  pending(frame: AIFrame, age: AgeDef | undefined): boolean {
    return !!age && (this.placement?.age === age.id || frame.own.some(e => (e.constructionProgress ?? 1) < 1 &&
      age.branches.some(b => b.landmarkBuildingId === e.defId)));
  }

  start(frame: AIFrame, age: AgeDef, branchId: string | undefined, center: VisibleEntityView,
    queueAvailable: boolean): 'landmark' | 'queue' | undefined {
    const { view, budget } = frame;
    if (!budget.canAfford(age.advanceCost) || !budget.available(center.id)) return;
    const cmd = { type: 'advance_age' as const, playerId: view.playerId, buildingId: center.id,
      targetAge: age.id, branchId };
    const id = age.branches.find(b => b.id === branchId)?.landmarkBuildingId;
    const nearCenter = frame.workers.filter(w => (w.x - center.x) ** 2 + (w.y - center.y) ** 2 <= 6500 ** 2 &&
      frame.budget.available(w.id) && frame.safeLeg(w, center));
    if ((frame.rules.microDepth >= 2 || (frame.rules.microDepth && nearCenter.length >= 2)) &&
        id && !frame.disabled.has(id) && frame.placeLandmark && this.useQueueFor !== age.id) {
      const def = frame.defs.get(id);
      const count = frame.own.filter(e => (e.constructionProgress ?? 1) >= 1 &&
        frame.defs.get(e.defId)?.kind === 'building' && frame.defs.get(e.defId)?.age === view.age).length;
      if (def && count >= age.requiredPreviousAgeBuildings) {
        const site = frame.placeLandmark(def);
        if (site?.builderIds.length && (frame.rules.microDepth >= 2 ||
            site.builderIds.filter(id => nearCenter.some(w => w.id === id)).length >= 2)) {
          if (!budget.issue({ ...cmd, ...site }, age.advanceCost)) return;
          this.placement = { age: age.id, defId: id, orderedAt: view.tick };
          return 'landmark';
        }
      }
    }
    if (queueAvailable && budget.issue(cmd, age.advanceCost)) return 'queue';
  }
}

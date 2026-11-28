import { MILLI_TILE, type AgeDef, type AgeId, type EntityDef, type PlayerView, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';

/** Compare the work and travel of the offered crew with an actual TC research slot.
 * Use the foundation perimeter rather than its center for travel and threat range. */
function competitiveSite(frame: AIFrame, age: AgeDef, def: EntityDef, site: { landmarkTile: Vec2i; builderIds: number[] }): boolean {
  const x = site.landmarkTile.x * MILLI_TILE, y = site.landmarkTile.y * MILLI_TILE;
  const right = x + (def.footprint.tilesX ?? 1) * MILLI_TILE, bottom = y + (def.footprint.tilesY ?? 1) * MILLI_TILE;
  const toFootprint = (e: Vec2i) => distMilli(e.x, e.y, Math.max(x, Math.min(right, e.x)), Math.max(y, Math.min(bottom, e.y)));
  if (frame.view.visibleEnemies.some(e => {
    const enemy = frame.enemyDefs.get(e.defId);
    return !enemy?.gatherer && enemy?.combat?.weapons.some(w => toFootprint(e) <= w.maxRangeMilli + 2 * MILLI_TILE);
  })) return false;
  const crew = frame.workers.filter(w => site.builderIds.includes(w.id) && frame.budget.available(w.id));
  if (crew.length < 2 || frame.workers.length - crew.length < 2) return false;
  const arrivals = crew.map(w => {
    const worker = frame.defs.get(w.defId)!;
    return { ticks: Math.ceil(toFootprint(w) / Math.max(1, worker.locomotion?.speedMilliPerTick ?? 1)),
      power: worker.gatherer!.buildPowerPerTick };
  }).sort((a, b) => a.ticks - b.ticks);
  let work = def.buildTicks, power = 0, ticks = 0;
  for (const arrival of arrivals) {
    if (power && work <= (arrival.ticks - ticks) * power) break;
    work -= (arrival.ticks - ticks) * power;
    ticks = arrival.ticks;
    power += arrival.power;
  }
  if (!power) return false;
  const finish = ticks + Math.ceil(work / power);
  // Pulling an active logger off a small economy costs more than assigning an idle reserve.
  const working = crew.filter(w => w.action !== 'idle').length;
  return finish + Math.ceil(finish * working / frame.workers.length) <= age.advanceTicks;
}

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
        if (site?.builderIds.length && competitiveSite(frame, age, def, site)) {
          if (!budget.issue({ ...cmd, ...site }, age.advanceCost)) return;
          this.placement = { age: age.id, defId: id, orderedAt: view.tick };
          return 'landmark';
        }
      }
    }
    if (queueAvailable && budget.issue(cmd, age.advanceCost)) return 'queue';
  }
}

import type { Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

type Unit = VisibleEntityView;
type March = (units: Unit[], sector: number, point: Vec2i) => boolean;
interface Patrol { ids: number[]; point?: Vec2i; until: number }
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** Keep small search parties on separate known-to-be-stale sectors until they
 * arrive or their travel window expires. Unreachable islands cannot pin a party. */
export class EndgameSweep {
  private patrols: Patrol[] = [];

  release(deployed: Set<number>): void {
    for (const patrol of this.patrols) for (const id of patrol.ids) deployed.add(id);
    this.patrols = [];
  }

  run(frame: AIFrame, memory: ScoutMemory, force: Unit[], home: Unit, march: March): void {
    if (!frame.rules.microDepth || frame.army.length < 8) {
      this.patrols = [];
      return;
    }
    const mobile = force.filter(u => frame.budget.available(u.id) && !frame.defs.get(u.defId)?.tags.includes('siege'));
    const living = new Map(mobile.map(u => [u.id, u]));
    for (const patrol of this.patrols) patrol.ids = patrol.ids.filter(id => living.has(id));
    this.patrols = this.patrols.filter(patrol => patrol.ids.length >= 2);
    const taken = new Set(this.patrols.flatMap(p => p.ids));
    const speed = (u: Unit) => frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0;
    const reserve = mobile.filter(u => !taken.has(u.id)).sort((a, b) => speed(b) - speed(a) || a.id - b.id);
    const wanted = Math.min(4, Math.floor(mobile.length / 2));
    while (this.patrols.length < wanted && reserve.length >= 2) {
      const count = Math.max(2, Math.min(5, Math.floor(reserve.length / (wanted - this.patrols.length))));
      const ids = reserve.splice(0, count).map(u => u.id);
      this.patrols.push({ ids, until: -1 });
    }
    for (const patrol of this.patrols) {
      const group = patrol.ids.map(id => living.get(id)!);
      const lead = group[0]!;
      if (patrol.point && frame.view.tick < patrol.until && sq(lead, patrol.point) > 1800 ** 2) continue;
      const next = memory.frontier(frame.view, lead, home);
      if (!next || !march(group, next.sector, next.point)) continue;
      const travel = distMilli(lead.x, lead.y, next.point.x, next.point.y);
      const pace = Math.max(1, Math.min(...group.map(speed)));
      patrol.point = next.point;
      patrol.until = frame.view.tick + 100 + 2 * Math.ceil(travel / pace);
      memory.recordDestination(next.sector, frame.view.tick);
    }
  }
}

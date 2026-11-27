import type { EntityDef, ResourceType, Vec2i, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { canHarvestOnLand, safeGatherLeg } from './harvest-sites.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const nearest = (p: Vec2i) => (a: Unit, b: Unit) => sq(a, p) - sq(b, p) || a.id - b.id;

interface ShelterParty {
  jobs: Map<number, ResourceType | undefined>;
  until: number;
  releasedAt?: number;
  nextRetry?: number;
}

/** An alarm belongs to the workers in range of a weapon, not to the whole settlement. */
export class WorkerShelter {
  private hp = new Map<number, number>();
  private readonly parties = new Map<number, ShelterParty>();
  private readonly released = new Map<number, number>();
  private wakeTick = -1;

  urgentDecision(tick: number): boolean { return this.wakeTick === tick; }

  update(frame: AIFrame, enemies: readonly Unit[]): void {
    const { home, view, budget } = frame;
    if (!home) return;
    const now = view.tick;
    const injured = new Set(frame.workers.filter(w => w.hp < (this.hp.get(w.id) ?? w.hp)).map(w => w.id));
    this.hp = new Map(frame.workers.map(w => [w.id, w.hp]));
    for (const [id, until] of this.released) if (now >= until) this.released.delete(id);
    if (!enemies.length && !this.parties.size && !injured.size) return;
    const shelters = frame.own.filter(b => {
      const def = frame.defs.get(b.defId);
      return def?.kind === 'building' && def.garrison && (b.constructionProgress ?? 1) >= 1;
    });
    const partyMembers = new Set<number>();
    for (const [id, party] of this.parties) {
      const host = shelters.find(e => e.id === id);
      if (!host) { this.parties.delete(id); continue; }
      if (party.releasedAt !== undefined) {
        this.resume(frame, host, party, enemies);
        // A blocked exit can leave an occupant inside. Re-open briefly, with a
        // bound on retries because an absent passenger could also have died.
        const wait = now - party.releasedAt;
        if (!party.jobs.size || wait >= 120) this.parties.delete(id);
        else if (now >= (party.nextRetry ?? 0) && budget.issue({ type: 'ungarrison', playerId: view.playerId, buildingId: id })) {
          this.wakeTick = now + 1;
          party.nextRetry = now + 30;
        }
        continue;
      }
      const close = enemies.some(e => sq(host, e) <= 5000 ** 2);
      if (!close || now >= party.until) {
        if (budget.issue({ type: 'ungarrison', playerId: view.playerId, buildingId: id })) {
          for (const worker of party.jobs.keys()) this.released.set(worker, now + 35);
          // Late arrivals are still visible, so resume them in this decision.
          // Seated units are absent from PlayerView. Wake on the tick that
          // the simulator exposes them again, then issue their work orders.
          this.resume(frame, host, party, enemies);
          if (!party.jobs.size) this.parties.delete(id);
          else { party.releasedAt = now; party.nextRetry = now + 30; this.wakeTick = now + 1; }
          continue;
        }
      }
      budget.hold([...party.jobs.keys()]);
      for (const worker of party.jobs.keys()) partyMembers.add(worker);
    }

    const risks: { worker: Unit; host: Unit | undefined; threat: Unit | undefined; distance: number }[] = [];
    for (const worker of frame.workers) {
      if (partyMembers.has(worker.id) || !budget.available(worker.id) || (!injured.has(worker.id) && this.released.has(worker.id))) continue;
      const threats = enemies.filter(e => {
        const def = frame.enemyDefs.get(e.defId)!;
        const radius = Math.min(5000, Math.max(...def.combat!.weapons.map(w => w.maxRangeMilli)) +
          (def.footprint.radiusMilli ?? 300) + 650);
        return sq(e, worker) <= radius ** 2;
      }).sort(nearest(worker));
      const threat = threats[0];
      if (!threat && !injured.has(worker.id)) continue;
      const host = shelters.filter(b => frame.defs.get(b.defId)!.garrison!.allowedTags.some(t =>
        frame.defs.get(worker.defId)!.tags.includes(t)) && frame.safeLeg(worker, b)).sort(nearest(worker))[0];
      if (threat && threats.length === 1 && !injured.has(worker.id) && worker.hp * 2 > worker.maxHp &&
          host && this.coveredByNeighbors(frame, worker, host, frame.enemyDefs.get(threat.defId)!)) continue;
      risks.push({ worker, host, threat, distance: threat ? sq(worker, threat) : 0 });
    }
    risks.sort((a, b) => Number(injured.has(b.worker.id)) - Number(injured.has(a.worker.id)) ||
      a.distance - b.distance || a.worker.id - b.worker.id);
    const boarding = new Map<Unit, Unit[]>();
    for (const { worker, host, threat } of risks.slice(0, 3)) {
      if (!host || sq(host, worker) > 8500 ** 2) {
        if (threat && sq(home, threat) > sq(worker, threat) && frame.safeLeg(worker, home) &&
            budget.issue({ type: 'move', playerId: view.playerId, entityIds: [worker.id], target: home, formation: 'line' })) {
          this.released.set(worker.id, now + 30);
        }
        continue;
      }
      if (this.parties.has(host.id)) continue;
      const group = boarding.get(host) ?? [];
      group.push(worker);
      boarding.set(host, group);
    }
    for (const [host, group] of boarding) {
      const crew = group.slice(0, frame.defs.get(host.defId)!.garrison!.capacity);
      if (budget.issue({ type: 'garrison', playerId: view.playerId, entityIds: crew.map(w => w.id), buildingId: host.id })) {
        this.parties.set(host.id, { until: now + 30, jobs: new Map(crew.map(w => [w.id, frame.harvestJob?.(w.id)])) });
      }
    }
  }

  private coveredByNeighbors(frame: AIFrame, worker: Unit, host: Unit, foe: EntityDef): boolean {
    if (!foe.tags.includes('light_cavalry') || !frame.defs.get(host.defId)?.combat?.weapons.some(w =>
      sq(host, worker) <= w.maxRangeMilli ** 2)) return false;
    return frame.workers.filter(w => sq(w, worker) <= 4800 ** 2).length >= 4;
  }

  private resume(frame: AIFrame, host: Unit, party: ShelterParty, enemies: readonly Unit[]): void {
    const nodes = [...frame.view.visibleResources, ...frame.own].filter(node => {
      const def = frame.defs.get(node.defId);
      return def?.resourceNode && (node.resourceRemaining ?? 0) > 0 && (node.constructionProgress ?? 1) >= 1 &&
        canHarvestOnLand(def, node, frame.view.playerId) && safeGatherLeg(frame, host, node) &&
        enemies.every(e => sq(e, node) > 5000 ** 2);
    }).sort(nearest(host));
    const jobs = new Map<Unit, number[]>();
    const idle: number[] = [];
    const visible = new Set(frame.workers.map(w => w.id));
    for (const [id, previous] of party.jobs) {
      if (!visible.has(id) || !frame.budget.available(id)) continue;
      const node = nodes.find(n => frame.defs.get(n.defId)!.resourceNode!.resourceType === previous) ?? nodes[0];
      if (!node) { idle.push(id); continue; }
      const group = jobs.get(node) ?? [];
      group.push(id);
      jobs.set(node, group);
    }
    for (const [node, entityIds] of jobs) {
      if (frame.budget.issue({ type: 'gather', playerId: frame.view.playerId, entityIds, resourceEntityId: node.id })) {
        for (const id of entityIds) party.jobs.delete(id);
      }
    }
    const approaching = frame.workers.filter(w => idle.includes(w.id) && w.action === 'moving');
    if (approaching.length) frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: approaching.map(w => w.id) });
    for (const id of idle) party.jobs.delete(id);
  }
}

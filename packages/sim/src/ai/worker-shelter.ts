import type { EntityDef, ResourceType, Vec2i, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import { canHarvestOnLand, safeGatherLeg } from './harvest-sites.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

interface ShelterParty {
  jobs: Map<number, ResourceType | undefined>;
  until: number;
  releasedAt?: number;
  nextRetry?: number;
}

/** An alarm belongs to the workers in range of a weapon, not to the whole settlement. */
export class WorkerShelter {
  private hp = new Map<number, number>();
  private nextHp = new Map<number, number>();
  private readonly parties = new Map<number, ShelterParty>();
  private readonly released = new Map<number, number>();
  private wakeTick = -1;

  urgentDecision(tick: number): boolean { return this.wakeTick === tick; }

  update(frame: AIFrame, enemies: readonly Unit[]): void {
    const { home, view, budget } = frame;
    if (!home) return;
    const now = view.tick;
    const injured = new Set<number>();
    this.nextHp.clear();
    for (const worker of frame.workers) {
      if (worker.hp < (this.hp.get(worker.id) ?? worker.hp)) injured.add(worker.id);
      this.nextHp.set(worker.id, worker.hp);
    }
    const oldHp = this.hp; this.hp = this.nextHp; this.nextHp = oldHp;
    for (const [id, until] of this.released) if (now >= until) this.released.delete(id);
    if (!enemies.length && !this.parties.size && !injured.size) return;
    const spatial = spatialFor(frame);
    const ranges = new Map<number, number>();
    for (const e of enemies) {
      const def = frame.enemyDefs.get(e.defId)!;
      let reach = 0;
      for (const w of def.combat!.weapons) reach = Math.max(reach, w.maxRangeMilli);
      ranges.set(e.id, Math.min(5000, reach + (def.footprint.radiusMilli ?? 300) + 650) ** 2);
    }
    const shelter = (b: Unit) => !!frame.defs.get(b.defId)?.garrison && (b.constructionProgress ?? 1) >= 1;
    const partyMembers = new Set<number>();
    for (const [id, party] of this.parties) {
      const host = frame.own.find(e => e.id === id && frame.defs.get(e.defId)?.kind === 'building' && shelter(e));
      if (!host) { this.parties.delete(id); continue; }
      if (party.releasedAt !== undefined) {
        this.resume(frame, host, party, ranges);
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
      const close = spatial.any('enemies', host, 5000, e => ranges.has(e.id));
      if (!close || now >= party.until) {
        if (budget.issue({ type: 'ungarrison', playerId: view.playerId, buildingId: id })) {
          for (const worker of party.jobs.keys()) this.released.set(worker, now + 35);
          // Late arrivals are still visible, so resume them in this decision.
          // Seated units are absent from PlayerView. Wake on the tick that
          // the simulator exposes them again, then issue their work orders.
          this.resume(frame, host, party, ranges);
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
      let threat: Unit | undefined, nearestRisk = Infinity, count = 0;
      spatial.any('enemies', worker, 5000, e => {
        const distance = sq(e, worker);
        if (distance <= (ranges.get(e.id) ?? -1)) {
          count++;
          if (distance < nearestRisk || (distance === nearestRisk && threat && e.id < threat.id)) {
            threat = e; nearestRisk = distance;
          }
        }
        return false;
      });
      if (!threat && !injured.has(worker.id)) continue;
      const tags = frame.defs.get(worker.defId)!.tags;
      const host = spatial.nearest('buildings', worker, b => shelter(b) &&
        frame.defs.get(b.defId)!.garrison!.allowedTags.some(t => tags.includes(t)) && frame.safeLeg(worker, b));
      if (threat && count === 1 && !injured.has(worker.id) && worker.hp * 2 > worker.maxHp &&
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
    let nearby = 0;
    return spatialFor(frame).any('workers', worker, 4800, () => ++nearby >= 4);
  }

  private resume(frame: AIFrame, host: Unit, party: ShelterParty, enemies: ReadonlyMap<number, number>): void {
    const spatial = spatialFor(frame);
    const live = new Map(frame.workers.map(w => [w.id, w]));
    const ready = [...party.jobs].filter(([id]) => live.has(id) && frame.budget.available(id));
    if (!ready.length) return;
    // A gatherer keeps its workplace while delivering. Use this seat's own orders
    // to count occupied jobs even when a worker is far from the resource.
    const assignment = new Map<number, number>();
    for (const w of frame.workers) {
      if (w.action !== 'gathering' && w.action !== 'returning') continue;
      const node = frame.harvestNode?.(w.id);
      if (node !== undefined) assignment.set(w.id, node);
    }
    for (const cmd of frame.budget.commands) {
      if (cmd.type === 'gather') for (const id of cmd.entityIds) assignment.set(id, cmd.resourceEntityId);
    }
    const occupied = new Map<number, number>();
    for (const node of assignment.values()) occupied.set(node, (occupied.get(node) ?? 0) + 1);
    const nearestNode = (kind?: ResourceType): Unit | undefined => {
      const accepts = (node: Unit) => {
        const def = frame.defs.get(node.defId);
        return !!def?.resourceNode && (occupied.get(node.id) ?? 0) < def.resourceNode.maxGatherers && (!kind || def.resourceNode.resourceType === kind) &&
          (node.resourceRemaining ?? 0) > 0 && (node.constructionProgress ?? 1) >= 1 &&
          canHarvestOnLand(def, node, frame.view.playerId) && safeGatherLeg(frame, host, node) &&
          !spatial.any('enemies', node, 5000, e => enemies.has(e.id));
      };
      const wild = spatial.nearest('resources', host, accepts), owned = spatial.nearest('own', host, accepts);
      const node = !wild || (owned && (sq(owned, host) < sq(wild, host) ||
        (sq(owned, host) === sq(wild, host) && owned.id < wild.id))) ? owned : wild;
      return node;
    };
    const jobs = new Map<Unit, number[]>();
    const idle: number[] = [];
    for (const [id, previous] of ready) {
      const old = assignment.get(id);
      if (old !== undefined) occupied.set(old, occupied.get(old)! - 1);
      const node = nearestNode(previous) ?? nearestNode();
      if (!node) { idle.push(id); continue; }
      occupied.set(node.id, (occupied.get(node.id) ?? 0) + 1);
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

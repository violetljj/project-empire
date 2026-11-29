import { SIM_TPS, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { harvestTrip, safeGatherLeg, type Source } from './harvest-sites.js';
import { escapeLane } from './march-discipline.js';
import { sq } from './unit-micro.js';

type Worker = VisibleEntityView;
const OBSERVE_EVERY = SIM_TPS;
const STALLED_FOR = 10 * SIM_TPS;
const RETRY_WINDOW = 10 * SIM_TPS;
const PROBE_WINDOW = 12 * SIM_TPS;

interface WorkObservation {
  x: number;
  y: number;
  action: Worker['action'];
  target?: number;
  load: number;
  construction: number;
  since: number;
}

interface RecoveryOrder {
  until: number;
  previous?: number;
  source?: number;
}

/** Break town-wide deadlocks without recalling a crew that is still making progress. */
export class HarvestRecovery {
  private readonly observations = new Map<number, WorkObservation>();
  private readonly trials = new Map<number, RecoveryOrder>();
  private readonly probeCrew = new Set<number>();
  private probeUntil = 0;
  private stalled: Worker[] = [];
  private nextObservation = 0;

  observe(frame: AIFrame): boolean {
    const now = frame.view.tick;
    if (now >= this.nextObservation) {
      this.nextObservation = now + OBSERVE_EVERY;
      const own = new Map(frame.own.map(e => [e.id, e]));
      const live = new Set<number>();
      let productive = 0;
      this.stalled = [];
      for (const worker of frame.workers) {
        live.add(worker.id);
        const old = this.observations.get(worker.id);
        const load = worker.carryAmount ?? 0;
        const construction = worker.action === 'building' ?
          own.get(worker.workTargetId ?? -1)?.constructionProgress ?? 0 : 0;
        const depositing = old && load < old.load && old.action === 'returning';
        if (depositing) {
          this.trials.delete(worker.id);
          if (this.probeCrew.has(worker.id)) this.probeUntil = now;
        }
        if (!old || old.action !== worker.action || old.target !== worker.workTargetId ||
            sq(worker, old) >= 900 ** 2 || load !== old.load || construction !== old.construction) {
          this.observations.set(worker.id, {
            x: worker.x, y: worker.y, action: worker.action, target: worker.workTargetId, load, construction, since: now,
          });
          if (worker.action === 'gathering' || worker.action === 'returning') productive++;
        } else if ((worker.action === 'building' || worker.action === 'returning' || worker.action === 'gathering') &&
                   now - old.since >= STALLED_FOR) {
          this.stalled.push(worker);
        } else if (worker.action === 'gathering' || worker.action === 'returning') productive++;
      }
      for (const id of this.observations.keys()) if (!live.has(id)) {
        this.observations.delete(id);
        this.trials.delete(id);
      }
      if (this.stalled.length < 2 || productive * 2 >= frame.workers.length) this.stalled = [];
    }
    return this.stalled.length > 0;
  }

  recover(frame: AIFrame, sourcesNear: (worker: Worker) => readonly Source[],
    assigned: (worker: Worker, source: Source) => void): boolean {
    if (!this.stalled.length) return false;
    const { view, budget } = frame;
    if (view.tick < this.probeUntil) return true;
    this.probeCrew.clear();
    let issued = 0;
    const claims = new Map<number, number>();
    // Keep the test crew small so each experiment leaves the normal gathering budget available.
    for (const previous of this.stalled) {
      const worker = frame.workers.find(w => w.id === previous.id);
      if (!worker || !budget.available(worker.id) || worker.action !== previous.action) continue;
      const trial = this.trials.get(worker.id);
      if (trial && view.tick < trial.until) continue;
      const source = this.chooseSource(frame, worker, sourcesNear(worker), claims, trial);
      const depot = worker.action === 'returning' && (worker.carryAmount ?? 0) > 0 && worker.carryType ?
        this.alternateDepot(frame, worker) : undefined;
      if (depot && !trial) {
        if (!budget.issue({ type: 'gather', playerId: view.playerId, entityIds: [worker.id], resourceEntityId: depot.id })) continue;
      } else if (source && (worker.action !== 'returning' || trial)) {
        if (!budget.issue({ type: 'gather', playerId: view.playerId, entityIds: [worker.id], resourceEntityId: source.node.id })) continue;
        assigned(worker, source);
        claims.set(source.node.id, (claims.get(source.node.id) ?? 0) + 1);
      } else {
        if (!source || !frame.home) continue;
        const lane = escapeLane(frame, worker, source);
        if (!lane || !budget.issue({ type: 'move', playerId: view.playerId, entityIds: [worker.id], target: lane })) continue;
      }
      this.trials.set(worker.id, {
        until: view.tick + RETRY_WINDOW, previous: trial?.source, source: source?.node.id,
      });
      this.probeCrew.add(worker.id);
      if (++issued === 4) break;
    }
    if (issued) this.probeUntil = view.tick + PROBE_WINDOW;
    return issued > 0;
  }

  private alternateDepot(frame: AIFrame, worker: Worker): VisibleEntityView | undefined {
    let nearest: VisibleEntityView | undefined;
    for (const e of frame.own) {
      if (e.id === worker.workTargetId || (e.constructionProgress ?? 1) < 1 ||
          !frame.defs.get(e.defId)?.dropOffResources?.includes(worker.carryType!) ||
          !safeGatherLeg(frame, worker, e)) continue;
      if (!nearest || sq(worker, e) < sq(worker, nearest)) nearest = e;
    }
    return nearest;
  }

  private chooseSource(frame: AIFrame, worker: Worker, sources: readonly Source[], claims: ReadonlyMap<number, number>,
    trial?: RecoveryOrder): Source | undefined {
    let best: Source | undefined;
    let bestCost = Infinity;
    for (const source of sources) {
      const id = source.node.id;
      const load = claims.get(id) ?? 0;
      if (load >= source.capacity || id === worker.workTargetId || id === trial?.source ||
          id === trial?.previous || sq(worker, source) > 20_000 ** 2) continue;
      const cost = harvestTrip(frame, worker, source, load, 1);
      if (cost >= bestCost || !safeGatherLeg(frame, worker, source.node)) continue;
      best = source;
      bestCost = cost;
    }
    return best;
  }
}

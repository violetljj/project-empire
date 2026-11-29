import { AGE_ORDER, SIM_TPS, type ResourceBundle, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { SpatialBuckets } from './ai-spatial.js';
import type { GatherDemand } from './resource-priorities.js';
import { approachDistance, atWorkFace, harvestCycle, harvestTrip, safeGatherLeg, type HarvestSafety, type Source } from './harvest-sites.js';

const TYPES: readonly ResourceType[] = ['food', 'wood', 'gold', 'stone'];
const zero = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const distance2 = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

interface Assignment {
  type: ResourceType;
  nodeId: number;
  since: number;
  distance: number;
  remaining: number;
  checkedAt: number;
  returning: boolean;
  deliveredAt?: number;
}

/** Largest remainder allocation, with resource order as the deterministic tie break. */
function apportion(count: number, demand: GatherDemand, sources: readonly Source[], lumberCrew: number, foodCrew: number): ResourceBundle {
  const capacity = zero();
  for (const entry of sources) capacity[entry.type] += entry.capacity;
  const wanted = zero();
  // Pay the mineral portion of an actual project out of a viable field crew.
  // Leave at least half the available hands for food and timber. A missing
  // safe work face or a fully funded bill releases the mining places at once.
  let mineSlots = Math.floor(count / 2);
  for (const ore of ['stone', 'gold'] as const) {
    const missing = demand.oreShortfall?.[ore] ?? 0;
    const crew = missing > 0 ? Math.max(missing >= 100 ? 2 : 1, Math.ceil(missing / 150)) : 0;
    wanted[ore] = Math.min(capacity[ore], mineSlots, 4, crew);
    mineSlots -= wanted[ore];
  }
  const remaining = count - wanted.gold - wanted.stone;
  wanted.food = Math.min(foodCrew, capacity.food, remaining);
  wanted.wood = Math.min(lumberCrew, capacity.wood, remaining - wanted.food);
  const weights = TYPES.map(r => capacity[r] > 0 ? demand[r] : 0);
  const total = weights.reduce((a, b) => a + b, 0);
  if (total === 0) return wanted;
  for (let n = wanted.wood + wanted.food + wanted.gold + wanted.stone; n < count; n++) {
    let best: ResourceType | undefined;
    let maxDeficit = -Infinity;
    for (const [i, type] of TYPES.entries()) {
      if (wanted[type] >= capacity[type] || weights[i]! <= 0) continue;
      const deficit = weights[i]! * count - wanted[type] * total;
      if (deficit > maxDeficit) { best = type; maxDeficit = deficit; }
    }
    if (best) wanted[best]++;
  }
  return wanted;
}

/** Houses, fields and military queues consume wood continuously. A paid bill
 * only removes its immediate deficit, it does not make the lumber line obsolete. */
export function lumberCrew(frame: AIFrame, available: number): number {
  if (available < 4) return 0;
  const cash = frame.budget.funds;
  // The slower opening still needs timber for its next house and production yard.
  if (!frame.rules.microDepth) return cash.wood < 200 ? Math.floor(available / 4) : 0;
  const stocked = cash.wood >= Math.max(400, available * 25);
  if (stocked) return Math.floor(available / 7);
  // A small town still needs a food crew that can keep its first TC running.
  if (frame.view.age === 'dark') return Math.floor((available + 1) / 3);
  if (AGE_ORDER.indexOf(frame.view.age) >= AGE_ORDER.indexOf('castle') && cash.wood < available * 14) {
    if (available >= 28 && cash.food < available * 5) return Math.floor(available / 3);
    return Math.floor(available * 3 / 5);
  }
  const nextVillager = frame.workers[0] && frame.defs.get(frame.workers[0].defId)?.cost?.food;
  // When the next villager is funded, put half the workforce behind new
  // fields and production buildings until the town can absorb another bill.
  if (cash.wood < Math.max(225, available * 12) && nextVillager && cash.food >= nextVillager) {
    return Math.floor(available / 2);
  }
  return Math.floor((available * 2 + 2) / 5);
}

export class HarvestAssignments {
  readonly jobs = new Map<number, Assignment>();
  private readonly blockedJobs = new Map<number, { point: Vec2i; until: number }>();
  private readonly unidentified = new Map<number, number>();

  harvestJob(workerId: number): ResourceType | undefined { return this.jobs.get(workerId)?.type; }

  remember(worker: VisibleEntityView, source: Source, tick: number): void {
    this.jobs.set(worker.id, { type: source.type, nodeId: source.node.id, since: tick,
      checkedAt: tick, distance: distance2(worker, source.node), remaining: source.node.resourceRemaining ?? 0, returning: false });
  }

  assign(frame: AIFrame, demand: ResourceBundle, sources: Source[], patches: SpatialBuckets<Source>,
    openings: ReadonlyMap<number, number>, minimumFoodCrew: number, safety: HarvestSafety, takeover: boolean): void {
    const rich = frame.rules.microDepth > 0 && sources.some(source => source.ratePct > 100);
    const workers = frame.workers.filter(w => w.action !== 'building' && frame.budget.available(w.id));
    const live = new Set(frame.workers.map(w => w.id));
    for (const id of this.jobs.keys()) {
      if (!live.has(id)) { this.jobs.delete(id); this.blockedJobs.delete(id); }
    }
    for (const id of this.unidentified.keys()) if (!live.has(id)) this.unidentified.delete(id);
    const quotas = apportion(workers.length, demand, sources, lumberCrew(frame, workers.length),
      Math.min(workers.length, minimumFoodCrew));
    const employed = zero();
    const occupied = new Map<number, number>();
    const byId = new Map(sources.map(source => [source.node.id, source]));
    const crowded = new Map<number, number>();
    const crowding = frame.rules.microDepth >= 2;
    const changeLoad = (id: number, change: number) => {
      occupied.set(id, (occupied.get(id) ?? 0) + change);
      const patch = byId.get(id);
      if (!patch || !crowding) return;
      patches.any(patch, 1200, s => {
        if (s.node.id !== id && s.circular && distance2(patch, s) < 1200 ** 2) {
          crowded.set(s.node.id, (crowded.get(s.node.id) ?? 0) + change);
        }
        return false;
      });
    };
    // A worker only compares patches of the scarce resource currently under
    // consideration. The walk-independent price of a full load is shared by
    // every worker of the same definition on this decision.
    const byType: Record<ResourceType, Source[]> = { food: [], wood: [], gold: [], stone: [] };
    for (const source of sources) byType[source.type].push(source);
    const indexes = new Map<ResourceType, SpatialBuckets<Source>>();
    const cycles = new Map<string, { byNode: Map<number, number>; minimum: ResourceBundle }>();
    const detailed = frame.rules.microDepth >= 2 || rich;
    const minHaul = { food: Infinity, wood: Infinity, gold: Infinity, stone: Infinity };
    for (const t of TYPES) {
      for (const s of byType[t]) minHaul[t] = Math.min(minHaul[t], s.haul2);
    }
    const maxFace = sources.reduce((n, s) => Math.max(n, s.faceRadius), 0);
    const pending = new Map<number, Source>();
    for (const command of frame.budget.commands) {
      if (command.type !== 'gather') continue;
      const source = byId.get(command.resourceEntityId);
      if (source) for (const id of command.entityIds) pending.set(id, source);
    }
    for (const worker of frame.workers) {
      // A released worker's resume order already claims a real work face,
      // although its snapshot still describes the tick before that command.
      const order = pending.get(worker.id);
      if (order) {
        changeLoad(order.node.id, 1);
        if (this.jobs.get(worker.id)?.nodeId !== order.node.id) this.remember(worker, order, frame.view.tick);
        continue;
      }
      if (worker.action === 'building') this.jobs.delete(worker.id);
      const job = this.jobs.get(worker.id);
      if (!job || (worker.action !== 'gathering' && worker.action !== 'returning')) continue;
      if (job.returning && worker.action === 'gathering') job.deliveredAt = frame.view.tick;
      job.returning = worker.action === 'returning';
      if (frame.budget.available(worker.id)) employed[job.type]++;
      changeLoad(job.nodeId, 1);
    }
    // F6 can hand us an entire working town. Adopt a visible job only when
    // the reachable faces agree on the resource. During a handoff, give inherited
    // orders two seconds to leave evidence. Later automatic rally assignments
    // still have a normal approach window before the AI replaces them.
    const adoptAfter = frame.view.tick + (takeover ? 2 : 8) * SIM_TPS;
    for (const worker of frame.workers) {
      if (worker.action !== 'gathering' || this.jobs.has(worker.id)) {
        this.unidentified.delete(worker.id);
        continue;
      }
      const reach = maxFace + (frame.defs.get(worker.defId)?.footprint.radiusMilli ?? 300);
      const faces = patches.near(worker, reach).filter(s => (occupied.get(s.node.id) ?? 0) < s.capacity && atWorkFace(frame, worker, s));
      const face = faces.sort((a, b) => distance2(worker, a.node) - distance2(worker, b.node) || a.node.id - b.node.id)[0];
      if (face && faces.every(s => s.type === face.type)) {
        this.remember(worker, face, frame.view.tick);
        this.unidentified.delete(worker.id);
        changeLoad(face.node.id, 1);
        if (frame.budget.available(worker.id)) employed[face.type]++;
      } else {
        if (!this.unidentified.has(worker.id)) this.unidentified.set(worker.id, adoptAfter);
      }
    }
    // Idle/rallied new workers get the first actions. Do not intercept a deposit.
    const order = [...workers].sort((a, b) => Number(this.jobs.has(a.id)) - Number(this.jobs.has(b.id)) || a.id - b.id);
    let visibleWorksites: Set<number> | undefined;
    for (const worker of order) {
      if (worker.action === 'returning') continue;
      const observeUntil = this.unidentified.get(worker.id);
      if (worker.action === 'gathering' && observeUntil !== undefined && frame.view.tick < observeUntil) continue;
      const job = this.jobs.get(worker.id);
      const current = worker.action === 'gathering' ? job : undefined;
      const oldSource = current && byId.get(current.nodeId);
      let stalled = false;
      if (current && oldSource && frame.view.tick - current.checkedAt >= 160) {
        const distance = distance2(worker, oldSource.node);
        const remaining = oldSource.node.resourceRemaining ?? 0;
        stalled = (current.deliveredAt ?? -Infinity) < current.checkedAt && distance + 500 ** 2 >= current.distance &&
          (!atWorkFace(frame, worker, oldSource) || current.remaining === remaining);
        current.distance = distance;
        current.remaining = remaining;
        current.checkedAt = frame.view.tick;
        if (stalled) this.blockedJobs.set(worker.id, { point: { x: oldSource.node.x, y: oldSource.node.y }, until: frame.view.tick + 900 });
      }
      if (current && oldSource && !stalled && safeGatherLeg(frame, worker, oldSource.node)) {
        const stock = frame.view.resources[current.type];
        const surplus = stock >= 300 && TYPES.some(r => quotas[r] > employed[r] && frame.view.resources[r] * 3 < stock);
        const gatherer = frame.defs.get(worker.defId)!.gatherer!;
        const loadTicks = Math.ceil(1000 * gatherer.carryCapacity / (gatherer.gatherPerTickMilli[current.type] ?? 20));
        const justUnloaded = current.deliveredAt === frame.view.tick;
        // A new camp improves the haul immediately. Reassign established miners
        // at a deposit boundary when scouting reveals a faster seam.
        const newDepot = frame.rules.microDepth >= 2 && openings.size > 0 && !openings.has(oldSource.depotId);
        const compareOre = rich && justUnloaded && (current.type === 'gold' || current.type === 'stone');
        // The first trees beside a camp eventually fall and new villagers may
        // open a second wood line. Recheck the commute when the basket is empty.
        const compareTimber = frame.rules.microDepth > 0 && current.type === 'wood' && justUnloaded && oldSource.haul > 2200;
        if ((newDepot || compareOre || compareTimber) && employed[current.type] <= quotas[current.type]) {
          let next: Source | undefined;
          let price = Math.trunc(harvestTrip(frame, worker, oldSource, 0, 3) * 94 / 100);
          for (const s of byType[current.type]) {
            const load = occupied.get(s.node.id) ?? 0;
            if (!(newDepot && openings.has(s.depotId)) && !(compareOre && s.ratePct > oldSource.ratePct) &&
                !(compareTimber && s.haul + 1500 < oldSource.haul)) continue;
            if (s.type !== current.type || load >= s.capacity ||
                (s.node.resourceRemaining ?? 0) < 3 * gatherer.carryCapacity || !safeGatherLeg(frame, worker, s.node)) continue;
            if (s.ratePct > 100 && safety.exposed(s.node, worker, 0)) continue;
            const trial = harvestTrip(frame, worker, s, load, 3);
            if (trial < price) { next = s; price = trial; }
          }
          if (next && frame.budget.issue({ type: 'gather', playerId: frame.view.playerId,
              entityIds: [worker.id], resourceEntityId: next.node.id })) {
            changeLoad(oldSource.node.id, -1);
            changeLoad(next.node.id, 1);
            this.remember(worker, next, frame.view.tick);
            continue;
          }
        }
        // During a normal change of priorities let the current basket finish.
        // An extreme stock surplus warrants an immediate shift to the scarce good.
        if (employed[current.type] <= quotas[current.type] || (!justUnloaded &&
            frame.view.tick - current.since < (surplus ? 3 * SIM_TPS : loadTicks + 6 * SIM_TPS))) continue;
      }
      let best: Source | undefined, bestTravel = Infinity, bestNeed = -Infinity;
      const blocked = this.blockedJobs.get(worker.id);
      const claimed = current?.nodeId;
      const displaced = !current || !oldSource || stalled;
      // When a raid closes a live worksite, try a safe site of the same kind
      // first so an interrupted worker can finish the load already in hand.
      const interrupted = frame.campaign?.screen && current && !oldSource &&
        (visibleWorksites ??= new Set(frame.view.visibleResources.filter(node => (node.resourceRemaining ?? 0) > 0)
          .map(node => node.id))).has(current.nodeId);
      let costs = cycles.get(worker.defId);
      if (detailed && !costs) {
        const minimum = { food: Infinity, wood: Infinity, gold: Infinity, stone: Infinity };
        const byNode = new Map<number, number>();
        const def = frame.defs.get(worker.defId)!;
        for (const source of sources) {
          const price = harvestCycle(def, source);
          byNode.set(source.node.id, price);
          minimum[source.type] = Math.min(minimum[source.type], price);
        }
        costs = { byNode, minimum };
        cycles.set(worker.defId, costs);
      }
      const needs = TYPES.map(type => {
        const deficit = quotas[type] - employed[type] + Number(current?.type === type);
        const need = interrupted && current.type === type ? 2 * workers.length + 1 :
          deficit > 0 ? deficit + (job?.type === type && displaced ? workers.length : 0) : 0;
        return { type, need };
      }).sort((a, b) => b.need - a.need);
      for (const { type, need } of needs) {
        if (need <= 0 || need < bestNeed) break;
        const candidates = byType[type], trips = type === 'wood' ? 3 : 1;
        const consider = (source: Source) => {
          const id = source.node.id, load = (occupied.get(id) ?? 0) - Number(claimed === id);
          if (load >= source.capacity || (blocked && blocked.until > frame.view.tick && distance2(blocked.point, source) < 900 ** 2)) return;
          const travel = costs ? costs.byNode.get(id)! + (load + (crowded.get(id) ?? 0)) * 1900 +
            Math.trunc(approachDistance(worker, source) / trips) : distance2(worker, source) + source.haul2 + 7_000_000 * load;
          if (need === bestNeed && (travel > bestTravel || (travel === bestTravel && best && id >= best.node.id))) return;
          if (!safeGatherLeg(frame, worker, source.node) || (source.ratePct > 100 && safety.exposed(source.node, worker, 0))) return;
          best = source; bestTravel = travel; bestNeed = need;
        };
        if (candidates.length <= 24) {
          for (const source of candidates) consider(source);
          continue;
        }
        let index = indexes.get(type);
        if (!index) { index = new SpatialBuckets(candidates); indexes.set(type, index); }
        const local = 8000;
        for (const source of index.near(worker, local)) consider(source);
        // The trip pays at least its unloaded cycle plus half the Euclidean
        // approach per trip. Once a local site wins, discard provably worse rings.
        const cutoff = need !== bestNeed ? Infinity : costs
          ? 2 * Math.max(0, bestTravel + 1 - costs.minimum[type]) * trips
          : Math.ceil(Math.sqrt(Math.max(0, bestTravel - minHaul[type])));
        if (cutoff <= local) continue;
        const wider = cutoff < 32_000 ? index.near(worker, cutoff) : candidates;
        for (const source of wider) if (distance2(worker, source) > local ** 2) consider(source);
      }
      // The candidate visitor above updates the winning site.
      const target = best as Source | undefined;
      if (!target) {
        if (current && frame.home && (!oldSource || !safeGatherLeg(frame, worker, oldSource.node)) &&
            frame.budget.issue({ type: 'move', playerId: frame.view.playerId,
              entityIds: [worker.id], target: { x: frame.home.x, y: frame.home.y } })) {
          this.jobs.delete(worker.id);
          employed[current.type]--;
        }
        continue;
      }
      if (current?.nodeId === target.node.id && !stalled) continue;
      if (!frame.budget.issue({
        type: 'gather', playerId: frame.view.playerId, entityIds: [worker.id], resourceEntityId: target.node.id,
      })) continue;
      if (current) {
        employed[current.type]--;
        changeLoad(current.nodeId, -1);
      }
      employed[target.type]++;
      changeLoad(target.node.id, 1);
      this.remember(worker, target, frame.view.tick);
    }
  }
}

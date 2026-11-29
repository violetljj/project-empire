import { SIM_TPS, type EntityDef, type ResourceBundle, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { SpatialBuckets, spatialFor } from './ai-spatial.js';
import type { AIFrame } from './ai-context.js';
import { networkExtension } from './economic-districts.js';
import { expansionCenter, MilitaryOrders } from './macro-expansion.js';
import { HarvestRoutes } from './harvest-routes.js';
import { repairCountdownDefense } from './countdown-repair.js';
import { HarvestAssignments, lumberCrew } from './harvest-assignments.js';
import { HarvestRecovery } from './harvest-recovery.js';
import { HarvestSafety, harvestTrip, inspectSources, safeGatherLeg, type Source } from './harvest-sites.js';

const TYPES: readonly ResourceType[] = ['food', 'wood', 'gold', 'stone'];
const finished = (e: VisibleEntityView): boolean => (e.constructionProgress ?? 1) >= 1;
const distance2 = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

export class EconomyManager {
  private readonly militaryOrders = new MilitaryOrders();
  private readonly assignments = new HarvestAssignments();
  private readonly recovery = new HarvestRecovery();
  private patches = new SpatialBuckets<Source>([]);
  private readonly repairTargets = new Map<number, number>();
  private readonly safety = new HarvestSafety();
  private readonly routes = new HarvestRoutes();
  private readonly depots = new Set<number>();
  private readonly openings = new Map<number, number>();
  private cachedView?: AIFrame['view'];
  private cachedSources: Source[] = [];
  private shortOfFoodSince?: number;
  private minimumFoodCrew = 0;

  /** A temporary low balance follows any large purchase. A whole harvest cycle
   * below two villager payments signals that the queues need a reliable food line. */
  foodSecurity(frame: AIFrame): { def: EntityDef; anchor: VisibleEntityView } | undefined {
    this.minimumFoodCrew = 0;
    const worker = frame.workers[0] && frame.defs.get(frame.workers[0].defId);
    const gatherer = worker?.gatherer, price = worker?.cost?.food;
    if (!frame.home || frame.rules.microDepth < 2 || frame.view.age === 'dark' || frame.workers.length < 12 ||
        !gatherer || !price || frame.view.resources.food >= (this.shortOfFoodSince === undefined ? 2 : 4) * price) {
      this.shortOfFoodSince = undefined;
      return;
    }
    const rate = gatherer.gatherPerTickMilli.food;
    if (!rate) return;
    this.shortOfFoodSince ??= frame.view.tick;
    if (frame.view.tick - this.shortOfFoodSince < Math.ceil(1000 * gatherer.carryCapacity / rate)) return;
    const centers = frame.own.filter(e => finished(e) && frame.defs.get(e.defId)?.production?.canAdvanceAge).length;
    // Support the TC queues and one army queue. The crew cap leaves hands for
    // timber and gold. Expanding food supply still costs the real field price.
    const target = Math.ceil(1000 * price * (centers + 1) / (Math.max(1, worker.trainTicks) * rate));
    this.minimumFoodCrew = Math.min(Math.ceil(frame.workers.length / 3), target);
    const farmers = frame.workers.filter(w => this.assignments.jobs.get(w.id)?.type === 'food' &&
      (w.action === 'gathering' || w.action === 'returning'));
    if (farmers.length >= this.minimumFoodCrew) return;
    const fields = frame.own.filter(e => frame.defs.get(e.defId)?.resourceNode?.isFarm);
    const worked = new Set(farmers.map(w => this.assignments.jobs.get(w.id)!.nodeId));
    const free = new Set(fields.filter(e => finished(e) && (e.resourceRemaining ?? 0) > 0 && !worked.has(e.id)).map(e => e.id));
    if (free.size) {
      // Assign the nearest available hand before another yard or camp takes the
      // same worker. Rechecks see this paid order even while the farmer walks.
      const sites = this.sources(frame).filter(s => s.farm && free.has(s.node.id));
      let best: { worker: VisibleEntityView; site: Source; score: number } | undefined;
      for (const w of frame.workers) {
        if ((w.action !== 'gathering' && w.action !== 'idle') || this.assignments.jobs.get(w.id)?.type === 'food' || !frame.budget.available(w.id)) continue;
        for (const site of sites) {
          const score = distance2(w, site.node) + (w.action === 'idle' ? 0 : 4500 ** 2);
          if ((!best || score < best.score) && safeGatherLeg(frame, w, site.node)) best = { worker: w, site, score };
        }
      }
      if (best && frame.budget.issue({ type: 'gather', playerId: frame.view.playerId,
        entityIds: [best.worker.id], resourceEntityId: best.site.node.id })) this.assignments.remember(best.worker, best.site, frame.view.tick);
      return;
    }
    if (fields.some(e => !finished(e))) return;
    const farm = frame.buildings.find(d => d.resourceNode?.isFarm);
    if (farm?.cost && frame.budget.canAfford(farm.cost)) return { def: farm, anchor: frame.home };
  }

  harvestJob(workerId: number): ResourceType | undefined { return this.assignments.harvestJob(workerId); }

  harvestNode(workerId: number): number | undefined { return this.assignments.jobs.get(workerId)?.nodeId; }

  private sources(frame: AIFrame): Source[] {
    if (this.cachedView !== frame.view) {
      const initial = !this.cachedView;
      this.cachedView = frame.view;
      for (const [id, until] of this.openings) if (until <= frame.view.tick) this.openings.delete(id);
      for (const e of frame.own) {
        if (!finished(e) || !frame.defs.get(e.defId)?.dropOffResources?.length || this.depots.has(e.id)) continue;
        this.depots.add(e.id);
        if (!initial) this.openings.set(e.id, frame.view.tick + 280);
      }
      this.safety.observe(frame);
      this.cachedSources = inspectSources(frame, this.safety, this.routes);
      this.patches = new SpatialBuckets(this.cachedSources);
    }
    return this.cachedSources;
  }

  housing(frame: AIFrame): EntityDef | undefined {
    let completedCap = 0, pendingCap = 0, producers = 0;
    for (const e of frame.own) {
      const def = frame.defs.get(e.defId);
      if (!def) continue;
      if (finished(e)) completedCap += def.populationProvided;
      else pendingCap += def.populationProvided;
      if (def.production?.trainableIds.length) producers++;
    }
    // A completed building with unused supply reveals the scenario's absolute cap.
    if (completedCap > frame.view.populationCap) return;
    const mature = frame.view.age === 'castle' || frame.view.age === 'imperial';
    const margin = Math.max(2, Math.min(producers + 1, mature ? 16 : 6));
    if (frame.view.populationCap + pendingCap - frame.view.population > margin) return;
    return frame.buildings.find(def => def.tags.includes('house') && def.populationProvided > 0);
  }

  expansion(frame: AIFrame, nextAgeCost?: ResourceBundle): EntityDef | undefined {
    return expansionCenter(frame, nextAgeCost);
  }

  repair(frame: AIFrame): void {
    const { view, budget } = frame;
    const active = new Map<number, number>();
    const repairing = new Set(frame.workers.filter(w => w.action === 'repairing').map(w => w.id));
    budget.hold([...repairing]);
    for (const [worker, site] of this.repairTargets) {
      if (repairing.has(worker)) active.set(site, (active.get(site) ?? 0) + 1);
      else this.repairTargets.delete(worker);
    }
    if (frame.crisis?.mode === 'hold') {
      repairCountdownDefense(frame, active, this.repairTargets);
      return;
    }
    if (budget.funds.wood <= 0) return;
    for (const site of frame.own) {
      const def = frame.defs.get(site.defId);
      if (!finished(site) || site.hp * 10 >= site.maxHp * 7 || def?.kind !== 'building' ||
          !(def.production?.canAdvanceAge || def.tags.includes('castle') || def.tags.includes('tower'))) continue;
      if (def.cost && def.cost.stone > def.cost.wood && budget.funds.stone <= 0) continue;
      if (spatialFor(frame).any('enemies', site, 6500, e => !!frame.enemyDefs.get(e.defId)?.combat)) continue;
      const needed = 2 - (active.get(site.id) ?? 0);
      if (needed <= 0) continue;
      const builders = spatialFor(frame).near('workers', site, 10_000).filter(w => budget.available(w.id) &&
        (w.action === 'idle' || (w.action === 'gathering' && this.assignments.jobs.get(w.id)?.type === 'wood')) && frame.safeLeg(w, site))
        .sort((a, b) => distance2(a, site) - distance2(b, site) || a.id - b.id).slice(0, needed).map(w => w.id);
      if (builders.length && budget.issue({ type: 'repair', playerId: view.playerId, entityIds: builders, targetEntityId: site.id })) {
        for (const id of builders) this.repairTargets.set(id, site.id);
      }
    }
  }

  infrastructure(frame: AIFrame, demand?: ResourceBundle): { def: EntityDef; anchor?: VisibleEntityView } | undefined {
    if (!frame.home) return;
    const sources = this.sources(frame);
    const food = sources.filter(e => e.type === 'food' && e.haul2 <= 12_000 ** 2);
    const farms = frame.own.filter(e => frame.defs.get(e.defId)?.resourceNode?.isFarm);
    const total = demand ? TYPES.reduce((sum, k) => sum + demand[k], 0) : 0;
    const wantedFarmers = Math.max(1, demand && total ? Math.ceil(frame.workers.length * demand.food / total) :
      Math.ceil(frame.workers.length / 2));
    const basket = frame.workers[0] && frame.defs.get(frame.workers[0].defId)?.gatherer?.carryCapacity;
    // A nearly empty bush or a crowded herd cannot feed a full crew for several
    // more deposits. Seed one field as each projected gathering slot disappears.
    // Reserve only reachable seats with several round trips left. A hunt almost
    // twelve tiles out is an expedition, not a replacement for a garden at home.
    const naturalSlots = food.reduce((sum, s) => sum + (s.farm || s.haul > 6500 ? 0 :
      Math.min(s.capacity, Math.trunc((s.node.resourceRemaining ?? 0) / (4 * (basket ?? 10))))), 0);
    let field: { def: EntityDef; anchor: VisibleEntityView } | undefined;
    if (naturalSlots + farms.length < wantedFarmers && !farms.some(e => !finished(e))) {
      const farm = frame.buildings.find(d => d.resourceNode?.isFarm);
      if (farm?.cost && frame.budget.canAfford(farm.cost)) {
        // Spread mature farm rings over food depots, including expansion TCs.
        const drops = frame.own.filter(e => finished(e) && frame.defs.get(e.defId)?.dropOffResources?.includes('food'));
        const fieldIndex = new SpatialBuckets(farms);
        const fieldsAt = (e: VisibleEntityView) => fieldIndex.near(e, 7000).length;
        const foodDrop = farms.length < 5 ? drops.find(e => frame.defs.get(e.defId)?.tags.includes('drop_off')) :
          drops.reduce<VisibleEntityView | undefined>((best, e) => !best || fieldsAt(e) < fieldsAt(best) ? e : best, undefined);
        field = { def: farm, anchor: foodDrop ?? frame.home };
      }
    }
    if (field && naturalSlots + farms.length < 3) return field;
    const yard = this.militaryOrders.expansion(frame);
    if (yard && (!field || frame.budget.funds.food >= 400)) return { def: yard };
    const extension = networkExtension(frame);
    const villager = frame.workers[0] && frame.defs.get(frame.workers[0].defId);
    if (frame.workers.length < 4 || !villager?.gatherer || !villager.locomotion) return field ?? (extension && { def: extension });
    const plannedWood = lumberCrew(frame, frame.workers.length);
    const firstLoggingCamp = !frame.own.some(e => {
      const def = frame.defs.get(e.defId);
      return def?.tags.includes('drop_off') && def.dropOffResources?.includes('wood');
    });
    const active = new Map<number, number>();
    for (const worker of frame.workers) {
      const job = this.assignments.jobs.get(worker.id);
      if (job && (worker.action === 'gathering' || worker.action === 'returning')) {
        active.set(job.nodeId, (active.get(job.nodeId) ?? 0) + 1);
      }
    }
    const camps = frame.buildings.filter(d => d.tags.includes('drop_off') && d.cost && frame.budget.canAfford(d.cost));
    let best: { def: EntityDef; anchor: VisibleEntityView } | undefined;
    let bestScore = 0;
    const localFood = food.reduce((sum, s) => sum + (s.haul < 1800 && !s.farm ? s.node.resourceRemaining ?? 0 : 0), 0);
    for (const source of sources) {
      const upcomingFood = frame.rules.microDepth >= 2 && source.type === 'food' && source.haul2 <= 12_000 ** 2 &&
        wantedFarmers >= 3 && frame.defs.get(source.node.defId)?.tags.includes('huntable');
      const openingTimber = firstLoggingCamp && plannedWood >= 2 && source.type === 'wood' &&
        source.haul2 <= 14_000 ** 2;
      const developed = frame.rules.microDepth >= 2 && frame.view.age !== 'dark' && frame.workers.length >= 12;
      const haulThreshold = developed ? Math.trunc(frame.rules.campDistance * 2 / 3) : frame.rules.campDistance;
      if ((!openingTimber && !upcomingFood && !active.has(source.node.id)) || source.farm ||
          source.haul2 < haulThreshold ** 2) continue;
      const localRadius = source.type === 'wood' ? 4300 : 6500;
      if (spatialFor(frame).any('buildings', source.node, localRadius, e => !!frame.defs.get(e.defId)?.dropOffResources?.includes(source.type) &&
          distance2(e, source.node) < localRadius ** 2 && (!finished(e) || !!frame.defs.get(e.defId)?.tags.includes('drop_off')))) continue;
      const camp = camps.find(d => d.dropOffResources?.includes(source.type));
      if (!camp) continue;
      let reserves = 0, activeCrew = 0, available = 0;
      for (const s of this.patches.near(source, 4500)) {
        if (s.type !== source.type) continue;
        reserves += s.node.resourceRemaining ?? 0;
        activeCrew += active.get(s.node.id) ?? 0;
        available += s.capacity;
      }
      // Place the first camp on a worked forest edge. The most distant tree
      // has the biggest theoretical saving even if nobody ever works there.
      if (openingTimber && !activeCrew) continue;
      // The first hunting lodge has to be planned before anyone works there.
      // Deduct the time to eat the herd already at home from its payback window.
      const potential = openingTimber ? Math.min(plannedWood, activeCrew + 2) : upcomingFood ? wantedFarmers : 0;
      const crew = Math.max(activeCrew, Math.min(potential, available));
      // Amortize the construction over the next six minutes or until this patch
      // runs dry. Compare workers' saved walking ticks with the ticks required to
      // gather the camp's price, including one builder's own opportunity cost.
      const speed = villager.locomotion.speedMilliPerTick;
      const rate = Math.max(1, Math.trunc((villager.gatherer.gatherPerTickMilli[source.type] ?? 20) * source.ratePct / 100));
      const capacity = villager.gatherer.carryCapacity;
      const cycle = Math.ceil(1000 * capacity / rate) + Math.ceil(2 * source.haul / speed);
      const nearbyFood = upcomingFood ? localFood : 0;
      const horizon = Math.max(0, 360 * SIM_TPS - Math.trunc(1000 * nearbyFood / Math.max(1, crew * rate)));
      const trips = Math.min(Math.trunc(reserves / capacity), Math.trunc(crew * horizon / cycle));
      const savedTicks = Math.trunc(2 * Math.max(0, source.haul - 1000) / speed) * trips;
      const paidTicks = TYPES.reduce((n, type) => n +
        Math.ceil(1000 * camp.cost![type] / (villager.gatherer!.gatherPerTickMilli[type] ?? 20)), 0);
      const woodAbundant = demand && demand[source.type] > 2 * demand.wood &&
        frame.budget.funds.wood >= camp.cost!.wood + 2 * (frame.buildings.find(d => d.tags.includes('house'))?.cost?.wood ?? 0);
      const score = savedTicks - (woodAbundant ? Math.ceil(paidTicks / 2) : paidTicks) -
        Math.ceil(camp.buildTicks / villager.gatherer.buildPowerPerTick);
      if (score > bestScore) { best = { def: camp, anchor: source.node }; bestScore = score; }
    }
    if (best && (best.def.dropOffResources?.includes('wood') || (frame.rules.microDepth >= 2 && naturalSlots + farms.length >= 5))) return best;
    return field ?? (extension && { def: extension }) ?? best;
  }

  /** A starter crew can take one group order, including on a one-order casual turn. */
  startCrew(frame: AIFrame): void {
    const crew = frame.workers;
    if (!crew.length || crew.some(w => w.action !== 'idle')) return;
    const patches = this.sources(frame).filter(s => s.type === 'food' || s.type === 'wood');
    const remaining = new Set(crew);
    // With the next villager already funded, one short timber run can repay
    // housing and workshops while the other founders keep the TC supplied.
    const recruit = frame.defs.get(crew[0]!.defId)?.cost?.food;
    const camp = frame.buildings.find(d => d.tags.includes('drop_off') && d.dropOffResources?.includes('wood'));
    const house = frame.buildings.find(d => d.tags.includes('house'));
    const workshop = frame.buildings.find(d => d.tags.includes('military') && d.production?.trainableIds.length);
    if (frame.rules.microDepth && crew.length === 3 && recruit && frame.budget.funds.food >= 2 * recruit &&
        frame.budget.funds.wood < (camp?.cost?.wood ?? 0) + (house?.cost?.wood ?? 0) + (workshop?.cost?.wood ?? 0)) {
      let best: { worker: VisibleEntityView; source: Source; trip: number } | undefined;
      for (const source of patches) {
        if (source.type !== 'wood' || source.haul > 2000) continue;
        for (const worker of crew) {
          if (distance2(worker, source.node) > 2300 ** 2 || !safeGatherLeg(frame, worker, source.node)) continue;
          const trip = harvestTrip(frame, worker, source, 0);
          if (!best || trip < best.trip) best = { worker, source, trip };
        }
      }
      if (best && frame.budget.issue({ type: 'gather', playerId: frame.view.playerId,
          entityIds: [best.worker.id], resourceEntityId: best.source.node.id })) {
        this.assignments.remember(best.worker, best.source, frame.view.tick);
        remaining.delete(best.worker);
        patches.splice(patches.indexOf(best.source), 1);
      }
    }
    // A tree often has more free faces than a sheep. Splitting the founding
    // crew by the first food and timber bills keeps that geometry from sending
    // the entire village logging until its first basket comes home.
    let foodSeats = crew.length, woodSeats = crew.length;
    const splitCrew = frame.rules.microDepth > 0 && crew.length >= 4 && patches.some(s => s.type === 'food') &&
      patches.some(s => s.type === 'wood');
    if (splitCrew) {
      woodSeats = Math.max(1, lumberCrew(frame, crew.length));
      foodSeats = crew.length - woodSeats;
    }
    while (remaining.size) {
      let best: Source | undefined, group: VisibleEntityView[] = [], bestTravel = Infinity;
      for (const patch of patches) {
        const seats = patch.type === 'food' ? foodSeats : woodSeats;
        if (!seats) continue;
        const reachable = [...remaining].filter(w => safeGatherLeg(frame, w, patch.node))
          .sort((a, b) => distance2(a, patch.node) - distance2(b, patch.node) || a.id - b.id)
          .slice(0, Math.min(patch.capacity, seats));
        if (!reachable.length) continue;
        const travel = harvestTrip(frame, reachable[0]!, patch, 0);
        let preferred = travel < bestTravel;
        // Pick the logger with the shortest commute before the larger food group
        // takes that worker; the remaining foragers can share several nearby animals.
        if (best && patch.type !== best.type) preferred = patch.type === (splitCrew ? 'wood' : 'food');
        if (!splitCrew && reachable.length !== group.length) preferred = reachable.length > group.length;
        if (!best || preferred) {
          best = patch; group = reachable; bestTravel = travel;
        }
      }
      if (!best || !frame.budget.issue({ type: 'gather', playerId: frame.view.playerId,
        entityIds: group.map(w => w.id), resourceEntityId: best.node.id })) break;
      if (best.type === 'food') foodSeats -= group.length;
      else woodSeats -= group.length;
      patches.splice(patches.indexOf(best), 1);
      for (const worker of group) {
        this.assignments.remember(worker, best, frame.view.tick);
        remaining.delete(worker);
      }
    }
  }

  gather(frame: AIFrame, demand: ResourceBundle, takeover = false): void {
    this.militaryOrders.observe(frame);
    const sources = this.sources(frame);
    this.assignments.assign(frame, demand, sources, this.patches, this.openings, this.minimumFoodCrew, this.safety, takeover);
  }

  observeRecovery(frame: AIFrame): boolean { return this.recovery.observe(frame); }

  recover(frame: AIFrame): boolean {
    this.sources(frame);
    return this.recovery.recover(frame, worker => this.patches.near(worker, 20_000), (worker, source) =>
      this.assignments.remember(worker, source, frame.view.tick));
  }
}

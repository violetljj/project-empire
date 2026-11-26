import { AGE_ORDER, SIM_TPS, type EntityDef, type ResourceBundle, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';

const TYPES: readonly ResourceType[] = ['food', 'wood', 'gold', 'stone'];
const zero = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const finished = (e: VisibleEntityView): boolean => (e.constructionProgress ?? 1) >= 1;
const distance2 = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

interface Source {
  node: VisibleEntityView;
  type: ResourceType;
  capacity: number;
  drop: VisibleEntityView;
  haul2: number;
  farm: boolean;
}

interface Assignment {
  type: ResourceType;
  nodeId: number;
  since: number;
  checkpoint: Vec2i;
  checkedAt: number;
}

function walkDistance(dx: number, dy: number): number {
  return Math.max(dx, dy) + Math.trunc(Math.min(dx, dy) * 2 / 5);
}

/** Compare the approach and the first loaded trip, including the time spent filling the basket. */
function harvestTrip(frame: AIFrame, worker: VisibleEntityView, source: Source, load: number): number {
  const def = frame.defs.get(worker.defId)!;
  const node = source.node;
  const tags = frame.defs.get(node.defId)!.tags;
  const productivity = tags.includes('huntable') ? 125 : tags.includes('herdable') ? 105 :
    source.farm ? 90 : tags.includes('berries') ? 95 : 100;
  const gatherer = def.gatherer!;
  const workTicks = Math.ceil(gatherer.carryCapacity * 100_000 /
    ((gatherer.gatherPerTickMilli[source.type] ?? 20) * productivity));
  const drop = frame.defs.get(source.drop.defId)!.footprint;
  const approach = walkDistance(Math.abs(worker.x - node.x), Math.abs(worker.y - node.y));
  const haul = walkDistance(Math.max(0, Math.abs(node.x - source.drop.x) - (drop.tilesX ?? 1) * 500),
    Math.max(0, Math.abs(node.y - source.drop.y) - (drop.tilesY ?? 1) * 500));
  return workTicks * def.locomotion!.speedMilliPerTick + approach + haul + load * 1200;
}

/** Resource sources with at least one open working face and a friendly drop-off. */
function inspectSources(frame: AIFrame): Source[] {
  const { view, defs } = frame;
  const drops = frame.own.filter(e => finished(e) && defs.get(e.defId)?.dropOffResources?.length);
  const known = [...view.visibleResources, ...frame.own];
  const blocked = new Set<number>();
  for (const e of known) {
    const fp = defs.get(e.defId)?.footprint;
    if (!fp?.blocksMovement || fp.shape !== 'grid') continue;
    const w = fp.tilesX ?? 1, h = fp.tilesY ?? 1;
    const x = milliToTile(e.x - w * 500), y = milliToTile(e.y - h * 500);
    for (let j = 0; j < h; j++) {
      for (let i = 0; i < w; i++) blocked.add((y + j) * view.mapWidth + x + i);
    }
  }
  const enemyWeapons = view.visibleEnemies.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.combat && !def.gatherer;
  });
  const sources: Source[] = [];
  for (const node of known) {
    if (!finished(node) || (node.resourceRemaining ?? 0) <= 0) continue;
    const def = defs.get(node.defId), res = def?.resourceNode;
    if (!def || !res) continue;
    if (res.isFarm && node.ownerId !== view.playerId) continue;
    if (enemyWeapons.some(enemy => distance2(enemy, node) < 5500 ** 2)) continue;
    let capacity = res.isFarm ? 1 : res.maxGatherers;
    if (def.footprint.blocksMovement) {
      const x = milliToTile(node.x), y = milliToTile(node.y);
      const open = (tx: number, ty: number) =>
        tx >= 0 && ty >= 0 && tx < view.mapWidth && ty < view.mapHeight && !blocked.has(ty * view.mapWidth + tx);
      const faces = Number(open(x - 1, y)) + Number(open(x + 1, y)) +
        Number(open(x, y - 1)) + Number(open(x, y + 1));
      capacity = Math.min(capacity, faces);
    }
    if (capacity <= 0) continue;
    let drop: VisibleEntityView | undefined;
    let haul2 = Infinity;
    for (const e of drops) {
      if (!defs.get(e.defId)?.dropOffResources?.includes(res.resourceType)) continue;
      const d = distance2(e, node);
      // A distant herd can be visible long after the scout left. Ten food per trip
      // cannot sustain a cross-map commute. Plant local fields when local food runs out.
      if (res.resourceType === 'food' && d > 14_000 ** 2) continue;
      if (d < haul2 && frame.safeLeg(e, node)) { drop = e; haul2 = d; }
    }
    if (drop) sources.push({ node, type: res.resourceType, capacity, drop, haul2, farm: res.isFarm });
  }
  return sources.sort((a, b) => a.node.id - b.node.id);
}

/** Largest remainder allocation, with resource order as the deterministic tie break. */
function apportion(count: number, demand: ResourceBundle, sources: readonly Source[]): ResourceBundle {
  const capacity = zero();
  for (const entry of sources) capacity[entry.type] += entry.capacity;
  const wanted = zero();
  const weights = TYPES.map(r => capacity[r] > 0 ? demand[r] : 0);
  const total = weights.reduce((a, b) => a + b, 0);
  if (total === 0) return wanted;
  for (let n = 0; n < count; n++) {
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

export class EconomyManager {
  private readonly jobs = new Map<number, Assignment>();
  private readonly repairTargets = new Map<number, number>();
  private readonly blockedJobs = new Map<number, { nodeId: number; until: number }>();
  private cachedView?: AIFrame['view'];
  private cachedSources: Source[] = [];

  private remember(worker: VisibleEntityView, source: Source, tick: number): void {
    this.jobs.set(worker.id, { type: source.type, nodeId: source.node.id, since: tick,
      checkedAt: tick, checkpoint: { x: worker.x, y: worker.y } });
  }

  private sources(frame: AIFrame): Source[] {
    if (this.cachedView !== frame.view) {
      this.cachedView = frame.view;
      this.cachedSources = inspectSources(frame);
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
    const margin = Math.max(2, Math.min(producers + 1, 6));
    if (frame.view.populationCap + pendingCap - frame.view.population > margin) return;
    return frame.buildings.find(def => def.tags.includes('house') && def.populationProvided > 0);
  }

  expansion(frame: AIFrame): EntityDef | undefined {
    const { view, home, workers } = frame;
    if (!home || !workers.length || frame.rules.microDepth === 0 ||
        AGE_ORDER.indexOf(view.age) < AGE_ORDER.indexOf('castle')) return;
    const centers = frame.own.filter(e => frame.defs.get(e.defId)?.production?.canAdvanceAge);
    if (centers.length !== 1 || !finished(centers[0]!)) return;
    if (view.visibleEnemies.some(e => frame.enemyDefs.get(e.defId)?.combat && distance2(e, home) <= 10_000 ** 2)) return;
    const center = frame.buildings.find(d => d.production?.canAdvanceAge);
    const foodPerWorker = frame.defs.get(workers[0]!.defId)?.cost?.food ?? 0;
    if (center?.cost && frame.budget.canAfford(center.cost) && frame.budget.funds.food >= center.cost.food + 2 * foodPerWorker) return center;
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
    if (budget.funds.wood <= 0) return;
    for (const site of frame.own) {
      const def = frame.defs.get(site.defId);
      if (!finished(site) || site.hp * 10 >= site.maxHp * 7 || def?.kind !== 'building' ||
          !(def.production?.canAdvanceAge || def.tags.includes('castle') || def.tags.includes('tower'))) continue;
      if (def.cost && def.cost.stone > def.cost.wood && budget.funds.stone <= 0) continue;
      if (view.visibleEnemies.some(e => frame.enemyDefs.get(e.defId)?.combat && distance2(e, site) <= 6500 ** 2)) continue;
      const needed = 2 - (active.get(site.id) ?? 0);
      if (needed <= 0) continue;
      const builders = frame.workers.filter(w => budget.available(w.id) && distance2(w, site) <= 10_000 ** 2 &&
        (w.action === 'idle' || (w.action === 'gathering' && this.jobs.get(w.id)?.type === 'wood')) && frame.safeLeg(w, site))
        .sort((a, b) => distance2(a, site) - distance2(b, site) || a.id - b.id).slice(0, needed).map(w => w.id);
      if (builders.length && budget.issue({ type: 'repair', playerId: view.playerId, entityIds: builders, targetEntityId: site.id })) {
        for (const id of builders) this.repairTargets.set(id, site.id);
      }
    }
  }

  infrastructure(frame: AIFrame): { def: EntityDef; anchor?: VisibleEntityView } | undefined {
    if (!frame.home) return;
    const sources = this.sources(frame);
    const food = sources.filter(e => e.type === 'food' && e.haul2 <= 12_000 ** 2);
    const farms = frame.own.filter(e => frame.defs.get(e.defId)?.resourceNode?.isFarm);
    const wantedFarmers = Math.max(2, Math.ceil(frame.workers.length / 2));
    // Farms vanish from the view on depletion. Keep replacement capacity rising
    // as nearby berries, herdables and game run out, before the food queue stalls.
    const naturalFood = food.reduce((n, s) => n + (s.farm ? 0 : s.node.resourceRemaining ?? 0), 0);
    if (naturalFood < 35 * wantedFarmers && farms.length < wantedFarmers &&
        !farms.some(e => !finished(e))) {
      const farm = frame.buildings.find(d => d.resourceNode?.isFarm);
      if (farm?.cost && frame.budget.canAfford(farm.cost)) {
        const foodDrop = frame.own.find(e => finished(e) && frame.defs.get(e.defId)?.tags.includes('drop_off') &&
          frame.defs.get(e.defId)?.dropOffResources?.includes('food'));
        return { def: farm, anchor: foodDrop ?? frame.home };
      }
    }
    if (frame.workers.length < 4) return;
    const active = new Map<number, number>();
    for (const worker of frame.workers) {
      const job = this.jobs.get(worker.id);
      if (job && (worker.action === 'gathering' || worker.action === 'returning')) {
        active.set(job.nodeId, (active.get(job.nodeId) ?? 0) + 1);
      }
    }
    const camps = frame.buildings.filter(d => d.tags.includes('drop_off') && d.cost && frame.budget.canAfford(d.cost));
    let best: { def: EntityDef; anchor: VisibleEntityView } | undefined;
    let bestScore = 0;
    for (const source of sources) {
      const holders = active.get(source.node.id) ?? 0;
      if (!holders || source.farm || source.haul2 < frame.rules.campDistance ** 2) continue;
      if (frame.own.some(e => !finished(e) && frame.defs.get(e.defId)?.dropOffResources?.includes(source.type))) continue;
      const camp = camps.find(d => d.dropOffResources?.includes(source.type));
      if (!camp) continue;
      const reserves = sources.filter(other => other.type === source.type &&
        distance2(other.node, source.node) <= 5000 ** 2).reduce((n, s) => n + (s.node.resourceRemaining ?? 0), 0);
      if (reserves < 100) continue;
      const score = holders * source.haul2 * Math.min(1000, reserves);
      if (score > bestScore) { best = { def: camp, anchor: source.node }; bestScore = score; }
    }
    return best;
  }

  gather(frame: AIFrame, demand: ResourceBundle): void {
    const sources = this.sources(frame);
    const workers = frame.workers.filter(w => w.action !== 'building' && frame.budget.available(w.id));
    const live = new Set(frame.workers.map(w => w.id));
    for (const id of this.jobs.keys()) {
      if (!live.has(id)) { this.jobs.delete(id); this.blockedJobs.delete(id); }
    }
    const quotas = apportion(workers.length, demand, sources);
    const employed = zero();
    const occupied = new Map<number, number>();
    const byId = new Map(sources.map(source => [source.node.id, source]));
    for (const worker of frame.workers) {
      if (worker.action === 'building') this.jobs.delete(worker.id);
      const job = this.jobs.get(worker.id);
      if (!job || (worker.action !== 'gathering' && worker.action !== 'returning')) continue;
      if (frame.budget.available(worker.id)) employed[job.type]++;
      occupied.set(job.nodeId, (occupied.get(job.nodeId) ?? 0) + 1);
    }
    // Finishing a field starts its builder farming without an AI gather command.
    // Adopt visible cultivators before allocating vacant fields to idle workers.
    const farms = sources.filter(s => s.farm);
    for (const worker of frame.workers) {
      if (worker.action !== 'gathering' || this.jobs.has(worker.id)) continue;
      const field = farms.find(s => !occupied.has(s.node.id) && distance2(worker, s.node) <= 1100 ** 2);
      if (!field) continue;
      this.remember(worker, field, frame.view.tick);
      occupied.set(field.node.id, 1);
      if (frame.budget.available(worker.id)) employed[field.type]++;
    }
    // Idle/rallied new workers get the first actions. Do not intercept a deposit.
    const order = [...workers].sort((a, b) => Number(this.jobs.has(a.id)) - Number(this.jobs.has(b.id)) || a.id - b.id);
    for (const worker of order) {
      if (worker.action === 'returning') continue;
      const job = this.jobs.get(worker.id);
      const current = worker.action === 'gathering' ? job : undefined;
      const oldSource = current && byId.get(current.nodeId);
      let stalled = false;
      if (current && oldSource && frame.view.tick - current.checkedAt >= 320) {
        stalled = distance2(worker, current.checkpoint) < 450 ** 2 &&
          distance2(worker, oldSource.node) > 1500 ** 2;
        current.checkpoint = { x: worker.x, y: worker.y };
        current.checkedAt = frame.view.tick;
        if (stalled) this.blockedJobs.set(worker.id, { nodeId: current.nodeId, until: frame.view.tick + 1200 });
      }
      if (current && oldSource && !stalled && frame.safeLeg(worker, oldSource.node)) {
        const stock = frame.view.resources[current.type];
        const imbalance = stock >= 300 && TYPES.some(r => quotas[r] > employed[r] && frame.view.resources[r] * 3 < stock);
        if (employed[current.type] <= quotas[current.type] ||
            frame.view.tick - current.since < (imbalance ? 3 : 30) * SIM_TPS) continue;
      }
      let best: Source | undefined, bestNeed = -Infinity, bestTravel = Infinity;
      for (const source of sources) {
        const load = (occupied.get(source.node.id) ?? 0) - Number(current?.nodeId === source.node.id);
        if (load >= source.capacity) continue;
        const blocked = this.blockedJobs.get(worker.id);
        if (blocked?.nodeId === source.node.id && blocked.until > frame.view.tick) continue;
        const need = quotas[source.type] - employed[source.type] + Number(current?.type === source.type);
        if (need < bestNeed || need <= 0 || !frame.safeLeg(worker, source.node)) continue;
        const travel = frame.rules.microDepth >= 2 ? harvestTrip(frame, worker, source, load) :
          distance2(worker, source.node) + source.haul2 + 7_000_000 * load;
        if (need > bestNeed || travel < bestTravel) { best = source; bestNeed = need; bestTravel = travel; }
      }
      if (!best) {
        if (current && frame.home && (!oldSource || !frame.safeLeg(worker, oldSource.node)) &&
            frame.budget.issue({ type: 'move', playerId: frame.view.playerId,
              entityIds: [worker.id], target: { x: frame.home.x, y: frame.home.y } })) {
          this.jobs.delete(worker.id);
          employed[current.type]--;
        }
        continue;
      }
      if (current?.nodeId === best.node.id && !stalled) continue;
      if (!frame.budget.issue({
        type: 'gather', playerId: frame.view.playerId, entityIds: [worker.id], resourceEntityId: best.node.id,
      })) continue;
      if (current) {
        employed[current.type]--;
        occupied.set(current.nodeId, (occupied.get(current.nodeId) ?? 1) - 1);
      }
      employed[best.type]++;
      occupied.set(best.node.id, (occupied.get(best.node.id) ?? 0) + 1);
      this.remember(worker, best, frame.view.tick);
    }
  }
}

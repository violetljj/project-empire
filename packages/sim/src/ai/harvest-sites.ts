import type { EntityDef, ResourceType, Vec2i, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { harvestBenefits } from './economic-districts.js';
import type { HarvestRoutes } from './harvest-routes.js';
import { carcass, hasPredators, wildlifeLaneOpen } from './wildlife-ai.js';

export const safeGatherLeg = (frame: AIFrame, from: Vec2i, to: Vec2i): boolean =>
  frame.safeLeg(from, to) && wildlifeLaneOpen(frame, from, to);

export function canHarvestOnLand(def: EntityDef, node: VisibleEntityView, playerId: number): boolean {
  return (!def.tags.includes('fish') || def.tags.includes('shore_fish')) &&
    (def.wildlifeBehavior?.temperament !== 'retaliatory' || carcass(node)) &&
    (!def.resourceNode?.isFarm || node.ownerId === playerId);
}

const finished = (e: VisibleEntityView): boolean => (e.constructionProgress ?? 1) >= 1;
const distance2 = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

export interface Source {
  node: VisibleEntityView;
  type: ResourceType;
  depotId: number;
  capacity: number;
  haul2: number;
  haul: number;
  farm: boolean;
  yieldBonus: number;
  ratePct: number;
}

interface RaidSighting { x: number; y: number; reach: number; until: number }

/** When a raider disappears behind a wood line, allow the people under the TC
 * to keep working but give an exposed hunt or timber route time to clear. */
export class HarvestSafety {
  private readonly raiders = new Map<number, RaidSighting>();

  observe(frame: AIFrame): void {
    for (const [id, last] of this.raiders) if (last.until <= frame.view.tick) this.raiders.delete(id);
    for (const enemy of frame.view.visibleEnemies) {
      const def = frame.enemyDefs.get(enemy.defId), weapon = def?.combat?.weapons[0];
      if (!weapon || def?.kind !== 'unit' || def.gatherer) continue;
      this.raiders.set(enemy.id, { x: enemy.x, y: enemy.y,
        reach: weapon.maxRangeMilli + 1200, until: frame.view.tick + 140 });
    }
  }

  exposed(node: VisibleEntityView, depot: VisibleEntityView, guardRange: number): boolean {
    if (!this.raiders.size) return false;
    const dx = node.x - depot.x, dy = node.y - depot.y;
    const length2 = dx * dx + dy * dy;
    const covered = guardRange > 0 && length2 <= guardRange ** 2;
    for (const raider of this.raiders.values()) {
      const radius = covered ? Math.max(2350, raider.reach) : Math.max(5900, raider.reach + 2200);
      // Check both the job and the loaded trip. A raider behind the town on
      // another face does not close every route through the building's center.
      const t = covered ? 1000 : Math.max(350, Math.min(1000,
        Math.trunc(1000 * ((raider.x - depot.x) * dx + (raider.y - depot.y) * dy) / Math.max(1, length2))));
      const x = depot.x + Math.trunc(t * dx / 1000), y = depot.y + Math.trunc(t * dy / 1000);
      if ((x - raider.x) ** 2 + (y - raider.y) ** 2 < radius ** 2) return true;
    }
    return false;
  }
}

function walkDistance(dx: number, dy: number): number {
  return Math.max(dx, dy) + Math.trunc(Math.min(dx, dy) * 2 / 5);
}

/** PlayerView omits order targets and carried loads. Physical work faces let
 * a controller taking over mid-game recover an existing job without issuing it again. */
export function atWorkFace(frame: AIFrame, worker: VisibleEntityView, source: Source): boolean {
  const footprint = frame.defs.get(source.node.defId)!.footprint;
  const radius = frame.defs.get(worker.defId)!.footprint.radiusMilli ?? 300;
  if (source.farm) return distance2(worker, source.node) <= 1100 ** 2;
  if (footprint.shape === 'circle') {
    return distance2(worker, source.node) <= ((footprint.radiusMilli ?? 300) + radius + 240) ** 2;
  }
  const dx = Math.max(0, Math.abs(worker.x - source.node.x) - (footprint.tilesX ?? 1) * 500);
  const dy = Math.max(0, Math.abs(worker.y - source.node.y) - (footprint.tilesY ?? 1) * 500);
  return dx * dx + dy * dy <= (radius + 380) ** 2;
}

/** Compare the approach and the first loaded trip, including the time spent filling the basket. */
export function harvestTrip(frame: AIFrame, worker: VisibleEntityView, source: Source, load: number, trips = 1): number {
  const def = frame.defs.get(worker.defId)!;
  const node = source.node;
  const patch = frame.defs.get(node.defId)!;
  const tags = patch.tags;
  const productivity = tags.includes('huntable') ? 125 : tags.includes('herdable') ? 105 :
    source.farm ? 90 : tags.includes('berries') ? 95 : 100;
  const gatherer = def.gatherer!;
  const workTicks = Math.ceil(gatherer.carryCapacity * 1_000_000_000 /
    ((gatherer.gatherPerTickMilli[source.type] ?? 20) * productivity * (100 + source.yieldBonus) *
    source.ratePct));
  const approach = walkDistance(Math.abs(worker.x - node.x), Math.abs(worker.y - node.y));
  // The approach is paid once, but the loader repeats both legs of the haul.
  return approach + trips * (workTicks * def.locomotion!.speedMilliPerTick + 2 * source.haul + load * 1900);
}

/** Resource sources with at least one open working face and a friendly drop-off. */
export function inspectSources(frame: AIFrame, safety: HarvestSafety, routes: HarvestRoutes): Source[] {
  const { view, defs } = frame;
  const drops: Record<ResourceType, { point: VisibleEntityView; def: EntityDef; guardRange: number }[]> =
    { wood: [], food: [], stone: [], gold: [] };
  const resources = view.visibleResources;
  routes.begin(view.mapWidth, view.mapHeight);
  routes.observeResources(resources, defs);
  for (const point of frame.own) {
    const def = defs.get(point.defId);
    const fp = def?.footprint;
    if (fp?.blocksMovement && fp.shape === 'grid') routes.block(point, fp);
    if (!finished(point) || !def?.dropOffResources?.length) continue;
    const drop = { point, def, guardRange: def.combat?.weapons[0]?.maxRangeMilli ?? 0 };
    for (const type of def.dropOffResources) drops[type].push(drop);
  }
  routes.finish();
  const sources: Source[] = [], distantOwnWood: VisibleEntityView[] = [];
  const predators = hasPredators(frame);
  const largeForest = frame.rules.microDepth > 0 && resources.length > 256;
  if (largeForest) {
    for (const drop of drops.wood) routes.markWorkArea(drop.point, 16);
    for (const worker of frame.workers) routes.markWorkArea(worker, 8);
  }
  const bonus = harvestBenefits(frame);
  const basket = frame.workers[0] && defs.get(frame.workers[0].defId)?.gatherer?.carryCapacity;
  let localWoodSeats = 0;
  function inspect(node: VisibleEntityView, deferOwnWood = false): void {
    if ((node.resourceRemaining ?? 0) <= 0 || !finished(node)) return;
    const def = defs.get(node.defId), res = def?.resourceNode;
    if (!def || !res || !drops[res.resourceType].length) return;
    const fp = def.footprint;
    const woodPath = res.resourceType === 'wood' && fp.blocksMovement && fp.shape === 'grid';
    if (deferOwnWood && woodPath && !routes.inWorkArea(node)) {
      distantOwnWood.push(node);
      return;
    }
    if (!canHarvestOnLand(def, node, view.playerId)) return;
    // Let the shepherd finish the return trip before sending villagers into the field.
    if (frame.rules.microDepth && node.ownerId === view.playerId && def.tags.includes('herdable') &&
        (node.action === 'moving' || (node.resourceRemaining === res.initialAmount &&
        frame.home && distance2(node, frame.home) > 4500 ** 2))) return;
    let capacity = res.isFarm ? 1 : res.maxGatherers;
    if (frame.rules.microDepth && fp.shape === 'circle') {
      // Small animals have a short interaction radius. A shoulder-to-shoulder ring
      // around a single carcass can physically exclude the next assigned worker.
      capacity = Math.min(capacity, 2);
    }
    if (fp.blocksMovement) {
      capacity = Math.min(capacity, routes.openFaces(node));
    }
    if (capacity <= 0) return;
    const ratePct = def.gatherRateMultiplierPct ?? 100;
    let drop: (typeof drops.wood)[number] | undefined;
    let haul2 = Infinity;
    for (const candidate of drops[res.resourceType]) {
      const d = distance2(candidate.point, node);
      // A long food commute cannot sustain a ten-food load. Keep farming local.
      if (d >= haul2 || (res.resourceType === 'food' && d > 14_000 ** 2)) continue;
      if (ratePct > 100 && d > 16_000 ** 2 && !frame.army.some(u => distance2(u, node) <= 7000 ** 2)) continue;
      if (!frame.safeLeg(candidate.point, node) || (predators && !wildlifeLaneOpen(frame, candidate.point, node)) ||
          safety.exposed(node, candidate.point, candidate.guardRange)) continue;
      drop = candidate;
      haul2 = d;
    }
    if (!drop) return;
    const depot = drop.def.footprint;
    const halfX = fp.radiusMilli ?? (fp.tilesX ?? 1) * 500;
    const halfY = fp.radiusMilli ?? (fp.tilesY ?? 1) * 500;
    // Both jobs can reach into the lane between their faces. When the deposit
    // and depot share a docking lane the worker can unload without walking.
    const dx = Math.max(0, Math.abs(node.x - drop.point.x) - (depot.tilesX ?? 1) * 500 - halfX);
    const dy = Math.max(0, Math.abs(node.y - drop.point.y) - (depot.tilesY ?? 1) * 500 - halfY);
    let haul = Math.max(0, walkDistance(dx, dy) - 1000);
    if (frame.rules.microDepth && woodPath) {
      haul = Math.max(haul, routes.distance(drop.point, drop.def, node, def));
      if (!Number.isFinite(haul)) return;
    }
    sources.push({ node, type: res.resourceType, depotId: drop.point.id, capacity, haul2, haul, farm: res.isFarm,
      ratePct, yieldBonus: bonus(node, def) });
    // Count only work faces that can keep a cutter busy for several trips.
    if (res.resourceType === 'wood' && haul <= 16_000) {
      localWoodSeats += Math.min(capacity, Math.floor(node.resourceRemaining! / (4 * (basket ?? 10))));
    }
  }
  if (largeForest) routes.visitResources(resources, inspect, false);
  else for (const node of resources) inspect(node);
  for (const node of frame.own) inspect(node, largeForest);
  // With too little safely reachable wood in town, search every remembered tree.
  // This preserves the last remote island grove or an opening beyond a dense forest wall.
  if (largeForest && localWoodSeats < Math.max(12, frame.workers.length)) {
    routes.visitResources(resources, inspect, true);
    for (const node of distantOwnWood) inspect(node);
  }
  return sources.sort((a, b) => a.node.id - b.node.id);
}

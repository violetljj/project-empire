import type { EntityDef, ResourceType, Vec2i, VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { harvestBenefits } from './economic-districts.js';
import type { HarvestRoutes } from './harvest-routes.js';
import { carcass, wildlifeLaneOpen } from './wildlife-ai.js';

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
  const sources: Source[] = [];
  routes.observe(view.mapWidth, view.mapHeight, blocked);
  const bonus = harvestBenefits(frame);
  for (const node of known) {
    if (!finished(node) || (node.resourceRemaining ?? 0) <= 0) continue;
    const def = defs.get(node.defId), res = def?.resourceNode;
    if (!def || !res) continue;
    if (!canHarvestOnLand(def, node, view.playerId)) continue;
    // Let the shepherd finish the return trip before sending villagers into the field.
    if (frame.rules.microDepth && node.ownerId === view.playerId && def.tags.includes('herdable') &&
        (node.action === 'moving' || (node.resourceRemaining === res.initialAmount &&
        frame.home && distance2(node, frame.home) > 4500 ** 2))) continue;
    let capacity = res.isFarm ? 1 : res.maxGatherers;
    if (frame.rules.microDepth && def.footprint.shape === 'circle') {
      // Small animals have a short interaction radius. A shoulder-to-shoulder ring
      // around a single carcass can physically exclude the next assigned worker.
      capacity = Math.min(capacity, 2);
    }
    if (def.footprint.blocksMovement) {
      const x = milliToTile(node.x), y = milliToTile(node.y);
      const open = (tx: number, ty: number) =>
        tx >= 0 && ty >= 0 && tx < view.mapWidth && ty < view.mapHeight && !blocked.has(ty * view.mapWidth + tx);
      const faces = Number(open(x - 1, y)) + Number(open(x + 1, y)) +
        Number(open(x, y - 1)) + Number(open(x, y + 1));
      capacity = Math.min(capacity, faces);
    }
    if (capacity <= 0) continue;
    const ratePct = def.gatherRateMultiplierPct ?? 100;
    let drop: VisibleEntityView | undefined;
    let haul2 = Infinity;
    for (const e of drops) {
      if (!defs.get(e.defId)?.dropOffResources?.includes(res.resourceType)) continue;
      const d = distance2(e, node);
      // A distant herd can be visible long after the scout left. Ten food per trip
      // cannot sustain a cross-map commute. Plant local fields when local food runs out.
      if (res.resourceType === 'food' && d > 14_000 ** 2) continue;
      if (d >= haul2 || !safeGatherLeg(frame, e, node)) continue;
      // A lone miner far beyond the last depot cannot react to a newly spotted raid.
      if (ratePct > 100 && d > 16_000 ** 2 && !frame.army.some(u => distance2(u, node) <= 7000 ** 2)) continue;
      if (!safety.exposed(node, e, defs.get(e.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0)) { drop = e; haul2 = d; }
    }
    if (!drop) continue;
    const depot = defs.get(drop.defId)!.footprint;
    const halfX = def.footprint.radiusMilli ?? (def.footprint.tilesX ?? 1) * 500;
    const halfY = def.footprint.radiusMilli ?? (def.footprint.tilesY ?? 1) * 500;
    // Both jobs can reach into the lane between their faces. When the deposit
    // and depot share a docking lane the worker can unload without walking.
    const dx = Math.max(0, Math.abs(node.x - drop.x) - (depot.tilesX ?? 1) * 500 - halfX);
    const dy = Math.max(0, Math.abs(node.y - drop.y) - (depot.tilesY ?? 1) * 500 - halfY);
    let haul = Math.max(0, walkDistance(dx, dy) - 1000);
    if (frame.rules.microDepth && res.resourceType === 'wood' && def.footprint.blocksMovement &&
        def.footprint.shape === 'grid') {
      haul = Math.max(haul, routes.distance(drop, defs.get(drop.defId)!, node, def));
      if (!Number.isFinite(haul)) continue;
    }
    sources.push({ node, type: res.resourceType, depotId: drop.id, capacity, haul2, haul, farm: res.isFarm,
      ratePct, yieldBonus: bonus(node, def) });
  }
  return sources.sort((a, b) => a.node.id - b.node.id);
}

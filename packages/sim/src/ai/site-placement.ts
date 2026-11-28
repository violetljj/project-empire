import { MILLI_TILE, PassabilityDomain, type EntityDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { SpatialBuckets, spatialFor } from './ai-spatial.js';
import type { AIFrame } from './ai-context.js';

const sq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
type Unit = VisibleEntityView;

export function shoreRule(def: EntityDef): boolean {
  return def.footprint.placementRule === 'coastal' || def.footprint.placementRule === 'shore_land';
}

/** PlayerView exposes no terrain grid. Bracket the coast between an observed
 * water user and dry-ground evidence. A confirmed port is a much better landmark.
 * Alternate across and along the transect after rejected orders. */
export function shoreline(frame: AIFrame, def: EntityDef, anchor: Unit | undefined, probe: number) {
  const { home, view, defs } = frame;
  if (!home) return;
  const observed = [...frame.own, ...view.visibleResources, ...view.visibleEnemies, ...(view.visibleObjectives ?? [])];
  const wet = (e: Unit) => {
    const d = defs.get(e.defId);
    return d?.tags.includes('fish') || d?.tags.includes('ship');
  };
  const port = (e: Unit) => defs.get(e.defId)?.footprint.placementRule === 'coastal';
  const nearest = (from: Vec2i, entities: Unit[]) => entities.sort((a, b) => sq(from, a) - sq(from, b) || a.id - b.id)[0];
  const water = anchor && wet(anchor) ? anchor : nearest(anchor ?? home, observed.filter(wet));
  const harbor = anchor && port(anchor) ? anchor : nearest(water ?? home, frame.own.filter(e =>
    port(e) && (!water || sq(e, water) <= 10_000 ** 2)));
  const landmark = harbor ?? water;
  if (!landmark) {
    const coast = frame.scoutedShore;
    if (coast && def.footprint.placementRule === 'coastal') return { aim: coast, origin: coast };
    return;
  }
  const land = nearest(landmark, observed.filter(e => {
    const d = defs.get(e.defId);
    if (!d || wet(e) || shoreRule(d)) return false;
    if (e.ownerId === view.playerId) return d.kind === 'building' || !!d.gatherer;
    return !!d.resourceNode && d.resourceNode.resourceType !== 'food' &&
      spatialFor(frame).any('workers', e, 6000, () => true);
  })) ?? home;
  const dx = (harbor && water ? water.x - harbor.x : landmark.x - land.x);
  const dy = (harbor && water ? water.y - harbor.y : landmark.y - land.y);
  const span = Math.max(MILLI_TILE, Math.abs(dx), Math.abs(dy));
  const nx = Math.trunc(MILLI_TILE * dx / span), ny = Math.trunc(MILLI_TILE * dy / span);
  const coastal = def.footprint.placementRule === 'coastal';
  const school = water && defs.get(water.defId);
  if (coastal && !harbor && school?.tags.includes('fish') &&
      !(school.footprint.passabilityMask & PassabilityDomain.WATER) && probe < 2) {
    // A shallow school marks the bank itself. Try beside it in both directions
    // before probing across the shore; its occupied tile cannot host the dock.
    const flank = (probe ? -1 : 1) * Math.ceil(Math.max(def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1) / 2);
    return { origin: landmark, aim: { x: landmark.x + nx - ny * flank, y: landmark.y + ny + nx * flank } };
  }
  if (harbor && !coastal) {
    // A fort directly behind the port is screened from the water by the dock's
    // footprint and access lane. Test its two flanks first, keeping the center
    // close to the observed waterline rather than repeatedly probing inland.
    const fp = defs.get(harbor.defId)!.footprint;
    const flank = Math.ceil((Math.max(fp.tilesX ?? 1, fp.tilesY ?? 1) +
      Math.max(def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1)) / 2) + 1;
    const depth = [1, 2, 0, 3, 4][Math.floor(probe / 2) % 5]!;
    const offset = (probe % 2 ? -1 : 1) * (flank + 2 * (Math.floor(probe / 10) % 3));
    const aim = { x: harbor.x - nx * depth - ny * offset, y: harbor.y - ny * depth + nx * offset };
    return { aim, origin: harbor };
  }
  // Probe both sides of the first estimate. Each group covers the same depths
  // on another stretch of coast, including obstructed or steep headlands.
  const across = [0, 1, -1, 3, -3, 5, -5];
  const along = [0, 3, -3, 6, -6];
  const depth = across[probe % across.length]! + (coastal ? 0 : -2);
  const offset = along[Math.floor(probe / across.length) % along.length]!;
  const origin = harbor ?? { x: Math.trunc((land.x + landmark.x) / 2), y: Math.trunc((land.y + landmark.y) / 2) };
  const aim = { x: origin.x + nx * depth - ny * offset, y: origin.y + ny * depth + nx * offset };
  return { aim, origin };
}

/** A packed TC ring can hide a perfectly serviceable building site at the far
 * end of a visible work district. Bound the search by distinct nearby work areas. */
export function openDistricts(frame: AIFrame, foci: Vec2i[]): void {
  if (!frame.home) return;
  for (const worker of frame.workers) {
    if (foci.length >= 6) break;
    if (sq(worker, frame.home) <= 24_000 ** 2 && foci.every(p => sq(worker, p) >= 8000 ** 2)) foci.push(worker);
  }
}

/** A second town can cover a working resource district without moving the whole economy.
 * Prefer several exposed workers to a solitary worker crossing the map. */
export function expansionDistrict(frame: AIFrame): Unit | undefined {
  if (!frame.home || frame.rules.microDepth < 2) return;
  const centers = frame.own.filter(e => frame.defs.get(e.defId)?.production?.canAdvanceAge);
  const working = frame.workers.filter(w => w.action === 'gathering' || w.action === 'returning');
  const districts = new SpatialBuckets(working);
  let best: Unit | undefined, bestScore = 0;
  for (const worker of working) {
    const nearest = centers.reduce((d, tc) => Math.min(d, sq(tc, worker)), Infinity);
    if (nearest < 6500 ** 2 || nearest > 20_000 ** 2 || !frame.safeLeg(frame.home, worker)) continue;
    const crew = districts.near(worker, 4500).length;
    if (crew < 2) continue;
    const score = 2 * Math.min(8, crew) + Math.min(8, Math.floor(nearest / 16_000_000));
    if (score > bestScore || (score === bestScore && best && worker.id < best.id)) {
      best = worker;
      bestScore = score;
    }
  }
  return best;
}

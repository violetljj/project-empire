import { MILLI_TILE, SIM_TPS, type EntityDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { domesticMarketSite, DOMESTIC_MARKET_SPACING } from './civ-districts.js';
import { districtPlacement } from './economic-districts.js';
import { clearRoad } from './trade-governance.js';
import { civicSiting } from './urban-planning.js';
import { expansionDistrict, openDistricts, shoreRule, shoreline } from './site-placement.js';
import { SiteMap, observeSites, markNewFoundations, MARKET_CORNER_UNCERTAINTY } from './site-map.js';
import { spatialFor, SpatialBuckets } from './ai-spatial.js';

function distance2(a: Vec2i, b: Vec2i): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

function approachSide(worker: Vec2i, center: Vec2i): number {
  const dx = worker.x - center.x, dy = worker.y - center.y;
  return Math.abs(dx) > Math.abs(dy) ? dx < 0 ? 1 : 2 : dy < 0 ? 4 : 8;
}

function lotKey(x: number, y: number, width: number, height: number): number {
  return (((width * 257 + height) * 257 + y) * 257 + x);
}

export class BasePlanner {
  // The view has no terrain or rejection events. Rotate away from a rejected footprint.
  private readonly attempted = new Map<number, number>();
  private readonly submitted = new Map<string, { center: Vec2i; tick: number; delay: number; probe: number }>();
  private proposedLandmark?: { commands: AIFrame['budget']['commands']; tile: Vec2i; key: number; tick: number };
  private readonly siteProgress = new Map<number, { progress: number; since: number; lastHelper?: number }>();
  private readonly reinforced = new Map<number, number>();
  private cachedMap?: { frame: AIFrame; commands: number; freshSight: boolean; sites: SiteMap };

  /** Resume abandoned or stalled foundations (e.g. builder killed, evacuated, or wedged). */
  resume(frame: AIFrame): void {
    const { view, budget } = frame;
    const activeSites = new Set<number>();
    const unsafe = (site: VisibleEntityView) => spatialFor(frame).any('enemies', site, 4500, enemy =>
      !!frame.enemyDefs.get(enemy.defId)?.combat && distance2(enemy, site) < 4500 ** 2);
    for (const site of frame.own) {
      const progress = site.constructionProgress ?? 1;
      if (progress >= 1 || frame.defs.get(site.defId)?.kind !== 'building') continue;
      activeSites.add(site.id);
      const def = frame.defs.get(site.defId)!;
      const landmark = def.tags.includes('age_landmark');
      const width = def.footprint.tilesX ?? 1, height = def.footprint.tilesY ?? 1;
      const x = milliToTile(site.x - width * 500), y = milliToTile(site.y - height * 500);
      const canApproach = (w: VisibleEntityView) => frame.safeLeg(w, site) &&
        this.siteMap(frame, false).clearWorkApproach(w, x, y, width, height);
      if (landmark && view.tick >= (this.reinforced.get(site.id) ?? 0) &&
          !unsafe(site)) {
        const working = spatialFor(frame).near('workers', site, 4000).filter(w => w.action === 'building').length;
        const needed = Math.min(6, Math.floor(frame.workers.length / 3)) - working;
        if (needed > 0) {
          const helpers = this.availableBuilders(frame).filter(w => distance2(w, site) <= 8500 ** 2 &&
            canApproach(w)).sort((a, b) => distance2(a, site) - distance2(b, site) || a.id - b.id)
            .slice(0, Math.min(3, needed));
          if (helpers.length && budget.issue({ type: 'gather', playerId: view.playerId,
            entityIds: helpers.map(w => w.id), resourceEntityId: site.id })) {
            this.reinforced.set(site.id, view.tick + 120);
          }
        }
      }
      const prev = this.siteProgress.get(site.id);
      if (!prev || progress > prev.progress) {
        this.siteProgress.set(site.id, { progress, since: view.tick });
        continue;
      }
      if (view.tick - prev.since < 160 || unsafe(site)) continue;
      const candidates = this.availableBuilders(frame).filter(w => !landmark || frame.safeLeg(w, site))
        .sort((a, b) => distance2(a, site) - distance2(b, site) || a.id - b.id);
      // A paid site still needs a crew when every straight approach is blocked.
      // Let the movement system route around the obstacle and rotate the next
      // relief order if this worker made no progress for a full stall interval.
      const direct = landmark ? candidates.filter(canApproach) : [];
      const pool = direct.length ? direct : candidates;
      const previous = landmark ? pool.findIndex(w => w.id === prev.lastHelper) : -1;
      const worker = pool[previous + 1] ?? pool[0];
      if (!worker) continue;
      if (budget.issue({ type: 'gather', playerId: view.playerId, entityIds: [worker.id], resourceEntityId: site.id })) {
        prev.since = view.tick;
        prev.lastHelper = worker.id;
      }
    }
    for (const id of this.siteProgress.keys()) {
      if (!activeSites.has(id)) { this.siteProgress.delete(id); this.reinforced.delete(id); }
    }
  }

  build(frame: AIFrame, def: EntityDef, anchor?: VisibleEntityView, innerCity = false,
    fieldBuilders?: VisibleEntityView[]): boolean {
    if (!frame.budget.canIssueOrder() || def.tags.includes('age_landmark') || !def.cost || !frame.buildings.some(allowed => allowed.id === def.id) ||
        !frame.budget.canAfford(def.cost)) return false;
    let previous = this.submitted.get(def.id);
    if (previous) {
      const center = previous.center;
      // The present view omits slopes and rejection events. A newly visible own foundation
      // confirms the order. If no foundation appeared, try alternate footprints less often.
      if (frame.view.tick - previous.tick > 1200 ||
          frame.own.some(e => e.defId === def.id && e.x === center.x && e.y === center.y)) {
        this.submitted.delete(def.id);
        previous = undefined;
      } else if (frame.view.tick - previous.tick < previous.delay) return false;
    }
    const builders = fieldBuilders?.filter(e => frame.budget.available(e.id)) ?? this.availableBuilders(frame);
    const probe = previous?.probe ?? 0;
    const groupWork = !fieldBuilders && frame.rules.microDepth >= 2 &&
      (!!def.production || innerCity || !!def.dropOffResources?.length);
    const site = this.selectSite(frame, def, builders, anchor, fieldBuilders ? 'field' : innerCity ? 'civic' : 'ordinary', 8000, probe, groupWork);
    if (!site) return false;
    const center = { x: site.x * MILLI_TILE + (def.footprint.tilesX ?? 2) * 500,
      y: site.y * MILLI_TILE + (def.footprint.tilesY ?? 2) * 500 };
    const helpers = site.crew?.filter(w => w.id !== site.worker.id && distance2(w, center) <= 11_000 ** 2)
      .sort((a, b) => distance2(a, center) - distance2(b, center) || a.id - b.id) ?? [];
    // A funded production line starts paying back when its first queue opens. Size
    // the crew to the actual work bill while leaving workers on the resource lines.
    const rich = groupWork && frame.budget.funds.food >= 2 * (def.cost.food + 200) &&
      frame.budget.funds.wood >= 2 * def.cost.wood;
    const crewCap = Math.min(rich ? 8 : 5, Math.max(2, Math.floor(builders.length / (rich ? 2 : 3))));
    const worker = frame.defs.get(site.worker.defId);
    const cycle = Math.max(8 * SIM_TPS, worker?.trainTicks ?? 20 * SIM_TPS);
    const targetTicks = rich ? Math.ceil(cycle / 2) : cycle;
    const crew = [site.worker];
    let power = worker?.gatherer?.buildPowerPerTick ?? 0;
    for (const helper of helpers) {
      if (crew.length >= crewCap || (groupWork && power * targetTicks >= def.buildTicks)) break;
      crew.push(helper);
      power += frame.defs.get(helper.defId)?.gatherer?.buildPowerPerTick ?? 0;
    }
    const accepted = frame.budget.issue({
      type: 'build', playerId: frame.view.playerId, builderIds: crew.map(w => w.id),
      buildingDefId: def.id, tileX: site.x, tileY: site.y,
    }, def.cost);
    if (accepted) {
      this.attempted.set(site.key, frame.view.tick + 1200);
      this.submitted.set(def.id, {
        center, tick: frame.view.tick, probe: probe + 1,
        delay: previous ? Math.min(shoreRule(def) ? 80 : 600, 2 * previous.delay) : frame.rules.cadence,
      });
    }
    return accepted;
  }

  /** Small field traps have a prescribed approach to cover. Validate the same
   * observed footprint and work lanes used for ordinary construction. */
  buildTrap(frame: AIFrame, def: EntityDef, points: readonly Vec2i[]): boolean {
    if (!frame.budget.canIssueOrder() || !def.cost || !frame.budget.canAfford(def.cost)) return false;
    const workers = this.availableBuilders(frame);
    if (!workers.length) return false;
    const { view, budget } = frame;
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    for (const point of points) {
      const x = milliToTile(point.x - (w - 1) * 500), y = milliToTile(point.y - (h - 1) * 500);
      if (x < 0 || y < 0 || x + w > view.mapWidth || y + h > view.mapHeight) continue;
      const key = lotKey(x, y, w, h);
      if ((this.attempted.get(key) ?? 0) > view.tick) continue;
      const center = { x: x * MILLI_TILE + w * 500, y: y * MILLI_TILE + h * 500 };
      let builder: VisibleEntityView | undefined, best = 8000 ** 2;
      for (const worker of workers) {
        if (worker.hp * 2 < worker.maxHp) continue;
        const distance = distance2(center, worker);
        if (distance >= best || !frame.safeLeg(worker, center)) continue;
        builder = worker;
        best = distance;
      }
      if (builder && this.siteMap(frame, false).footprintPenalty(x, y, w, h, false, false, false) === 0 &&
          budget.issue({ type: 'build', playerId: view.playerId, builderIds: [builder.id],
        buildingDefId: def.id, tileX: x, tileY: y }, def.cost)) {
        this.attempted.set(key, view.tick + 1200);
        return true;
      }
    }
    return false;
  }

  /** The next age unlocks this structure. The host accepts it only as part of advance_age. */
  placeLandmark(frame: AIFrame, def: EntityDef): { landmarkTile: Vec2i; builderIds: number[] } | undefined {
    if (!frame.budget.canIssueOrder() || def.kind !== 'building' || frame.disabled.has(def.id)) return;
    const previous = this.proposedLandmark;
    if (previous) {
      // Only rotate past a real attempt. A budget exhausted by defense may have discarded
      // our proposal, in which case its footprint is still the best choice next decision.
      if (previous.commands.some(c => c.type === 'advance_age' &&
          c.landmarkTile?.x === previous.tile.x && c.landmarkTile.y === previous.tile.y)) {
        this.attempted.set(previous.key, previous.tick + 1200);
      }
      this.proposedLandmark = undefined;
    }
    const workers = this.availableBuilders(frame).filter(w => frame.defs.get(w.defId)?.tags.includes('villager'));
    const healthy = workers.filter(w => w.hp * 2 >= w.maxHp);
    const crew = healthy.length >= 2 ? healthy : workers;
    if (crew.length < 2) return;
    // In a mature town the inner ring may already be paved over. Try the
    // visible, screened town edge before tying up the TC for an entire age.
    const site = this.selectSite(frame, def, crew, undefined, 'landmark') ??
      (frame.view.age !== 'dark' ? this.selectSite(frame, def, crew, undefined, 'landmark', 11_000) : undefined);
    if (!site?.crew) return;
    const landmarkTile = { x: site.x, y: site.y };
    const center = { x: site.x * MILLI_TILE + (def.footprint.tilesX ?? 1) * 500,
      y: site.y * MILLI_TILE + (def.footprint.tilesY ?? 1) * 500 };
    const helpers = site.crew.filter(w => w.id !== site.worker.id)
      .sort((a, b) => distance2(a, center) - distance2(b, center) || a.id - b.id);
    const wanted = Math.min(4, Math.max(2, Math.floor(frame.workers.length / 3)));
    this.proposedLandmark = { commands: frame.budget.commands, tile: landmarkTile, key: site.key, tick: frame.view.tick };
    return { landmarkTile, builderIds: [site.worker.id, ...helpers.slice(0, wanted - 1).map(w => w.id)] };
  }

  private availableBuilders(frame: AIFrame): VisibleEntityView[] {
    return frame.workers.filter(w => w.action !== 'building' && w.action !== 'returning' && frame.budget.available(w.id));
  }

  private siteMap(frame: AIFrame, freshSight: boolean): SiteMap {
    let cache = this.cachedMap;
    if (cache?.frame !== frame || cache.freshSight !== freshSight) {
      const { mapWidth, mapHeight } = frame.view;
      const sites = cache?.sites.width === mapWidth && cache.sites.height === mapHeight
        ? cache.sites : new SiteMap(mapWidth, mapHeight);
      observeSites(sites, frame, freshSight);
      this.cachedMap = cache = { frame, commands: 0, freshSight, sites };
    }
    markNewFoundations(cache.sites, frame, cache.commands);
    cache.commands = frame.budget.commands.length;
    return cache.sites;
  }

  private selectSite(frame: AIFrame, def: EntityDef, workers: VisibleEntityView[], anchor: VisibleEntityView | undefined,
    purpose: 'ordinary' | 'civic' | 'landmark' | 'field', landmarkRadius = 8000, probe = 0, groupWork = false) {
    const { home, view } = frame;
    if (!home || !workers.length) return;
    const w = def.footprint.tilesX ?? 2, h = def.footprint.tilesY ?? 2;
    const large = Math.max(w, h) >= 5;
    const freshSight = (large || shoreRule(def)) && (view.tick === 0 || view.tick % 2 === 1);
    const sites = this.siteMap(frame, freshSight);
    const defense = def.tags.includes('defense');
    const farm = !!def.resourceNode?.isFarm;
    const shore = shoreRule(def) ? shoreline(frame, def, anchor, probe) : undefined;
    if (shoreRule(def) && !shore) return;
    const foodDrops = farm ? frame.own.filter(e => (e.constructionProgress ?? 1) >= 1 &&
      frame.defs.get(e.defId)?.dropOffResources?.includes('food')) : [];
    const district = districtPlacement(frame, def);
    const city = civicSiting(frame, def);
    const landmark = purpose === 'landmark';
    const field = purpose === 'field' && anchor;
    const expansion = def.production?.canAdvanceAge ? expansionDistrict(frame) : undefined;
    const market = domesticMarketSite(frame, def);
    const foci: Vec2i[] = shore ? [shore.aim] : field ? [field] :
      market ? [market.target, home] : foodDrops.length ? [...foodDrops] : expansion ? [expansion, home] : [anchor && !defense ? anchor : home];
    for (const point of landmark || field || shore ? [] : [...district.anchors, ...(city?.centers ?? [])]) {
      if (foci.every(other => distance2(point, other) >= 6500 ** 2)) foci.push(point);
    }
    if ((large || market) && !field && !landmark && !shore) openDistricts(frame, foci);
    const producer = !!def.production?.trainableIds.length;
    const accepts = def.dropOffResources;
    const logging = anchor && accepts?.includes('wood') && def.tags.includes('drop_off') &&
      frame.defs.get(anchor.defId)?.resourceNode?.resourceType === 'wood';
    const cutters = logging ? frame.workers.filter(worker => frame.harvestJob?.(worker.id) === 'wood' &&
      distance2(worker, anchor) <= 8000 ** 2) : [];
    const ring = field ? 3 : def.production?.canAdvanceAge ? 9 : anchor && !defense ? 3 : defense || producer ? 7 : 5;
    const anchorAura = anchor && frame.profile && frame.defs.get(anchor.defId)?.buildingAura;
    const cluster = anchorAura && ((farm && anchorAura.farmGoldPerDeposit) || anchorAura.goldPerNearbyDistinctBuilding);
    const threats = view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat);
    // Preserve the founding timber line when another worker can staff the site.
    // An assigned cutter may still be walking to the first tree.
    const foundingCutters = frame.rules.microDepth && purpose === 'ordinary' && !defense && !threats.length &&
      view.age === 'dark' && workers.length >= 2 ? workers.filter(w => frame.harvestJob?.(w.id) === 'wood') : [];
    const soleCutter = foundingCutters.length === 1 ? foundingCutters[0] : undefined;
    const unsafeRadii = new Map<number, number>();
    let maxDanger = 0;
    for (const enemy of threats) {
      const d = frame.enemyDefs.get(enemy.defId)!;
      if (field && d.gatherer) continue;
      const reach = Math.max(0, ...d.combat!.weapons.map(w => w.maxRangeMilli));
      const range = field ? Math.max(5000, reach + 1500) : defense ? 4500 : 7000;
      // Squared distances are integral. Inclusive siege ranges and the normal
      // strict exclusion radius can therefore share one inclusive threshold.
      const radius2 = landmark && reach + 1000 > 7000 ? (reach + 1000) ** 2 : range ** 2 - 1;
      maxDanger = Math.max(maxDanger, range, landmark ? reach + 1000 : 0);
      unsafeRadii.set(enemy.id, radius2);
    }
    const nearestThreat = threats.reduce<VisibleEntityView | undefined>((best, e) =>
      !best || distance2(e, home) < distance2(best, home) ? e : best, undefined);
    const hostile = anchor ?? nearestThreat;
    const hands = new SpatialBuckets(workers);
    const drops = new SpatialBuckets(foodDrops);
    const dropMargin = foodDrops.reduce((max, drop) => {
      const fp = frame.defs.get(drop.defId)!.footprint;
      return Math.max(max, ((fp.tilesX ?? 1) + (fp.tilesY ?? 1)) * 500);
    }, 0);
    // With no enemy sighting the map centre is a weak prior for the open side of town.
    const approach = nearestThreat ?? { x: view.mapWidth * 500, y: view.mapHeight * 500 };
    let best: { x: number; y: number; worker: VisibleEntityView; key: number; crew?: VisibleEntityView[] } | undefined;
    const canApproach = (worker: VisibleEntityView, center: Vec2i, x: number, y: number, approaches: number, marketEdge: boolean) => {
      if (approaches && !(approaches & approachSide(worker, center))) return false;
      const dx = Math.max(0, Math.abs(center.x - worker.x) - w * 500);
      const dy = Math.max(0, Math.abs(center.y - worker.y) - h * 500);
      const radius = frame.defs.get(worker.defId)!.footprint.radiusMilli ?? 300;
      return (!def.footprint.blocksMovement || dx * dx + dy * dy >= radius * radius) &&
        (!marketEdge || sites.observedLine(worker, milliToTile(center.x), milliToTile(center.y), false)) &&
        (!landmark || sites.clearWorkApproach(worker, x, y, w, h)) && frame.safeLeg(worker, center);
    };
    let bestScore = Infinity, bestInfluence = false, bestApproaches = 0, bestEdge = false;
    for (const [key, until] of this.attempted) {
      if (until <= view.tick) this.attempted.delete(key);
    }
    for (const focus of foci) {
      const tx = milliToTile(focus.x), ty = milliToTile(focus.y);
      // Intersect the default district with the actual center-radius constraint.
      const radius = field || (logging && anchor === focus) ? 4000 : landmark ? landmarkRadius : undefined;
      const firstX = Math.max(0, tx - 12, radius ? Math.ceil((focus.x - radius - w * 500) / MILLI_TILE) : 0);
      const lastX = Math.min(view.mapWidth - w, tx + 12, radius ? Math.floor((focus.x + radius - w * 500) / MILLI_TILE) : Infinity);
      const firstY = Math.max(0, ty - 12, radius ? Math.ceil((focus.y - radius - h * 500) / MILLI_TILE) : 0);
      const lastY = Math.min(view.mapHeight - h, ty + 12, radius ? Math.floor((focus.y + radius - h * 500) / MILLI_TILE) : Infinity);
      for (let y = firstY; y <= lastY; y++) {
        let starts = sites.legalStarts(y, firstX, lastX, w, h, farm, !!market);
        while (starts) {
          const x = firstX + 31 - Math.clz32(starts & -starts);
          starts &= starts - 1;
          // Ships leave through the nearest navigable water beside the footprint.
          let score = sites.footprintPenalty(x, y, w, h, producer && def.footprint.placementRule !== 'coastal', farm, !!market);
          if (!Number.isFinite(score)) continue;
          const key = lotKey(x, y, w, h);
          if (this.attempted.size && this.attempted.has(key)) continue;
          const marketEdge = score >= MARKET_CORNER_UNCERTAINTY;
          const center = { x: x * MILLI_TILE + w * 500, y: y * MILLI_TILE + h * 500 };
          if (market && distance2(center, market.hub) < DOMESTIC_MARKET_SPACING ** 2) continue;
          if (logging && distance2(center, anchor) > 4000 ** 2) continue;
          const radius2 = distance2(center, home);
          if (shore && distance2(center, shore.origin) > 10_000 ** 2) continue;
          if (field && (radius2 < 7000 ** 2 || distance2(center, field) > 4000 ** 2)) continue;
          if (anchor && cluster && distance2(center, anchor) > (anchorAura.radiusTiles * MILLI_TILE) ** 2) continue;
          if (landmark && (radius2 < 4000 ** 2 || radius2 > landmarkRadius ** 2)) continue;
          if (maxDanger && spatialFor(frame).any('enemies', center, maxDanger, enemy =>
            distance2(enemy, center) <= (unsafeRadii.get(enemy.id) ?? -1))) continue;
          const insideCity = city && city.contains(center);
          if (purpose === 'civic' && !insideCity) continue;
          const influence = district.value(center);
          const influenced = farm && drops.any(center, influence > 15 ? 6500 : 4500, () => true);
          if (bestInfluence && !influenced) continue;
          // Build in concentric rings; drops sit just off the resource face.
          // Keep haul lanes clear even when a densely covered district is valuable.
          score = score * 20 + Math.abs(distance2(center, focus) - (ring * MILLI_TILE) ** 2) - influence * 5_000_000;
          if (expansion) score += 4 * distance2(center, expansion);
          if (shore) score += distance2(center, shore.aim) * 18;
          if (city && insideCity) score -= city.weight * 3_000_000;
          if (landmark) {
            const dx = approach.x - home.x, dy = approach.y - home.y;
            const forward = Math.trunc(((center.x - home.x) * dx + (center.y - home.y) * dy) /
              Math.max(1, Math.abs(dx), Math.abs(dy)));
            score += forward * (nearestThreat ? 24_000 : 4000);
          }
          if (accepts?.length) score -= 100_000_000 * sites.campFaces(x, y, w, h, accepts);
          if (logging) {
            score += 5 * distance2(center, anchor);
            // Two faces on the crew's current forest are worth more than an
            // unworked stand behind the depot, even at the same walking radius.
            if (cutters.length) score += 4 * Math.trunc(cutters.reduce((sum, worker) =>
              sum + distance2(worker, center), 0) / cutters.length);
          }
          if (farm) {
            // Influence alone does not bound the round trip. Favor a field flush with a drop's
            // straight face over a field near a corner on the same influence circle.
            let dockDistance = Infinity;
            // Any more distant depot is farther even after subtracting its footprint.
            const closeDrops = drops.near(center, 6500 + dropMargin);
            const pool = closeDrops.some(drop => distance2(center, drop) <= 6500 ** 2) ? closeDrops : foodDrops;
            for (const drop of pool) {
              const fp = frame.defs.get(drop.defId)!.footprint;
              const dx = Math.max(0, Math.abs(center.x - drop.x) - (fp.tilesX ?? 1) * 500);
              const dy = Math.max(0, Math.abs(center.y - drop.y) - (fp.tilesY ?? 1) * 500);
              dockDistance = Math.min(dockDistance, dx * dx + dy * dy);
            }
            if (Number.isFinite(dockDistance)) score += dockDistance * 10;
          }
          if (!shore && anchor && frame.defs.get(anchor.defId)?.resourceNode && !frame.defs.get(anchor.defId)?.resourceNode?.isFarm &&
              def.tags.includes('drop_off') && distance2(center, anchor) > 4500 ** 2) continue;
          if (defense && hostile) {
            const dx = hostile.x - home.x, dy = hostile.y - home.y;
            const span = Math.max(Math.abs(dx), Math.abs(dy), 1);
            score -= Math.trunc(((center.x - home.x) * dx + (center.y - home.y) * dy) / span) * MILLI_TILE;
          }
          if (influenced === bestInfluence && score >= bestScore) continue;
          if (market && !clearRoad(frame, market.hub, center)) continue;
          const needsApproach = landmark || large || marketEdge;
          const approaches = needsApproach ? sites.buildingApproaches(x, y, w, h) : 0;
          if (needsApproach && !approaches) continue;
          let siteScore = influenced === bestInfluence ? bestScore : Infinity;
          let builder: VisibleEntityView | undefined, eligible = 0;
          const limit = landmark ? 10_000 : Number.isFinite(siteScore) ? Math.ceil(Math.sqrt((siteScore - score) / 2)) : Infinity;
          const candidates = Number.isFinite(limit) ? hands.near(center, limit) : workers;
          for (const worker of candidates) {
            const workScore = score + distance2(worker, center) * 2 + (worker.action === 'idle' ? 0 : 4_000_000) +
              (worker === soleCutter ? 2 * 8000 ** 2 : 0);
            const better = workScore < siteScore || (workScore === siteScore && builder && worker.id < builder.id);
            if (!better && (!landmark || eligible >= 2)) continue;
            if (!canApproach(worker, center, x, y, approaches, marketEdge)) continue;
            eligible++;
            if (better) { siteScore = workScore; builder = worker; }
          }
          if (builder && (!landmark || eligible >= 2)) {
            bestScore = siteScore;
            bestInfluence = influenced;
            bestApproaches = approaches;
            bestEdge = marketEdge;
            best = { x, y, worker: builder, key };
          }
        }
      }
    }
    if (best && (landmark || large || groupWork)) {
      const { x, y } = best;
      const center = { x: x * MILLI_TILE + w * 500, y: y * MILLI_TILE + h * 500 };
      best.crew = hands.near(center, landmark ? 10_000 : 11_000).filter(worker =>
        worker !== soleCutter && canApproach(worker, center, x, y, bestApproaches, bestEdge));
    }
    return best;
  }
}

import { MILLI_TILE, SIM_TPS, type EntityDef, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { domesticMarketSite, DOMESTIC_MARKET_SPACING } from './civ-districts.js';
import { districtPlacement } from './economic-districts.js';
import { clearRoad } from './trade-governance.js';
import { civicSiting } from './urban-planning.js';
import { expansionDistrict, openDistricts, shoreRule, shoreline } from './site-placement.js';

const VISION = 1;
const OCCUPIED = 2;
const AISLE = 4;
const HAUL = 8;
const EXIT = 16;
const BLOCKED = 32;
const MARKET_CORNER_UNCERTAINTY = 1_000_000_000_000;

function distance2(a: Vec2i, b: Vec2i): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

function approachSide(worker: Vec2i, center: Vec2i): number {
  const dx = worker.x - center.x, dy = worker.y - center.y;
  return Math.abs(dx) > Math.abs(dy) ? dx < 0 ? 1 : 2 : dy < 0 ? 4 : 8;
}

/** A local raster built from the player's own sight and observed footprints. */
class SiteMap {
  private readonly cells: Uint8Array;
  private readonly workFaces = new Map<ResourceType, Set<number>>();

  constructor(private readonly width: number, private readonly height: number) {
    this.cells = new Uint8Array(width * height);
  }

  private mark(x: number, y: number, flag: number): void {
    if (x < 0 || x >= this.width || y < 0 || y >= this.height) return;
    const i = y * this.width + x;
    this.cells[i] = this.cells[i]! | flag;
  }

  vision(e: VisibleEntityView, def: EntityDef, freshSight: boolean): void {
    const cx = milliToTile(e.x), cy = milliToTile(e.y);
    // Moving observers can cross a tile between the engine's two sight updates.
    const radius = Math.max(0, def.visionRadiusTiles - (def.locomotion && !freshSight ? 2 : 0));
    for (let dy = -radius; dy <= radius; dy++) {
      for (let dx = -radius; dx <= radius; dx++) {
        if (dx * dx + dy * dy <= radius * radius) this.mark(cx + dx, cy + dy, VISION);
      }
    }
  }

  footprint(e: Vec2i, def: EntityDef, busyYard = false): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = def.footprint.shape === 'grid' ? milliToTile(e.x - w * 500) : milliToTile(e.x);
    const y = def.footprint.shape === 'grid' ? milliToTile(e.y - h * 500) : milliToTile(e.y);
    const gap = def.kind === 'building' && def.footprint.blocksMovement ? 1 : 0;
    for (let j = -gap; j < h + gap; j++) {
      for (let i = -gap; i < w + gap; i++) {
        this.mark(x + i, y + j, i < 0 || j < 0 || i >= w || j >= h ? AISLE :
          OCCUPIED | (def.footprint.blocksMovement ? BLOCKED : 0));
      }
    }
    // Single-file alleys work for pathfinding but jam when a siege train meets
    // returning villagers. Leave passing space around the busiest land buildings.
    if (busyYard && gap) {
      for (let i = -2; i <= w + 1; i++) {
        this.mark(x + i, y - 2, HAUL);
        this.mark(x + i, y + h + 1, HAUL);
      }
      for (let j = -1; j <= h; j++) {
        this.mark(x - 2, y + j, HAUL);
        this.mark(x + w + 1, y + j, HAUL);
      }
    }
    // Training exits face south in the host. Keep the first two rows outside clear.
    if (def.production?.trainableIds.length) {
      const exit = x + Math.floor(w / 2);
      for (let dy = 0; dy < (busyYard ? 4 : 2); dy++) {
        for (let dx = -1; dx <= 1; dx++) this.mark(exit + dx, y + h + dy, EXIT);
      }
    }
  }

  /** These face tiles let a worker harvest a solid deposit and deliver to an adjacent camp
   * without taking a single step. An observed villager on the face is a temporary occupant. */
  recordWorkFaces(node: VisibleEntityView, def: EntityDef): void {
    if (!def.resourceNode || (node.resourceRemaining ?? 0) <= 0 || def.footprint.shape !== 'grid' ||
        !def.footprint.blocksMovement) return;
    const type = def.resourceNode.resourceType;
    let faces = this.workFaces.get(type);
    if (!faces) {
      faces = new Set();
      this.workFaces.set(type, faces);
    }
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(node.x - w * 500), y = milliToTile(node.y - h * 500);
    for (const i of this.perimeter(x, y, w, h)) {
      if (!(this.cells[i]! & BLOCKED)) faces.add(i);
    }
  }

  private *perimeter(x: number, y: number, w: number, h: number): Iterable<number> {
    for (let i = x; i < x + w; i++) {
      if (y > 0) yield (y - 1) * this.width + i;
      if (y + h < this.height) yield (y + h) * this.width + i;
    }
    for (let j = y; j < y + h; j++) {
      if (x > 0) yield j * this.width + x - 1;
      if (x + w < this.width) yield j * this.width + x + w;
    }
  }

  reserveWorkingFaces(drop: VisibleEntityView, def: EntityDef): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(drop.x - w * 500), y = milliToTile(drop.y - h * 500);
    for (const resource of def.dropOffResources ?? []) {
      const uncovered = this.workFaces.get(resource);
      if (!uncovered) continue;
      for (const i of this.perimeter(x, y, w, h)) {
        // Keep live lanes clear and only credit new camps for previously unserved faces.
        if (uncovered.delete(i)) this.cells[i] = this.cells[i]! | HAUL;
      }
    }
  }

  campFaces(x: number, y: number, w: number, h: number, accepts: readonly ResourceType[]): number {
    let faces = 0;
    for (const i of this.perimeter(x, y, w, h)) {
      if (accepts.some(resource => this.workFaces.get(resource)?.has(i))) faces++;
    }
    return Math.min(4, faces);
  }

  /** Several villagers walking through a one-tile mouth can jam before any of them
   * reaches the foundation. Look for two adjacent lanes two cells deep on each side. */
  buildingApproaches(x: number, y: number, w: number, h: number): number {
    const walkable = (tx: number, ty: number) => tx >= 0 && tx < this.width && ty >= 0 && ty < this.height &&
      (this.cells[ty * this.width + tx]! & (VISION | BLOCKED)) === VISION;
    const clear = (sx: number, sy: number, dx: number, dy: number, width: number) => {
      let previous = false;
      for (let i = 0; i < width; i++) {
        const tx = sx + Math.abs(dy) * i, ty = sy + Math.abs(dx) * i;
        const open = walkable(tx, ty) && walkable(tx + dx, ty + dy);
        if (open && (previous || width === 1)) return true;
        previous = open;
      }
      return false;
    };
    return (clear(x - 1, y, -1, 0, h) ? 1 : 0) | (clear(x + w, y, 1, 0, h) ? 2 : 0) |
      (clear(x, y - 1, 0, -1, w) ? 4 : 0) | (clear(x, y + h, 0, 1, w) ? 8 : 0);
  }

  haulLane(from: Vec2i, to: Vec2i): void {
    const x = milliToTile(from.x), y = milliToTile(from.y);
    const dx = milliToTile(to.x) - x, dy = milliToTile(to.y) - y;
    const n = Math.max(Math.abs(dx), Math.abs(dy), 1);
    for (let s = 0; s <= n; s++) {
      this.mark(x + Math.round(dx * s / n), y + Math.round(dy * s / n), HAUL);
    }
  }

  observedLine(from: Vec2i, tileX: number, tileY: number, solidBlocks: boolean): boolean {
    const x = milliToTile(from.x), y = milliToTile(from.y);
    const dx = tileX - x, dy = tileY - y;
    const mask = solidBlocks ? VISION | BLOCKED : VISION;
    const steps = Math.max(Math.abs(dx), Math.abs(dy), 1);
    for (let i = 0; i <= steps; i++) {
      const tx = x + Math.round(dx * i / steps), ty = y + Math.round(dy * i / steps);
      if ((this.cells[ty * this.width + tx]! & mask) !== VISION) return false;
    }
    return true;
  }

  /** A landmark cannot be moved once paid for. Trace the builder's route to
   * the nearest perimeter tile through observed ground and solid footprints. */
  clearWorkApproach(worker: Vec2i, x: number, y: number, w: number, h: number): boolean {
    const sx = milliToTile(worker.x), sy = milliToTile(worker.y);
    const dockX = Math.max(x - 1, Math.min(x + w, sx));
    const dockY = Math.max(y - 1, Math.min(y + h, sy));
    if (dockX >= x && dockX < x + w && dockY >= y && dockY < y + h) return false;
    return this.observedLine(worker, dockX, dockY, true);
  }

  footprintPenalty(x: number, y: number, w: number, h: number, producer: boolean, farm: boolean, market: boolean): number {
    let penalty = 0;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const cell = this.cells[(y + dy) * this.width + x + dx]!;
        // Fields are walkable. They may abut the mill or TC, but leave training exits open.
        if (cell & (OCCUPIED | EXIT) || (!farm && cell & AISLE)) return Infinity;
        if (!(cell & VISION)) {
          // Circular sight sometimes clips one corner of a distant market's lot.
          // Prefer completely observed lots. The engine still validates the footprint.
          if (!market || w < 3 || h < 3 || penalty >= MARKET_CORNER_UNCERTAINTY ||
              (dx !== 0 && dx !== w - 1) || (dy !== 0 && dy !== h - 1)) return Infinity;
          penalty += MARKET_CORNER_UNCERTAINTY;
        }
        if (!farm && cell & HAUL) penalty += 100_000_000;
      }
    }
    if (producer) {
      const exitX = x + Math.floor(w / 2);
      const exitY = y + h;
      if (exitY >= this.height - 1) return Infinity;
      for (let dy = 0; dy < 2; dy++) {
        const cell = this.cells[(exitY + dy) * this.width + exitX]!;
        if (!(cell & VISION) || cell & OCCUPIED) return Infinity;
      }
    }
    return penalty;
  }
}

function observedMap(frame: AIFrame, freshSight: boolean): SiteMap {
  const { view, defs } = frame;
  const sites = new SiteMap(view.mapWidth, view.mapHeight);
  const busyTown = frame.rules.microDepth >= 2 && frame.workers.length + frame.army.length >= 10;
  const busyYard = (def: EntityDef) => busyTown && !shoreRule(def) &&
    (!!def.dropOffResources?.length || !!def.production?.trainableIds.length);
  for (const e of frame.own) {
    const def = defs.get(e.defId);
    if (def) sites.vision(e, def, freshSight);
  }
  for (const e of [...frame.own, ...view.visibleResources, ...view.visibleEnemies, ...(view.visibleObjectives ?? [])]) {
    const def = defs.get(e.defId);
    if (def) sites.footprint(e, def, e.ownerId === view.playerId && busyYard(def));
  }
  // Settlement and age decisions share one snapshot. Ordinary foundations placed earlier
  // in this command bundle must already reserve their footprint for landmark siting.
  for (const cmd of frame.budget.commands) {
    if (cmd.type === 'build') {
      const def = defs.get(cmd.buildingDefId)!;
      sites.footprint({ x: cmd.tileX * MILLI_TILE + (def.footprint.tilesX ?? 2) * 500,
        y: cmd.tileY * MILLI_TILE + (def.footprint.tilesY ?? 2) * 500 }, def, busyYard(def));
    }
  }
  for (const node of view.visibleResources) {
    const def = defs.get(node.defId);
    if (def) sites.recordWorkFaces(node, def);
  }
  for (const drop of frame.own) {
    const def = defs.get(drop.defId);
    const accepts = def?.dropOffResources;
    if (!accepts) continue;
    sites.reserveWorkingFaces(drop, def);
    for (const resource of accepts) {
      let nearest: VisibleEntityView | undefined;
      for (const node of view.visibleResources) {
        if (defs.get(node.defId)?.resourceNode?.resourceType !== resource) continue;
        const d = distance2(drop, node);
        if (d > 14_000 ** 2) continue;
        if (!nearest || d < distance2(drop, nearest) || (d === distance2(drop, nearest) && node.id < nearest.id)) {
          nearest = node;
        }
      }
      if (nearest) sites.haulLane(drop, nearest);
    }
  }
  return sites;
}

export class BasePlanner {
  // The view has no terrain or rejection events. Rotate away from a rejected footprint.
  private readonly attempted = new Map<string, number>();
  private readonly submitted = new Map<string, { center: Vec2i; tick: number; delay: number; probe: number }>();
  private proposedLandmark?: { commands: AIFrame['budget']['commands']; tile: Vec2i; key: string; tick: number };
  private readonly siteProgress = new Map<number, { progress: number; since: number; lastHelper?: number }>();
  private readonly reinforced = new Map<number, number>();
  private cachedMap?: { frame: AIFrame; placements: number; freshSight: boolean; sites: SiteMap };

  /** Resume abandoned or stalled foundations (e.g. builder killed, evacuated, or wedged). */
  resume(frame: AIFrame): void {
    const { view, budget } = frame;
    const activeSites = new Set<number>();
    const threats = view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat);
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
          !threats.some(e => distance2(e, site) < 4500 ** 2)) {
        const near = (w: VisibleEntityView) => distance2(w, site) <= 4000 ** 2;
        const working = frame.workers.filter(w => w.action === 'building' && near(w)).length;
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
      if (view.tick - prev.since < 160 || threats.some(t => distance2(t, site) < 4500 ** 2)) continue;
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
    if (def.tags.includes('age_landmark') || !def.cost || !frame.buildings.some(allowed => allowed.id === def.id) ||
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
    if (!def.cost || !frame.budget.canAfford(def.cost)) return false;
    const workers = this.availableBuilders(frame);
    if (!workers.length) return false;
    const { view, budget } = frame;
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    for (const point of points) {
      const x = milliToTile(point.x - (w - 1) * 500), y = milliToTile(point.y - (h - 1) * 500);
      if (x < 0 || y < 0 || x + w > view.mapWidth || y + h > view.mapHeight) continue;
      const key = `${x},${y},${w},${h}`;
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
    if (def.kind !== 'building' || frame.disabled.has(def.id)) return;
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
    // Placements which were chosen earlier in the same decision reserve their footprint now.
    const placements = frame.budget.commands.filter(c => c.type === 'build').length;
    if (this.cachedMap?.frame !== frame || this.cachedMap.placements !== placements || this.cachedMap.freshSight !== freshSight) {
      this.cachedMap = { frame, placements, freshSight, sites: observedMap(frame, freshSight) };
    }
    return this.cachedMap.sites;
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
    const unsafeBuildZones = threats.flatMap(enemy => {
      const enemyDef = frame.enemyDefs.get(enemy.defId)!;
      if (field && enemyDef.gatherer) return [];
      const range = field ? Math.max(5000, ...enemyDef.combat!.weapons.map(w => w.maxRangeMilli + 1500)) :
        defense ? 4500 : 7000;
      return [{ enemy, radius2: range ** 2 }];
    });
    const nearestThreat = threats.reduce<VisibleEntityView | undefined>((best, e) =>
      !best || distance2(e, home) < distance2(best, home) ? e : best, undefined);
    const hostile = anchor ?? nearestThreat;
    const siegeRanges = landmark ? threats.flatMap(enemy => {
      const reach = Math.max(0, ...frame.enemyDefs.get(enemy.defId)!.combat!.weapons.map(w => w.maxRangeMilli));
      return reach + 1000 > 7000 ? [{ enemy, radius2: (reach + 1000) ** 2 }] : [];
    }) : [];
    // With no enemy sighting the map centre is a weak prior for the open side of town.
    const approach = nearestThreat ?? { x: view.mapWidth * 500, y: view.mapHeight * 500 };
    let best: { x: number; y: number; worker: VisibleEntityView; key: string; crew?: VisibleEntityView[] } | undefined;
    let bestScore = Infinity, bestInfluence = false;
    for (const [key, until] of this.attempted) {
      if (until <= view.tick) this.attempted.delete(key);
    }
    for (const focus of foci) {
      const tx = milliToTile(focus.x), ty = milliToTile(focus.y);
      for (let y = Math.max(0, ty - 12); y <= Math.min(view.mapHeight - h, ty + 12); y++) {
        for (let x = Math.max(0, tx - 12); x <= Math.min(view.mapWidth - w, tx + 12); x++) {
          const key = `${x},${y},${w},${h}`;
          if (this.attempted.has(key)) continue;
          // Ships leave through the nearest navigable water beside the footprint.
          let score = sites.footprintPenalty(x, y, w, h, producer && def.footprint.placementRule !== 'coastal', farm, !!market);
          if (!Number.isFinite(score)) continue;
          const marketEdge = score >= MARKET_CORNER_UNCERTAINTY;
          const center = { x: x * MILLI_TILE + w * 500, y: y * MILLI_TILE + h * 500 };
          if (market && (distance2(center, market.hub) < DOMESTIC_MARKET_SPACING ** 2 ||
              !clearRoad(frame, market.hub, center))) continue;
          if (logging && distance2(center, anchor) > 4000 ** 2) continue;
          const radius2 = distance2(center, home);
          if (shore && distance2(center, shore.origin) > 10_000 ** 2) continue;
          if (field && (radius2 < 7000 ** 2 || distance2(center, field) > 4000 ** 2)) continue;
          if (anchor && cluster && distance2(center, anchor) > (anchorAura.radiusTiles * MILLI_TILE) ** 2) continue;
          if (landmark && (radius2 < 4000 ** 2 || radius2 > landmarkRadius ** 2)) continue;
          if (siegeRanges.some(t => distance2(t.enemy, center) <= t.radius2)) continue;
          const insideCity = city && city.contains(center);
          if (purpose === 'civic' && !insideCity) continue;
          const influence = district.value(center);
          const nearDrop = farm && foodDrops.some(drop => distance2(drop, center) <= 4500 ** 2);
          const influenced = nearDrop || (farm && influence > 15 && foodDrops.some(drop => distance2(drop, center) <= 6500 ** 2));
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
            for (const drop of foodDrops) {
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
          if (unsafeBuildZones.some(zone => distance2(zone.enemy, center) < zone.radius2)) continue;
          const needsApproach = landmark || large || marketEdge;
          const approaches = needsApproach ? sites.buildingApproaches(x, y, w, h) : 0;
          if (needsApproach && !approaches) continue;
          const crew: VisibleEntityView[] | undefined = landmark || large || groupWork ? [] : undefined;
          let siteScore = Infinity, builder: VisibleEntityView | undefined;
          for (const worker of workers) {
            const d = distance2(worker, center);
            if (needsApproach && !(approaches & approachSide(worker, center))) continue;
            if (marketEdge && !sites.observedLine(worker, milliToTile(center.x), milliToTile(center.y), false)) continue;
            if (landmark && (d > 10_000 ** 2 || !sites.clearWorkApproach(worker, x, y, w, h))) continue;
            if (!frame.safeLeg(worker, center)) continue;
            // A solid foundation must leave the builder's whole collision disc outside it.
            const dx = Math.max(0, Math.abs(center.x - worker.x) - w * 500);
            const dy = Math.max(0, Math.abs(center.y - worker.y) - h * 500);
            const radius = frame.defs.get(worker.defId)!.footprint.radiusMilli ?? 300;
            if (def.footprint.blocksMovement && dx * dx + dy * dy < radius * radius) continue;
            if (worker !== soleCutter) crew?.push(worker);
            const workScore = score + d * 2 + (worker.action === 'idle' ? 0 : 4_000_000) +
              (worker === soleCutter ? 2 * 8000 ** 2 : 0);
            if (workScore < siteScore) { siteScore = workScore; builder = worker; }
          }
          if (builder && (!landmark || crew!.length >= 2) && ((influenced && !bestInfluence) || siteScore < bestScore)) {
            bestScore = siteScore;
            bestInfluence = influenced;
            best = { x, y, worker: builder, key, crew };
          }
        }
      }
    }
    return best;
  }
}

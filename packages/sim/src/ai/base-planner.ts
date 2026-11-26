import { MILLI_TILE, type EntityDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';

const VISION = 1;
const OCCUPIED = 2;
const AISLE = 4;
const HAUL = 8;
const EXIT = 16;

function distance2(a: Vec2i, b: Vec2i): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

/** A local raster built from the player's own sight and observed footprints. */
class SiteMap {
  private readonly cells: Uint8Array;

  constructor(private readonly width: number, private readonly height: number) {
    this.cells = new Uint8Array(width * height);
  }

  private mark(x: number, y: number, flag: number): void {
    if (x < 0 || x >= this.width || y < 0 || y >= this.height) return;
    const i = y * this.width + x;
    this.cells[i] = this.cells[i]! | flag;
  }

  vision(e: VisibleEntityView, def: EntityDef): void {
    const cx = milliToTile(e.x), cy = milliToTile(e.y);
    // Moving observers can cross a tile between the engine's two sight updates.
    const radius = Math.max(0, def.visionRadiusTiles - (def.locomotion ? 2 : 0));
    for (let dy = -radius; dy <= radius; dy++) {
      for (let dx = -radius; dx <= radius; dx++) {
        if (dx * dx + dy * dy <= radius * radius) this.mark(cx + dx, cy + dy, VISION);
      }
    }
  }

  footprint(e: VisibleEntityView, def: EntityDef): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = def.footprint.shape === 'grid' ? milliToTile(e.x - w * 500) : milliToTile(e.x);
    const y = def.footprint.shape === 'grid' ? milliToTile(e.y - h * 500) : milliToTile(e.y);
    const gap = def.kind === 'building' ? 1 : 0;
    for (let j = -gap; j < h + gap; j++) {
      for (let i = -gap; i < w + gap; i++) {
        this.mark(x + i, y + j, i < 0 || j < 0 || i >= w || j >= h ? AISLE : OCCUPIED);
      }
    }
    // Training exits face south in the host. Keep the first two rows outside clear.
    if (def.production?.trainableIds.length) {
      const exit = x + Math.floor(w / 2);
      for (let dy = 0; dy < 2; dy++) {
        for (let dx = -1; dx <= 1; dx++) this.mark(exit + dx, y + h + dy, EXIT);
      }
    }
  }

  haulLane(from: Vec2i, to: Vec2i): void {
    const x = milliToTile(from.x), y = milliToTile(from.y);
    const dx = milliToTile(to.x) - x, dy = milliToTile(to.y) - y;
    const n = Math.max(Math.abs(dx), Math.abs(dy), 1);
    for (let s = 0; s <= n; s++) {
      this.mark(x + Math.round(dx * s / n), y + Math.round(dy * s / n), HAUL);
    }
  }

  footprintPenalty(x: number, y: number, w: number, h: number, producer: boolean, farm: boolean): number {
    let penalty = 0;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const cell = this.cells[(y + dy) * this.width + x + dx]!;
        // Fields are walkable. They may abut the mill or TC, but leave training exits open.
        if (!(cell & VISION) || cell & (OCCUPIED | EXIT) || (!farm && cell & AISLE)) return Infinity;
        if (cell & HAUL) penalty += 100_000_000;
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

function observedMap(frame: AIFrame): SiteMap {
  const { view, defs } = frame;
  const sites = new SiteMap(view.mapWidth, view.mapHeight);
  for (const e of frame.own) {
    const def = defs.get(e.defId);
    if (def) sites.vision(e, def);
  }
  for (const e of [...frame.own, ...view.visibleResources, ...view.visibleEnemies]) {
    const def = defs.get(e.defId);
    if (def) sites.footprint(e, def);
  }
  for (const drop of frame.own) {
    const accepts = defs.get(drop.defId)?.dropOffResources;
    if (!accepts) continue;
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
  private readonly stationaryBuilders = new Set<number>();
  private readonly siteProgress = new Map<number, { progress: number; since: number }>();

  /** Resume abandoned or stalled foundations (e.g. builder killed, evacuated, or wedged). */
  resume(frame: AIFrame): void {
    const { view, budget } = frame;
    const activeSites = new Set<number>();
    const threats = view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat);
    for (const site of frame.own) {
      const progress = site.constructionProgress ?? 1;
      if (progress >= 1 || frame.defs.get(site.defId)?.kind !== 'building') continue;
      activeSites.add(site.id);
      const prev = this.siteProgress.get(site.id);
      if (!prev || progress > prev.progress) {
        this.siteProgress.set(site.id, { progress, since: view.tick });
        continue;
      }
      if (view.tick - prev.since < 160 || threats.some(t => distance2(t, site) < 4500 ** 2)) continue;
      const worker = frame.workers
        .filter(w => w.action !== 'building' && w.action !== 'returning' && budget.available(w.id))
        .sort((a, b) => distance2(a, site) - distance2(b, site) || a.id - b.id)[0];
      if (!worker) continue;
      if (budget.issue({ type: 'gather', playerId: view.playerId, entityIds: [worker.id], resourceEntityId: site.id })) {
        prev.since = view.tick;
      }
    }
    for (const id of this.siteProgress.keys()) {
      if (!activeSites.has(id)) this.siteProgress.delete(id);
    }
  }

  build(frame: AIFrame, def: EntityDef, anchor?: VisibleEntityView): boolean {
    const { home, view, budget } = frame;
    if (!home || !def.cost || !frame.buildings.some(allowed => allowed.id === def.id) ||
        !budget.canAfford(def.cost)) return false;
    const workers = frame.workers.filter(w =>
      w.action !== 'building' && w.action !== 'returning' && budget.available(w.id));
    if (!workers.length) return false;
    const sites = observedMap(frame);
    const defense = def.tags.includes('defense');
    const farm = !!def.resourceNode?.isFarm;
    const foodDrops = farm ? frame.own.filter(e => (e.constructionProgress ?? 1) >= 1 &&
      frame.defs.get(e.defId)?.dropOffResources?.includes('food')) : [];
    const foci = foodDrops.length ? foodDrops : [anchor && !defense ? anchor : home];
    const w = def.footprint.tilesX ?? 2, h = def.footprint.tilesY ?? 2;
    const producer = !!def.production?.trainableIds.length;
    const ring = def.production?.canAdvanceAge ? 9 : anchor && !defense ? 3 : defense || producer ? 7 : 5;
    const threats = view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat);
    const hostile = anchor ?? threats[0];
    let best: { x: number; y: number; worker: VisibleEntityView; key: string } | undefined;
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
          let score = sites.footprintPenalty(x, y, w, h, producer, farm);
          if (!Number.isFinite(score)) continue;
          const center = { x: x * MILLI_TILE + w * 500, y: y * MILLI_TILE + h * 500 };
          const influenced = farm && foodDrops.length > 0 && distance2(center, focus) <= 4500 ** 2;
          if (bestInfluence && !influenced) continue;
          // Build in concentric rings; drops sit just off the resource face.
          score += Math.abs(distance2(center, focus) - (ring * MILLI_TILE) ** 2);
          if (anchor && def.tags.includes('drop_off') && distance2(center, anchor) > 4500 ** 2) continue;
          if (defense && hostile) {
            const dx = hostile.x - home.x, dy = hostile.y - home.y;
            const span = Math.max(Math.abs(dx), Math.abs(dy), 1);
            score -= Math.trunc(((center.x - home.x) * dx + (center.y - home.y) * dy) / span) * MILLI_TILE;
          }
          if (threats.some(e => distance2(e, center) < (defense ? 4500 : 7000) ** 2)) continue;
          for (const worker of workers) {
            const d = distance2(worker, center);
            if (def.production?.canAdvanceAge && !frame.safeLeg(worker, center)) continue;
            // The work reach extends beyond a worker's weapon reach. Leave the
            // builder on that outside face, clear of the new blocking footprint.
            const melee = frame.defs.get(worker.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0;
            if (d <= (w * 500 + melee + 160) ** 2) continue;
            const workScore = score + d * 2 + (worker.action === 'idle' ? 0 : 4_000_000) +
              (this.stationaryBuilders.has(worker.id) ? 0 : 12_000_000);
            if ((influenced && !bestInfluence) || workScore < bestScore) {
              bestScore = workScore;
              bestInfluence = influenced;
              best = { x, y, worker, key };
            }
          }
        }
      }
    }
    if (!best) return false;
    // The command protocol shares the builder's target slot with combat. A
    // pursuing worker will walk INTO dagger range even after construction began.
    // Hold position before assigning a site; normal build-path movement still runs.
    if (!this.stationaryBuilders.has(best.worker.id)) {
      const issued = budget.issue({
        type: 'set_stance', playerId: view.playerId, entityIds: [best.worker.id], stance: 'stand_ground',
      });
      if (issued) this.stationaryBuilders.add(best.worker.id);
      return false;
    }
    const accepted = budget.issue({
      type: 'build', playerId: view.playerId, builderIds: [best.worker.id],
      buildingDefId: def.id, tileX: best.x, tileY: best.y,
    }, def.cost);
    if (accepted) this.attempted.set(best.key, view.tick + 1200);
    return accepted;
  }
}

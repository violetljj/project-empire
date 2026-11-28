import { GAIA_PLAYER_ID, type EntityDef, type PlayerView, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, milliToTile, sinDegMilli, tileToMilliCenter } from '@empire/math';
import { selectFront } from './multiplayer-targeting.js';
import { SightGrid } from './sight-grid.js';

export interface Sighting extends VisibleEntityView {
  lastSeenTick: number;
  /** The unit type still informs counter-production after its old tile was checked. */
  vacated?: boolean;
}

// Each sector samples one tile. This is a recon itinerary, not a terrain or passability map.
const SECTOR = 7;
const MOBILE_MEMORY = 1200;

export class ScoutMemory {
  private readonly byId = new Map<number, Sighting>();
  contacts: readonly Sighting[] = [];
  focusEnemyId?: number;
  campaignObjective?: Sighting;
  private focusedContacts?: readonly Sighting[];
  get campaignContacts(): readonly Sighting[] { return this.focusedContacts ?? this.contacts; }
  fortifications: readonly (Vec2i & { radius: number; id: number })[] = [];
  private columns = 0;
  private rows = 0;
  private sectors: Vec2i[] = [];
  private lastSeen = new Int32Array(0);
  private lastOrdered = new Int32Array(0);
  private readonly innerSight = new SightGrid();

  observe(view: PlayerView, defs: ReadonlyMap<string, EntityDef>, enemyDefs = defs): void {
    if (!this.columns) {
      this.columns = Math.ceil(view.mapWidth / SECTOR);
      this.rows = Math.ceil(view.mapHeight / SECTOR);
      this.sectors = Array.from({ length: this.columns * this.rows }, (_, i) => ({
        x: tileToMilliCenter(Math.min(view.mapWidth - 1, (i % this.columns) * SECTOR + (SECTOR >> 1))),
        y: tileToMilliCenter(Math.min(view.mapHeight - 1, Math.floor(i / this.columns) * SECTOR + (SECTOR >> 1))),
      }));
      this.lastSeen = new Int32Array(this.sectors.length).fill(-1);
      this.lastOrdered = new Int32Array(this.sectors.length).fill(-1);
    }

    // Only older contacts can need a negative sighting. In peaceful openings
    // the coarse sector itinerary is enough and no tile raster is necessary.
    const revisit = this.byId.size > 0;
    if (revisit) this.innerSight.begin(view.mapWidth, view.mapHeight);
    for (const e of view.ownEntities) {
      const x = milliToTile(e.x), y = milliToTile(e.y), radius = defs.get(e.defId)?.visionRadiusTiles ?? 0;
      if (revisit && radius > 1) this.innerSight.paint(x, y, radius - 1);
      const left = Math.max(0, Math.floor((x - radius) / SECTOR));
      const right = Math.min(this.columns - 1, Math.floor((x + radius) / SECTOR));
      const top = Math.max(0, Math.floor((y - radius) / SECTOR));
      const bottom = Math.min(this.rows - 1, Math.floor((y + radius) / SECTOR));
      for (let row = top; row <= bottom; row++) {
        for (let col = left; col <= right; col++) {
          const i = row * this.columns + col;
          const sector = this.sectors[i]!;
          if (this.lastSeen[i] === view.tick) continue;
          const dx = milliToTile(sector.x) - x;
          const dy = milliToTile(sector.y) - y;
          if (dx * dx + dy * dy <= radius * radius) this.lastSeen[i] = view.tick;
        }
      }
    }

    for (const e of view.visibleEnemies) {
      // Predators are local hazards. Their movements do not identify another player's front.
      if (e.ownerId !== GAIA_PLAYER_ID) this.byId.set(e.id, { ...e, lastSeenTick: view.tick });
    }
    for (const contact of this.byId.values()) {
      const clock = view.victoryCountdown;
      if (clock && clock.ownerTeam === view.playerTeam && contact.ownerId === clock.ownerPlayerId) {
        this.byId.delete(contact.id);
        continue;
      }
      if (contact.lastSeenTick === view.tick) continue;
      const mobile = enemyDefs.get(contact.defId)?.kind !== 'building';
      // Refreshes of the actual fog can lag movement by a tick. Use an inner circle
      // when deciding that a revisited position has been visibly vacated.
      if (mobile && view.tick - contact.lastSeenTick > MOBILE_MEMORY) {
        this.byId.delete(contact.id);
      } else if (revisit && !contact.vacated && this.innerSight.sees(contact)) {
        if (mobile) contact.vacated = true;
        else this.byId.delete(contact.id);
      }
    }
    this.contacts = [...this.byId.values()].sort((a, b) => a.id - b.id);
    const front = selectFront(view, defs, enemyDefs, this.contacts, this.focusEnemyId);
    this.focusEnemyId = front?.ownerId;
    this.campaignObjective = front?.objective;
    this.focusedContacts = front && this.contacts.filter(e => e.ownerId === front.ownerId);
    this.fortifications = this.contacts.flatMap(e => {
      const def = enemyDefs.get(e.defId);
      // A newly placed foundation cannot shoot. Give nearly finished fortifications a
      // safety margin so scouts do not ride under a tower as it comes online.
      if (def?.kind !== 'building' || !def.combat?.weapons.length || (e.constructionProgress ?? 1) < 0.8) return [];
      const reach = Math.max(...def.combat.weapons.map(w => w.maxRangeMilli));
      // A stationary weapon shoots from the building centre. Its footprint
      // affects a melee attack *against* it, not how far its arrows fly.
      return [{ id: e.id, x: e.x, y: e.y, radius: reach + 1000 }];
    });
  }

  safeLeg(start: Vec2i, end: Vec2i): boolean {
    if (!this.fortifications.length) return true;
    const dx = end.x - start.x;
    const dy = end.y - start.y;
    const d2 = Math.max(1, dx * dx + dy * dy);
    return this.fortifications.every(fort => {
      // Closest point on the proposed leg, including its endpoints.
      const dot = (fort.x - start.x) * dx + (fort.y - start.y) * dy;
      const inside = (fort.x - start.x) ** 2 + (fort.y - start.y) ** 2 < fort.radius ** 2;
      if (inside) return dot <= 0 && (dx !== 0 || dy !== 0);
      const t = Math.max(0, Math.min(1000, Math.trunc(1000 * dot / d2)));
      const x = start.x + Math.trunc(dx * t / 1000) - fort.x;
      const y = start.y + Math.trunc(dy * t / 1000) - fort.y;
      return x * x + y * y >= fort.radius * fort.radius;
    });
  }

  /** Approach a defended sighting far enough to see its outskirts without entering its weapons envelope. */
  observationPost(view: PlayerView, from: Vec2i, objective: Vec2i): Vec2i | undefined {
    const fort = this.fortifications.find(f => (objective.x - f.x) ** 2 + (objective.y - f.y) ** 2 <= f.radius ** 2);
    if (!fort) return;
    let chosen: Vec2i | undefined, cost = Infinity;
    for (let angle = 0; angle < 360; angle += 30) {
      const distance = fort.radius + 2300;
      const p = { x: fort.x + Math.trunc(cosDegMilli(angle) * distance / 1000),
        y: fort.y + Math.trunc(sinDegMilli(angle) * distance / 1000) };
      if (p.x < 1000 || p.y < 1000 || p.x > (view.mapWidth - 1) * 1000 || p.y > (view.mapHeight - 1) * 1000 ||
          !this.safeLeg(from, p)) continue;
      const d = (p.x - from.x) ** 2 + (p.y - from.y) ** 2;
      if (d < cost) { cost = d; chosen = p; }
    }
    return chosen;
  }

  /** Pick fresh ground in a forward fan, switching sectors if a destination proves unreachable. */
  frontier(view: PlayerView, scout: Vec2i, origin: Vec2i): { sector: number; point: Vec2i } | undefined {
    const sx = milliToTile(scout.x);
    const sy = milliToTile(scout.y);
    const headingX = Math.trunc(view.mapWidth / 2) - milliToTile(origin.x);
    const headingY = Math.trunc(view.mapHeight / 2) - milliToTile(origin.y);
    const scale = Math.max(1, Math.abs(headingX) + Math.abs(headingY));
    let best = -1;
    let bestScore = -Infinity;
    for (let i = 0; i < this.sectors.length; i++) {
      const point = this.sectors[i]!;
      const dx = milliToTile(point.x) - sx;
      const dy = milliToTile(point.y) - sy;
      const d2 = dx * dx + dy * dy;
      if (d2 < 9 || !this.safeLeg(scout, point)) continue;
      const seen = this.lastSeen[i]!;
      const ordered = this.lastOrdered[i]!;
      const fresh = seen < 0 ? 200_000 : Math.min(6000, view.tick - seen);
      const retry = ordered < 0 ? 0 : Math.max(0, 2400 - (view.tick - ordered)) * 160;
      const bearing = Math.trunc((dx * headingX + dy * headingY) / scale);
      const score = fresh - retry - d2 + 14 * bearing;
      if (score > bestScore) { best = i; bestScore = score; }
    }
    if (best >= 0) return { sector: best, point: this.sectors[best]! };
  }

  recordDestination(sector: number, tick: number): void {
    this.lastOrdered[sector] = tick;
  }
}

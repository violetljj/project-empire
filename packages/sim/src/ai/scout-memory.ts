import { GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type PlayerView, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, milliToTile, sinDegMilli, tileToMilliCenter } from '@empire/math';
import { selectFront } from './multiplayer-targeting.js';
import { SightGrid } from './sight-grid.js';
import { SpatialBuckets } from './ai-spatial.js';

export interface Sighting extends VisibleEntityView {
  lastSeenTick: number;
  /** The unit type still informs counter-production after its old tile was checked. */
  vacated?: boolean;
}

// Each sector samples one tile. This is a recon itinerary, not a terrain or passability map.
const SECTOR = 7;
const MOBILE_MEMORY = 1200;
const REGION = 8 * MILLI_TILE;
type Fort = Vec2i & { radius: number; id: number };

export class ScoutMemory {
  private readonly byId = new Map<number, Sighting>();
  contacts: readonly Sighting[] = [];
  focusEnemyId?: number;
  campaignObjective?: Sighting;
  private focusedContacts?: readonly Sighting[];
  get campaignContacts(): readonly Sighting[] { return this.focusedContacts ?? this.contacts; }
  fortifications: readonly Fort[] = [];
  private fortIndex = new SpatialBuckets<Fort>([]);
  private maxReach = 0;
  private regionCols = 0;
  private regionRows = 0;
  private readonly legRegions = new Map<number, readonly Fort[]>();
  private columns = 0;
  private rows = 0;
  private sectors: Vec2i[] = [];
  private lastSeen = new Int32Array(0);
  private lastOrdered = new Int32Array(0);
  private readonly sight = new SightGrid();

  observe(view: PlayerView, defs: ReadonlyMap<string, EntityDef>, enemyDefs = defs,
          sight = this.sight.observe(view, defs)): void {
    if (!this.columns) {
      this.columns = Math.ceil(view.mapWidth / SECTOR);
      this.rows = Math.ceil(view.mapHeight / SECTOR);
      this.regionCols = Math.ceil(view.mapWidth * MILLI_TILE / REGION);
      this.regionRows = Math.ceil(view.mapHeight * MILLI_TILE / REGION);
      this.sectors = Array.from({ length: this.columns * this.rows }, (_, i) => ({
        x: tileToMilliCenter(Math.min(view.mapWidth - 1, (i % this.columns) * SECTOR + (SECTOR >> 1))),
        y: tileToMilliCenter(Math.min(view.mapHeight - 1, Math.floor(i / this.columns) * SECTOR + (SECTOR >> 1))),
      }));
      this.lastSeen = new Int32Array(this.sectors.length).fill(-1);
      this.lastOrdered = new Int32Array(this.sectors.length).fill(-1);
    }

    for (let i = 0; i < this.sectors.length; i++) {
      if (sight.seesSector(this.sectors[i]!)) this.lastSeen[i] = view.tick;
    }

    for (const e of view.visibleEnemies) {
      // Predators are local hazards. Their movements do not identify another player's front.
      if (e.ownerId !== GAIA_PLAYER_ID) this.byId.set(e.id, { ...e, lastSeenTick: view.tick });
    }
    for (const contact of this.byId.values()) {
      const rival = view.otherPlayers?.find(p => p.playerId === contact.ownerId);
      const clock = view.victoryCountdown;
      if ((rival && (rival.defeated || rival.ourStance !== 'enemy')) ||
          (clock && clock.ownerTeam === view.playerTeam && contact.ownerId === clock.ownerPlayerId)) {
        this.byId.delete(contact.id);
        continue;
      }
      if (contact.lastSeenTick === view.tick) continue;
      const mobile = enemyDefs.get(contact.defId)?.kind !== 'building';
      // Refreshes of the actual fog can lag movement by a tick. Use an inner circle
      // when deciding that a revisited position has been visibly vacated.
      if (mobile && view.tick - contact.lastSeenTick > MOBILE_MEMORY) {
        this.byId.delete(contact.id);
      } else if (!contact.vacated && sight.seesInner(contact)) {
        if (mobile) contact.vacated = true;
        else this.byId.delete(contact.id);
      }
    }
    this.contacts = [...this.byId.values()].sort((a, b) => a.id - b.id);
    const front = selectFront(view, defs, enemyDefs, this.contacts, this.focusEnemyId);
    this.focusEnemyId = front?.ownerId;
    this.campaignObjective = front?.objective;
    this.focusedContacts = front && this.contacts.filter(e => e.ownerId === front.ownerId);
    let changed: Fort[] | undefined;
    let count = 0;
    for (const e of this.contacts) {
      const def = enemyDefs.get(e.defId);
      // A newly placed foundation cannot shoot. Give nearly finished fortifications a
      // safety margin so scouts do not ride under a tower as it comes online.
      if (def?.kind !== 'building' || !def.combat?.weapons.length || (e.constructionProgress ?? 1) < 0.8) continue;
      let reach = 0;
      for (const weapon of def.combat.weapons) reach = Math.max(reach, weapon.maxRangeMilli);
      // A stationary weapon shoots from the building centre. Its footprint
      // affects a melee attack *against* it, not how far its arrows fly.
      const prev = this.fortifications[count], radius = reach + MILLI_TILE;
      if (prev && prev.id === e.id && prev.x === e.x && prev.y === e.y && prev.radius === radius) {
        changed?.push(prev);
      } else {
        (changed ??= this.fortifications.slice(0, count)).push({ id: e.id, x: e.x, y: e.y, radius });
      }
      count++;
    }
    if (changed || count !== this.fortifications.length) {
      this.fortifications = changed ?? this.fortifications.slice(0, count);
      this.fortIndex = new SpatialBuckets(this.fortifications);
      this.maxReach = this.fortifications.reduce((radius, f) => Math.max(radius, f.radius), 0);
      this.legRegions.clear();
    }
  }

  /** Every leg between the two regions stays inside their common bounding box.
   * Cache only the possible forts. Escape direction and exact sub-tile range still matter. */
  private possibleForts(start: Vec2i, end: Vec2i): readonly Fort[] {
    const ax = Math.floor(start.x / REGION), ay = Math.floor(start.y / REGION);
    const bx = Math.floor(end.x / REGION), by = Math.floor(end.y / REGION);
    if (ax < 0 || bx < 0 || ay < 0 || by < 0 || ax >= this.regionCols || bx >= this.regionCols ||
        ay >= this.regionRows || by >= this.regionRows) return this.fortifications;
    const a = ay * this.regionCols + ax, b = by * this.regionCols + bx;
    const key = Math.min(a, b) * this.regionCols * this.regionRows + Math.max(a, b);
    const cached = this.legRegions.get(key);
    if (cached) return cached;
    const left = Math.min(ax, bx) * REGION, right = (Math.max(ax, bx) + 1) * REGION;
    const top = Math.min(ay, by) * REGION, bottom = (Math.max(ay, by) + 1) * REGION;
    const center = { x: (left + right) / 2, y: (top + bottom) / 2 };
    const candidates = this.fortIndex.near(center, this.maxReach + (right - left + bottom - top) / 2)
      .filter(f => f.x + f.radius >= left && f.x - f.radius <= right && f.y + f.radius >= top && f.y - f.radius <= bottom);
    if (this.legRegions.size === 512) this.legRegions.delete(this.legRegions.keys().next().value!);
    this.legRegions.set(key, candidates);
    return candidates;
  }

  safeLeg(start: Vec2i, end: Vec2i, breachTargetId?: number): boolean {
    if (!this.fortifications.length) return true;
    const dx = end.x - start.x;
    const dy = end.y - start.y;
    const d2 = Math.max(1, dx * dx + dy * dy);
    for (const fort of this.possibleForts(start, end)) {
      if (fort.id === breachTargetId) continue;
      // Closest point on the proposed leg, including its endpoints.
      const dot = (fort.x - start.x) * dx + (fort.y - start.y) * dy;
      const inside = (fort.x - start.x) ** 2 + (fort.y - start.y) ** 2 < fort.radius ** 2;
      if (inside) {
        if (dot > 0 || (dx === 0 && dy === 0)) return false;
        continue;
      }
      const t = Math.max(0, Math.min(1000, Math.trunc(1000 * dot / d2)));
      const x = start.x + Math.trunc(dx * t / 1000) - fort.x;
      const y = start.y + Math.trunc(dy * t / 1000) - fort.y;
      if (x * x + y * y < fort.radius * fort.radius) return false;
    }
    return true;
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
      if (d2 < 9) continue;
      const seen = this.lastSeen[i]!;
      const ordered = this.lastOrdered[i]!;
      const fresh = seen < 0 ? 200_000 : Math.min(6000, view.tick - seen);
      const retry = ordered < 0 ? 0 : Math.max(0, 2400 - (view.tick - ordered)) * 160;
      const bearing = Math.trunc((dx * headingX + dy * headingY) / scale);
      const score = fresh - retry - d2 + 14 * bearing;
      if (score > bestScore && this.safeLeg(scout, point)) { best = i; bestScore = score; }
    }
    if (best >= 0) return { sector: best, point: this.sectors[best]! };
  }

  recordDestination(sector: number, tick: number): void {
    this.lastOrdered[sector] = tick;
  }
}

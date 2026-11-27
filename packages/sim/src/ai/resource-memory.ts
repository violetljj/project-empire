import { GAIA_PLAYER_ID, type EntityDef, type PlayerView, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { entitiesById, type ResourceInterests } from './ai-context.js';
import { SightGrid } from './sight-grid.js';

function unchanged(a: VisibleEntityView, b: VisibleEntityView): boolean {
  return a.defId === b.defId && a.ownerId === b.ownerId && a.x === b.x && a.y === b.y &&
    a.hp === b.hp && a.maxHp === b.maxHp && a.action === b.action && a.resourceRemaining === b.resourceRemaining &&
    a.constructionProgress === b.constructionProgress && a.sacredOwnerId === b.sacredOwnerId &&
    a.sacredCaptureProgress === b.sacredCaptureProgress && a.waystationOwnerId === b.waystationOwnerId &&
    a.waystationCaptureProgress === b.waystationCaptureProgress && a.tradeCargoResource === b.tradeCargoResource;
}

type Interest = keyof ResourceInterests;
interface Deposit { report: VisibleEntityView; interests: readonly Interest[] }

/** PlayerView reports gatherables on explored tiles. A mobile animal must be
 * seen now; a stationary deposit can only be remembered as last observed. */
export class ResourceMemory {
  private deposits: Deposit[] = [];
  private nextDeposits: Deposit[] = [];
  private readonly sight = new SightGrid();
  private readonly roles = new WeakMap<EntityDef, readonly Interest[]>();
  private initialized = false;
  interests: ResourceInterests = { fish: [], animals: [], sacred: [] };

  private interestsFor(def: EntityDef): readonly Interest[] {
    const cached = this.roles.get(def);
    if (cached) return cached;
    const roles: Interest[] = [];
    if (def.tags.includes('fish')) roles.push('fish');
    if (def.wildlifeBehavior || def.tags.includes('herdable')) roles.push('animals');
    if (def.tags.includes('relic') || def.tags.includes('sacred_site')) roles.push('sacred');
    this.roles.set(def, roles);
    return roles;
  }

  observe(view: PlayerView, defs: ReadonlyMap<string, EntityDef>): VisibleEntityView[] {
    const { sight } = this;
    // On handoff, PlayerView includes the terrain resources the human already explored.
    // After this one seed, only revisiting a site can update what we remember there.
    const takeover = !this.initialized && view.tick > 0;
    this.initialized = true;
    sight.begin(view.mapWidth, view.mapHeight);
    const own = entitiesById(view.ownEntities);
    const staleGrid = view.tick > 0 && view.tick % 2 === 0;
    for (const e of own) {
      const d = defs.get(e.defId);
      if (!d || d.visionRadiusTiles <= 0 || e.action === 'dead') continue;
      // The engine initializes sight at tick zero and refreshes after every even
      // simulation step. On intervening views a mobile eye may have crossed a tile edge.
      const mobile = d.locomotion || d.tags.includes('herdable');
      const radius = d.visionRadiusTiles - (staleGrid && mobile ? 2 : 0);
      if (radius >= 0) sight.paint(milliToTile(e.x), milliToTile(e.y), radius);
    }
    const reports = entitiesById(view.visibleResources);
    const old = this.deposits, next = this.nextDeposits, result: VisibleEntityView[] = [];
    const interests: Record<Interest, VisibleEntityView[]> = { fish: [], animals: [], sacred: [] };
    next.length = 0;
    // The report and remembered lists are merged in ID order, so ownership can
    // be checked with one forward cursor as sheep and other nodes change hands.
    let owned = 0, ownedId = own[0]?.id ?? Infinity;
    const owns = (id: number) => {
      while (ownedId < id) ownedId = own[++owned]?.id ?? Infinity;
      return ownedId === id;
    };
    const remember = (record: Deposit) => {
      next.push(record);
      result.push(record.report);
      if (record.interests.length) for (const kind of record.interests) interests[kind].push(record.report);
    };
    const retain = (last: Deposit) => {
      if (!sight.sees(last.report) && !owns(last.report.id)) remember(last);
    };
    let i = 0;
    for (const e of reports) {
      // Most neighbouring entries are the same immutable view objects.
      const cached = old[i];
      if (cached?.report === e) {
        i++;
        if (!owns(e.id)) remember(cached);
        continue;
      }
      while (i < old.length && old[i]!.report.id < e.id) retain(old[i++]!);
      const previous = old[i]?.report.id === e.id ? old[i++] : undefined;
      if (previous?.report === e) {
        if (!owns(e.id)) remember(previous);
        continue;
      }
      const neutral = e.ownerId === GAIA_PLAYER_ID;
      const visible = sight.sees(e);
      // Explored deposits account for the bulk of reports. Skip those outside
      // sight before resolving their type. Relics carry no resource stock.
      if (!takeover && neutral && !visible && e.resourceRemaining !== undefined) {
        if (previous) retain(previous);
        continue;
      }
      if (owns(e.id)) continue;
      const def = defs.get(e.defId);
      const deposit = neutral && def?.resourceNode;
      const stationary = deposit && !def.locomotion && !def.wildlifeBehavior &&
        !def.tags.includes('herdable') && !def.tags.includes('huntable');
      if ((def?.wildlifeBehavior && !visible) ||
          (deposit && ((e.resourceRemaining ?? 0) <= 0 || (!visible && !(takeover && stationary))))) {
        if (previous) retain(previous);
        continue;
      }
      if (stationary) {
        remember(previous && unchanged(previous.report, e) ? previous : {
          report: Object.isFrozen(e) ? e : Object.freeze({ ...e }),
          interests: this.interestsFor(def),
        });
      } else {
        if (previous) next.push(previous);
        result.push(e);
        if (def) for (const kind of this.interestsFor(def)) interests[kind].push(e);
      }
    }
    while (i < old.length) retain(old[i++]!);
    this.nextDeposits = old;
    this.deposits = next;
    this.interests = interests;
    return result;
  }
}

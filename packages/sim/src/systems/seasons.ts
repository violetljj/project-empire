import { MILLI_TILE, PassabilityDomain, SEASON_ORDER, SIM_TPS, type EntityDef, type PlayerId, type Vec2i } from '@empire/contracts';
import { milliToTile, SpatialHashGrid, tileToMilliCenter, type StateHasher } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { cancelMarch } from '../engine/unit-orders.js';
import { clearSweep, exitPoint, standingPoint, type TravelProfile } from '../nav/clearance.js';
import type { SimEntity } from '../types.js';

const SEASON_TICKS = 4 * 60 * SIM_TPS;
const FREEZE_START = SEASON_TICKS * 15 / 100;
const FREEZE_END = SEASON_TICKS * 90 / 100;
const SHELTER_RADIUS = 10 * MILLI_TILE;
const distanceSq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

type ThawGuest = { entity: SimEntity; profile: TravelProfile; onIce: boolean };
type ShelterIndex = { grid: SpatialHashGrid; neighborhoods: Map<number, number[]> };
type Occupant = { entity: SimEntity; radius: number };

function relocate(engine: SimEngine, entity: SimEntity, point: Vec2i): void {
  entity.x = point.x;
  entity.y = point.y;
  entity.z = (engine.map.elevation[engine.nav.index(milliToTile(point.x), milliToTile(point.y))] ?? 1) * 750;
  for (const id of entity.garrisonedIds) {
    const passenger = engine.entities.get(id);
    if (passenger) { passenger.x = entity.x; passenger.y = entity.y; passenger.z = entity.z; }
  }
}

function stopRoute(state: EngineState, entity: SimEntity): void {
  cancelMarch(state, entity);
  entity.waypoints = [];
  if (entity.action === 'moving') entity.action = 'idle';
}

const neighbors = [[0, -1], [-1, 0], [1, 0], [0, 1]] as const;

/** Search the ship's own inlet, so a nearby lake across dry land is never an escape. */
function nearestOpenWater(engine: SimEngine, ship: SimEntity, p: TravelProfile, occupants: Occupant[]): Vec2i | undefined {
  const { nav } = engine;
  const sx = milliToTile(ship.x), sy = milliToTile(ship.y);
  const frontier = [nav.index(sx, sy)], seen = new Set(frontier);
  let best: Vec2i | undefined, bestTile = Infinity, bestSq = (3 * MILLI_TILE) ** 2;
  for (let i = 0; i < frontier.length; i++) {
    const tile = frontier[i]!, x = tile % nav.width, y = Math.floor(tile / nav.width);
    if (!nav.isWinterIce(tile) && engine.map.terrain[tile] === 'deep_water') {
      const point = standingPoint(nav, { x: tileToMilliCenter(x), y: tileToMilliCenter(y) }, p);
      if (point) {
        const sq = distanceSq(ship, point);
        if ((sq < bestSq || sq === bestSq && tile < bestTile) && occupants.every(other => other.entity === ship ||
            distanceSq(other.entity, point) >= (p.radius + other.radius) ** 2)) {
          best = point; bestSq = sq; bestTile = tile;
        }
      }
    }
    for (const [dx, dy] of neighbors) {
      const nx = x + dx, ny = y + dy;
      if (!nav.inBounds(nx, ny) || Math.abs(nx - sx) > 3 || Math.abs(ny - sy) > 3) continue;
      const next = nav.index(nx, ny);
      if (seen.has(next)) continue;
      seen.add(next);
      const mask = nav.isWinterIce(next) ? PassabilityDomain.LAND : p.mask;
      if (nav.isWalkable(nx, ny, mask, p.team)) frontier.push(next);
    }
  }
  return best;
}

function freeze(engine: SimEngine, state: EngineState): void {
  const { nav } = engine;
  nav.setWinterFreeze(true);
  const occupants: Occupant[] = [];
  const ships: Occupant[] = [];
  for (const entity of engine.entities.roster.mobile) {
    if (entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
    const { passabilityMask: mask, radiusMilli } = engine.getDefForEntity(entity).footprint;
    if (mask & PassabilityDomain.AIR) continue;
    const occupant = { entity, radius: radiusMilli ?? 300 };
    occupants.push(occupant);
    if ((mask & PassabilityDomain.WATER) && !(mask & PassabilityDomain.LAND) &&
        touchesIce(engine, entity, occupant.radius)) ships.push(occupant);
  }
  // Roster order is entity ID order. Later ships see the berths already taken this transition.
  for (const { entity, radius } of ships) {
    const profile = { radius, mask: engine.getDefForEntity(entity).footprint.passabilityMask,
      team: engine.players.get(entity.ownerId)?.team };
    const water = nearestOpenWater(engine, entity, profile, occupants);
    stopRoute(state, entity);
    if (water) relocate(engine, entity, water);
    else entity.frozenLocked = true;
  }
}

/** Catch an ice crossing under a unit's footprint as well as under its center. */
function touchesIce(engine: SimEngine, entity: SimEntity, radius: number): boolean {
  const { nav } = engine;
  const left = Math.max(0, milliToTile(entity.x - radius));
  const right = Math.min(nav.width - 1, milliToTile(entity.x + radius));
  const top = Math.max(0, milliToTile(entity.y - radius));
  const bottom = Math.min(nav.height - 1, milliToTile(entity.y + radius));
  for (let y = top; y <= bottom; y++) {
    for (let x = left; x <= right; x++) {
      if (!nav.isWinterIce(nav.index(x, y))) continue;
      const dx = Math.max(x * MILLI_TILE - entity.x, entity.x - (x + 1) * MILLI_TILE, 0);
      const dy = Math.max(y * MILLI_TILE - entity.y, entity.y - (y + 1) * MILLI_TILE, 0);
      if (dx * dx + dy * dy < radius * radius) return true;
    }
  }
  return false;
}

/** exitPoint already scans tile centers map-wide. A crowded shore can still fit a
 * hull between centers, so try the half-tile lattice before giving up on it. */
function crowdedShore(engine: SimEngine, from: Vec2i, profile: TravelProfile,
                      free: (point: Vec2i) => boolean): Vec2i | undefined {
  const { nav } = engine;
  let best: Vec2i | undefined, bestSq = Infinity;
  const point = { x: 0, y: 0 };
  for (point.y = MILLI_TILE / 4; point.y < nav.height * MILLI_TILE; point.y += MILLI_TILE / 2) {
    for (point.x = MILLI_TILE / 4; point.x < nav.width * MILLI_TILE; point.x += MILLI_TILE / 2) {
      const sq = distanceSq(point, from);
      if (sq < bestSq && clearSweep(nav, point, point, profile) && free(point)) {
        best = { ...point };
        bestSq = sq;
      }
    }
  }
  return best;
}

function thaw(engine: SimEngine, state: EngineState): void {
  const occupants: Occupant[] = [];
  const guests: ThawGuest[] = [];
  for (const entity of engine.entities.roster.actors) {
    if (entity.frozenLocked) entity.frozenLocked = undefined;
    if (entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
    const def = engine.getDefForEntity(entity);
    const animal = def.tags.includes('herdable') || def.tags.includes('huntable') || !!def.wildlifeBehavior;
    const relic = def.tags.includes('relic');
    if (!def.locomotion && !animal && !relic) continue;
    const mask = def.locomotion || relic ? def.footprint.passabilityMask : PassabilityDomain.LAND;
    if (mask & PassabilityDomain.AIR) continue;
    const radius = Math.max(animal ? 380 : 0, def.footprint.radiusMilli ?? 300);
    occupants.push({ entity, radius });
    if (!(mask & PassabilityDomain.LAND) || !touchesIce(engine, entity, radius)) continue;
    guests.push({
      entity, profile: { mask, radius, team: engine.players.get(entity.ownerId)?.team },
      onIce: engine.nav.isWinterIce(engine.nav.index(milliToTile(entity.x), milliToTile(entity.y))),
    });
  }
  engine.nav.setWinterFreeze(false);
  for (const { entity, profile, onIce } of guests) {
    if (!onIce && clearSweep(engine.nav, entity, entity, profile)) continue;
    const free = (point: Vec2i) => occupants.every(other => other.entity === entity ||
      distanceSq(point, other.entity) >= (profile.radius + other.radius) ** 2);
    const shore = exitPoint(engine.nav, entity, { ...profile, mask: PassabilityDomain.LAND }, free) ??
      (profile.mask !== PassabilityDomain.LAND ? exitPoint(engine.nav, entity, profile, free) : undefined) ??
      crowdedShore(engine, entity, profile, free);
    if (!shore) continue;
    relocate(engine, entity, shore);
    stopRoute(state, entity);
  }
}

export class SeasonSystem {
  private index = 0;
  private elapsed = 0;
  private frozen = false;
  private shelterVersion = -1;
  private readonly shelters = new Map<PlayerId, ShelterIndex>();

  get season() { return SEASON_ORDER[this.index]!; }
  get farmBonusPct(): number { return this.season === 'autumn' ? 20 : 0; }

  snapshot() {
    return { season: this.season, seasonProgress: this.elapsed / SEASON_TICKS, waterFrozen: this.frozen };
  }

  hash(hasher: StateHasher): void {
    hasher.writeInt(this.index);
    hasher.writeInt(this.elapsed);
    hasher.writeInt(this.frozen ? 1 : 0);
  }

  step(engine: SimEngine, state: EngineState): void {
    const tick = engine.tick;
    const next = Math.floor(tick / SEASON_TICKS) % SEASON_ORDER.length;
    const changed = next !== this.index;
    this.index = next;
    this.elapsed = tick % SEASON_TICKS;
    const season = this.season;
    const frozen = season === 'winter' && this.elapsed >= FREEZE_START && this.elapsed <= FREEZE_END;
    if (frozen !== this.frozen) {
      this.frozen = frozen;
      if (frozen) freeze(engine, state);
      else thaw(engine, state);
    }
    if (changed) state.pendingEvents.push({ type: 'season_changed', tick, season, waterFrozen: frozen });
    if (season !== 'spring' || tick === 0 || tick % 200 !== 0) return;
    for (const node of engine.entities.roster.liveResourcesByType('food')) {
      const amount = node.resourceRemaining ?? 0;
      if (amount <= 0) continue;
      const def = engine.getDefForEntity(node);
      const max = def.resourceNode?.initialAmount ?? 0;
      if (!def.tags.includes('berries') || amount >= max) continue;
      node.resourceRemaining = Math.min(amount + 5, max);
      engine.entities.markStaticResourceChanged(node);
    }
  }

  movementPct(engine: SimEngine, entity: SimEntity, def: EntityDef, influenceBonusPct: number): number {
    const season = this.season;
    if (season === 'summer') return def.tags.includes('cavalry') ? 5 : 0;
    if (season !== 'winter' || def.kind !== 'unit' || influenceBonusPct > 0 ||
        engine.players.get(entity.ownerId)?.archStyle === 'nordic_viking') return 0;
    this.refreshShelters(engine);
    const shelter = this.shelters.get(entity.ownerId);
    if (!shelter) return -8;
    // A query with the same radius as the grid cell has the same nine candidate
    // buckets throughout the cell. Check exact distances against those cached IDs.
    const stride = Math.ceil(engine.nav.width * MILLI_TILE / SHELTER_RADIUS);
    const key = Math.floor(entity.y / SHELTER_RADIUS) * stride + Math.floor(entity.x / SHELTER_RADIUS);
    let nearby = shelter.neighborhoods.get(key);
    if (!nearby) {
      nearby = shelter.grid.queryRadius(entity.x, entity.y, SHELTER_RADIUS);
      shelter.neighborhoods.set(key, nearby);
    }
    for (const id of nearby) if (distanceSq(engine.entities.get(id)!, entity) <= SHELTER_RADIUS ** 2) return 0;
    return -8;
  }

  private refreshShelters(engine: SimEngine): void {
    const version = engine.entities.buildingTopologyVersion;
    if (this.shelterVersion === version) return;
    this.shelterVersion = version;
    for (const shelter of this.shelters.values()) {
      shelter.grid.clear();
      shelter.neighborhoods.clear();
    }
    for (const building of engine.entities.roster.liveBuildings) {
      if (building.action === 'dead' || !building.isComplete) continue;
      const def = engine.getDefForEntity(building);
      if (def.tags.includes('stakes') || (def.tags.includes('wall') && !def.garrison?.capacity)) continue;
      let shelter = this.shelters.get(building.ownerId);
      if (!shelter) {
        shelter = { grid: new SpatialHashGrid(SHELTER_RADIUS), neighborhoods: new Map() };
        this.shelters.set(building.ownerId, shelter);
      }
      shelter.grid.insertOrUpdate(building.id, building.x, building.y);
    }
  }
}

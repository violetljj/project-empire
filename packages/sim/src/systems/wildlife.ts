import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type EntityDef, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import { atan2MilliDeg, cosDegMilli, isqrt, milliToTile, sinDegMilli } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { inBuildingStrikeRange } from '../nav/building-approach.js';
import { clearSweep, exitPoint, type TravelProfile } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import type { SimEntity, SimPlayerState } from '../types.js';

const STEP = 22;
const MIN_GRAZING_RADIUS = 380;
const HOME_RADIUS = 2200;
const CLAIM_RADIUS = 3 * MILLI_TILE;
const CLAIM_RADIUS_SQ = CLAIM_RADIUS ** 2;

const grazingTiles = new WeakMap<SimEngine, { version: number; tiles: ReadonlySet<number> }>();

// Farmers may enter planted ground. Grazing and player-directed herding both skirt it.
function grazingExclusions(engine: SimEngine): ReadonlySet<number> {
  const version = engine.entities.buildingTopologyVersion;
  const cached = grazingTiles.get(engine);
  if (cached?.version === version) return cached.tiles;
  const tiles = new Set<number>();
  for (const e of engine.entities.roster.buildings) {
    if (e.action === 'dead' || e.tileX === undefined || e.tileY === undefined) continue;
    const def = engine.getDefForEntity(e);
    if (def.kind !== 'building' || def.footprint.blocksMovement) continue;
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) tiles.add(engine.nav.index(e.tileX + dx, e.tileY + dy));
    }
  }
  grazingTiles.set(engine, { version, tiles });
  return tiles;
}

interface NearbyUnits {
  units: SimEntity[];
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

function withinUnitBounds(animal: Vec2i, radius: number, nearby: NearbyUnits): boolean {
  return animal.x >= nearby.minX - radius && animal.x <= nearby.maxX + radius &&
    animal.y >= nearby.minY - radius && animal.y <= nearby.maxY + radius;
}

function soleNearbyOwner(animal: SimEntity, nearby: NearbyUnits): PlayerId | undefined {
  if (!withinUnitBounds(animal, CLAIM_RADIUS, nearby)) return;
  let owner: PlayerId | undefined;
  for (const unit of nearby.units) {
    if ((unit.x - animal.x) ** 2 + (unit.y - animal.y) ** 2 > CLAIM_RADIUS_SQ) continue;
    if (owner !== undefined && owner !== unit.ownerId) return;
    owner = unit.ownerId;
  }
  return owner;
}

/** Herdable resources use the same slow gait as grazing; unit definitions use the ordinary march system. */
export function moveHerdables(engine: SimEngine, player: SimPlayerState, ids: readonly EntityId[], target: Vec2i): void {
  let excludedTiles: ReadonlySet<number> | undefined;
  for (const id of new Set(ids)) {
    const animal = engine.entities.get(id);
    if (!animal || animal.ownerId !== player.playerId || animal.action === 'dead' || animal.resourceFelled) continue;
    const def = engine.getDefForEntity(animal);
    if (def.locomotion || !def.tags.includes('herdable')) continue;
    excludedTiles ??= grazingExclusions(engine);
    const ground = { mask: PassabilityDomain.LAND, radius: Math.max(MIN_GRAZING_RADIUS, def.footprint.radiusMilli ?? 0),
      team: player.team, excludedTiles };
    let goal = engine.nav.resolveGoal(target, ground.mask, ground.team);
    if (goal && !clearSweep(engine.nav, goal, goal, ground)) goal = exitPoint(engine.nav, goal, ground) ?? null;
    animal.waypoints = goal ? planRoute(engine.nav, animal, goal, ground) : [];
    animal.action = animal.waypoints.length ? 'moving' : 'idle';
  }
}

function withinPasture(point: Vec2i, home: Vec2i): boolean {
  return (point.x - home.x) ** 2 + (point.y - home.y) ** 2 <= HOME_RADIUS ** 2;
}

function grazeHash(seed: number, id: number, tick: number): number {
  const bits = seed ^ Math.imul(id, 0x9e3779b1) ^ Math.imul(tick, 0x85ebca6b);
  const mixed = Math.imul(bits ^ (bits >>> 16), 0x21f0aaad);
  return (mixed ^ (mixed >>> 15)) >>> 0;
}

const distanceSq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

function nearestUnit(animal: SimEntity, nearby: NearbyUnits, radius: number): SimEntity | undefined {
  if (!withinUnitBounds(animal, radius, nearby)) return;
  let best: SimEntity | undefined;
  let bestDistance = radius * radius;
  for (const unit of nearby.units) {
    const distance = distanceSq(unit, animal);
    if (distance < bestDistance || (distance === bestDistance && (!best || unit.id < best.id))) {
      best = unit;
      bestDistance = distance;
    }
  }
  return best;
}

function stepToward(engine: SimEngine, animal: SimEntity, goal: Vec2i, speed: number, ground: TravelProfile, pasture?: Vec2i): boolean {
  const dx = goal.x - animal.x, dy = goal.y - animal.y;
  const squared = dx * dx + dy * dy;
  const length = isqrt(squared) + 1;
  const next = squared <= speed * speed ? goal : {
    x: animal.x + Math.trunc(dx * speed / length), y: animal.y + Math.trunc(dy * speed / length),
  };
  if ((pasture && !withinPasture(next, pasture)) || !clearSweep(engine.nav, animal, next, ground)) return false;
  animal.facingMilliDeg = atan2MilliDeg(next.y - animal.y, next.x - animal.x);
  animal.x = next.x;
  animal.y = next.y;
  animal.z = engine.map.elevation[milliToTile(next.y) * engine.map.width + milliToTile(next.x)]! * 750;
  animal.action = 'moving';
  return true;
}

function pursue(engine: SimEngine, animal: SimEntity, goal: Vec2i, speed: number, ground: TravelProfile): void {
  if (clearSweep(engine.nav, animal, goal, ground)) {
    animal.waypoints.length = 0;
    stepToward(engine, animal, goal, speed, ground);
    return;
  }
  if (!animal.waypoints.length || engine.tick % 24 === animal.id % 24) {
    animal.waypoints = planRoute(engine.nav, animal, goal, ground);
  }
  const next = animal.waypoints[0];
  if (!next || !stepToward(engine, animal, next, speed, ground)) {
    animal.waypoints.length = 0;
    animal.action = 'idle';
  } else if (animal.x === next.x && animal.y === next.y) animal.waypoints.shift();
}

/** Gaia animals maintain a territory independently of player movement orders. */
function stepTerritory(engine: SimEngine, animal: SimEntity, def: EntityDef, nearby: NearbyUnits, ground: TravelProfile): void {
  const behavior = def.wildlifeBehavior!;
  const home = animal.wildlifeHome ??= { x: animal.x, y: animal.y };
  let target = animal.targetEntityId === undefined ? undefined : engine.entities.get(animal.targetEntityId);
  if (animal.wildlifeEnraged && (!target || target.action === 'dead' || target.garrisonedInId !== undefined ||
      engine.players.get(target.ownerId)?.defeated || distanceSq(home, target) > behavior.leashRadiusMilli ** 2 ||
      distanceSq(home, animal) > behavior.leashRadiusMilli ** 2)) {
    animal.wildlifeEnraged = false;
    animal.targetEntityId = undefined;
    animal.waypoints.length = 0;
    animal.wildlifeReturning = true;
    target = undefined;
  }
  if (animal.wildlifeReturning) {
    pursue(engine, animal, home, behavior.chaseSpeedMilliPerTick, ground);
    if (animal.x === home.x && animal.y === home.y) {
      animal.wildlifeReturning = false;
      animal.action = 'idle';
    }
    return;
  }
  if (!target && behavior.temperament === 'aggressive') {
    target = nearestUnit(animal, nearby, behavior.aggroRadiusMilli);
    if (target) {
      animal.targetEntityId = target.id;
      animal.wildlifeEnraged = true;
    }
  }
  if (!target) return;
  const weapon = def.combat!.weapons[0]!;
  const footprint = engine.getDefForEntity(target).footprint;
  const inRange = footprint.shape === 'grid'
    ? inBuildingStrikeRange(animal, target, footprint, weapon, ground.radius)
    : distanceSq(animal, target) <= (weapon.maxRangeMilli + (footprint.radiusMilli ?? 300)) ** 2;
  if (inRange) {
    animal.waypoints.length = 0;
    animal.action = 'attacking';
    animal.facingMilliDeg = atan2MilliDeg(target.y - animal.y, target.x - animal.x);
  } else {
    pursue(engine, animal, target, behavior.chaseSpeedMilliPerTick, ground);
  }
}

export class WildlifeSystem {
  private readonly grazing = new WeakMap<SimEntity, { home: Vec2i; nextWalk: number }>();

  stepWildlifeSystem(engine: SimEngine, seed: number): void {
    const wildlife = engine.entities.roster.wildlife;
    if (!wildlife.length) return;
    const claimed = new Set<number>();
    const nearby: NearbyUnits = { units: [], minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
    let excludedTiles: ReadonlySet<number> | undefined;
    for (const e of engine.entities.roster.units) {
      if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
      if (e.gatherTargetId !== undefined) claimed.add(e.gatherTargetId);
      if (e.ownerId !== GAIA_PLAYER_ID && e.hp > 0 && !engine.players.get(e.ownerId)?.defeated) {
        const def = engine.getDefForEntity(e);
        if (def.kind === 'unit' && !def.tags.includes('herdable') && (def.footprint.passabilityMask & PassabilityDomain.LAND)) {
          nearby.units.push(e);
          nearby.minX = Math.min(nearby.minX, e.x);
          nearby.maxX = Math.max(nearby.maxX, e.x);
          nearby.minY = Math.min(nearby.minY, e.y);
          nearby.maxY = Math.max(nearby.maxY, e.y);
        }
      }
    }
    for (const animal of wildlife) {
      if (animal.action === 'dead' || animal.resourceRemaining === 0) continue;
      const def = engine.getDefForEntity(animal);
      const behavior = def.wildlifeBehavior;
      const herdable = def.tags.includes('herdable');
      if (!herdable && (animal.ownerId !== GAIA_PLAYER_ID || (!behavior && !def.tags.includes('huntable')))) continue;
      const owner = herdable && !animal.resourceFelled ? soleNearbyOwner(animal, nearby) : undefined;
      if (owner !== undefined && owner !== animal.ownerId) {
        animal.ownerId = owner;
        animal.waypoints.length = 0;
        animal.action = 'idle';
      }
      const territorial = behavior?.temperament === 'aggressive' || behavior?.temperament === 'retaliatory';
      if (animal.resourceFelled || (!territorial && claimed.has(animal.id))) {
        animal.waypoints.length = 0;
        if (animal.action === 'moving') animal.action = 'idle';
        continue;
      }

      const wild = animal.ownerId === GAIA_PLAYER_ID;
      if (!wild && (def.locomotion || !animal.waypoints.length)) continue;
      excludedTiles ??= grazingExclusions(engine);
      const ground = { mask: PassabilityDomain.LAND, radius: Math.max(MIN_GRAZING_RADIUS, def.footprint.radiusMilli ?? 0),
        team: engine.players.get(animal.ownerId)?.team, excludedTiles };
      if (territorial && wild) {
        stepTerritory(engine, animal, def, nearby, ground);
        continue;
      }
      if (wild && behavior?.temperament === 'timid') {
        const threat = nearestUnit(animal, nearby, behavior.aggroRadiusMilli);
        if (threat) {
          const direction = animal.x === threat.x && animal.y === threat.y ? animal.id % 360 :
            Math.trunc(atan2MilliDeg(animal.y - threat.y, animal.x - threat.x) / 1000);
          animal.waypoints.length = 0;
          animal.action = 'idle';
          for (const offset of [0, 45, -45, 90, -90]) {
            const angle = direction + offset;
            const goal = { x: animal.x + cosDegMilli(angle), y: animal.y + sinDegMilli(angle) };
            if (stepToward(engine, animal, goal, behavior.chaseSpeedMilliPerTick, ground)) break;
          }
          // Resume grazing where the herd settled, so scouts can push deer to a new pasture.
          this.grazing.delete(animal);
          continue;
        }
      }
      let state = wild ? this.grazing.get(animal) : undefined;
      if (wild && !state) {
        state = { home: { x: animal.x, y: animal.y }, nextWalk: engine.tick + grazeHash(seed, animal.id, 0) % 12 };
        this.grazing.set(animal, state);
      }
      if (state && engine.tick >= state.nextWalk) {
        const roll = grazeHash(seed, animal.id, engine.tick);
        state.nextWalk = engine.tick + 80 + (roll >>> 16) % 61;
        const stride = 800 + (roll >>> 8) % 801;
        for (let turn = 0; turn < 360; turn += 45) {
          const angle = (roll % 360) + turn;
          const goal = {
            x: animal.x + Math.round(stride * cosDegMilli(angle) / MILLI_TILE),
            y: animal.y + Math.round(stride * sinDegMilli(angle) / MILLI_TILE),
          };
          if (!withinPasture(goal, state.home)) continue;
          if (!clearSweep(engine.nav, animal, goal, ground)) continue;
          animal.waypoints = [goal];
          break;
        }
      }

      const goal = animal.waypoints[0];
      if (!goal) continue;
      // A foundation can block grass that was clear when this leg began.
      if (!stepToward(engine, animal, goal, STEP, ground, state?.home)) {
        animal.waypoints.length = 0;
        animal.action = 'idle';
        continue;
      }
      if (animal.x === goal.x && animal.y === goal.y) animal.waypoints.shift();
      animal.action = animal.waypoints.length ? 'moving' : 'idle';
    }
  }
}

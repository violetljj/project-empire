import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type EntityDef, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import { atan2MilliDeg, cosDegMilli, isqrt, milliToTile, sinDegMilli } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { inBuildingStrikeRange } from '../nav/building-approach.js';
import { clearSweep, exitPoint, type TravelProfile } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { WildlifeNeighbors } from './wildlife-neighbors.js';

const STEP = 22;
const MIN_GRAZING_RADIUS = 380;
const HOME_RADIUS = 2200;
const CLAIM_RADIUS = 3 * MILLI_TILE;
const CLAIM_RADIUS_SQ = CLAIM_RADIUS ** 2;
const WILDLIFE_GAP = 140;
const CARCASS_GAP = 60;
const UNIT_GAP = 60;
const SEPARATION_PUSH = 18;
const HERD_RING_SPACING = 940;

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
  radii: number[];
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

/** Deterministic non-overlapping flock slot offset around a herd target. */
function herdSlotOffset(index: number, count: number): Vec2i {
  if (count <= 1) return { x: 0, y: 0 };
  if (count <= 4) {
    const radius = 680;
    const angle = Math.trunc(360 * index / count) + 20;
    return {
      x: Math.round(radius * cosDegMilli(angle) / MILLI_TILE),
      y: Math.round(radius * sinDegMilli(angle) / MILLI_TILE),
    };
  }
  if (index === 0) return { x: 0, y: 0 };
  let ring = 1;
  let remaining = index - 1;
  while (remaining >= ring * 6) {
    remaining -= ring * 6;
    ring++;
  }
  const slotsInRing = ring * 6;
  const radius = ring * HERD_RING_SPACING;
  const angle = Math.trunc(360 * remaining / slotsInRing) + (ring % 2 ? 15 : 0);
  return {
    x: Math.round(radius * cosDegMilli(angle) / MILLI_TILE),
    y: Math.round(radius * sinDegMilli(angle) / MILLI_TILE),
  };
}

/** Herdable resources use the same slow gait as grazing; unit definitions use the ordinary march system. */
export function moveHerdables(engine: SimEngine, player: SimPlayerState, ids: readonly EntityId[], target: Vec2i): void {
  let excludedTiles: ReadonlySet<number> | undefined;
  const herd: { animal: SimEntity; ground: TravelProfile }[] = [];
  for (const id of new Set(ids)) {
    const animal = engine.entities.get(id);
    if (!animal || animal.ownerId !== player.playerId || animal.action === 'dead' || animal.resourceFelled) continue;
    const def = engine.getDefForEntity(animal);
    if (def.locomotion || !def.tags.includes('herdable')) continue;
    excludedTiles ??= grazingExclusions(engine);
    const ground: TravelProfile = {
      mask: PassabilityDomain.LAND,
      radius: Math.max(MIN_GRAZING_RADIUS, def.footprint.radiusMilli ?? 0),
      team: player.team,
      excludedTiles,
    };
    herd.push({ animal, ground });
  }
  if (!herd.length) return;
  herd.sort((a, b) => a.animal.id - b.animal.id);
  const count = herd.length;
  for (let i = 0; i < count; i++) {
    const { animal, ground } = herd[i]!;
    let base = engine.nav.resolveGoal(target, ground.mask, ground.team);
    if (base && !clearSweep(engine.nav, base, base, ground)) base = exitPoint(engine.nav, base, ground) ?? null;
    let goal = base;
    if (base && count > 1) {
      const offset = herdSlotOffset(i, count);
      const radius = isqrt(offset.x * offset.x + offset.y * offset.y);
      const baseAngle = radius > 0 ? Math.trunc(atan2MilliDeg(offset.y, offset.x) / 1000) : 0;
      let chosen: Vec2i | null = null;
      const turns = radius > 0 ? [0, 30, -30, 60, -60, 120, -120, 180] : [0];
      for (const turn of turns) {
        const angle = baseAngle + turn;
        const candidate = radius > 0
          ? {
            x: base.x + Math.round(radius * cosDegMilli(angle) / MILLI_TILE),
            y: base.y + Math.round(radius * sinDegMilli(angle) / MILLI_TILE),
          }
          : base;
        if (clearSweep(engine.nav, candidate, candidate, ground)) {
          chosen = candidate;
          break;
        }
      }
      goal = chosen ?? base;
    }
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

interface LiveAnimal {
  animal: SimEntity;
  def: EntityDef;
  herdable: boolean;
  radius: number;
  ground: TravelProfile;
  startX: number;
  startY: number;
  movable: boolean;
  pasture?: Vec2i;
}

function animalOverlap(
  point: Vec2i,
  selfId: EntityId,
  selfRadius: number,
  live: readonly LiveAnimal[],
  extraGap: number,
): boolean {
  for (const other of live) {
    if (other.animal.id === selfId) continue;
    const gap = other.animal.resourceFelled ? CARCASS_GAP : extraGap;
    const limitSq = (selfRadius + other.radius + gap) ** 2;
    if (distanceSq(point, other.animal) < limitSq) return true;
    const otherGoal = other.animal.waypoints[0];
    if (otherGoal && distanceSq(point, otherGoal) < limitSq) return true;
  }
  return false;
}

function separateWildlife(engine: SimEngine, live: readonly LiveAnimal[], nearby: NearbyUnits, neighbors: WildlifeNeighbors): void {
  neighbors.prepare(live);
  for (let i = 0; i < live.length; i++) {
    const entry = live[i]!;
    if (!entry.movable) continue;
    const a = entry.animal;
    if (a.action === 'attacking') continue;
    let rx = 0;
    let ry = 0;
    for (const j of neighbors.candidates(i)) {
      const other = live[j]!;
      const b = other.animal;
      const gap = b.resourceFelled ? CARCASS_GAP : WILDLIFE_GAP;
      const minDist = entry.radius + other.radius + gap;
      let dx = a.x - b.x;
      let dy = a.y - b.y;
      const sq = dx * dx + dy * dy;
      if (sq >= minDist * minDist) continue;
      let dist = isqrt(sq);
      const overlap = minDist - dist;
      const share = other.movable ? Math.ceil((overlap + 2) / 2) : overlap + 2;
      if (dist === 0) {
        const angle = (Math.imul(a.id, 137) + Math.imul(b.id, 31)) % 360;
        dx = cosDegMilli(angle);
        dy = sinDegMilli(angle);
        if (!dx && !dy) dx = a.id < b.id ? MILLI_TILE : -MILLI_TILE;
        dist = isqrt(dx * dx + dy * dy) || 1;
      }
      rx += Math.sign(dx) * Math.round(Math.abs(dx) * share / dist);
      ry += Math.sign(dy) * Math.round(Math.abs(dy) * share / dist);
    }
    if (withinUnitBounds(a, entry.radius + 600, nearby)) {
      for (let j = 0; j < nearby.units.length; j++) {
        const unit = nearby.units[j]!;
        if (a.targetEntityId === unit.id) continue;
        const unitRadius = nearby.radii[j]!;
        const minDist = entry.radius + unitRadius + UNIT_GAP;
        let dx = a.x - unit.x;
        let dy = a.y - unit.y;
        const sq = dx * dx + dy * dy;
        if (sq >= minDist * minDist) continue;
        let dist = isqrt(sq);
        const push = minDist - dist + 2;
        if (dist === 0) {
          const angle = Math.imul(a.id, 137) % 360;
          dx = cosDegMilli(angle);
          dy = sinDegMilli(angle);
          if (!dx && !dy) dx = MILLI_TILE;
          dist = isqrt(dx * dx + dy * dy) || 1;
        }
        rx += Math.sign(dx) * Math.round(Math.abs(dx) * push / dist);
        ry += Math.sign(dy) * Math.round(Math.abs(dy) * push / dist);
      }
    }
    if (!rx && !ry) continue;
    const rSq = rx * rx + ry * ry;
    if (rSq > SEPARATION_PUSH * SEPARATION_PUSH) {
      const len = isqrt(rSq - 1) + 1;
      rx = Math.trunc(rx * SEPARATION_PUSH / len);
      ry = Math.trunc(ry * SEPARATION_PUSH / len);
    }
    if (!rx && !ry) continue;
    const shifts: readonly Vec2i[] = [
      { x: rx, y: ry },
      { x: -ry, y: rx },
      { x: ry, y: -rx },
    ];
    for (const shift of shifts) {
      let nextX = a.x + shift.x;
      let nextY = a.y + shift.y;
      if (entry.pasture) {
        const sdx = nextX - entry.startX;
        const sdy = nextY - entry.startY;
        const stepSq = sdx * sdx + sdy * sdy;
        if (stepSq > STEP * STEP) {
          const stepLen = isqrt(stepSq - 1) + 1;
          nextX = entry.startX + Math.trunc(sdx * STEP / stepLen);
          nextY = entry.startY + Math.trunc(sdy * STEP / stepLen);
        }
        if (nextX === a.x && nextY === a.y) continue;
        if (!withinPasture({ x: nextX, y: nextY }, entry.pasture)) continue;
      }
      const next = { x: nextX, y: nextY };
      if (!clearSweep(engine.nav, a, next, entry.ground)) continue;
      a.x = nextX;
      a.y = nextY;
      a.z = engine.map.elevation[milliToTile(nextY) * engine.map.width + milliToTile(nextX)]! * 750;
      // Later bodies respond to this new position in the same tick.
      if (neighbors.moved(i, a)) neighbors.rebuild(live);
      break;
    }
  }
}

export class WildlifeSystem {
  private readonly grazing = new WeakMap<SimEntity, { home: Vec2i; nextWalk: number }>();
  private readonly neighbors = new WildlifeNeighbors(Math.max(WILDLIFE_GAP, CARCASS_GAP));
  private readonly liveAnimals: LiveAnimal[] = [];

  stepWildlifeSystem(engine: SimEngine, seed: number): void {
    const wildlife = engine.entities.roster.wildlife;
    if (!wildlife.length) return;
    const claimed = new Set<number>();
    const nearby: NearbyUnits = { units: [], radii: [], minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
    let excludedTiles: ReadonlySet<number> | undefined;
    for (const e of engine.entities.roster.units) {
      if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
      if (e.gatherTargetId !== undefined) claimed.add(e.gatherTargetId);
      if (e.ownerId !== GAIA_PLAYER_ID && e.hp > 0 && !engine.players.get(e.ownerId)?.defeated) {
        const def = engine.getDefForEntity(e);
        if (def.kind === 'unit' && !def.tags.includes('herdable') && (def.footprint.passabilityMask & PassabilityDomain.LAND)) {
          nearby.units.push(e);
          nearby.radii.push(def.footprint.radiusMilli ?? 300);
          nearby.minX = Math.min(nearby.minX, e.x);
          nearby.maxX = Math.max(nearby.maxX, e.x);
          nearby.minY = Math.min(nearby.minY, e.y);
          nearby.maxY = Math.max(nearby.maxY, e.y);
        }
      }
    }
    const liveAnimals = this.liveAnimals;
    let count = 0;
    for (const animal of wildlife) {
      if (animal.action === 'dead' || animal.resourceRemaining === 0) continue;
      const def = engine.getDefForEntity(animal);
      const behavior = def.wildlifeBehavior;
      const herdable = def.tags.includes('herdable');
      if (!herdable && (animal.ownerId !== GAIA_PLAYER_ID || (!behavior && !def.tags.includes('huntable')))) continue;
      excludedTiles ??= grazingExclusions(engine);
      const radius = def.footprint.radiusMilli ?? 300;
      const entry = liveAnimals[count++] ??= {
        animal, def, herdable, radius, startX: 0, startY: 0, movable: false,
        ground: { mask: PassabilityDomain.LAND, radius: 0 },
      };
      entry.animal = animal;
      entry.def = def;
      entry.herdable = herdable;
      entry.radius = radius;
      entry.startX = animal.x;
      entry.startY = animal.y;
      entry.movable = false;
      entry.pasture = undefined;
      entry.ground.radius = Math.max(MIN_GRAZING_RADIUS, radius);
      entry.ground.team = engine.players.get(animal.ownerId)?.team;
      entry.ground.excludedTiles = excludedTiles;
    }
    liveAnimals.length = count;
    for (const entry of liveAnimals) {
      const { animal, def, herdable } = entry;
      const behavior = def.wildlifeBehavior;
      const owner = herdable && !animal.resourceFelled ? soleNearbyOwner(animal, nearby) : undefined;
      if (owner !== undefined && owner !== animal.ownerId) {
        animal.ownerId = owner;
        animal.waypoints.length = 0;
        animal.action = 'idle';
        entry.ground.team = engine.players.get(owner)?.team;
      }
      const territorial = behavior?.temperament === 'aggressive' || behavior?.temperament === 'retaliatory';
      if (animal.resourceFelled || (!territorial && claimed.has(animal.id))) {
        animal.waypoints.length = 0;
        if (animal.action === 'moving') animal.action = 'idle';
        continue;
      }

      const wild = animal.ownerId === GAIA_PLAYER_ID;
      entry.movable = !def.locomotion;
      const ground = entry.ground;
      if (!wild && (def.locomotion || !animal.waypoints.length)) continue;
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
      if (state) entry.pasture = state.home;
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
          if (animalOverlap(goal, animal.id, entry.radius, liveAnimals, WILDLIFE_GAP + 20)) continue;
          animal.waypoints = [goal];
          break;
        }
      }

      const goal = animal.waypoints[0];
      if (!goal) continue;
      // Stop cleanly if another flockmate settled onto this grazing spot.
      if (state && animal.waypoints.length === 1 &&
          distanceSq(animal, goal) <= (entry.radius * 2 + 260) ** 2 &&
          animalOverlap(goal, animal.id, entry.radius, liveAnimals, WILDLIFE_GAP - 20)) {
        animal.waypoints.length = 0;
        animal.action = 'idle';
        continue;
      }
      // A foundation can block grass that was clear when this leg began.
      if (!stepToward(engine, animal, goal, STEP, ground, state?.home)) {
        animal.waypoints.length = 0;
        animal.action = 'idle';
        continue;
      }
      if (animal.x === goal.x && animal.y === goal.y) animal.waypoints.shift();
      animal.action = animal.waypoints.length ? 'moving' : 'idle';
    }
    separateWildlife(engine, liveAnimals, nearby, this.neighbors);
  }
}

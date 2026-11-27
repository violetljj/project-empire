import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import { atan2MilliDeg, cosDegMilli, isqrt, milliToTile, sinDegMilli } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep, exitPoint } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import type { SimEntity, SimPlayerState } from '../types.js';

const STEP = 22;
const MIN_GRAZING_RADIUS = 380;
const HOME_RADIUS = 2200;
const CLAIM_RADIUS_SQ = (3 * MILLI_TILE) ** 2;

// Farmers may enter planted ground. Grazing and player-directed herding both skirt it.
function grazingExclusions(engine: SimEngine): Set<number> {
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
  return tiles;
}

function soleNearbyOwner(animal: SimEntity, units: readonly SimEntity[]): PlayerId | undefined {
  let owner: PlayerId | undefined;
  for (const unit of units) {
    if ((unit.x - animal.x) ** 2 + (unit.y - animal.y) ** 2 > CLAIM_RADIUS_SQ) continue;
    if (owner !== undefined && owner !== unit.ownerId) return;
    owner = unit.ownerId;
  }
  return owner;
}

/** Herdable resources use the same slow gait as grazing; unit definitions use the ordinary march system. */
export function moveHerdables(engine: SimEngine, player: SimPlayerState, ids: readonly EntityId[], target: Vec2i): void {
  let excludedTiles: Set<number> | undefined;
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

export class WildlifeSystem {
  private readonly grazing = new WeakMap<SimEntity, { home: Vec2i; nextWalk: number }>();

  stepWildlifeSystem(engine: SimEngine, seed: number): void {
    const claimed = new Set<number>();
    const units: SimEntity[] = [];
    let excludedTiles: Set<number> | undefined;
    for (const e of engine.entities.roster.units) {
      if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
      if (e.gatherTargetId !== undefined) claimed.add(e.gatherTargetId);
      if (e.ownerId !== GAIA_PLAYER_ID && e.hp > 0 && !engine.players.get(e.ownerId)?.defeated) {
        const def = engine.getDefForEntity(e);
        if (def.kind === 'unit' && !def.tags.includes('herdable')) units.push(e);
      }
    }
    for (const animal of engine.entities.roster.wildlife) {
      if (animal.action === 'dead' || (animal.resourceRemaining ?? 0) <= 0) continue;
      const def = engine.getDefForEntity(animal);
      const herdable = def.tags.includes('herdable');
      if (!herdable && (animal.ownerId !== GAIA_PLAYER_ID || !def.tags.includes('huntable'))) continue;
      const owner = herdable && !animal.resourceFelled ? soleNearbyOwner(animal, units) : undefined;
      if (owner !== undefined && owner !== animal.ownerId) {
        animal.ownerId = owner;
        animal.waypoints.length = 0;
        animal.action = 'idle';
      }
      if (animal.resourceFelled || claimed.has(animal.id)) {
        animal.waypoints.length = 0;
        if (animal.action === 'moving') animal.action = 'idle';
        continue;
      }

      const wild = animal.ownerId === GAIA_PLAYER_ID;
      if (!wild && (def.locomotion || !animal.waypoints.length)) continue;
      excludedTiles ??= grazingExclusions(engine);
      const ground = { mask: PassabilityDomain.LAND, radius: Math.max(MIN_GRAZING_RADIUS, def.footprint.radiusMilli ?? 0),
        team: engine.players.get(animal.ownerId)?.team, excludedTiles };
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
      const dx = goal.x - animal.x, dy = goal.y - animal.y;
      const squared = dx * dx + dy * dy;
      const arrived = squared <= STEP * STEP;
      const length = isqrt(squared) + 1;
      const next = arrived ? goal : {
        x: animal.x + Math.trunc(dx * STEP / length),
        y: animal.y + Math.trunc(dy * STEP / length),
      };
      // A foundation can block grass that was clear when this leg began.
      if ((state && !withinPasture(next, state.home)) || !clearSweep(engine.nav, animal, next, ground)) {
        animal.waypoints.length = 0;
        animal.action = 'idle';
        continue;
      }
      animal.facingMilliDeg = atan2MilliDeg(next.y - animal.y, next.x - animal.x);
      animal.x = next.x;
      animal.y = next.y;
      animal.z = engine.map.elevation[milliToTile(next.y) * engine.map.width + milliToTile(next.x)]! * 750;
      if (arrived) animal.waypoints.shift();
      animal.action = animal.waypoints.length ? 'moving' : 'idle';
    }
  }
}

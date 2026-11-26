import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type Vec2i } from '@empire/contracts';
import { atan2MilliDeg, cosDegMilli, isqrt, milliToTile, sinDegMilli } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep } from '../nav/clearance.js';
import type { SimEntity } from '../types.js';

const STEP = 22;
const HOME_RADIUS = 2200;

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
    for (const e of engine.entities.values()) {
      if (e.action !== 'dead' && e.gatherTargetId !== undefined) claimed.add(e.gatherTargetId);
    }
    // All claims are known before any animal moves; animals never read each other's positions.
    for (const animal of engine.entities.values()) {
      if (animal.ownerId !== GAIA_PLAYER_ID || animal.action === 'dead' || (animal.resourceRemaining ?? 0) <= 0) continue;
      const def = engine.getDefForEntity(animal);
      if (!def.tags.includes('herdable') && !def.tags.includes('huntable')) continue;
      if (animal.resourceFelled || claimed.has(animal.id)) {
        animal.waypoints.length = 0;
        if (animal.action === 'moving') animal.action = 'idle';
        continue;
      }

      let state = this.grazing.get(animal);
      if (!state) {
        state = { home: { x: animal.x, y: animal.y }, nextWalk: engine.tick + grazeHash(seed, animal.id, 0) % 12 };
        this.grazing.set(animal, state);
      }
      const ground = { mask: PassabilityDomain.LAND, radius: def.footprint.radiusMilli ?? 0 };
      if (engine.tick >= state.nextWalk) {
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
      if (!withinPasture(next, state.home) || !clearSweep(engine.nav, animal, next, ground)) {
        animal.waypoints.length = 0;
        animal.action = 'idle';
        continue;
      }
      animal.facingMilliDeg = atan2MilliDeg(next.y - animal.y, next.x - animal.x);
      animal.x = next.x;
      animal.y = next.y;
      animal.z = engine.map.elevation[milliToTile(next.y) * engine.map.width + milliToTile(next.x)]! * 750;
      animal.action = arrived ? 'idle' : 'moving';
      if (arrived) animal.waypoints.length = 0;
    }
  }
}

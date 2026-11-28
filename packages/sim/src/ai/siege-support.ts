import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import { combatObservations } from './combat-observations.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

const bursts = new WeakMap<EntityDef, WeakMap<EntityDef, number>>();
const ownSpeeds = new WeakMap<AIFrame, number>();

/** Public equal-elevation burst estimate. A zero armor entry declares membership in a bonus class. */
export function effectiveBurst(attacker: EntityDef, target: EntityDef): number {
  const w = attacker.combat?.weapons[0];
  if (!w) return 0;
  // Resolved definitions change identity when a seat researches or advances.
  let row = bursts.get(attacker);
  if (!row) { row = new WeakMap(); bursts.set(attacker, row); }
  const cached = row.get(target);
  if (cached !== undefined) return cached;
  const armor: Readonly<Record<string, number | undefined>> = target.health?.armorByClass ?? {};
  let damage = 0;
  for (const [cls, power] of Object.entries(w.damageByClass)) {
    if (armor[cls] !== undefined || cls === 'melee' || cls === 'pierce' || cls === 'fire') {
      damage += Math.max(0, power - (armor[cls] ?? 0));
    }
  }
  const result = Math.max(1, damage) * w.burstCount;
  row.set(target, result);
  return result;
}

export function breaksBuildings(def: EntityDef | undefined): boolean {
  return !!def?.tags.includes('siege') && !!def.combat?.weapons.some(w => (w.damageByClass.building ?? 0) >= 35);
}

export function escorted(gun: Unit, troops: readonly Unit[]): boolean {
  let count = 0;
  for (const unit of troops) if (sq(unit, gun) <= 6500 ** 2 && ++count === 2) return true;
  return false;
}

/** Compare time to breach with losses under return fire using the last observed HP.
 * A second volley accounts for the possibility of a garrison without reading its occupants. */
export function canStorm(frame: AIFrame, troops: readonly Unit[], fort: Unit): boolean {
  const building = frame.enemyDefs.get(fort.defId), battery = building?.combat?.weapons[0];
  if (building?.kind !== 'building' || !battery || (fort.constructionProgress ?? 1) < 0.8) return true;
  let outgoing = 0, incoming = 0, hp = 0, count = 0;
  for (const unit of troops) {
    const d = frame.defs.get(unit.defId), w = d?.combat?.weapons[0];
    if (!d || !w) continue;
    outgoing += Math.trunc(1000 * effectiveBurst(d, building) / w.reloadTicks);
    incoming += Math.trunc(1000 * effectiveBurst(building, d) / battery.reloadTicks);
    hp += unit.hp;
    count++;
  }
  const volleys = building.garrison?.extraArrowsPerUnit ? 2 : 1;
  return count > 0 && hp * outgoing * count >= 2 * fort.hp * incoming * volleys;
}

export function exposedAtFort(frame: AIFrame, fort: Vec2i & { radius: number; id: number }): Unit[] {
  const spatial = spatialFor(frame), range = fort.radius + 6500;
  const local = spatial.near('army', fort, range).filter(u => sq(u, fort) < range ** 2);
  if (!local.length) return [];
  const sighting = frame.rules.microDepth >= 2 && combatObservations(frame).enemies.get(fort.id);
  const losing = sighting && !canStorm(frame, local, sighting);
  return local.filter(u => {
    if (sq(u, fort) >= fort.radius ** 2 || sq(u, frame.home!) <= 6500 ** 2 || !frame.budget.available(u.id)) return false;
    let support = 0;
    const hasSiege = spatial.any('army', u, 6500, ally => {
      support++;
      return breaksBuildings(frame.defs.get(ally.defId));
    });
    if (hasSiege) return false;
    if (losing || support < 6) return true;
    let defenders = 0;
    spatial.any('enemies', u, 6500, e => {
      const def = frame.enemyDefs.get(e.defId);
      if (def?.kind === 'unit' && def.combat && !def.gatherer) defenders++;
      return false;
    });
    if (support >= 12 && support >= 2 * defenders + 4) return false;
    return (defenders + 2) * 2 >= support * 3;
  });
}

/** Enemy structures that still produce units sustain conquest. Normal economic
 * buildings are fallback targets when no strategic structure has been scouted. */
export function structurePriority(def: EntityDef | undefined): number {
  if (def?.kind !== 'building') return 0;
  if (def.tags.includes('wonder')) return 5;
  if (def.production?.canAdvanceAge) return 4;
  if (def.production?.trainableIds.length) return 3;
  if (def.combat || def.tags.includes('wall')) return 2;
  return 1;
}

/** The engine resolves splash at the recorded impact point after projectile flight. */
export function clearSiegeShot(frame: AIFrame, gun: Unit, target: Unit): boolean {
  const weapon = frame.defs.get(gun.defId)?.combat?.weapons[0];
  if (!weapon || !weapon.friendlyFire || !weapon.splashRadiusMilli) return true;
  const distance = distMilli(gun.x, gun.y, target.x, target.y);
  if (distance < weapon.minRangeMilli) return false;
  const flight = Math.ceil(distance / Math.max(1, weapon.projectileSpeedMilliPerTick));
  let fastest = ownSpeeds.get(frame);
  if (fastest === undefined) {
    fastest = 0;
    for (const u of frame.own) fastest = Math.max(fastest, frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0);
    ownSpeeds.set(frame, fastest);
  }
  return !spatialFor(frame).any('own', target, weapon.splashRadiusMilli + fastest * (flight + frame.rules.cadence), ally => {
    const speed = frame.defs.get(ally.defId)?.locomotion?.speedMilliPerTick ?? 0;
    const margin = weapon.splashRadiusMilli + speed * (flight + frame.rules.cadence);
    return sq(ally, target) <= margin ** 2;
  });
}

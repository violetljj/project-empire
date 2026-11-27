import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

export function breaksBuildings(def: EntityDef | undefined): boolean {
  return !!def?.tags.includes('siege') && !!def.combat?.weapons.some(w => (w.damageByClass.building ?? 0) >= 35);
}

export function escorted(gun: Unit, troops: readonly Unit[]): boolean {
  let count = 0;
  for (const unit of troops) if (sq(unit, gun) <= 6500 ** 2 && ++count === 2) return true;
  return false;
}

export function exposedAtFort(frame: AIFrame, fort: Vec2i & { radius: number }, enemies: Unit[]): Unit[] {
  const local = frame.army.filter(u => sq(u, fort) < (fort.radius + 6500) ** 2);
  return local.filter(u => {
    if (sq(u, fort) >= fort.radius ** 2 || sq(u, frame.home!) <= 6500 ** 2 || !frame.budget.available(u.id)) return false;
    const support = local.filter(ally => sq(ally, u) <= 6500 ** 2);
    if (support.some(ally => frame.defs.get(ally.defId)?.tags.includes('siege'))) return false;
    const defenders = enemies.filter(enemy => sq(enemy, u) <= 6500 ** 2);
    if (support.length >= 12 && support.length >= 2 * defenders.length + 4) return false;
    return support.length < 6 || (defenders.length + 2) * 2 >= support.length * 3;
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
  return frame.own.every(ally => {
    const speed = frame.defs.get(ally.defId)?.locomotion?.speedMilliPerTick ?? 0;
    const margin = weapon.splashRadiusMilli + speed * (flight + frame.rules.cadence);
    return sq(ally, target) > margin ** 2;
  });
}

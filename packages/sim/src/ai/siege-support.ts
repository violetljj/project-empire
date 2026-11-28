import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** Public equal-elevation burst estimate. A zero armor entry declares membership in a bonus class. */
export function effectiveBurst(attacker: EntityDef, target: EntityDef): number {
  const w = attacker.combat?.weapons[0];
  if (!w) return 0;
  const armor: Readonly<Record<string, number | undefined>> = target.health?.armorByClass ?? {};
  let damage = 0;
  for (const [cls, power] of Object.entries(w.damageByClass)) {
    if (armor[cls] !== undefined || cls === 'melee' || cls === 'pierce' || cls === 'fire') {
      damage += Math.max(0, power - (armor[cls] ?? 0));
    }
  }
  return Math.max(1, damage) * w.burstCount;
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

export function exposedAtFort(frame: AIFrame, fort: Vec2i & { radius: number; id: number }, enemies: Unit[]): Unit[] {
  const local = frame.army.filter(u => sq(u, fort) < (fort.radius + 6500) ** 2);
  const sighting = frame.rules.microDepth >= 2 && frame.view.visibleEnemies.find(e => e.id === fort.id);
  const losing = sighting && !canStorm(frame, local, sighting);
  return local.filter(u => {
    if (sq(u, fort) >= fort.radius ** 2 || sq(u, frame.home!) <= 6500 ** 2 || !frame.budget.available(u.id)) return false;
    const support = local.filter(ally => sq(ally, u) <= 6500 ** 2);
    if (support.some(ally => breaksBuildings(frame.defs.get(ally.defId)))) return false;
    if (losing) return true;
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

import { MILLI_TILE, PassabilityDomain, type EntityDef, type Vec2i } from '../../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { computeArmorClassDamage } from '../../../../packages/sim/src/systems/combat.js';
import { chooseForce } from '../force.js';
import { formation } from './deployment.js';
import { planFixture } from './fixture.js';
import type { BatchConfig, BatchResult } from './types.js';

interface Force {
  count: number;
  hp: number;
  speed: number;
  reach: number;
  damage: number;
  reload: number;
  projectileSpeed: number;
}

function force(squad: ReturnType<typeof chooseForce>, enemy: EntityDef, hp: number | undefined): Force {
  const def = squad.def, weapon = def.combat!.weapons[0]!;
  if (!(def.footprint.passabilityMask & PassabilityDomain.LAND)) throw new Error('Skirmish mode requires land units: ' + def.id);
  if (weapon.splashRadiusMilli || weapon.minRangeMilli || weapon.requiresUnpacked || weapon.selfDestructOnHit ||
      def.health!.regenPerMinute || def.combat!.weapons.length !== 1) {
    throw new Error('Use engine mode for area damage, minimum range, unpacking, self-destruction, regeneration or multiple weapons: ' + def.id);
  }
  const perShot = computeArmorClassDamage(weapon.damageByClass, enemy.health!.armorByClass, 1, 1);
  return {
    count: squad.count, hp: hp ?? def.health!.maxHp,
    speed: def.locomotion!.speedMilliPerTick, reach: weapon.maxRangeMilli + (enemy.footprint.radiusMilli ?? 300),
    damage: perShot * (weapon.projectileSpeedMilliPerTick > 0 ? weapon.burstCount : 1),
    reload: weapon.reloadTicks, projectileSpeed: weapon.projectileSpeedMilliPerTick,
  };
}

interface Fighter extends Vec2i {
  hp: number;
  ready: number;
  target?: Fighter;
  vx: number;
  vy: number;
  distanceToRange: number;
}
interface Army {
  force: Force;
  members: Fighter[];
  alive: number;
}
interface Shot { tick: number; victim: Fighter; army: Army; damage: number }

function deploy(force: Force, tiles: Vec2i[]): Army {
  const members = tiles.map(({ x, y }) => ({
    x: x * MILLI_TILE, y: y * MILLI_TILE, hp: force.hp, ready: 0, vx: 0, vy: 0, distanceToRange: 0,
  }));
  return { force, members, alive: members.length };
}

function aim(unit: Fighter, enemy: Army): Fighter | undefined {
  if (unit.target && unit.target.hp > 0) return unit.target;
  let closest: Fighter | undefined;
  let nearest = Infinity;
  for (const target of enemy.members) {
    if (!target.hp) continue;
    const distance = (unit.x - target.x) ** 2 + (unit.y - target.y) ** 2;
    if (distance < nearest) { closest = target; nearest = distance; }
  }
  unit.target = closest;
  return closest;
}

function hit(victim: Fighter, army: Army, damage: number): void {
  if (!victim.hp) return;
  victim.hp = Math.max(0, victim.hp - damage);
  if (!victim.hp) army.alive--;
}

function strike(army: Army, enemy: Army, tick: number, shots: Shot[]): void {
  const { reach, reload, damage, projectileSpeed } = army.force;
  for (const unit of army.members) {
    if (!unit.hp || unit.ready > tick || !enemy.alive) continue;
    const victim = aim(unit, enemy)!;
    const distanceSq = (unit.x - victim.x) ** 2 + (unit.y - victim.y) ** 2;
    if (distanceSq > reach ** 2) continue;
    unit.ready = tick + reload;
    if (projectileSpeed === 0) hit(victim, enemy, damage);
    else {
      const flight = Math.max(1, Math.ceil(Math.sqrt(distanceSq) / projectileSpeed));
      shots.push({ tick: tick + flight, victim, army: enemy, damage });
    }
  }
}

// Outside range the front advances in short straight segments. Both armies' headings
// are taken from the same positions before anyone moves. During exchanges the clock
// jumps directly to the next reload, impact or newly reachable target.
function prepareMarch(army: Army, enemy: Army, tick: number, next: number): number {
  for (const unit of army.members) {
    unit.distanceToRange = 0;
    if (!unit.hp || !enemy.alive) continue;
    const target = aim(unit, enemy)!;
    const dx = target.x - unit.x, dy = target.y - unit.y;
    const distance = Math.sqrt(dx * dx + dy * dy);
    const gap = distance - army.force.reach;
    if (gap <= 0) {
      next = Math.min(next, Math.max(tick + 1, unit.ready));
    } else {
      unit.vx = dx / distance;
      unit.vy = dy / distance;
      unit.distanceToRange = gap + 1; // Allow integer rounding to cross the range boundary.
      const earliestContact = Math.ceil(gap / (army.force.speed + enemy.force.speed));
      next = Math.min(next, tick + Math.min(8, earliestContact));
    }
  }
  return next;
}

function march(army: Army, ticks: number): void {
  const stride = army.force.speed * ticks;
  for (const unit of army.members) {
    if (unit.distanceToRange <= 0) continue;
    const distance = Math.min(stride, unit.distanceToRange);
    unit.x += Math.round(unit.vx * distance);
    unit.y += Math.round(unit.vy * distance);
  }
}

function fight(a: Army, b: Army, aWest: boolean, horizon: number): BatchResult {
  const first = aWest ? a : b, second = aWest ? b : a;
  const shots: Shot[] = [];
  let tick = 0;
  while (tick < horizon) {
    let next = horizon;
    for (let i = shots.length - 1; i >= 0; i--) {
      const shot = shots[i]!;
      if (shot.tick > tick) continue;
      hit(shot.victim, shot.army, shot.damage);
      shots.splice(i, 1);
    }
    strike(first, second, tick, shots);
    strike(second, first, tick, shots);
    if ((!a.alive && !b.alive) || ((!a.alive || !b.alive) && !shots.length)) { tick++; break; }
    for (const shot of shots) next = Math.min(next, shot.tick);
    next = prepareMarch(a, b, tick, next);
    next = prepareMarch(b, a, tick, next);
    march(a, next - tick);
    march(b, next - tick);
    tick = next;
  }
  let outcome: BatchResult['outcome'];
  if (!a.alive && !b.alive) outcome = 'draw';
  else if ((!a.alive || !b.alive) && !shots.length) outcome = a.alive ? 'a' : 'b';
  else {
    const aHp = a.members.reduce((total, unit) => total + unit.hp, 0) / (a.force.hp * a.force.count);
    const bHp = b.members.reduce((total, unit) => total + unit.hp, 0) / (b.force.hp * b.force.count);
    outcome = aHp > bHp ? 'limitA' : aHp < bHp ? 'limitB' : 'limitDraw';
  }
  return { outcome, ticks: tick, aRemaining: a.alive, bRemaining: b.alive };
}

/** Fast flat-ground approximation. No collision avoidance, fog, charge, bracing,
 * flanking, veteran ranks, heals, civilization effects or micro. Single-target
 * volleys use the game's per-projectile armor calculation and retain their target. */
export function makeSkirmish(config: BatchConfig): (index: number) => BatchResult {
  const ticks = config.ticks;
  if (ticks === null || config.untilVictory) throw new Error('小队交战需要固定 tick 上限');
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const [idA, idB] = config.units;
  const aSquad = chooseForce(registry, idA, config.budget);
  const bSquad = chooseForce(registry, idB, config.budget);
  const a = force(aSquad, bSquad.def, config.hp[idA]);
  const b = force(bSquad, aSquad.def, config.hp[idB]);
  return index => {
    const fixture = planFixture(config.seed, index);
    const tiles = formation(fixture, a.count, b.count);
    return fight(deploy(a, tiles.a), deploy(b, tiles.b), fixture.aWest, ticks);
  };
}

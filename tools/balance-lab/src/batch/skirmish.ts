import { MILLI_TILE, PassabilityDomain, type EntityDef, type Vec2i } from '../../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { computeArmorClassDamage } from '../../../../packages/sim/src/systems/combat.js';
import { chooseForce } from '../force.js';
import { formation } from './deployment.js';
import { duelLayout, duelLayouts, planFixture } from './fixture.js';
import type { BatchConfig, BatchResult, SquadConfig } from './types.js';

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
  attackers: number;
  target?: Fighter;
  vx: number;
  vy: number;
  distanceToRange: number;
}
interface Army {
  force: Force;
  members: Fighter[];
  moving: Fighter[];
  alive: number;
}
interface Shot { tick: number; victim: Fighter; army: Army; damage: number }

function deploy(force: Force, tiles: Vec2i[]): Army {
  const members = tiles.map(({ x, y }) => ({
    x: x * MILLI_TILE, y: y * MILLI_TILE, hp: force.hp, ready: 0, attackers: 0, vx: 0, vy: 0, distanceToRange: 0,
  }));
  return { force, members, moving: [], alive: members.length };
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
  const reachSq = reach * reach;
  for (const unit of army.members) {
    if (!enemy.alive) break;
    if (!unit.hp || unit.ready > tick) continue;
    const victim = aim(unit, enemy)!;
    const distanceSq = (unit.x - victim.x) ** 2 + (unit.y - victim.y) ** 2;
    if (distanceSq > reachSq) continue;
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
  const { members, moving, force } = army;
  const speed = force.speed + enemy.force.speed;
  const reachSq = force.reach * force.reach;
  let alive = 0, advancing = 0;
  for (let i = 0; i < members.length; i++) {
    const unit = members[i]!;
    if (!unit.hp) continue;
    // Stable compaction preserves both initiative and nearest-target tie breaks.
    if (i !== alive) members[alive] = unit;
    alive++;
    const target = aim(unit, enemy)!;
    const dx = target.x - unit.x, dy = target.y - unit.y;
    const distanceSq = dx * dx + dy * dy;
    if (distanceSq <= reachSq) {
      next = Math.min(next, Math.max(tick + 1, unit.ready));
    } else {
      const distance = Math.sqrt(distanceSq);
      const gap = distance - force.reach;
      unit.vx = dx / distance;
      unit.vy = dy / distance;
      unit.distanceToRange = gap + 1; // Allow integer rounding to cross the range boundary.
      moving[advancing++] = unit;
      const earliestContact = Math.ceil(gap / speed);
      next = Math.min(next, tick + Math.min(8, earliestContact));
    }
  }
  if (members.length !== alive) members.length = alive;
  if (moving.length !== advancing) moving.length = advancing;
  return next;
}

function march(army: Army, ticks: number): void {
  const stride = army.force.speed * ticks;
  for (const unit of army.moving) {
    const distance = Math.min(stride, unit.distanceToRange);
    unit.x += Math.round(unit.vx * distance);
    unit.y += Math.round(unit.vy * distance);
  }
}

// Nobody moves and there are no projectiles: strikes commute only until
// someone can die. Each attacker has the same damage and period on its side.
// Before the earliest possible lethal round, every complete round against a
// target takes exactly attackers * damage HP, regardless of cooldown phases.
function firstDanger(army: Army, start: number, end: number): number {
  const { damage, reload } = army.force;
  for (const unit of army.members) unit.target!.attackers = 0;
  for (const unit of army.members) unit.target!.attackers++;
  for (const unit of army.members) {
    const target = unit.target!;
    const rounds = Math.floor((target.hp - 1) / (target.attackers * damage));
    end = Math.min(end, Math.max(start, unit.ready) + rounds * reload);
  }
  return end;
}

function applyNonlethalHits(army: Army, start: number, end: number): void {
  const { damage, reload } = army.force;
  for (const unit of army.members) {
    const ready = Math.max(start, unit.ready);
    if (ready >= end) continue;
    const hits = Math.ceil((end - ready) / reload);
    unit.target!.hp -= hits * damage;
    unit.ready = ready + hits * reload;
  }
}

export function limitOutcome(a: number, maxA: number, b: number, maxB: number): BatchResult['outcome'] {
  const left = a / maxA, right = b / maxB;
  return left > right ? 'limitA' : left < right ? 'limitB' : 'limitDraw';
}

interface SkirmishResult extends BatchResult {
  limitHp?: { a: number; b: number };
}

function fight(a: Army, b: Army, aWest: boolean, horizon: number, retainLimit: boolean): SkirmishResult {
  const first = aWest ? a : b, second = aWest ? b : a;
  const shots: Shot[] = [];
  let tick = 0;
  while (tick < horizon) {
    let next = horizon;
    for (let i = shots.length - 1; i >= 0; i--) {
      const shot = shots[i]!;
      if (shot.tick > tick) {
        next = Math.min(next, shot.tick);
        continue;
      }
      hit(shot.victim, shot.army, shot.damage);
      // Every impact precedes both strikes; only the sum per victim matters.
      shots[i] = shots[shots.length - 1]!;
      shots.pop();
    }
    const pending = shots.length;
    strike(first, second, tick, shots);
    strike(second, first, tick, shots);
    if ((!a.alive && !b.alive) || ((!a.alive || !b.alive) && !shots.length)) { tick++; break; }
    for (let i = pending; i < shots.length; i++) next = Math.min(next, shots[i]!.tick);
    if (a.alive && b.alive) {
      next = prepareMarch(a, b, tick, next);
      next = prepareMarch(b, a, tick, next);
      if (a.moving.length || b.moving.length) {
        march(a, next - tick);
        march(b, next - tick);
      } else if (!a.force.projectileSpeed && !b.force.projectileSpeed) {
        const start = tick + 1;
        const end = firstDanger(a, start, firstDanger(b, start, horizon));
        if (end > next) {
          applyNonlethalHits(a, start, end);
          applyNonlethalHits(b, start, end);
          next = end; // Resolve the potentially lethal tick in normal initiative order.
        }
      }
    }
    tick = next;
  }
  const result: SkirmishResult = { outcome: 'draw', ticks: tick, aRemaining: a.alive, bRemaining: b.alive };
  if (!a.alive && !b.alive) return result;
  if ((!a.alive || !b.alive) && !shots.length) result.outcome = a.alive ? 'a' : 'b';
  else {
    const aHp = a.members.reduce((total, unit) => total + unit.hp, 0);
    const bHp = b.members.reduce((total, unit) => total + unit.hp, 0);
    result.outcome = limitOutcome(aHp, a.force.hp * a.force.count, bHp, b.force.hp * b.force.count);
    if (retainLimit) result.limitHp = { a: aHp, b: bHp };
  }
  return result;
}

/** Fast flat-ground approximation. No collision avoidance, fog, charge, bracing,
 * flanking, veteran ranks, heals, civilization effects or micro. Single-target
 * volleys use the game's per-projectile armor calculation and retain their target. */
export function makeSkirmish(config: BatchConfig): (index: number) => BatchResult {
  return prepareSkirmish(config, new ContentRegistry([BASE_CONTENT_PACK])).run;
}

export function prepareSkirmish(config: SquadConfig, registry: ContentRegistry, retainLimit = false) {
  const ticks = config.ticks;
  if (ticks === null || config.untilVictory) throw new Error('小队交战需要固定 tick 上限');
  const [idA, idB] = config.units;
  const aSquad = chooseForce(registry, idA, config.budget);
  const bSquad = chooseForce(registry, idB, config.budget);
  const a = force(aSquad, bSquad.def, config.hp[idA]);
  const b = force(bSquad, aSquad.def, config.hp[idB]);
  // Only the deterministic skirmish model can reuse an identical deployment.
  // Scope the table to one runner so HP overrides and horizons never collide.
  const duels = a.count === 1 && b.count === 1 ? new Array<SkirmishResult>(duelLayouts) : undefined;
  const run = (index: number): SkirmishResult => {
    const fixture = planFixture(config.seed, index);
    const key = duels ? duelLayout(fixture) : 0;
    const previous = duels?.[key];
    if (previous) return { ...previous };
    const tiles = formation(fixture, a.count, b.count);
    const result = fight(deploy(a, tiles.a), deploy(b, tiles.b), fixture.aWest, ticks, retainLimit);
    if (duels) duels[key] = { ...result };
    return result;
  };
  return { a, b, run };
}

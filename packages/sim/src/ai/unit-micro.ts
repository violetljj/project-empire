import type { AbilityDef, FormationType, Vec2i, VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, normalizeMilli, sinDegMilli } from '@empire/math';
import { advanceInterval, combatInterval, type AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import { attackableOnRaid } from './civ-fieldcraft.js';
import { combatObservations } from './combat-observations.js';
import { escapeLane } from './march-discipline.js';
import type { ScoutMemory } from './scout-memory.js';

type Unit = VisibleEntityView;
export const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
export const ids = (units: readonly Unit[]) => units.map(u => u.id);

export function center(units: readonly Unit[]): Vec2i {
  let x = 0, y = 0;
  for (const unit of units) { x += unit.x; y += unit.y; }
  return { x: Math.trunc(x / units.length), y: Math.trunc(y / units.length) };
}

export function nearest<T extends Vec2i & { id: number }>(from: Vec2i, choices: readonly T[]): T | undefined {
  let best: T | undefined;
  let distance = Infinity;
  for (const candidate of choices) {
    const d = sq(from, candidate);
    if (d < distance || (d === distance && best && candidate.id < best.id)) {
      best = candidate;
      distance = d;
    }
  }
  return best;
}

export function away(frame: AIFrame, from: Vec2i, threat: Vec2i, distance: number): Vec2i {
  const dir = normalizeMilli(from.x - threat.x || (from.y === threat.y ? 1 : 0), from.y - threat.y);
  return {
    x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, from.x + Math.trunc(dir.x * distance / 1000))),
    y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, from.y + Math.trunc(dir.y * distance / 1000))),
  };
}

interface LastOrder {
  key: string;
  tick: number;
  focus?: { id: number; x: number; y: number };
  march?: { point: Vec2i; tick: number; via?: Vec2i };
}

/** Shared order discipline for individual units, scouts and army formations. */
export class UnitMicro {
  private previousOpponents: ReadonlyMap<number, Unit> = new Map();
  protected readonly orders = new Map<number, LastOrder>();
  protected scoutId?: number;
  protected scoutGoal?: { point: Vec2i; tick: number };
  get scoutMarch(): { id: number; target: Vec2i } | undefined {
    if (this.scoutId !== undefined && this.scoutGoal) return { id: this.scoutId, target: this.scoutGoal.point };
  }
  protected retreatUntil = -1;
  protected readonly nextAbility = new Map<number, number>();
  protected move(frame: AIFrame, group: readonly Unit[], key: string, target: Vec2i,
    assault: boolean, formation: FormationType, interval: number): boolean {
    let units = group.filter(u => this.ready(frame, u, key, interval));
    if (!units.length) return false;
    const now = frame.view.tick, disciplined = assault && frame.rules.microDepth >= 2;
    if (disciplined) {
      const stalled: Unit[] = [];
      units = units.filter(u => {
        const order = this.orders.get(u.id), march = order?.march;
        if (order?.key !== key || !march) return true;
        if (march.via) return sq(u, march.via) < 1700 ** 2 || now - march.tick > 2 * interval;
        if (u.action === 'attacking') return false;
        if (u.action !== 'moving' || sq(u, target) < 6500 ** 2) return true;
        if (sq(u, march.point) >= 850 ** 2) {
          march.point = { x: u.x, y: u.y }; march.tick = now;
          return false;
        }
        if (now - march.tick < 2 * interval) return false;
        stalled.push(u);
        return false;
      });
      if (stalled.length) {
        const lead = stalled[0]!, via = escapeLane(frame, lead, target);
        if (via) {
          const group = stalled.filter(u => sq(u, lead) <= 3200 ** 2).slice(0, 6);
          if (frame.budget.issue({ type: 'move', playerId: frame.view.playerId, entityIds: ids(group), target: via, formation: 'line' })) {
            for (const u of group) this.orders.set(u.id, { key, tick: now, march: { point: { x: u.x, y: u.y }, tick: now, via } });
          }
        } else units.push(...stalled);
      }
      if (!units.length) return false;
    }
    const accepted = frame.budget.issue({
      type: assault ? 'attack_move' : 'move', playerId: frame.view.playerId,
      entityIds: ids(units), target: { x: target.x, y: target.y }, formation,
    });
    if (accepted) {
      for (const u of units) this.orders.set(u.id, { key, tick: now,
        march: disciplined ? { point: { x: u.x, y: u.y }, tick: now } : undefined });
    }
    return accepted;
  }

  protected ready(frame: AIFrame, unit: Unit, key: string, interval: number): boolean {
    const last = this.orders.get(unit.id);
    return frame.budget.available(unit.id) &&
      (!last || last.key !== key || frame.view.tick - last.tick >= interval);
  }

  protected focus(frame: AIFrame, group: readonly Unit[], enemy: Unit): void {
    const key = 'focus-' + enemy.id;
    const units = group.filter(u => this.ready(frame, u, key, combatInterval(frame.rules)) &&
      !(this.orders.get(u.id)?.key === key && u.action === 'attacking'));
    if (!units.length) return;
    if (frame.budget.issue({
      type: 'attack_target', playerId: frame.view.playerId, entityIds: ids(units), targetEntityId: enemy.id,
    })) {
      for (const u of units) this.orders.set(u.id, {
        key, tick: frame.view.tick, focus: { id: enemy.id, x: enemy.x, y: enemy.y },
      });
    }
  }

  /** Drop engine entity locks as soon as our target disappears. Search only its last observed position. */
  protected breakLostFocus(frame: AIFrame): void {
    const visible = combatObservations(frame).enemies;
    const missing = new Map<number, { point: Vec2i; units: Unit[] }>();
    for (const unit of frame.army) {
      const lock = this.orders.get(unit.id)?.focus;
      if (!lock) continue;
      const now = visible.get(lock.id);
      if (now) { lock.x = now.x; lock.y = now.y; continue; }
      const group = missing.get(lock.id) ?? { point: { x: lock.x, y: lock.y }, units: [] };
      group.units.push(unit);
      missing.set(lock.id, group);
    }
    for (const [id, group] of missing) this.move(frame, group.units, 'search-' + id, group.point, false, 'line', combatInterval(frame.rules));
  }

  protected activateAbilities(frame: AIFrame, abilities: Iterable<AbilityDef>): void {
    const previous = this.previousOpponents, marks = combatObservations(frame);
    this.previousOpponents = marks.enemies;
    if (!frame.rules.microDepth || !marks.enemies.size) return;
    const sorted = [...abilities].sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    const spatial = spatialFor(frame), contacts = new Map<number, number>();
    const raidRules = new Map<string, ReturnType<typeof attackableOnRaid>>();
    const armor = 1, volley = 2, rush = 4;
    // Each nearby opponent is checked once per fighter, even when several abilities apply.
    const opportunities = (u: Unit): number => {
      const known = contacts.get(u.id);
      if (known !== undefined) return known;
      const def = frame.defs.get(u.defId)!, range = def.combat?.weapons[0]?.maxRangeMilli ?? 0;
      const hull = def.footprint.radiusMilli ?? 300;
      let attackable = raidRules.get(def.id);
      if (!attackable) { attackable = attackableOnRaid(frame, [u]); raidRules.set(def.id, attackable); }
      let possible = 0;
      const radius = hull + marks.footprint + Math.max(range, marks.reach + 300, 7000);
      spatial.any('enemies', u, radius, enemy => {
        if (frame.rules.microDepth === 1 && !previous.has(enemy.id)) return false;
        const mark = frame.enemyDefs.get(enemy.defId);
        if (!mark || !attackable(enemy)) return false;
        const edge = hull + (mark.footprint.radiusMilli ?? Math.max(mark.footprint.tilesX ?? 1, mark.footprint.tilesY ?? 1) * 500);
        const d = sq(u, enemy), threat = mark.combat?.weapons[0];
        if (threat && d <= (edge + Math.max(1700, threat.maxRangeMilli + 300)) ** 2) possible |= armor;
        if (range && d <= (edge + range) ** 2) possible |= volley;
        if (mark.kind === 'unit' && u.hp * 4 >= u.maxHp && d <= (edge + 7000) ** 2 &&
            (d > (edge + range) ** 2 || u.action === 'attacking')) possible |= rush;
        return possible === (armor | volley | rush);
      });
      contacts.set(u.id, possible);
      return possible;
    };
    for (const ability of sorted) {
      const effects = ability.effects;
      const wants = ((effects.meleeArmorAdd > 0 || effects.pierceArmorAdd > 0) ? armor : 0) |
        (effects.attackCooldownPct > 0 ? volley : 0) | (effects.chargeInstant || effects.speedPct > 0 ? rush : 0);
      const ready = frame.army.filter(u => {
        if (!frame.budget.available(u.id) || (this.nextAbility.get(u.id) ?? 0) > frame.view.tick ||
            (u.id === this.scoutId && effects.speedPct > 0)) return false;
        const def = frame.defs.get(u.defId)!;
        return (ability.appliesToDefIds.includes(def.id) || ability.appliesToTags.some(t => def.tags.includes(t))) &&
          !!(wants & opportunities(u));
      });
      if (ready.length && frame.budget.issue({ type: 'use_ability', playerId: frame.view.playerId,
        entityIds: ids(ready), abilityId: ability.id })) {
        for (const unit of ready) this.nextAbility.set(unit.id, frame.view.tick + ability.cooldownTicks);
      }
    }
  }

  protected skirmish(frame: AIFrame, group: readonly Unit[]): void {
    if (!frame.rules.microDepth) return;
    const spatial = spatialFor(frame);
    for (const unit of group) {
      if (!frame.budget.available(unit.id)) continue;
      const def = frame.defs.get(unit.defId);
      const last = this.orders.get(unit.id);
      const valuable = def?.tags.includes('cavalry') || def?.tags.includes('hero');
      const recovering = last?.key === 'recover' && unit.hp * 3 < unit.maxHp * 2;
      if (valuable && frame.home && (unit.hp * 4 < unit.maxHp || recovering)) {
        const medic = frame.rules.microDepth >= 2 ? this.nearbyMedic(frame, unit) : undefined;
        const shelter = medic ?? frame.home;
        if (sq(unit, shelter) > (medic ? 3600 : 5500) ** 2 || unit.action === 'attacking') {
          this.move(frame, [unit], medic ? 'recover' : 'withdraw', shelter, false, 'line', combatInterval(frame.rules));
        }
        frame.budget.hold([unit.id]);
        continue;
      }
      const weapon = def?.combat?.weapons[0];
      if (!weapon || weapon.maxRangeMilli < 2500) continue;
      if (last?.key === 'kite' && frame.view.tick - last.tick < Math.min(25, weapon.reloadTicks - 1)) {
        frame.budget.hold([unit.id]);
        continue;
      }
      if (unit.action !== 'attacking') continue;
      const pursuer = spatial.nearest('enemies', unit, e => {
        const d = frame.enemyDefs.get(e.defId);
        return d?.kind === 'unit' && !!d.combat;
      }, weapon.maxRangeMilli + 600);
      if (!pursuer) continue;
      const reach = frame.enemyDefs.get(pursuer.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0;
      if (reach + 1000 >= weapon.maxRangeMilli || sq(unit, pursuer) > (reach + 1600) ** 2) continue;
      const retreat = away(frame, unit, pursuer, Math.min(3000, weapon.maxRangeMilli - reach));
      // Allow at least a reload between successive retreats to leave a firing window.
      if (last?.focus && frame.view.tick - last.tick < weapon.reloadTicks) continue;
      this.move(frame, [unit], 'kite', retreat, false, 'line', weapon.reloadTicks);
    }
  }

  protected nearbyMedic(frame: AIFrame, unit: Unit): Unit | undefined {
    return spatialFor(frame).nearest('own', unit, e => {
      const def = frame.defs.get(e.defId);
      return e.action !== 'returning' && e.action !== 'gathering' && def?.kind === 'unit' &&
        def.tags.some(t => t === 'monk' || t === 'healer') && frame.safeLeg(unit, e);
    });
  }

  protected protectScout(frame: AIFrame, memory: ScoutMemory, scout: Unit, skills: readonly AbilityDef[] = []): void {
    const fort = nearest(scout, memory.fortifications.filter(f => sq(scout, f) < f.radius ** 2));
    const mobile = frame.rules.microDepth >= 1 && spatialFor(frame).nearest('enemies', scout, e => {
      const def = frame.enemyDefs.get(e.defId);
      const weapon = def?.combat?.weapons[0];
      if (def?.kind !== 'unit' || !weapon || def.gatherer) return false;
      // A mounted defender can close several tiles in the time it takes to turn.
      const speed = def.locomotion?.speedMilliPerTick ?? 0;
      const fast = speed * 10 >= (frame.defs.get(scout.defId)?.locomotion?.speedMilliPerTick ?? 1) * 8;
      const reach = fast ? Math.max(def.combat!.aggroRangeMilli + speed * 18, weapon.maxRangeMilli + 3000) : weapon.maxRangeMilli + 2000;
      return sq(scout, e) < reach ** 2;
    }, combatObservations(frame).pursuit);
    const home = frame.home;
    const last = this.orders.get(scout.id)?.key;
    if (mobile && scout.action === 'moving' && (last === 'recall-scout' || last === 'lure-under-cover') &&
        frame.view.tick >= (this.nextAbility.get(scout.id) ?? 0)) {
      const sprint = skills.find(a => a.effects.speedPct > 0 && (a.appliesToDefIds.includes(scout.defId) ||
        a.appliesToTags.some(t => frame.defs.get(scout.defId)!.tags.includes(t))));
      if (sprint && frame.budget.issue({ type: 'use_ability', playerId: frame.view.playerId, entityIds: [scout.id], abilityId: sprint.id })) {
        this.nextAbility.set(scout.id, frame.view.tick + sprint.cooldownTicks);
      }
    }
    if (mobile && home && scout.hp * 4 <= scout.maxHp * 3 && sq(scout, home) <= 8500 ** 2) {
      // Draw the pursuer across the TC's firing line. A damaged scout that turns
      // to defend alongside workers is an easy kill for the next cavalry charge.
      const goal = away(frame, home, mobile, 4200);
      if (memory.safeLeg(scout, goal) && sq(scout, goal) > 1200 ** 2) {
        this.move(frame, [scout], 'lure-under-cover', goal, false, 'line', 32);
      }
      frame.budget.hold([scout.id]);
      this.retreatUntil = frame.view.tick + 80;
      return;
    }
    if (mobile && home && sq(scout, home) > 7000 ** 2) this.retreatUntil = frame.view.tick + advanceInterval(frame.rules);
    if (fort || (home && this.retreatUntil > frame.view.tick && sq(scout, home) > 5500 ** 2)) {
      const goal = this.scoutGoal;
      const current = this.orders.get(scout.id);
      const stillSafe = current?.key === 'recall-scout' && scout.action === 'moving' && goal &&
        frame.view.tick - goal.tick <= 120 && sq(goal.point, scout) > 2000 ** 2 && memory.safeLeg(scout, goal.point);
      if (!stillSafe && home) {
        // A single path back to the TC can cut straight through the hostile fort that
        // triggered the retreat. Recede in short safe legs, favouring our own cover.
        const towardHome = normalizeMilli(home.x - scout.x, home.y - scout.y);
        const danger = mobile || fort;
        const evade = danger ? normalizeMilli(scout.x - danger.x, scout.y - danger.y) : { x: 0, y: 0 };
        let best: Vec2i | undefined, bestScore = -Infinity;
        for (let deg = 0; deg < 360; deg += 30) {
          const point = {
            x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, scout.x + cosDegMilli(deg) * 8)),
            y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, scout.y + sinDegMilli(deg) * 8)),
          };
          if (!memory.safeLeg(scout, point)) continue;
          const dx = point.x - scout.x, dy = point.y - scout.y;
          const score = dx * (2 * towardHome.x + evade.x) + dy * (2 * towardHome.y + evade.y);
          if (score > bestScore) { best = point; bestScore = score; }
        }
        if (best && this.move(frame, [scout], 'recall-scout', best, false, 'line', 0)) {
          this.scoutGoal = { point: best, tick: frame.view.tick };
        }
      }
      frame.budget.hold([scout.id]);
    } else if (home && this.retreatUntil > frame.view.tick && mobile) {
      frame.budget.hold([scout.id]);
    } else if (this.scoutGoal && !memory.safeLeg(scout, this.scoutGoal.point) && frame.home) {
      // A newly spotted tower can invalidate a previously safe leg before the scout is in range.
      this.scoutGoal = undefined;
      this.scout(frame, memory, scout, frame.home);
    } else if (home && sq(home, scout) <= 5500 ** 2) {
      this.retreatUntil = -1;
    }
  }

  protected scout(frame: AIFrame, memory: ScoutMemory, unit: Unit, home: Unit): void {
    if (!frame.budget.available(unit.id)) return;
    if (frame.rules.microDepth && unit.hp * 4 < unit.maxHp && memory.contacts.length) {
      const medic = this.nearbyMedic(frame, unit);
      const shelter = medic ?? home;
      if (sq(unit, shelter) > (medic ? 3600 : 4700) ** 2 && memory.safeLeg(unit, shelter)) {
        this.move(frame, [unit], 'recover-scout', shelter, false, 'line', 100);
      }
      return;
    }
    if (frame.rules.microDepth && unit.hp * 2 >= unit.maxHp) {
      const spatial = spatialFor(frame);
      const prey = spatial.nearest('enemies', unit, e => !!frame.enemyDefs.get(e.defId)?.gatherer &&
        sq(unit, e) < 7500 ** 2 && memory.safeLeg(unit, e) && !spatial.any('enemies', e, 6500, guard => {
          const d = frame.enemyDefs.get(guard.defId);
          return d?.kind === 'unit' && !d.gatherer && !!d.combat && sq(guard, e) < 6500 ** 2;
        }), 7500);
      if (prey) {
        this.focus(frame, [unit], prey);
        return;
      }
    }
    const goal = this.scoutGoal;
    const elapsed = goal ? frame.view.tick - goal.tick : Infinity;
    if (goal && elapsed < advanceInterval(frame.rules) && sq(unit, goal.point) > 2200 ** 2 && unit.action === 'moving') return;
    // Avoid spending the whole low-APM budget retrying an unreachable endpoint.
    if (elapsed < Math.max(40, frame.rules.cadence)) return;
    const frontier = memory.frontier(frame.view, unit, home);
    if (!frontier) return;
    if (this.move(frame, [unit], 'scout-' + frontier.sector, frontier.point, false, 'line', advanceInterval(frame.rules))) {
      this.scoutGoal = { point: frontier.point, tick: frame.view.tick };
      memory.recordDestination(frontier.sector, frame.view.tick);
    }
  }
}

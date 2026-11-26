import type { AbilityDef, FormationType, Vec2i, VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, distMilli, normalizeMilli, sinDegMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const ids = (units: readonly Unit[]) => units.map(u => u.id);

function center(units: readonly Unit[]): Vec2i {
  let x = 0, y = 0;
  for (const unit of units) { x += unit.x; y += unit.y; }
  return { x: Math.trunc(x / units.length), y: Math.trunc(y / units.length) };
}

function nearest<T extends Vec2i & { id: number }>(from: Vec2i, choices: readonly T[]): T | undefined {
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

function away(frame: AIFrame, from: Vec2i, threat: Vec2i, distance: number): Vec2i {
  const dir = normalizeMilli(from.x - threat.x || (from.y === threat.y ? 1 : 0), from.y - threat.y);
  return {
    x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, from.x + Math.trunc(dir.x * distance / 1000))),
    y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, from.y + Math.trunc(dir.y * distance / 1000))),
  };
}

interface LastOrder {
  key: string;
  tick: number;
  // Only explicit focus fire needs cancellation when sight breaks.
  focus?: { id: number; x: number; y: number };
}

export class TacticalMicro {
  private readonly orders = new Map<number, LastOrder>();
  private readonly evacuated = new Set<number>();
  private readonly shelterRequests = new Map<number, Set<number>>();
  private readonly manualSiege = new Set<number>();
  private scoutId?: number;
  private scoutGoal?: { point: Vec2i; tick: number };
  private retreatUntil = -1;
  private readonly deployed = new Set<number>();
  // PlayerView exposes unit actions. Remember the global cooldown for commands we issued.
  private readonly nextAbility = new Map<number, number>();
  private lastSpread = -1000;

  private move(frame: AIFrame, group: readonly Unit[], key: string, target: Vec2i,
    assault: boolean, formation: FormationType, interval: number): boolean {
    const units = group.filter(u => this.ready(frame, u, key, interval));
    if (!units.length) return false;
    const accepted = frame.budget.issue({
      type: assault ? 'attack_move' : 'move', playerId: frame.view.playerId,
      entityIds: ids(units), target: { x: target.x, y: target.y }, formation,
    });
    if (accepted) {
      for (const u of units) this.orders.set(u.id, { key, tick: frame.view.tick });
    }
    return accepted;
  }

  private ready(frame: AIFrame, unit: Unit, key: string, interval: number): boolean {
    const last = this.orders.get(unit.id);
    return frame.budget.available(unit.id) &&
      (!last || last.key !== key || frame.view.tick - last.tick >= interval);
  }

  private focus(frame: AIFrame, group: readonly Unit[], enemy: Unit): void {
    const key = 'focus-' + enemy.id;
    const units = group.filter(u => this.ready(frame, u, key, 500) &&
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
  private breakLostFocus(frame: AIFrame): void {
    const visible = new Map(frame.view.visibleEnemies.map(e => [e.id, e]));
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
    for (const [id, group] of missing) this.move(frame, group.units, 'search-' + id, group.point, false, 'line', 400);
  }

  /** The engine resolves splash at the recorded impact point after projectile flight. */
  private clearShot(frame: AIFrame, gun: Unit, target: Unit): boolean {
    const weapon = frame.defs.get(gun.defId)?.combat?.weapons[0];
    if (!weapon || !weapon.friendlyFire || !weapon.splashRadiusMilli) return true;
    const distance = distMilli(gun.x, gun.y, target.x, target.y);
    if (distance < weapon.minRangeMilli) return false;
    const flight = Math.ceil(distance / Math.max(1, weapon.projectileSpeedMilliPerTick));
    return frame.own.every(ally => {
      const speed = frame.defs.get(ally.defId)?.locomotion?.speedMilliPerTick ?? 0;
      // An actor can start moving before our next observation (including a fresh escort order).
      const margin = weapon.splashRadiusMilli + speed * (flight + frame.rules.cadence);
      return sq(ally, target) > margin * margin;
    });
  }

  private siegeDiscipline(frame: AIFrame): void {
    const machines = frame.army.filter(u => frame.defs.get(u.defId)?.tags.includes('siege'));
    const unarmed: Unit[] = [];
    const halt: Unit[] = [];
    for (const gun of machines) {
      if (!this.manualSiege.has(gun.id)) {
        // A newly observed engine can already be engaging on aggressive stance.
        // Movement clears the old lock; set no_attack on the following observation.
        if (gun.action === 'attacking') {
          this.move(frame, [gun], 'cease-fire', frame.home ?? gun, false, 'line', 0);
        } else {
          unarmed.push(gun);
        }
        continue;
      }
      // PlayerView omits the current target. A gun which looked idle can still have
      // acquired a distant target before its stance changed. Explicitly clear it once.
      if (this.orders.get(gun.id)?.key === 'enter-manual-fire') {
        halt.push(gun);
        continue;
      }
      const lock = this.orders.get(gun.id)?.focus;
      if (!lock) continue;
      const enemy = frame.view.visibleEnemies.find(e => e.id === lock.id);
      const cover = frame.army.filter(e => e.id !== this.scoutId && !frame.defs.get(e.defId)?.tags.includes('siege') &&
        sq(gun, e) <= 5200 ** 2);
      if (!enemy || cover.length < 2 || !this.clearShot(frame, gun, enemy)) halt.push(gun);
    }
    if (halt.length && frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: ids(halt) })) {
      for (const gun of halt) this.orders.delete(gun.id);
    }
    if (unarmed.length && frame.budget.issue({
      type: 'set_stance', playerId: frame.view.playerId, entityIds: ids(unarmed), stance: 'no_attack',
    })) {
      for (const gun of unarmed) {
        this.manualSiege.add(gun.id);
        this.orders.set(gun.id, { key: 'enter-manual-fire', tick: frame.view.tick });
      }
    }
  }

  private activateAbilities(frame: AIFrame, abilities: Iterable<AbilityDef>): void {
    if (frame.rules.microDepth < 2 || !frame.view.visibleEnemies.length) return;
    const sorted = [...abilities].sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    for (const ability of sorted) {
      const effects = ability.effects;
      const ready = frame.army.filter(u => {
        if (!frame.budget.available(u.id) || (this.nextAbility.get(u.id) ?? 0) > frame.view.tick) return false;
        const def = frame.defs.get(u.defId)!;
        if (!ability.appliesToDefIds.includes(def.id) && !ability.appliesToTags.some(t => def.tags.includes(t))) return false;
        const reach = def.combat!.weapons[0]?.maxRangeMilli ?? 0;
        return frame.view.visibleEnemies.some(enemy => {
          const mark = frame.enemyDefs.get(enemy.defId);
          if (!mark) return false;
          const edge = (def.footprint.radiusMilli ?? 300) + (mark.footprint.radiusMilli ??
            Math.max(mark.footprint.tilesX ?? 1, mark.footprint.tilesY ?? 1) * 500);
          const d = sq(u, enemy);
          const threat = mark.combat?.weapons[0];
          if ((effects.meleeArmorAdd > 0 || effects.pierceArmorAdd > 0) && threat &&
              d <= (edge + Math.max(1700, threat.maxRangeMilli + 300)) ** 2) return true;
          if (effects.attackCooldownPct > 0 && reach && d <= (edge + reach) ** 2) return true;
          return (effects.chargeInstant || effects.speedPct > 0) && mark.kind === 'unit' &&
            u.hp * 4 >= u.maxHp && d <= (edge + 7000) ** 2 &&
            (d > (edge + reach) ** 2 || u.action === 'attacking');
        });
      });
      if (ready.length && frame.budget.issue({ type: 'use_ability', playerId: frame.view.playerId,
        entityIds: ids(ready), abilityId: ability.id })) {
        for (const unit of ready) this.nextAbility.set(unit.id, frame.view.tick + ability.cooldownTicks);
      }
    }
  }

  private retreatFromForts(frame: AIFrame, memory: ScoutMemory, enemies: Unit[]): void {
    const home = frame.home!;
    for (const fort of memory.fortifications) {
      // Count the fight at this position. Reinforcements at the TC cannot cover an assault party.
      const local = frame.army.filter(u => sq(u, fort) < (fort.radius + 1800) ** 2);
      const exposed = local.filter(u => {
        if (sq(u, fort) >= fort.radius ** 2 || sq(u, home) <= 6500 ** 2 || !frame.budget.available(u.id)) return false;
        const support = local.filter(ally => sq(ally, u) <= 6500 ** 2);
        if (support.some(ally => frame.defs.get(ally.defId)?.tags.includes('siege'))) return false;
        const defenders = enemies.filter(enemy => sq(enemy, u) <= 6500 ** 2);
        return (defenders.length + 2) * 2 >= support.length * 3;
      });
      if (!exposed.length) continue;
      const from = center(exposed);
      const goal = memory.safeLeg(from, home) ? home : away(frame, from, fort, fort.radius + 1600);
      const key = 'withdraw-fort-' + fort.id;
      this.move(frame, exposed, key, goal, false, 'box', 80);
      for (const unit of exposed) this.deployed.delete(unit.id);
      frame.budget.hold(ids(exposed));
    }
    // Let withdrawing units finish clearing the firing line before they can join another wave.
    const regrouping = frame.army.filter(u => {
      const last = this.orders.get(u.id);
      return last?.key.startsWith('withdraw-fort-') && frame.view.tick - last.tick < 160;
    });
    frame.budget.hold(ids(regrouping));
  }

  defend(frame: AIFrame, memory: ScoutMemory, abilities: Iterable<AbilityDef>): void {
    this.siegeDiscipline(frame);
    const scout = frame.army.find(u => u.id === this.scoutId);
    // Emergency escape precedes build orders and normal scouting in the shared APM budget.
    if (scout) this.protectScout(frame, memory, scout);
    this.breakLostFocus(frame);
    const home = frame.home;
    if (!home) {
      this.activateAbilities(frame, abilities);
      return;
    }
    const enemies = frame.view.visibleEnemies.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.kind === 'unit' && def.combat && !def.gatherer;
    });
    const invaders = enemies.filter(e => sq(home, e) < 10_000 ** 2 &&
      (e.action === 'attacking' || sq(home, e) < 6300 ** 2));
    const shelters = frame.own.filter(e => {
      const def = frame.defs.get(e.defId);
      return def?.kind === 'building' && def.garrison && (e.constructionProgress ?? 1) >= 1;
    });
    const fleeing = new Map<number, { shelter: Unit; units: Unit[]; threat: Unit }>();
    const atShelter = new Map<Unit, Unit[]>();
    for (const worker of frame.workers) {
      const threat = nearest(worker, enemies);
      const reach = threat ? (frame.enemyDefs.get(threat.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0) + 1850 : 0;
      if (threat && sq(worker, threat) < reach ** 2) {
        const shelter = nearest(worker, shelters) ?? home;
        const group = fleeing.get(shelter.id) ?? { shelter, units: [], threat };
        group.units.push(worker);
        fleeing.set(shelter.id, group);
      } else if (this.evacuated.has(worker.id)) {
        const shelter = nearest(worker, shelters);
        const reach = (shelter ? frame.defs.get(shelter.defId)?.footprint.tilesX ?? 2 : 0) * 500 + 1800;
        if (invaders.length && shelter && sq(shelter, worker) < reach ** 2) {
          const group = atShelter.get(shelter) ?? [];
          group.push(worker);
          atShelter.set(shelter, group);
        } else if (worker.action !== 'moving' || frame.budget.issue({
          type: 'stop', playerId: frame.view.playerId, entityIds: [worker.id],
        })) {
          this.evacuated.delete(worker.id);
        }
      }
    }
    for (const { shelter, units, threat } of fleeing.values()) {
      // The current simulation executes movement to cover. Town centres/towers fire automatically.
      const clearance = (frame.defs.get(shelter.defId)?.footprint.tilesX ?? 2) * 500 + 1400;
      if (this.move(frame, units, 'shelter-' + shelter.id, away(frame, shelter, threat, clearance), false, 'line', 90)) {
        for (const u of units) this.evacuated.add(u.id);
      }
      frame.budget.hold(ids(units));
    }
    for (const [shelter, group] of atShelter) {
      const sent = this.shelterRequests.get(shelter.id) ?? new Set<number>();
      const garrison = frame.defs.get(shelter.defId)?.garrison;
      if (!garrison) continue;
      const waiting = group.filter(u => !sent.has(u.id) && garrison.allowedTags.some(tag =>
        frame.defs.get(u.defId)?.tags.includes(tag))).slice(0, Math.max(0, garrison.capacity - sent.size));
      // Workers reached cover first. If the host does not execute garrison they stay under
      // friendly fire support and remain eligible for further escape orders.
      if (waiting.length && frame.budget.issue({ type: 'garrison', playerId: frame.view.playerId,
        entityIds: ids(waiting), buildingId: shelter.id })) {
        for (const u of waiting) sent.add(u.id);
        this.shelterRequests.set(shelter.id, sent);
      }
      frame.budget.hold(ids(group));
    }
    if (!invaders.length && !fleeing.size) {
      for (const [buildingId] of this.shelterRequests) {
        if (!shelters.some(e => e.id === buildingId) || frame.budget.issue({
          type: 'ungarrison', playerId: frame.view.playerId, buildingId,
        })) this.shelterRequests.delete(buildingId);
      }
    }
    this.retreatFromForts(frame, memory, enemies);
    this.activateAbilities(frame, abilities);
    if (!invaders.length) return;
    const target = this.target(frame, home, invaders, false);
    if (target) {
      const defenders = frame.army.filter(u => (u.id !== scout?.id || sq(home, u) < 9000 ** 2) &&
        !frame.defs.get(u.defId)?.tags.includes('siege'));
      this.skirmish(frame, defenders, target);
      this.focus(frame, defenders, target);
      frame.budget.hold(ids(defenders));
    }
  }

  /** Concentrate fire on vulnerable specialists; raiders give exposed workers first priority. */
  private target(frame: AIFrame, from: Vec2i, choices: readonly Unit[], raid: boolean): Unit | undefined {
    let best: Unit | undefined, bestScore = -Infinity;
    for (const enemy of choices) {
      const def = frame.enemyDefs.get(enemy.defId);
      if (!def) continue;
      const priority = def.tags.includes('siege') || def.tags.includes('monk') ? 90 :
        def.gatherer ? (raid ? 120 : 56) : def.kind === 'unit' ? 65 : def.production?.canAdvanceAge ? 50 : 20;
      const score = (priority + Math.trunc(18 * (enemy.maxHp - enemy.hp) / Math.max(1, enemy.maxHp))) * 1_000_000 -
        Math.trunc(sq(from, enemy) / 5);
      if (score > bestScore || (score === bestScore && best && enemy.id < best.id)) { best = enemy; bestScore = score; }
    }
    return best;
  }

  private skirmish(frame: AIFrame, group: readonly Unit[], enemy: Unit): void {
    if (frame.rules.microDepth < 2) return;
    const localThreats = frame.view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'unit' &&
      frame.enemyDefs.get(e.defId)?.combat);
    for (const unit of group) {
      if (!frame.budget.available(unit.id)) continue;
      const def = frame.defs.get(unit.defId);
      const last = this.orders.get(unit.id);
      if (def?.tags.includes('cavalry') && unit.hp * 4 < unit.maxHp && frame.home) {
        if (sq(unit, frame.home) > 5500 ** 2) {
          this.move(frame, [unit], 'withdraw', frame.home, false, 'line', 240);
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
      const pursuer = nearest(unit, localThreats);
      if (!pursuer || unit.action !== 'attacking') continue;
      const reach = frame.enemyDefs.get(pursuer.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0;
      if (reach + 1000 >= weapon.maxRangeMilli || sq(unit, pursuer) > (reach + 1600) ** 2) continue;
      const retreat = away(frame, unit, pursuer, Math.min(3000, weapon.maxRangeMilli - reach));
      // Allow at least a reload between successive retreats to leave a firing window.
      if (last?.focus?.id === enemy.id && frame.view.tick - last.tick < weapon.reloadTicks) continue;
      this.move(frame, [unit], 'kite', retreat, false, 'line', weapon.reloadTicks);
    }
  }

  private protectScout(frame: AIFrame, memory: ScoutMemory, scout: Unit): void {
    const fort = nearest(scout, memory.fortifications.filter(f => sq(scout, f) < f.radius ** 2));
    const mobile = frame.rules.microDepth >= 2 && nearest(scout, frame.view.visibleEnemies.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      const weapon = def?.combat?.weapons[0];
      if (def?.kind !== 'unit' || !weapon || def.gatherer) return false;
      // A mounted defender can close several tiles in the time it takes to turn.
      // Break contact before aggro if its speed allows it to run the scout down.
      const speed = def.locomotion?.speedMilliPerTick ?? 0;
      const fast = speed * 10 >= (frame.defs.get(scout.defId)?.locomotion?.speedMilliPerTick ?? 1) * 8;
      const reach = fast ? Math.max(8000, weapon.maxRangeMilli + 3000) : weapon.maxRangeMilli + 2000;
      return sq(scout, e) < reach ** 2;
    }));
    const home = frame.home;
    if (mobile && home && sq(scout, home) > 7000 ** 2) this.retreatUntil = frame.view.tick + 420;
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

  private scout(frame: AIFrame, memory: ScoutMemory, unit: Unit, home: Unit): void {
    if (!frame.budget.available(unit.id)) return;
    const goal = this.scoutGoal;
    const elapsed = goal ? frame.view.tick - goal.tick : Infinity;
    if (goal && elapsed < 260 && sq(unit, goal.point) > 2200 ** 2 && unit.action === 'moving') return;
    // Avoid spending the whole low-APM budget retrying an unreachable endpoint.
    if (elapsed < Math.max(40, frame.rules.cadence)) return;
    const frontier = memory.frontier(frame.view, unit, home);
    if (!frontier) return;
    if (this.move(frame, [unit], 'scout-' + frontier.sector, frontier.point, false, 'line', 260)) {
      this.scoutGoal = { point: frontier.point, tick: frame.view.tick };
      memory.recordDestination(frontier.sector, frame.view.tick);
    }
  }

  /** Detach two guards with the siege train instead of sending cavalry ahead on a raid. */
  private siegeColumn(frame: AIFrame, memory: ScoutMemory, force: Unit[]): Unit[] {
    const machines = force.filter(e => frame.defs.get(e.defId)?.tags.includes('siege'));
    if (!machines.length) return force;
    const battery = machines[0]!; // Stable lead engine; a distant reinforcement must not pull the escort away.
    const troops = force.filter(e => !frame.defs.get(e.defId)?.tags.includes('siege'));
    const guards = [...troops].sort((a, b) => sq(a, battery) - sq(b, battery) || a.id - b.id).slice(0, 2);
    const remainder = troops.filter(e => !guards.includes(e));
    const visible = new Set(frame.view.visibleEnemies.map(e => e.id));
    const targets = memory.contacts.filter(e => !e.vacated);
    const buildingScore = (e: Unit) => {
      const def = frame.enemyDefs.get(e.defId);
      const fortified = def?.tags.includes('wall') || def?.tags.includes('defense') || def?.combat;
      const priority = fortified ? 90 : e.maxHp >= 1500 ? 45 : 15;
      return priority * 1000 + Math.min(5000, e.hp) - Math.trunc(sq(e, battery) / 18000);
    };
    const structures = targets.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building')
      .sort((a, b) => buildingScore(b) - buildingScore(a) || a.id - b.id);
    const objective = structures[0] ?? this.target(frame, battery, frame.view.visibleEnemies, false);
    if (!objective) return troops;

    const guardsClose = guards.length === 2 && guards.every(u => sq(u, battery) <= 5200 ** 2);
    const intruders = frame.view.visibleEnemies.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.kind === 'unit' && def.combat && !def.gatherer && sq(e, battery) <= 5500 ** 2;
    });
    const intercept = this.target(frame, battery, intruders, false);
    if (intercept && guardsClose) {
      this.focus(frame, guards, intercept);
    } else {
      const facing = normalizeMilli(objective.x - battery.x, objective.y - battery.y);
      const screen = { x: battery.x + facing.x * 2, y: battery.y + facing.y * 2 };
      const displaced = guards.filter(g => sq(g, screen) > 1700 ** 2 || g.action === 'attacking' || this.orders.get(g.id)?.focus);
      this.move(frame, displaced, 'screen-siege', screen, false, 'line', 48);
    }

    for (const gun of machines) {
      if (!this.manualSiege.has(gun.id) || !frame.budget.available(gun.id)) continue;
      const guarded = guards.length === 2 && guards.every(g => sq(gun, g) <= 5200 ** 2);
      if (!guarded) {
        if (gun.id !== battery.id && guardsClose && frame.home && sq(gun, frame.home) < sq(battery, frame.home) &&
            memory.safeLeg(gun, battery)) {
          this.move(frame, [gun], 'join-siege-column', battery, false, 'box', 120);
          continue;
        }
        // An order from the last decision could still be marching/chasing. Wait for
        // the escort to arrive instead of moving artillery into the fight on its own.
        if (gun.action === 'moving' || gun.action === 'attacking' || this.orders.get(gun.id)?.focus) {
          if (frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: [gun.id] })) this.orders.delete(gun.id);
        }
        continue;
      }
      const weapon = frame.defs.get(gun.defId)?.combat?.weapons[0];
      if (!weapon) continue;
      const clear = (e: Unit) => visible.has(e.id) && this.clearShot(frame, gun, e);
      const mark = structures.find(clear) ?? this.target(frame, gun, frame.view.visibleEnemies.filter(clear), false);
      if (mark) {
        const footprint = frame.enemyDefs.get(mark.defId)?.footprint;
        const half = footprint?.shape === 'grid' ? (footprint.tilesX ?? 1) * 500 : footprint?.radiusMilli ?? 300;
        if (sq(gun, mark) <= (weapon.maxRangeMilli + half) ** 2) {
          this.focus(frame, [gun], mark);
          continue;
        }
      }
      // March in short legs. A last-known structure is only a position until reacquired.
      const destination = mark ?? objective;
      const range = Math.max(weapon.minRangeMilli + 500, weapon.maxRangeMilli - 400);
      const distance = distMilli(gun.x, gun.y, destination.x, destination.y);
      const stride = Math.min(3000, distance - range);
      if (stride > 0) {
        const point = {
          x: gun.x + Math.trunc((destination.x - gun.x) * stride / distance),
          y: gun.y + Math.trunc((destination.y - gun.y) * stride / distance),
        };
        this.move(frame, [gun], 'approach-' + destination.id, point, false, 'box', 40);
      }
    }
    return remainder;
  }

  private advance(frame: AIFrame, memory: ScoutMemory, group: Unit[], raid: boolean): void {
    if (!group.length) return;
    const from = center(group);
    const targets = frame.view.visibleEnemies.filter(e => sq(from, e) < 8600 ** 2);
    const target = this.target(frame, from, targets, raid);
    if (target) {
      if (frame.rules.microDepth >= 3 && group.length >= 3) {
        const artillery = targets.find(e => (frame.enemyDefs.get(e.defId)?.combat?.weapons[0]?.splashRadiusMilli ?? 0) > 0);
        if (artillery && frame.view.tick - this.lastSpread >= 120) {
          const clustered = group.filter(u => sq(u, from) < 1800 ** 2);
          if (clustered.length >= 3 && this.move(frame, group, 'spread', away(frame, from, artillery, 1300), false, 'staggered', 120)) {
            this.lastSpread = frame.view.tick;
            return;
          }
        }
        if (artillery && frame.view.tick - this.lastSpread < 24) return;
      }
      this.skirmish(frame, group, target);
      const siegeTarget = this.target(frame, from, targets.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building'), false);
      if (siegeTarget) {
        const antiBuilding = group.filter(e => {
          const def = frame.defs.get(e.defId);
          return def?.tags.includes('siege') && (def.combat?.weapons[0]?.damageByClass.building ?? 0) >= 30;
        });
        this.focus(frame, antiBuilding, siegeTarget);
        frame.budget.hold(ids(antiBuilding));
      }
      this.focus(frame, group, target);
      return;
    }
    // A landmark is a stable strategic destination. Worker sightings can serve a mobile raid.
    const locations = memory.contacts.filter(e => !e.vacated);
    const landmarks = locations.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building');
    const workers = locations.filter(e => frame.enemyDefs.get(e.defId)?.gatherer);
    const objective = raid ? nearest(from, workers) ?? nearest(from, landmarks) :
      this.target(frame, from, landmarks, false) ?? nearest(from, workers) ?? nearest(from, locations);
    if (!objective) return;
    const splash = frame.rules.microDepth >= 3 && memory.contacts.some(e =>
      (frame.enemyDefs.get(e.defId)?.combat?.weapons[0]?.splashRadiusMilli ?? 0) > 0);
    const formation = splash ? 'staggered' : raid ? 'flank' : 'box';
    this.move(frame, group, (raid ? 'raid-' : 'advance-') + objective.id + '-' + formation,
      objective, true, formation, 360);
  }

  /** Form each replacement wave from troops which have actually reached one another. */
  private muster(frame: AIFrame, memory: ScoutMemory, force: Unit[], home: Unit): Unit[] {
    const known = memory.contacts.filter(e => !e.vacated);
    const objective = nearest(home, known.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building')) ??
      nearest(home, known);
    if (!objective) return [];
    if (force.filter(u => this.deployed.has(u.id)).length < 2) this.deployed.clear();
    const isSiege = (u: Unit) => frame.defs.get(u.defId)?.tags.includes('siege');
    const guards = force.filter(u => this.deployed.has(u.id) && !isSiege(u));
    for (const gun of force.filter(isSiege)) {
      if (guards.filter(u => sq(u, gun) <= 3500 ** 2).length >= 2) this.deployed.add(gun.id);
    }
    const recruits = force.filter(u => !this.deployed.has(u.id) && frame.budget.available(u.id));
    const dir = normalizeMilli(objective.x - home.x, objective.y - home.y);
    const distance = distMilli(home.x, home.y, objective.x, objective.y);
    const stride = Math.min(6300, Math.trunc(distance / 2));
    const forward = { x: home.x + Math.trunc(dir.x * stride / 1000), y: home.y + Math.trunc(dir.y * stride / 1000) };
    const waitingGun = recruits.find(isSiege);
    // Have escorts come to a new engine. An unguarded ram must not lead the march to muster.
    const rally = waitingGun && memory.safeLeg(home, waitingGun) ? waitingGun :
      memory.safeLeg(home, forward) ? forward : home;
    // An already assembled force in the field need not march back via the rally point.
    const front = recruits.filter(u => sq(u, rally) <= 3000 ** 2 ||
      (sq(u, home) > 5200 ** 2 && sq(u, objective) < sq(home, objective)));
    if (front.length >= frame.rules.attackSize) {
      for (const lead of front) {
        const column = front.filter(u => sq(u, lead) <= 3500 ** 2);
        if (column.length < frame.rules.attackSize) continue;
        if (column.some(isSiege) && column.filter(u => !isSiege(u)).length < 2) continue;
        for (const u of column) this.deployed.add(u.id);
        break;
      }
    }
    const gathering = recruits.filter(u => !this.deployed.has(u.id) && !isSiege(u) &&
      (sq(u, rally) > 1600 ** 2 || u.action === 'attacking'));
    this.move(frame, gathering, 'muster', rally, false, 'box', 160);
    return force.filter(u => this.deployed.has(u.id));
  }

  maneuver(frame: AIFrame, memory: ScoutMemory): void {
    const home = frame.home;
    if (!home || !frame.army.length) return;
    const mobile = frame.army.filter(e => !frame.defs.get(e.defId)?.tags.includes('siege'));
    const needEscorts = mobile.length < frame.army.length &&
      mobile.length <= 2 && memory.contacts.some(e => !e.vacated);
    if (needEscorts) this.scoutId = undefined;
    let scout = mobile.find(e => e.id === this.scoutId);
    if (!needEscorts && !scout && (!memory.contacts.length || mobile.some(e => frame.defs.get(e.defId)?.tags.includes('light_cavalry')))) {
      scout = [...mobile].sort((a, b) => {
        const rating = (u: Unit) => {
          const def = frame.defs.get(u.defId);
          return (def?.visionRadiusTiles ?? 0) * (def?.locomotion?.speedMilliPerTick ?? 0);
        };
        return rating(b) - rating(a) || a.id - b.id;
      })[0];
      this.scoutId = scout?.id;
      this.scoutGoal = undefined;
      this.retreatUntil = -1;
    }
    const force = this.muster(frame, memory, frame.army.filter(e => e.id !== scout?.id), home);
    if (force.length) {
      let main = this.siegeColumn(frame, memory, force);
      if (frame.rules.microDepth >= 3 && main.length >= frame.rules.attackSize + 3) {
        const mounted = main.filter(e => frame.defs.get(e.defId)?.tags.includes('cavalry'));
        const raiders = mounted.length >= 2 ? mounted.slice(0, 2) : [];
        const reserve = nearest(home, main.filter(u => !raiders.includes(u)));
        this.advance(frame, memory, raiders, true);
        if (reserve && sq(reserve, home) > 7000 ** 2) this.move(frame, [reserve], 'guard', home, false, 'box', 400);
        main = main.filter(e => !raiders.includes(e) && e !== reserve);
      }
      this.advance(frame, memory, main, false);
    }
    if (scout) this.scout(frame, memory, scout, home);
    // Forget orders for casualties; controllers are long-lived across the four ages.
    const living = new Set(frame.own.map(e => e.id));
    for (const id of this.deployed) if (!living.has(id)) this.deployed.delete(id);
    for (const id of this.nextAbility.keys()) if (!living.has(id)) this.nextAbility.delete(id);
    for (const id of this.orders.keys()) if (!living.has(id)) this.orders.delete(id);
    for (const id of this.manualSiege) if (!living.has(id)) this.manualSiege.delete(id);
    for (const id of this.evacuated) if (!living.has(id)) this.evacuated.delete(id);
  }
}

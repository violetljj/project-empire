import type { AbilityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { CountdownPlan } from './countdown-crisis.js';
import { clearSiegeShot } from './tactical-micro.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const ids = (group: readonly Unit[]) => group.map(u => u.id);
const pointKey = (p: Vec2i) => p.x + ',' + p.y;

function approach(frame: AIFrame, objective: Vec2i, distance: number): Vec2i {
  const origin = frame.home ?? frame.army[0] ?? objective;
  const dir = normalizeMilli(origin.x - objective.x, origin.y - objective.y);
  const reach = Math.min(distance, Math.trunc(distMilli(origin.x, origin.y, objective.x, objective.y) / 2));
  return { x: objective.x + Math.trunc(dir.x * reach / 1000), y: objective.y + Math.trunc(dir.y * reach / 1000) };
}

function defenderTarget(frame: AIFrame, position: Vec2i, sacred: boolean): Unit | undefined {
  let best: Unit | undefined, bestScore = -Infinity;
  for (const e of frame.view.visibleEnemies) {
    const d = frame.enemyDefs.get(e.defId);
    if (d?.kind !== 'unit' || (d.gatherer && e.action !== 'attacking')) continue;
    const distance = sq(e, position);
    const reach = Math.max(7000, ...d.combat?.weapons.map(w => w.maxRangeMilli + 2500) ?? []);
    if (distance > reach ** 2 || (!d.combat && !(sacred && d.tags.includes('monk')))) continue;
    const priority = sacred && d.tags.includes('monk') ? 3 : d.tags.includes('siege') ? 2 : 1;
    const score = priority * 100_000_000 - distance;
    if (score > bestScore || (score === bestScore && best && e.id < best.id)) { best = e; bestScore = score; }
  }
  return best;
}

/** A public victory clock overrides troop muster, remote raids and scout duty.
 * A held order is retried when interrupted; it is not rebuilt on every tick. */
export class CountdownBattle {
  private mission?: string;
  private launched = false;
  private readonly orders = new Map<number, { key: string; tick: number }>();
  private readonly unloads = new Set<number>();
  private readonly cooldowns = new Map<number, number>();

  reset(frame?: AIFrame): void {
    if (!this.mission) return;
    if (frame) {
      const travelling = frame.own.filter(u => this.orders.has(u.id) && frame.budget.available(u.id) &&
        (u.action === 'moving' || u.action === 'attacking'));
      if (travelling.length) frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: ids(travelling) });
    }
    this.mission = undefined;
    this.launched = false;
    this.orders.clear();
    this.unloads.clear();
  }

  run(frame: AIFrame, crisis: CountdownPlan, abilities: Iterable<AbilityDef>): void {
    const objective = crisis.target ?? crisis.anchor ?? crisis.visibleTarget;
    if (!objective) { this.reset(frame); return; }
    const key = [crisis.mode, crisis.kind, pointKey(objective), crisis.anchor?.id ?? ''].join('/');
    if (this.mission !== key) {
      this.reset();
      this.mission = key;
    }
    const living = new Set(frame.own.map(u => u.id));
    for (const id of this.orders.keys()) if (!living.has(id)) this.orders.delete(id);
    for (const id of this.cooldowns.keys()) if (!living.has(id)) this.cooldowns.delete(id);
    const army = frame.army.filter(u => frame.budget.available(u.id));
    const monks = frame.own.filter(u => frame.budget.available(u.id) &&
      frame.defs.get(u.defId)?.tags.some(t => t === 'monk' || t === 'healer'));
    const sacred = crisis.kind === 'sacred_sites';
    const hold = crisis.mode === 'hold';
    const rally = approach(frame, objective, 5600);
    if (crisis.mode === 'assault' || (!hold && army.length > 0 && army.filter(u => sq(u, rally) <= 7000 ** 2).length >=
        Math.min(6, army.length))) this.launched = true;
    const advancing = this.launched && !hold;
    // Sightings from an earlier view are coordinates only. Gaia sacred sites
    // are captured by a monk's presence and must never receive attack_target.
    const visible = crisis.visibleTarget && frame.view.visibleEnemies.find(e => e.id === crisis.visibleTarget!.id);
    const target = hold || (sacred && advancing) ? defenderTarget(frame, objective, sacred) : advancing ? visible : undefined;
    const destination = hold ? objective : advancing ? objective : rally;
    if (target) {
      const clear = army.filter(u => clearSiegeShot(frame, u, target));
      this.focus(frame, clear, target);
      // A friendly formation in the predicted blast zone takes precedence over
      // a shot. Keep that artillery outside the melee until its lane clears.
      const blocked = army.filter(u => !clear.includes(u));
      this.move(frame, blocked, approach(frame, objective, 5000), false);
    } else this.move(frame, army, destination, advancing);

    // A separate formation places the monks inside the three-tile capture
    // radius even when twenty soldiers are occupying their own formation slots.
    this.move(frame, monks, sacred || hold ? objective : approach(frame, destination, 2800), false);
    if (advancing || hold) {
      this.useAbilities(frame, army, abilities, destination);
      this.releaseCrew(frame, army, objective);
    }
    frame.budget.hold([...ids(army), ...ids(monks)]);
  }

  private focus(frame: AIFrame, units: Unit[], mark: Unit): void {
    const key = 'attack/' + mark.id, tick = frame.view.tick;
    const group = units.filter(u => {
      const last = this.orders.get(u.id);
      return last?.key !== key || (u.action === 'idle' && tick - last.tick >= 30);
    });
    if (group.length && frame.budget.issue({ type: 'attack_target', playerId: frame.view.playerId,
      entityIds: ids(group), targetEntityId: mark.id })) {
      for (const u of group) this.orders.set(u.id, { key, tick });
    }
  }

  private move(frame: AIFrame, units: Unit[], to: Vec2i, assault: boolean): void {
    const key = (assault ? 'advance/' : 'move/') + pointKey(to), tick = frame.view.tick;
    const group = units.filter(u => {
      const last = this.orders.get(u.id);
      if (last?.key !== key) return true;
      return (u.action === 'idle' || (!assault && u.action === 'attacking')) &&
        sq(u, to) > 3000 ** 2 && tick - last.tick >= 50;
    });
    if (group.length && frame.budget.issue({ type: assault ? 'attack_move' : 'move', playerId: frame.view.playerId,
      entityIds: ids(group), target: { x: to.x, y: to.y }, formation: 'box' })) {
      for (const u of group) this.orders.set(u.id, { key, tick });
    }
  }

  private releaseCrew(frame: AIFrame, units: Unit[], objective: Vec2i): void {
    for (const u of units) {
      const d = frame.defs.get(u.defId);
      if (!d?.garrison?.capacity || !d.locomotion || !d.tags.includes('siege') ||
          sq(u, objective) > 4200 ** 2 || this.unloads.has(u.id) || !frame.budget.available(u.id)) continue;
      if (frame.budget.issue({ type: 'ungarrison', playerId: frame.view.playerId, buildingId: u.id })) this.unloads.add(u.id);
    }
  }

  private useAbilities(frame: AIFrame, army: Unit[], abilities: Iterable<AbilityDef>, destination: Vec2i): void {
    const tick = frame.view.tick;
    for (const a of [...abilities].sort((x, y) => x.id < y.id ? -1 : x.id > y.id ? 1 : 0)) {
      const effects = a.effects;
      const group = army.filter(u => {
        if (!frame.budget.available(u.id) || !this.orders.has(u.id) || (this.cooldowns.get(u.id) ?? 0) > tick) return false;
        const d = frame.defs.get(u.defId)!;
        if (!a.appliesToDefIds.includes(d.id) && !d.tags.some(t => a.appliesToTags.includes(t))) return false;
        if (effects.speedPct > 0 && sq(u, destination) > 4000 ** 2) return true;
        const range = Math.max(3000, ...d.combat!.weapons.map(w => w.maxRangeMilli + 900));
        return frame.view.visibleEnemies.some(e => sq(u, e) <= range ** 2) &&
          (effects.chargeInstant || effects.attackCooldownPct > 0 || effects.meleeArmorAdd > 0 || effects.pierceArmorAdd > 0);
      });
      if (group.length && frame.budget.issue({ type: 'use_ability', playerId: frame.view.playerId, abilityId: a.id, entityIds: ids(group) })) {
        for (const u of group) this.cooldowns.set(u.id, tick + a.cooldownTicks);
      }
    }
  }
}

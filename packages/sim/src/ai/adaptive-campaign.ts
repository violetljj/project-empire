import { SIM_TPS, type AgeDef, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { resourceKeys } from './ai-context.js';
import type { ScoutMemory, Sighting } from './scout-memory.js';
import { spatialFor } from './ai-spatial.js';
import { sq } from './unit-micro.js';

type Unit = VisibleEntityView;
type Priority = 'develop' | 'defend' | 'attack';

export interface CampaignPlan {
  priority: Priority;
  screen?: { enemy: Unit; ids: readonly number[] };
  objective?: Sighting;
  /** Only reads as a veto when a known attack was abandoned or home needs the army. */
  holdOffensive: boolean;
  postponeAge: boolean;
}

const ATTACK_WINDOW = 15 * SIM_TPS;
const RECONSIDER_AFTER = 35 * SIM_TPS;

interface AttackWatch {
  target: Sighting;
  troops: readonly number[];
  distance: number;
  damageBaseline: number;
  deadline: number;
}

/** Keep a short, evidence-driven commitment above the existing production and combat controllers. */
export class AdaptiveCampaign {
  private priority: Priority = 'develop';
  private target?: Sighting;
  private watch?: AttackWatch;
  private readonly rejected = new Map<number, number>();
  private recallUntil = 0;

  constructor(private readonly adaptive = true) {}

  plan(frame: AIFrame, memory: ScoutMemory, nextAge: AgeDef | undefined, economicStall: boolean): CampaignPlan {
    const now = frame.view.tick;
    for (const [id, until] of this.rejected) if (until <= now) this.rejected.delete(id);
    this.observeAttack(frame, memory);

    const { home, army, workers } = frame;
    const spatial = spatialFor(frame);
    const threats = frame.view.visibleEnemies.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      if (def?.kind !== 'unit' || !def.combat?.weapons.length || def.gatherer || def.tags.includes('ship')) return false;
      const reach = def.combat.weapons[0]!.maxRangeMilli + 4200;
      return !!home && sq(e, home) <= 7200 ** 2 ||
        spatial.any('workers', e, reach, w => sq(e, w) <= reach ** 2);
    });
    const threat = threats.reduce<Unit | undefined>((closest, e) =>
      !closest || (home && sq(home, e) < sq(home, closest)) ? e : closest, undefined);
    const defenders: number[] = [];
    let uncovered = 0;
    let underAttack = false;
    let localCount = 0;
    if (threat) {
      const local = threats.filter(e => sq(e, threat) <= 8500 ** 2);
      localCount = local.length;
      underAttack = local.some(e => e.action === 'attacking');
      const attackers = local.reduce((sum, foe) => sum + this.strength(frame, foe, true), 0);
      const foeTags = frame.enemyDefs.get(threat.defId)!.tags;
      const horse = foeTags.includes('cavalry') && !foeTags.includes('ranged');
      const screenReach = this.adaptive ? 15_000 : 11_000;
      const candidates = army.filter(u => sq(u, threat) <= screenReach ** 2 &&
        !frame.defs.get(u.defId)?.tags.includes('siege') && frame.safeLeg(u, threat))
        .map(u => {
          const d = frame.defs.get(u.defId)!;
          const strength = this.strength(frame, u, false) *
            (horse && d.tags.includes('anti_cavalry') ? 2 : 1);
          const travel = Math.trunc(distFrom(u, threat) / Math.max(1, d.locomotion?.speedMilliPerTick ?? 1));
          return { u, strength, cost: travel - 2 * strength };
        }).sort((a, b) => a.cost - b.cost || a.u.id - b.u.id);
      let reserve = 0;
      for (const candidate of candidates) {
        defenders.push(candidate.u.id);
        reserve += candidate.strength;
        if (reserve >= attackers + 3) break;
      }
      uncovered = Math.max(0, attackers - reserve);
    }

    const primary = memory.campaignObjective;
    const objective = this.adaptive ? this.chooseObjective(frame, memory, primary) : undefined;
    const surplus = Math.max(0, army.length - defenders.length - frame.rules.attackSize);
    const nearAge = nextAge && resourceKeys.every(k => 4 * frame.view.resources[k] >= 3 * nextAge.advanceCost[k]);
    const scores: Record<Priority, number> = {
      develop: 28 + (nearAge ? 20 : 0) + (economicStall ? 32 : 0) + (workers.length < 10 ? 16 : 0),
      defend: threat ? 22 + 3 * Math.min(20, uncovered) + (underAttack ? 12 : 0) : 0,
      attack: objective && surplus > 0 ? 24 + Math.min(32, 3 * surplus) + (objective.id !== primary?.id ? 8 : 0) : 0,
    };
    let priority: Priority = 'develop';
    for (const candidate of ['defend', 'attack'] as const) {
      if (scores[candidate] + (candidate === this.priority ? 5 : 0) >
        scores[priority] + (priority === this.priority ? 5 : 0)) priority = candidate;
    }
    if (priority === 'defend' && uncovered >= 4 && (underAttack || surplus === 0)) {
      this.recallUntil = now + 5 * SIM_TPS;
    } else if (now < this.recallUntil && localCount >= 4) {
      // An army that pauses between swings can still contest the same mine.
      this.recallUntil = now + 5 * SIM_TPS;
    }
    const emergency = now < this.recallUntil;
    const holdOffensive = emergency || (!objective && this.rejected.size > 0);
    this.priority = emergency ? 'defend' : priority;
    this.target = objective;
    if (holdOffensive || !objective || this.watch?.target.id !== objective.id) this.watch = undefined;
    return {
      priority: this.priority,
      screen: threat ? { enemy: threat, ids: defenders } : undefined,
      objective,
      holdOffensive,
      postponeAge: this.adaptive && emergency,
    };
  }

  /** Start the watchdog only after a corresponding field order has used the ordinary order budget. */
  record(frame: AIFrame): void {
    const target = this.target;
    if (!target || this.watch || frame.campaign?.holdOffensive) return;
    for (const command of frame.budget.commands) {
      const matches = command.type === 'attack_target' ? command.targetEntityId === target.id :
        command.type === 'attack_move' && sq(command.target, target) <= 1400 ** 2;
      if (!matches || !('entityIds' in command)) continue;
      const troops = command.entityIds.slice(0, 8);
      const field = frame.army.filter(unit => troops.includes(unit.id));
      if (!field.length) continue;
      this.watch = { target, troops, distance: this.distanceTo(field, target),
        damageBaseline: target.hp, deadline: frame.view.tick + ATTACK_WINDOW };
      return;
    }
  }

  private observeAttack(frame: AIFrame, memory: ScoutMemory): void {
    const watch = this.watch;
    if (!watch) return;
    const now = frame.view.tick;
    const visible = frame.view.visibleEnemies.find(e => e.id === watch.target.id);
    const contact = memory.contacts.find(e => e.id === watch.target.id);
    if (!contact || contact.vacated) {
      this.watch = undefined;
      return;
    }
    const field = frame.army.filter(e => watch.troops.includes(e.id));
    const distance = this.distanceTo(field, watch.target);
    if (field.length * 3 <= watch.troops.length * 2) {
      this.rejected.set(watch.target.id, now + RECONSIDER_AFTER);
      this.watch = undefined;
    } else if (distance + 1200 <= watch.distance || visible && visible.hp + 12 <= watch.damageBaseline) {
      watch.distance = Math.min(distance, watch.distance);
      watch.damageBaseline = Math.min(watch.damageBaseline, visible?.hp ?? watch.damageBaseline);
      watch.deadline = now + ATTACK_WINDOW;
    } else if (now >= watch.deadline) {
      this.rejected.set(watch.target.id, now + RECONSIDER_AFTER);
      this.watch = undefined;
    }
  }

  private chooseObjective(frame: AIFrame, memory: ScoutMemory, primary?: Sighting): Sighting | undefined {
    if (this.watch && !this.rejected.has(this.watch.target.id)) {
      return memory.contacts.find(e => e.id === this.watch!.target.id && !e.vacated);
    }
    if (primary && !primary.vacated && !this.rejected.has(primary.id)) return primary;
    if (!this.rejected.size || !frame.home) return;
    const from = frame.home;
    let best: Sighting | undefined;
    let bestScore = -Infinity;
    for (const e of memory.campaignContacts) {
      const age = frame.view.tick - e.lastSeenTick;
      const def = frame.enemyDefs.get(e.defId);
      if (e.vacated || age > ATTACK_WINDOW || this.rejected.has(e.id) ||
          !(def?.gatherer || def?.production || def?.dropOffResources?.length) || !memory.safeLeg(from, e)) continue;
      const score = (def.gatherer ? 22000 : 18000) - distFrom(from, e) - 10 * age;
      if (score > bestScore || score === bestScore && e.id < (best?.id ?? Infinity)) {
        best = e;
        bestScore = score;
      }
    }
    return best;
  }

  private strength(frame: AIFrame, unit: Unit, enemy: boolean): number {
    const def = (enemy ? frame.enemyDefs : frame.defs).get(unit.defId);
    const cost = def?.cost;
    const value = cost ? Math.max(4, Math.trunc(resourceKeys.reduce((n, k) => n + cost[k], 0) / 16)) : 4;
    return Math.max(1, Math.trunc(value * unit.hp / Math.max(1, unit.maxHp)));
  }

  private distanceTo(units: readonly Unit[], point: Unit): number {
    return units.reduce((distance, u) => Math.min(distance, distFrom(u, point)), Infinity);
  }
}

function distFrom(a: Unit, b: Unit): number {
  // Integer distance estimate with an extra cost for a diagonal leg.
  const dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y);
  return Math.max(dx, dy) + Math.trunc(2 * Math.min(dx, dy) / 5);
}

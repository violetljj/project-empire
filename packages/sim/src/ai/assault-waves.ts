import type { AgeId, CivAIProfile, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { BattleOrders } from './combined-arms.js';
import type { ScoutMemory, Sighting } from './scout-memory.js';
import { EndgameSweep } from './endgame-sweep.js';
import { breaksBuildings, escorted, structurePriority } from './siege-support.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** Higher-aggression profiles launch at the opening of a power spike. */
export function assaultSize(age: AgeId, profile?: CivAIProfile): number {
  const caution = 100 - (profile?.aggression ?? 60);
  if (age === 'imperial') return 20 + Math.trunc(caution * 6 / 100);
  if (age === 'castle') return 12 + Math.trunc(caution * 6 / 100);
  return 6 + Math.trunc(caution * 2 / 100);
}

/** A fresh reinforcement column and a fighting vanguard have different contact pictures. */
export function marchColumns(force: Unit[], objective: Vec2i | undefined): Unit[][] {
  if (!objective || force.length < 4) return [force];
  const columns: Unit[][] = [];
  // The lead unit anchors each column. A long string of reinforcements cannot move its
  // centre backwards and make the vanguard lose a target already within weapons range.
  for (const unit of [...force].sort((a, b) => sq(a, objective) - sq(b, objective) || a.id - b.id)) {
    const column = columns.find(c => sq(c[0]!, unit) <= 7500 ** 2);
    if (column) column.push(unit);
    else columns.push([unit]);
  }
  return columns;
}

export class AssaultWaves {
  objective?: Sighting;
  private readonly deployed = new Set<number>();
  private readonly search = new EndgameSweep();
  private assemblingSince?: number;
  isDeployed(id: number): boolean { return this.deployed.has(id); }
  recall(id: number): void { this.deployed.delete(id); }

  muster(frame: AIFrame, memory: ScoutMemory, force: Unit[], home: Unit, orders: BattleOrders,
    crewSize: (ramId: number) => number,
    sweep: (units: Unit[], sector: number, point: Vec2i) => boolean): Unit[] {
    const known = memory.campaignContacts.filter(e => !e.vacated);
    const nearest = (a: Unit, b: Unit) => sq(home, a) - sq(home, b) || a.id - b.id;
    const objective = frame.campaign?.objective ?? memory.campaignObjective ?? known.sort((a, b) =>
      structurePriority(frame.enemyDefs.get(b.defId)) - structurePriority(frame.enemyDefs.get(a.defId)) || nearest(a, b))[0];
    this.objective = objective;
    if (!objective) {
      this.search.run(frame, memory, force, home, sweep);
      return [];
    }
    this.search.release(this.deployed);
    const living = new Set(force.map(u => u.id));
    for (const id of this.deployed) if (!living.has(id)) this.deployed.delete(id);
    const isSiege = (u: Unit) => frame.defs.get(u.defId)?.tags.includes('siege');
    const old = force.filter(u => this.deployed.has(u.id));
    if (old.length < 2 && !old.some(isSiege)) this.deployed.clear();
    const guards = old.filter(u => !isSiege(u));
    for (const gun of force.filter(isSiege)) {
      if (escorted(gun, guards)) this.deployed.add(gun.id);
    }
    const recruits = force.filter(u => !this.deployed.has(u.id) && frame.budget.available(u.id));
    const dir = normalizeMilli(objective.x - home.x, objective.y - home.y);
    const distance = distMilli(home.x, home.y, objective.x, objective.y);
    const stride = Math.min(6300, Math.trunc(distance / 2));
    const forward = { x: home.x + Math.trunc(dir.x * stride / 1000), y: home.y + Math.trunc(dir.y * stride / 1000) };
    const waitingGun = recruits.find(u => breaksBuildings(frame.defs.get(u.defId))) ?? recruits.find(isSiege);
    const rally = waitingGun && memory.safeLeg(home, waitingGun) ? waitingGun : memory.safeLeg(home, forward) ? forward : home;
    const assembly = recruits.filter(u => sq(u, rally) <= 5300 ** 2 ||
      (sq(u, home) > 5200 ** 2 && sq(u, objective) < sq(home, objective)));
    const opening = assaultSize(frame.view.age, frame.profile);
    const late = frame.view.age === 'castle' || frame.view.age === 'imperial';
    // Scale follow-up columns once the settlement can replace losses. Near the
    // cap, send the army already mustered rather than wait for impossible reinforcements.
    const massing = late && frame.workers.length >= 28 && force.length >= 40;
    const targetSize = massing ? Math.min(100, Math.max(40, Math.floor(force.length * 2 / 3))) : opening;
    if (assembly.length >= 4) this.assemblingSince ??= frame.view.tick;
    else this.assemblingSince = undefined;
    // A stranded field army with no workers cannot replenish. It may raid a
    // known undefended target or operate a guarded engine with the troops left.
    const lastStand = !frame.workers.length && !known.some(e => {
      const d = frame.enemyDefs.get(e.defId);
      return d?.kind === 'building' && d.combat?.weapons.length;
    });
    const defenders = known.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return frame.view.tick - e.lastSeenTick < 360 && def?.kind === 'unit' &&
        !def.gatherer && def.combat && sq(e, objective) <= 8000 ** 2;
    }).length;
    const targetDef = frame.enemyDefs.get(objective.defId);
    const economicTarget = targetDef?.gatherer || targetDef?.dropOffResources?.length ||
      targetDef?.production || targetDef?.resourceNode?.isFarm;
    const openingToRaid = frame.rules.microDepth >= 2 && !defenders && economicTarget &&
      frame.view.tick - objective.lastSeenTick <= 160 && frame.safeLeg(rally, objective);
    for (const lead of assembly) {
      const column = assembly.filter(u => sq(u, lead) <= (targetSize >= 20 ? 6500 : 4800) ** 2);
      const machines = column.filter(isSiege), engines = machines.length;
      const strength = column.length + machines.reduce((sum, gun) => sum + crewSize(gun.id), 0);
      const troops = column.length - engines;
      const waited = this.assemblingSince !== undefined && frame.view.tick - this.assemblingSince >= 900;
      const relieved = massing && (waited || frame.view.populationCap - frame.view.population < 3);
      const required = lastStand ? frame.rules.attackSize : relieved ? Math.min(opening, targetSize) :
        openingToRaid && !massing && !old.length ? Math.min(5, opening) : targetSize;
      const siegeOpening = engines && troops >= 4 && this.assemblingSince !== undefined &&
        frame.view.tick - this.assemblingSince >= 900 && troops >= 2 * defenders;
      if (!(engines && troops >= 2 && !frame.workers.length) && !siegeOpening && strength < required) continue;
      if (engines && troops < 2) continue;
      for (const u of column) this.deployed.add(u.id);
      this.assemblingSince = undefined;
      break;
    }
    const gathering = recruits.filter(u => !this.deployed.has(u.id) && !isSiege(u) &&
      (sq(u, rally) > 1700 ** 2 || u.action === 'attacking'));
    if (gathering.length) orders.move(gathering, 'muster', rally, 'box', 160);
    return force.filter(u => this.deployed.has(u.id));
  }
}

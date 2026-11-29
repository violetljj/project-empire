import type { AbilityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import { advanceInterval, type AIFrame } from './ai-context.js';
import { AssaultWaves, marchColumns } from './assault-waves.js';
import { UnitMicro, center, nearest, away, sq, ids } from './unit-micro.js';
import { combatObservations } from './combat-observations.js';
import { spatialFor } from './ai-spatial.js';
import { CombinedArms, type BattleOrders } from './combined-arms.js';
import { attackableOnRaid, deployFieldParties, layFieldworks } from './civ-fieldcraft.js';
import { WorkerShelter } from './worker-shelter.js';
import { WallArchers } from './wall-archers.js';
import { RamCrews } from './ram-crews.js';
import { SquadSkirmish } from './squad-skirmish.js';
import { treatyActive, TreatyMuster } from './treaty-muster.js';
import type { Posture } from './strategic-posture.js';
import type { ScoutMemory } from './scout-memory.js';
import { breaksBuildings, canStorm, clearSiegeShot, exposedAtFort, structurePriority } from './siege-support.js';
export { clearSiegeShot } from './siege-support.js';
type Unit = VisibleEntityView;

function hasEscort(frame: AIFrame, gun: Unit): boolean {
  let guards = 0;
  return spatialFor(frame).any('army', gun, 6500, u => !frame.defs.get(u.defId)?.tags.includes('siege') && ++guards === 2);
}

export class TacticalMicro extends UnitMicro {
  readonly fieldworks = layFieldworks;
  private readonly treaty = new TreatyMuster();
  private readonly combined = new CombinedArms();
  private readonly squads = new SquadSkirmish();
  private readonly ramCrews = new RamCrews();
  private readonly shelter = new WorkerShelter();
  private readonly wallArchers = new WallArchers();
  private readonly manualSiege = new Set<number>();
  private readonly waves = new AssaultWaves();
  private reserveIds = new Set<number>();
  private lastSpread = -1000;
  private battleOrders(frame: AIFrame): BattleOrders {
    return {
      focus: (units, target) => this.focus(frame, units, target),
      move: (units, key, point, formation, interval) => this.move(frame, units, key, point, false, formation, interval),
    };
  }

  private siegeDiscipline(frame: AIFrame): void {
    const machines = frame.army.filter(u => frame.defs.get(u.defId)?.tags.includes('siege'));
    if (!machines.length) return;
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
      const enemy = combatObservations(frame).enemies.get(lock.id);
      if (!enemy || !hasEscort(frame, gun) || !clearSiegeShot(frame, gun, enemy)) halt.push(gun);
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

  private retreatFromForts(frame: AIFrame, memory: ScoutMemory): void {
    const home = frame.home!;
    for (const fort of memory.fortifications) {
      const exposed = exposedAtFort(frame, fort);
      if (!exposed.length) continue;
      const from = center(exposed);
      const goal = memory.safeLeg(from, home) ? home : away(frame, from, fort, fort.radius + 1600);
      const key = 'withdraw-fort-' + fort.id;
      this.move(frame, exposed, key, goal, false, 'box', 80);
      for (const unit of exposed) this.waves.recall(unit.id);
      frame.budget.hold(ids(exposed));
    }
    // Let withdrawing units finish clearing the firing line before they can join another wave.
    const regrouping = frame.army.filter(u => {
      const last = this.orders.get(u.id);
      return last?.key.startsWith('withdraw-fort-') && frame.view.tick - last.tick < 160;
    });
    frame.budget.hold(ids(regrouping));
  }

  urgentDecision(tick: number): boolean { return this.shelter.urgentDecision(tick); }

  protectWorkers(frame: AIFrame): void {
    const threats = frame.view.visibleEnemies.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.kind === 'unit' && def.combat?.weapons.length && (!def.gatherer || e.action === 'attacking');
    });
    this.shelter.update(frame, threats);
    this.wallArchers.defend(frame, threats);
  }

  defend(frame: AIFrame, memory: ScoutMemory, abilities: Iterable<AbilityDef>): void {
    if (treatyActive(frame.view)) return;
    this.siegeDiscipline(frame);
    const scout = frame.army.find(u => u.id === this.scoutId);
    const skills = [...abilities];
    if (scout) this.protectScout(frame, memory, scout, skills);
    this.breakLostFocus(frame);
    const home = frame.home;
    if (!home) {
      const troops = this.siegeColumn(frame, memory, frame.army);
      this.deployReserve(frame, memory, troops.filter(u => !frame.defs.get(u.defId)?.tags.includes('siege')));
      this.skirmish(frame, troops);
      this.activateAbilities(frame, skills);
      this.advance(frame, memory, troops, false);
      return;
    }
    const alarm = frame.view.waterFrozen ? 12_000 : 10_000;
    const immediate = frame.view.waterFrozen ? 8000 : 6300;
    const spatial = spatialFor(frame);
    const nearHome = spatial.near('enemies', home, alarm).filter(e => sq(home, e) < alarm ** 2);
    const invaders = nearHome.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.kind === 'unit' && def.combat && !def.gatherer &&
        (e.action === 'attacking' || sq(home, e) < immediate ** 2);
    });
    this.retreatFromForts(frame, memory);
    this.ramCrews.update(frame, memory, this.scoutId);
    if (frame.campaign?.holdOffensive) {
      frame.budget.spendEmergencyReserve(frame.rules.microDepth === 2);
      this.recallCampaign(frame, memory, home);
      frame.budget.spendEmergencyReserve(false);
    }
    const fieldTroops = frame.army.filter(u => u.id !== scout?.id && !this.ramCrews.boarding(u.id) &&
      !frame.defs.get(u.defId)?.tags.includes('siege'));
    this.deployReserve(frame, memory, fieldTroops);
    if (frame.rules.microDepth) this.combined.regroup(frame, fieldTroops, this.battleOrders(frame));
    if (frame.campaign && frame.rules.microDepth >= 3) this.squads.run(frame, fieldTroops, this.battleOrders(frame));
    this.skirmish(frame, fieldTroops);
    this.activateAbilities(frame, skills);
    const screen = frame.campaign?.screen;
    if (screen) {
      const defenders = frame.army.filter(u => screen.ids.includes(u.id));
      const enemies = spatial.near('enemies', screen.enemy, 7700);
      this.combined.engage(frame, defenders, enemies, this.battleOrders(frame), true);
      frame.budget.hold(screen.ids);
      return;
    }
    const homeTarget = this.target(frame, home, invaders, false);
    const worksite = !homeTarget && frame.rules.microDepth === 1 ? this.worksiteThreat(frame, home) : undefined;
    const target = homeTarget ?? worksite;
    if (!target) return;
    const troops = frame.army.filter(u => (u.id !== scout?.id || sq(home, u) < 9000 ** 2) &&
      !frame.defs.get(u.defId)?.tags.includes('siege'));
    const local = worksite
      ? troops.filter(u => sq(target, u) <= 10_500 ** 2 && frame.safeLeg(u, target))
      : troops.filter(u => sq(home, u) < 14_000 ** 2);
    const responders = worksite || local.length ? local : troops;
    const defenders = [...responders].sort((a, b) => sq(target, a) - sq(target, b) || a.id - b.id)
      .slice(0, worksite ? 3 : Math.max(2, invaders.length * 2));
    if (frame.rules.microDepth) {
      this.combined.engage(frame, defenders, worksite ? [target] : nearHome, this.battleOrders(frame), true);
    } else this.focus(frame, defenders, target);
    frame.budget.hold(ids(defenders));
  }

  private deployReserve(frame: AIFrame, memory: ScoutMemory, field: Unit[]): void {
    if (frame.rules.microDepth < 2 || frame.army.length < 12 || frame.campaign?.holdOffensive ||
        (!frame.view.visibleEnemies.length && !memory.campaignContacts.length)) return;
    const screen = frame.campaign?.screen?.ids;
    const mobile = field.filter(u => {
      const def = frame.defs.get(u.defId)!;
      return frame.budget.available(u.id) && !screen?.includes(u.id) && u.hp * 3 >= u.maxHp &&
        (def.tags.includes('cavalry') || (def.locomotion?.speedMilliPerTick ?? 0) >= 105);
    });
    if (!mobile.length) return;
    mobile.sort((a, b) => Number(this.reserveIds.has(b.id)) - Number(this.reserveIds.has(a.id)) ||
      frame.defs.get(b.defId)!.locomotion!.speedMilliPerTick - frame.defs.get(a.defId)!.locomotion!.speedMilliPerTick || a.id - b.id);
    const reserve = mobile.slice(0, Math.round(frame.army.length * 28 / 100));
    const reserveIds = new Set(ids(reserve));
    const main = field.filter(u => !reserveIds.has(u.id));
    if (!main.length) return;
    const line = center(main), spatial = spatialFor(frame);
    const armed = (e: Unit) => {
      const def = frame.enemyDefs.get(e.defId);
      return e.ownerId >= 0 && def?.kind === 'unit' && !def.gatherer && !def.tags.includes('ship') && !!def.combat?.weapons.length;
    };
    const contacts = spatial.near('enemies', line, 14_000).filter(armed);
    // Last-seen positions give the march a bearing; committing the detachment
    // below still requires a live contact on the front or an exposed flank.
    const enemy = nearest(line, contacts) ?? frame.campaign?.objective ?? memory.campaignObjective ??
      nearest(line, memory.campaignContacts.filter(e => !e.vacated));
    if (!enemy) return;
    this.reserveIds = reserveIds;
    const axis = sq(enemy, line) > 0 ? line : frame.home ?? line;
    const face = normalizeMilli(enemy.x === axis.x && enemy.y === axis.y ? 1 : enemy.x - axis.x, enemy.y - axis.y);
    const wing = frame.view.playerId % 2 ? -1 : 1;
    const positioned = (origin: Vec2i, forward: number, side: number): Vec2i => ({
      x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, origin.x + forward * face.x - side * face.y)),
      y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, origin.y + forward * face.y + side * face.x)),
    });
    const flankDistance = (u: Unit) => Math.trunc(((u.y - line.y) * face.x - (u.x - line.x) * face.y) / 1000);
    const engaged = main.some(u => u.action === 'attacking' && spatial.any('enemies', u, 3800, armed));
    // Relief of a threatened wing takes precedence over raiding the enemy's battery.
    const exposed = engaged && contacts.filter(e => {
      const def = frame.enemyDefs.get(e.defId)!;
      return (def.tags.includes('siege') || (def.combat?.weapons[0]?.maxRangeMilli ?? 0) >= 3000 ||
        Math.abs(flankDistance(e)) >= 4000) &&
        !spatial.any('enemies', e, 2700, escort => escort.id !== e.id && armed(escort) && escort.action !== 'attacking' &&
          (frame.enemyDefs.get(escort.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0) < 2500);
    });
    const threatened = engaged && contacts.find(e => Math.abs(flankDistance(e)) >= 2800 &&
      e.action === 'attacking' && main.some(u => sq(u, e) < 3200 ** 2 && (u.hp * 2 < u.maxHp ||
        (frame.defs.get(u.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0) >= 3000)));
    const target = threatened || (exposed && nearest(center(reserve), exposed));
    if (target) {
      const side = Math.sign(flankDistance(target)) || wing;
      const approach = positioned(target, 0, 3 * side);
      const cutIn = reserve.filter(u => sq(u, approach) <= 1800 ** 2 || sq(u, target) <= 4000 ** 2 ||
        this.orders.get(u.id)?.focus?.id === target.id);
      this.focus(frame, cutIn.filter(u => frame.safeLeg(u, target)), target);
      this.move(frame, reserve.filter(u => !cutIn.includes(u) && frame.safeLeg(u, approach)),
        'reserve-flank-' + target.id, approach, false, 'flank', 60);
    } else {
      const post = positioned(line, -5, 3 * wing);
      this.move(frame, reserve.filter(u => (sq(u, post) > 1400 ** 2 || u.action === 'attacking') && frame.safeLeg(u, post)),
        'reserve-stage', post, false, 'flank', 60);
    }
    frame.budget.hold(ids(reserve));
  }

  private worksiteThreat(frame: AIFrame, home: Unit): Unit | undefined {
    const spatial = spatialFor(frame);
    return spatial.nearest('enemies', home, enemy => {
      const def = frame.enemyDefs.get(enemy.defId);
      const weapon = def?.combat?.weapons[0];
      if (enemy.ownerId < 0 || def?.kind !== 'unit' || !weapon || def.gatherer || def.tags.includes('ship')) return false;
      const reach = Math.min(5200, weapon.maxRangeMilli + 2600);
      return spatial.any('workers', enemy, reach, worker =>
        (worker.action === 'gathering' || worker.action === 'returning') && sq(worker, enemy) <= reach ** 2);
    });
  }

  private target(frame: AIFrame, from: Vec2i, choices: readonly Unit[], raid: boolean): Unit | undefined {
    let best: Unit | undefined, bestScore = -Infinity;
    for (const enemy of choices) {
      const def = frame.enemyDefs.get(enemy.defId);
      if (!def) continue;
      const priority = def.tags.includes('siege') || def.tags.includes('monk') ? 90 :
        def.gatherer ? (raid ? 120 : 56) : def.kind === 'unit' ? 65 : 18 * structurePriority(def);
      const score = (priority + Math.trunc(18 * (enemy.maxHp - enemy.hp) / Math.max(1, enemy.maxHp))) * 1_000_000 -
        Math.trunc(sq(from, enemy) / 5);
      if (score > bestScore || (score === bestScore && best && enemy.id < best.id)) { best = enemy; bestScore = score; }
    }
    return best;
  }

  /** Detach two guards with the siege train instead of sending cavalry ahead on a raid. */
  private siegeColumn(frame: AIFrame, memory: ScoutMemory, force: Unit[]): Unit[] {
    const machines = force.filter(e => frame.defs.get(e.defId)?.tags.includes('siege'));
    if (!machines.length) return force;
    const battery = machines.find(u => breaksBuildings(frame.defs.get(u.defId))) ?? machines[0]!;
    const troops = force.filter(e => !frame.defs.get(e.defId)?.tags.includes('siege') && !this.ramCrews.boarding(e.id));
    const spatial = spatialFor(frame);
    const guards = [...troops].sort((a, b) => sq(a, battery) - sq(b, battery) || a.id - b.id).slice(0, 2);
    const remainder = troops.filter(e => !guards.includes(e));
    const visible = combatObservations(frame);
    const targets = memory.campaignContacts.filter(e => !e.vacated);
    const buildingRank = (e: Unit) => structurePriority(frame.enemyDefs.get(e.defId));
    const structures = targets.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building')
      .sort((a, b) => buildingRank(b) - buildingRank(a) || sq(a, battery) - sq(b, battery) || a.id - b.id);
    const primary = frame.campaign?.objective ?? memory.campaignObjective;
    if (primary && structures[0] && buildingRank(primary) >= buildingRank(structures[0])) {
      const index = structures.findIndex(e => e.id === primary.id);
      if (index > 0) structures.unshift(structures.splice(index, 1)[0]!);
    }
    const objective = structures[0] ?? primary ?? this.target(frame, battery, targets, false);
    if (!objective) return troops;

    const guardsClose = guards.length === 2 && guards.every(u => sq(u, battery) <= 5200 ** 2);
    const intruders = spatial.near('enemies', battery, 5500).filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.kind === 'unit' && def.combat && !def.gatherer;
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
      const guarded = hasEscort(frame, gun);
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
      const canFire = (e: Unit) => {
        if (!visible.enemies.has(e.id)) return false;
        const footprint = frame.enemyDefs.get(e.defId)?.footprint;
        const half = footprint?.shape === 'grid' ? (footprint.tilesX ?? 1) * 500 : footprint?.radiusMilli ?? 300;
        const d2 = sq(gun, e);
        return d2 >= weapon.minRangeMilli ** 2 && d2 <= (weapon.maxRangeMilli + half) ** 2 && clearSiegeShot(frame, gun, e);
      };
      // A distant town centre must not mask an open shot on the production line being
      // breached. Field artillery supports the escort against visible combatants first.
      const breaches = breaksBuildings(frame.defs.get(gun.defId));
      const structure = structures.find(canFire);
      const unit = !breaches || !structure ? this.target(frame, gun, spatial.near('enemies', gun, weapon.maxRangeMilli + visible.footprint).filter(e =>
        frame.enemyDefs.get(e.defId)?.kind === 'unit' && canFire(e)), false) : undefined;
      const mark = breaches ? structure ?? unit : unit ?? structure;
      if (mark) {
        this.focus(frame, [gun], mark);
        continue;
      }
      // March in short legs. A last-known structure is only a position until reacquired.
      const destination = objective;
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

  private advance(frame: AIFrame, memory: ScoutMemory, group: Unit[], raid: boolean, raidObjective?: Unit): void {
    if (!group.length) return;
    const from = center(group);
    // Small waves can deny exposed work, but cannot trade effectively under a fresh TC.
    const campaignTarget = frame.campaign?.objective ?? memory.campaignObjective;
    const objectiveFort = campaignTarget ?? this.waves.objective;
    const outgunned = frame.rules.microDepth >= 2 && objectiveFort && !canStorm(frame, group, objectiveFort);
    const spatial = spatialFor(frame);
    const probe = frame.rules.microDepth > 0 && (raid || group.length < 6 || outgunned) && !spatial.any('army', from, 7500, u =>
      breaksBuildings(frame.defs.get(u.defId)) && sq(u, from) < 7500 ** 2);
    const attackable = attackableOnRaid(frame, group, !probe && !raid);
    const targets = spatial.near('enemies', from, 8600).filter(e => attackable(e) && sq(from, e) < 8600 ** 2 &&
      (memory.focusEnemyId === undefined || e.ownerId === memory.focusEnemyId ||
        (e.action === 'attacking' && group.some(u => sq(u, e) <= 5500 ** 2))) &&
      (!probe || memory.safeLeg(from, e)) &&
      (!raidObjective || !frame.enemyDefs.get(e.defId)?.gatherer || sq(e, raidObjective) < 4000 ** 2));
    const target = this.target(frame, from, targets, raid);
    if (target) {
      const strongpoint = nearest(from, targets.filter(e => frame.enemyDefs.get(e.defId)?.production?.canAdvanceAge)) ??
        nearest(from, targets.filter(e => frame.enemyDefs.get(e.defId)?.production?.trainableIds.length)) ??
        targets.find(e => e.id === campaignTarget?.id && frame.enemyDefs.get(e.defId)?.kind === 'building') ??
        nearest(from, targets.filter(e => structurePriority(frame.enemyDefs.get(e.defId)) >= 2));
      if (!raid && !probe && strongpoint && (group.length >= 10 || spatial.any('army', strongpoint, 9000, u =>
        !!frame.defs.get(u.defId)?.tags.includes('siege')))) {
        // Keep a decisive contingent on the production centre when a few
        // villagers or a fresh reinforcement appear near the breach.
        const demolition = group.filter(u => {
          const w = frame.defs.get(u.defId)?.combat?.weapons[0];
          return w && (w.maxRangeMilli < 2500 || (w.damageByClass.building ?? 0) > 0);
        });
        this.focus(frame, demolition, strongpoint);
        frame.budget.hold(ids(demolition));
      }
      if (frame.rules.microDepth >= 2 && group.length >= 3) {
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
      // The battery and its two escorts already have orders from siegeColumn.
      if (frame.rules.microDepth) {
        const breach = nearest(from, targets.filter(e => {
          const d = frame.enemyDefs.get(e.defId);
          return d?.kind === 'building' && (d.combat || d.tags.includes('wall'));
        }));
        if (breach) {
          const sappers = group.filter(e => frame.defs.get(e.defId)?.combat?.weapons.some(w => w.selfDestructOnHit));
          this.focus(frame, sappers, breach);
          frame.budget.hold(ids(sappers));
        }
        this.combined.engage(frame, group, targets, this.battleOrders(frame));
      }
      else this.focus(frame, group, target);
      return;
    }
    // A landmark is a stable strategic destination. Worker sightings can serve a mobile raid.
    const locations = memory.campaignContacts.filter(e => !e.vacated && attackable(e));
    const landmarks = locations.filter(e => frame.enemyDefs.get(e.defId)?.kind === 'building');
    const workers = locations.filter(e => frame.enemyDefs.get(e.defId)?.gatherer);
    const exposed = probe ? nearest(from, workers.filter(e => memory.safeLeg(from, e))) ??
      nearest(from, landmarks.filter(e => memory.safeLeg(from, e))) : undefined;
    const objective = exposed ?? (raid ? raidObjective ?? nearest(from, workers) ?? nearest(from, landmarks) :
      (frame.rules.microDepth >= 2 ? objectiveFort : memory.campaignObjective) ??
      this.target(frame, from, landmarks, false) ?? nearest(from, workers) ?? nearest(from, locations));
    if (!objective) return;
    if (probe && !memory.safeLeg(from, objective)) {
      const post = memory.observationPost(frame.view, from, objective);
      if (post) {
        const moving = group.filter(u => sq(u, post) > 2100 ** 2 || u.action === 'attacking');
        this.move(frame, moving, 'watch-' + objective.id, post, false, 'line', advanceInterval(frame.rules));
      }
      return;
    }
    const splash = frame.rules.microDepth >= 2 && memory.contacts.some(e =>
      (frame.enemyDefs.get(e.defId)?.combat?.weapons[0]?.splashRadiusMilli ?? 0) > 0);
    const formation = splash ? 'staggered' : raid ? 'flank' : 'box';
    this.move(frame, group, (raid ? 'raid-' : 'advance-') + objective.id + '-' + formation,
      objective, true, formation, advanceInterval(frame.rules));
  }

  private recallCampaign(frame: AIFrame, memory: ScoutMemory, home: VisibleEntityView): void {
    const screen = new Set(frame.campaign?.screen?.ids);
    const returning: VisibleEntityView[] = [];
    for (const unit of frame.army) {
      if (unit.id === this.scoutId || this.ramCrews.boarding(unit.id) || screen.has(unit.id) ||
          !frame.budget.available(unit.id) || sq(unit, home) <= 9000 ** 2) continue;
      const last = this.orders.get(unit.id);
      if (last?.key === 'campaign-regroup' && unit.action === 'moving' && frame.view.tick - last.tick < 120) {
        frame.budget.hold([unit.id]);
      } else if ((this.waves.isDeployed(unit.id) || last?.march || last?.focus) && memory.safeLeg(unit, home)) {
        returning.push(unit);
      }
    }
    const column = returning.slice(0, 8);
    if (!column.length) return;
    const from = center(column);
    const rally = away(frame, home, { x: 2 * home.x - from.x, y: 2 * home.y - from.y }, 3600);
    if (memory.safeLeg(from, rally)) this.move(frame, column, 'campaign-regroup', rally, false, 'box', 120);
  }

  maneuver(frame: AIFrame, memory: ScoutMemory, posture: Posture): void {
    const home = frame.home;
    if (!home || !frame.army.length) return;
    if (treatyActive(frame.view)) {
      this.treaty.stage(frame, memory);
      return;
    }
    this.wallArchers.recallForAssault(frame, posture);
    if (!frame.campaign?.holdOffensive) deployFieldParties(frame, memory, posture, this.battleOrders(frame));
    const mobile = frame.army.filter(e => !frame.defs.get(e.defId)?.tags.includes('siege') && !this.ramCrews.boarding(e.id));
    const needEscorts = mobile.length < frame.army.length &&
      mobile.length <= 2 && memory.contacts.some(e => !e.vacated);
    if (needEscorts) this.scoutId = undefined;
    let scout = mobile.find(e => e.id === this.scoutId);
    if (scout && scout.hp * 4 < scout.maxHp && mobile.some(e => e.hp * 2 >= e.maxHp &&
        frame.defs.get(e.defId)?.tags.includes('light_cavalry'))) scout = undefined;
    if (!needEscorts && !scout && (!memory.campaignContacts.some(e => !e.vacated) || mobile.some(e => frame.defs.get(e.defId)?.tags.includes('light_cavalry')))) {
      let bestRating = -1;
      for (const unit of mobile) {
        if (this.reserveIds.has(unit.id) && !frame.budget.available(unit.id)) continue;
        const def = frame.defs.get(unit.defId);
        const rating = (def?.visionRadiusTiles ?? 0) * (def?.locomotion?.speedMilliPerTick ?? 0) *
          (unit.hp * 4 < unit.maxHp ? 1 : 4);
        if (rating > bestRating || (rating === bestRating && scout && unit.id < scout.id)) {
          scout = unit; bestRating = rating;
        }
      }
      this.scoutId = scout?.id;
      this.scoutGoal = undefined;
      this.retreatUntil = -1;
      if (scout) this.protectScout(frame, memory, scout);
    }
    const eligible = frame.army.filter(e => e.id !== scout?.id && !this.ramCrews.boarding(e.id));
    if (!frame.rules.microDepth && eligible.length >= frame.rules.attackSize + 2) {
      const guards = eligible.filter(u => u.action === 'idle' && sq(u, home) <= 5200 ** 2 &&
        !this.waves.isDeployed(u.id) && !frame.defs.get(u.defId)?.tags.includes('siege'))
        .sort((a, b) => sq(a, home) - sq(b, home) || a.id - b.id).slice(0, 2);
      frame.budget.hold(ids(guards));
    }
    const force = frame.campaign?.holdOffensive ? [] :
      this.waves.muster(frame, memory, eligible, home, this.battleOrders(frame), id => this.ramCrews.crewSize(id),
        (group, sector, point) => this.move(frame, group, 'sweep-' + sector, point, true, 'line', 80));
    if (force.length) {
      let main = this.siegeColumn(frame, memory, force);
      if (posture !== 'defend' && (frame.rules.microDepth >= 2 || (frame.rules.microDepth && posture === 'raid')) &&
          main.length >= frame.rules.attackSize + 2) {
        const mounted = main.filter(e => frame.defs.get(e.defId)?.tags.includes('cavalry'));
        const count = Math.min(5, mounted.length, Math.floor(main.length / 3));
        const raiders = count >= 4 ? mounted.slice(0, count) : [];
        const workers = memory.campaignContacts.filter(e => !e.vacated && frame.enemyDefs.get(e.defId)?.gatherer);
        const left = raiders[0] && nearest(raiders[0], workers);
        if (left) this.advance(frame, memory, raiders, true, left);
        else raiders.length = 0;
        main = main.filter(e => !raiders.includes(e));
      }
      const available = main.filter(u => frame.budget.available(u.id));
      const columns = frame.rules.microDepth >= 2 ? marchColumns(available, this.waves.objective) : [available];
      for (const column of columns) this.advance(frame, memory, column, false);
    }
    if (scout) this.scout(frame, memory, scout, home);
    const living = new Set(frame.own.map(e => e.id));
    for (const id of this.nextAbility.keys()) if (!living.has(id)) this.nextAbility.delete(id);
    for (const id of this.orders.keys()) if (!living.has(id)) this.orders.delete(id);
    for (const id of this.manualSiege) if (!living.has(id)) this.manualSiege.delete(id);
  }
}

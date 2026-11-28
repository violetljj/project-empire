import { GAIA_PLAYER_ID, type AgeDef, type ResourceBundle, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile, normalizeMilli } from '@empire/math';
import { resourceInterests, type AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import { combatObservations } from './combat-observations.js';
import { MarketExchange } from './market-exchange.js';
import { hostileVictoryCountdown, sacredInterception } from './multiplayer-targeting.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const complete = (e: Unit): boolean => (e.constructionProgress ?? 1) >= 1;
const position = (e: Unit): Vec2i => ({ x: e.x, y: e.y });
const tags = (f: AIFrame, e: Unit): readonly string[] =>
  (e.ownerId === f.view.playerId ? f.defs : f.enemyDefs).get(e.defId)?.tags ?? [];
const nearest = (from: Vec2i, units: readonly Unit[]): Unit | undefined => units.reduce<Unit | undefined>(
  (best, u) => !best || sq(from, u) < sq(from, best) || (sq(from, u) === sq(from, best) && u.id < best.id) ? u : best,
  undefined);

function threatened(f: AIFrame, at: Vec2i): boolean {
  return spatialFor(f).any('enemies', at, Math.max(5000, combatObservations(f).reach + 1500), enemy => {
    const def = f.enemyDefs.get(enemy.defId), weapon = def?.combat?.weapons[0];
    return !!weapon && !def.gatherer && sq(at, enemy) <= Math.max(5000, weapon.maxRangeMilli + 1500) ** 2;
  });
}

/** Leave space for a villager to work beside each sheep and for other workers to pass it. */
function pasture(f: AIFrame, home: Unit, sheep: Unit, occupied: readonly Vec2i[]): Vec2i | undefined {
  const footprint = f.defs.get(home.defId)!.footprint;
  const halfX = (footprint.tilesX ?? 1) * 500, halfY = (footprint.tilesY ?? 1) * 500;
  const buildings = f.own.filter(e => e.id !== home.id && f.defs.get(e.defId)?.kind === 'building');
  let best: Vec2i | undefined, bestCost = Infinity;
  for (const sign of [-1, 1]) for (const offset of [0, -1, 1]) {
    for (const p of [
      { x: home.x + sign * (halfX + 850), y: home.y + offset * Math.max(1000, halfY - 350) },
      { x: home.x + offset * Math.max(1000, halfX - 350), y: home.y + sign * (halfY + 850) },
    ]) {
      if (p.x < 500 || p.y < 500 || p.x > f.view.mapWidth * 1000 - 500 || p.y > f.view.mapHeight * 1000 - 500 ||
          !f.safeLeg(sheep, p) || occupied.some(q => sq(p, q) < 1450 ** 2)) continue;
      if (buildings.some(b => {
        const fp = f.defs.get(b.defId)!.footprint;
        return Math.abs(p.x - b.x) < (fp.tilesX ?? 1) * 500 + 650 && Math.abs(p.y - b.y) < (fp.tilesY ?? 1) * 500 + 650;
      })) continue;
      const cost = sq(p, sheep);
      if (cost < bestCost) { bestCost = cost; best = p; }
    }
  }
  return best;
}

interface Assignment { target: number; until: number }

export class CivicMicro {
  private shepherd?: { scout: number; sheep: number; until: number };
  private readonly monkOrders = new Map<number, Assignment>();
  private readonly convertAfter = new Map<number, number>();
  private readonly grazedAfter = new Map<number, number>();
  private readonly pastures = new Map<number, Vec2i>();
  private readonly capturing = new Map<number, Assignment>();
  private readonly guardedSites = new Map<number, number>();
  private readonly escortAfter = new Map<number, number>();
  private readonly market = new MarketExchange();
  private exchangeTick = -1;

  manage(f: AIFrame, demand: ResourceBundle): void {
    if (!f.rules.microDepth) return;
    this.herd(f);
    this.monks(f);
    if (this.exchangeTick !== f.view.tick) this.exchange(f, demand);
  }

  private herd(f: AIFrame): void {
    const home = f.own.find(e => complete(e) && (tags(f, e).includes('town_center') || f.defs.get(e.defId)?.production?.canAdvanceAge));
    if (!home) return;
    const { tick, playerId } = f.view;
    const intact = (e: Unit): boolean => tags(f, e).includes('herdable') &&
      (e.resourceRemaining === undefined || e.resourceRemaining >= (f.defs.get(e.defId)?.resourceNode?.initialAmount ?? 1));
    const flock = f.own.filter(e => tags(f, e).includes('herdable') && (e.resourceRemaining ?? 1) > 0);
    const present = new Set(flock.map(e => e.id));
    for (const id of this.pastures.keys()) {
      if (!present.has(id)) { this.pastures.delete(id); this.grazedAfter.delete(id); }
    }
    const stray = nearest(home, flock.filter(e => intact(e) && e.action === 'idle' && sq(home, e) > 4300 ** 2 &&
      tick >= (this.grazedAfter.get(e.id) ?? 0) && f.budget.available(e.id) && f.safeLeg(e, home)));
    if (stray) {
      const occupied = flock.filter(e => e.id !== stray.id).map(e => e.action === 'moving' ? this.pastures.get(e.id) ?? e : e);
      const target = pasture(f, home, stray, occupied);
      if (target && f.budget.issue({ type: 'move', playerId, entityIds: [stray.id], target })) {
        this.pastures.set(stray.id, target);
        this.grazedAfter.set(stray.id, tick + 120);
      }
    }
    const scouts = f.own.filter(e => (e.action === 'idle' || e.action === 'moving') && f.budget.available(e.id) &&
      tags(f, e).some(t => t === 'scout' || t === 'light_cavalry') && !threatened(f, e));
    let chosen: { scout: Unit; sheep: Unit; distance: number } | undefined;
    for (const scout of scouts) {
      const vision = f.defs.get(scout.defId)!.visionRadiusTiles;
      for (const sheep of spatialFor(f).near('resources', scout, (vision + 2) * 1000)) {
        // Explored resource entries can outlive current sight; only acquire sheep the scout can see now.
        if (sheep.ownerId !== GAIA_PLAYER_ID || (milliToTile(sheep.x) - milliToTile(scout.x)) ** 2 +
            (milliToTile(sheep.y) - milliToTile(scout.y)) ** 2 > vision ** 2 || !intact(sheep) ||
            sq(home, sheep) <= 4500 ** 2 || !f.safeLeg(scout, sheep) || threatened(f, sheep)) continue;
        const distance = sq(scout, sheep);
        if (!chosen || distance < chosen.distance) chosen = { scout, sheep, distance };
      }
    }
    if (!chosen) return;
    const { scout, sheep, distance } = chosen;
    if (distance <= 3000 ** 2 || (this.shepherd?.scout === scout.id && this.shepherd.sheep === sheep.id &&
        this.shepherd.until > tick && scout.action === 'moving')) {
      f.budget.hold([scout.id]);
    } else if (f.budget.issue({ type: 'move', playerId, entityIds: [scout.id], target: position(sheep) })) {
      this.shepherd = { scout: scout.id, sheep: sheep.id, until: tick + 100 };
    }
  }

  private monks(f: AIFrame): void {
    const { tick, playerId } = f.view;
    const monks = f.own.filter(e => tags(f, e).some(t => t === 'monk' || t === 'healer'));
    if (!monks.length) return;
    const spatial = spatialFor(f);
    const reserved = new Map<number, number>();
    for (const monk of monks) {
      const order = this.monkOrders.get(monk.id);
      if (order && (order.until > tick || monk.action === 'gathering' || monk.action === 'attacking')) reserved.set(order.target, monk.id);
    }
    const monasteries = f.own.filter(e => complete(e) && tags(f, e).includes('religious'));
    const friendlySacredClock = f.view.victoryCountdown?.kind === 'sacred_sites' && !hostileVictoryCountdown(f.view);
    const sites = [...(f.view.visibleObjectives ?? []), ...resourceInterests(f, 'sacred'), ...f.view.visibleEnemies].filter(e =>
      !friendlySacredClock && e.ownerId !== playerId && e.sacredOwnerId !== playerId && tags(f, e).includes('sacred_site') && !spatial.any('enemies', e, 3000, guard => tags(f, guard).includes('monk')));
    const canRespond = (m: Unit) => f.budget.available(m.id) && tags(f, m).includes('monk') &&
      (m.action === 'idle' || m.action === 'moving');
    const interrupt = hostileVictoryCountdown(f.view)?.kind === 'sacred_sites' ? sacredInterception({
      ...f.view, visibleObjectives: sites.filter(s => !threatened(f, s) && monks.some(m => canRespond(m) && f.safeLeg(m, s))),
    }, f.defs) : undefined;
    const responder = interrupt && nearest(interrupt, monks.filter(m => canRespond(m) && f.safeLeg(m, interrupt)));
    let canEscort: boolean | undefined;
    for (const monk of monks) {
      if (!f.budget.available(monk.id) || (monk.action !== 'idle' && monk.action !== 'moving')) continue;
      const capture = this.capturing.get(monk.id);
      if (capture && (monk.id !== responder?.id || capture.target === interrupt?.id)) {
        const site = sites.find(e => e.id === capture.target);
        if (site && sq(site, monk) <= 3000 ** 2 && !threatened(f, site)) {
          if (tick < capture.until) {
            reserved.set(site.id, monk.id);
            f.budget.hold([monk.id]);
            continue;
          }
          // Recheck a stalled capture later while other unclaimed sites remain.
          this.guardedSites.set(site.id, tick + 1000);
        }
        this.capturing.delete(monk.id);
      }
      const free = (e: Unit): boolean => !reserved.has(e.id) || reserved.get(e.id) === monk.id;
      const healthyRoute = (e: Unit): boolean => free(e) && f.safeLeg(monk, e) && !threatened(f, e);
      const priority = (e: Unit): number => Number(tags(f, e).some(t => t === 'hero' || t === 'heavy_cavalry' || t === 'cavalry')) * 2 +
        Number(tags(f, e).some(t => t === 'infantry' || t === 'melee'));
      const wounded = spatial.near('own', monk, 12_000).filter(e => {
        const d = f.defs.get(e.defId);
        return e.id !== monk.id && d?.kind === 'unit' && (d.combat || d.tags.includes('hero')) && d.health &&
          !d.gatherer && !d.tags.some(t => t === 'siege' || t === 'ship') &&
          e.hp * 100 < e.maxHp * 85 && free(e) && f.safeLeg(monk, e) &&
          (sq(monk, e) <= 4000 ** 2 || !threatened(f, e));
      }).sort((a, b) => priority(b) - priority(a) || a.hp * b.maxHp - b.hp * a.maxHp || sq(monk, a) - sq(monk, b) || a.id - b.id);
      const intercepting = monk.id === responder?.id;
      let target = intercepting ? interrupt : wounded[0];
      let interaction: 'gather' | 'attack_target' | 'move' = intercepting ? 'move' : target ? 'attack_target' : 'gather';
      if (!target && tags(f, monk).includes('monk')) {
        const nearby = spatial.near('enemies', monk, 7000).filter(e => f.enemyDefs.get(e.defId)?.combat);
        if ((f.view.treatyRemainingTicks ?? 0) <= 0 &&
            nearby.length === 1 && tick >= (this.convertAfter.get(monk.id) ?? 0)) {
          const enemy = nearby[0]!, d = f.enemyDefs.get(enemy.defId)!;
          if (free(enemy) && d.kind === 'unit' && !d.tags.some(t => t === 'king' || t === 'siege') &&
              d.tags.some(t => t === 'cavalry' || t === 'heavy' || t === 'hero')) {
            target = enemy;
            interaction = 'attack_target';
          }
        }
        if (!target) target = nearest(monk, resourceInterests(f, 'sacred').filter(e => e.ownerId === GAIA_PLAYER_ID &&
          tags(f, e).includes('relic') && healthyRoute(e) && monasteries.some(home => f.safeLeg(e, home))));
        if (!target) {
          target = nearest(monk, sites.filter(e => healthyRoute(e) && tick >= (this.guardedSites.get(e.id) ?? 0)));
          interaction = 'move';
        }
      }
      if (!target) {
        if (f.home && tick >= (this.escortAfter.get(monk.id) ?? 0)) {
          if (canEscort === undefined) {
            let outside = 0;
            for (const unit of f.army) if (sq(unit, f.home) > 10_000 ** 2 && ++outside === 2) break;
            canEscort = outside >= 2;
          }
          if (canEscort) this.escort(f, monk, f.home);
        }
        continue;
      }
      const previous = this.monkOrders.get(monk.id);
      if (interaction === 'move' && sq(monk, target) <= 3000 ** 2) {
        if (monk.action === 'moving' && !f.budget.issue({ type: 'stop', playerId, entityIds: [monk.id] })) continue;
        reserved.set(target.id, monk.id);
        const capture = { target: target.id, until: tick + 100 };
        this.capturing.set(monk.id, capture);
        this.monkOrders.set(monk.id, capture);
        f.budget.hold([monk.id]);
        continue;
      }
      if (previous?.target === target.id && previous.until > tick) { f.budget.hold([monk.id]); continue; }
      const actor = { playerId, entityIds: [monk.id] };
      const issued = interaction === 'move' ? f.budget.issue({ ...actor, type: 'move', target: position(target) }) :
        interaction === 'attack_target' ? f.budget.issue({ ...actor, type: 'attack_target', targetEntityId: target.id }) :
          f.budget.issue({ ...actor, type: 'gather', resourceEntityId: target.id });
      if (issued) {
        this.monkOrders.set(monk.id, { target: target.id, until: tick + 100 });
        reserved.set(target.id, monk.id);
        if (interaction === 'attack_target' && target.ownerId !== playerId) this.convertAfter.set(monk.id, tick + 330);
      }
    }
  }

  private escort(f: AIFrame, monk: Unit, home: Unit): void {
    const escort = spatialFor(f).nearest('army', monk, unit => sq(unit, home) > 10_000 ** 2)!;
    const rear = normalizeMilli(home.x - escort.x, home.y - escort.y);
    const target = { x: escort.x + 4 * rear.x, y: escort.y + 4 * rear.y };
    if (sq(monk, target) <= 2500 ** 2 || threatened(f, target) || !f.safeLeg(monk, target)) return;
    if (f.budget.issue({ type: 'move', playerId: f.view.playerId, entityIds: [monk.id], target })) {
      this.escortAfter.set(monk.id, f.view.tick + 120);
    }
  }

  exchange(f: AIFrame, demand: ResourceBundle, age?: AgeDef, advanceReady = false): void {
    this.exchangeTick = f.view.tick;
    this.market.run(f, demand, age, advanceReady);
  }
}

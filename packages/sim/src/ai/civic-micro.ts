import { GAIA_PLAYER_ID, type ResourceBundle, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { resourceKeys } from './ai-context.js';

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
  return f.view.visibleEnemies.some(enemy => {
    const def = f.enemyDefs.get(enemy.defId), weapon = def?.combat?.weapons[0];
    return weapon && !def.gatherer && sq(at, enemy) <= Math.max(5000, weapon.maxRangeMilli + 1500) ** 2;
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
  private exchangeAfter = 0;
  private barter?: { donor: 'food' | 'wood' | 'stone'; shortage: keyof ResourceBundle };

  manage(f: AIFrame, demand: ResourceBundle): void {
    if (!f.rules.microDepth) return;
    this.herd(f);
    this.monks(f);
    this.exchange(f, demand);
  }

  private herd(f: AIFrame): void {
    const home = f.own.find(e => complete(e) && (tags(f, e).includes('town_center') || f.defs.get(e.defId)?.production?.canAdvanceAge));
    if (!home) return;
    const { tick, playerId } = f.view;
    const intact = (e: Unit): boolean => tags(f, e).includes('herdable') &&
      (e.resourceRemaining === undefined || e.resourceRemaining >= (f.defs.get(e.defId)?.resourceNode?.initialAmount ?? 1));
    const flock = f.own.filter(e => tags(f, e).includes('herdable') && (e.resourceRemaining ?? 1) > 0);
    for (const id of this.pastures.keys()) {
      if (!flock.some(e => e.id === id)) { this.pastures.delete(id); this.grazedAfter.delete(id); }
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
      for (const sheep of f.view.visibleResources) {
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
    const reserved = new Map<number, number>();
    for (const monk of monks) {
      const order = this.monkOrders.get(monk.id);
      if (order && (order.until > tick || monk.action === 'gathering' || monk.action === 'attacking')) reserved.set(order.target, monk.id);
    }
    const monasteries = f.own.filter(e => complete(e) && tags(f, e).includes('religious'));
    const sites = [...(f.view.visibleObjectives ?? []), ...f.view.visibleResources, ...f.view.visibleEnemies].filter(e =>
      e.ownerId !== playerId && tags(f, e).includes('sacred_site') && !f.view.visibleEnemies.some(guard =>
        tags(f, guard).includes('monk') && sq(guard, e) <= 3000 ** 2));
    for (const monk of monks) {
      if (!f.budget.available(monk.id) || (monk.action !== 'idle' && monk.action !== 'moving')) continue;
      const capture = this.capturing.get(monk.id);
      if (capture) {
        const site = sites.find(e => e.id === capture.target);
        if (site && sq(site, monk) <= 3000 ** 2 && !threatened(f, site)) {
          if (tick < capture.until) {
            reserved.set(site.id, monk.id);
            f.budget.hold([monk.id]);
            continue;
          }
          // Ownership isn't in PlayerView. After a full uncontested capture window,
          // serve other objectives before revisiting this observed site.
          this.guardedSites.set(site.id, tick + 1000);
        }
        this.capturing.delete(monk.id);
      }
      const free = (e: Unit): boolean => !reserved.has(e.id) || reserved.get(e.id) === monk.id;
      const healthyRoute = (e: Unit): boolean => free(e) && f.safeLeg(monk, e) && !threatened(f, e);
      const priority = (e: Unit): number => Number(tags(f, e).some(t => t === 'hero' || t === 'heavy_cavalry' || t === 'cavalry')) * 2 +
        Number(tags(f, e).some(t => t === 'infantry' || t === 'melee'));
      const wounded = f.own.filter(e => {
        const d = f.defs.get(e.defId);
        return e.id !== monk.id && d?.kind === 'unit' && (d.combat || d.tags.includes('hero')) && d.health &&
          !d.gatherer && !d.tags.some(t => t === 'siege' || t === 'ship') &&
          e.hp * 100 < e.maxHp * 85 && sq(monk, e) <= 12_000 ** 2 && free(e) && f.safeLeg(monk, e) &&
          (sq(monk, e) <= 4000 ** 2 || !threatened(f, e));
      }).sort((a, b) => priority(b) - priority(a) || a.hp * b.maxHp - b.hp * a.maxHp || sq(monk, a) - sq(monk, b) || a.id - b.id);
      let target = wounded[0];
      let interaction: 'gather' | 'attack_target' | 'move' = target ? 'attack_target' : 'gather';
      if (!target && tags(f, monk).includes('monk')) {
        const nearby = f.view.visibleEnemies.filter(e => sq(monk, e) <= 7000 ** 2 && f.enemyDefs.get(e.defId)?.combat);
        if (nearby.length === 1 && tick >= (this.convertAfter.get(monk.id) ?? 0)) {
          const enemy = nearby[0]!, d = f.enemyDefs.get(enemy.defId)!;
          if (free(enemy) && d.kind === 'unit' && !d.tags.some(t => t === 'king' || t === 'siege') &&
              d.tags.some(t => t === 'cavalry' || t === 'heavy' || t === 'hero')) {
            target = enemy;
            interaction = 'attack_target';
          }
        }
        if (!target) target = nearest(monk, f.view.visibleResources.filter(e => e.ownerId === GAIA_PLAYER_ID &&
          tags(f, e).includes('relic') && healthyRoute(e) && monasteries.some(home => f.safeLeg(e, home))));
        if (!target) {
          target = nearest(monk, sites.filter(e => healthyRoute(e) && tick >= (this.guardedSites.get(e.id) ?? 0)));
          interaction = 'move';
        }
      }
      if (!target) {
        this.escort(f, monk);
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

  private escort(f: AIFrame, monk: Unit): void {
    const home = f.home;
    if (!home || f.view.tick < (this.escortAfter.get(monk.id) ?? 0)) return;
    const troops = f.army.filter(unit => sq(unit, home) > 10_000 ** 2);
    if (troops.length < 2) return;
    const escort = nearest(monk, troops)!;
    const rear = normalizeMilli(home.x - escort.x, home.y - escort.y);
    const target = { x: escort.x + 4 * rear.x, y: escort.y + 4 * rear.y };
    if (sq(monk, target) <= 2500 ** 2 || threatened(f, target) || !f.safeLeg(monk, target)) return;
    if (f.budget.issue({ type: 'move', playerId: f.view.playerId, entityIds: [monk.id], target })) {
      this.escortAfter.set(monk.id, f.view.tick + 120);
    }
  }

  private exchange(f: AIFrame, demand: ResourceBundle): void {
    if (f.view.tick < this.exchangeAfter || !f.own.some(e => complete(e) && tags(f, e).includes('market'))) return;
    const stock = f.budget.funds;
    const short = resourceKeys.filter(k => stock[k] < 120 && demand[k] > 0)
      .sort((a, b) => demand[b] - demand[a] || stock[a] - stock[b])[0];
    if (!short || short !== this.barter?.shortage) this.barter = undefined;
    if (!short || (!this.barter && !resourceKeys.some(k => stock[k] > 750))) return;
    // A first sale can take the surplus below 750 before it finances the purchase.
    const donor = (['food', 'wood', 'stone'] as const).filter(k =>
      stock[k] > 750 || (k === this.barter?.donor && stock[k] >= 300))
      .sort((a, b) => stock[b] - stock[a] || demand[a] - demand[b])[0];
    const action = short !== 'gold' && (stock.gold >= 300 || (!donor && stock.gold >= 100)) ? 'buy' : 'sell';
    const resource = action === 'buy' ? short : donor;
    if (!resource) return;
    // The public view omits the global quote. Reserve the maximum buy price for this decision.
    const cost: ResourceBundle = { food: 0, wood: 0, gold: 0, stone: 0 };
    cost[action === 'buy' ? 'gold' : resource] = action === 'buy' ? Math.min(stock.gold, 300) : 100;
    if (f.budget.issue({ type: 'market_trade', playerId: f.view.playerId, resource, action, amount: 100 }, cost)) {
      this.exchangeAfter = f.view.tick + 80;
      this.barter = action === 'sell' && donor ? { donor, shortage: short } : undefined;
    }
  }
}

import type { EntityDef, FormationType, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';

type Unit = VisibleEntityView;
type Catalogue = ReadonlyMap<string, EntityDef>;
export interface BattleOrders {
  focus(units: readonly Unit[], enemy: Unit): void;
  move(units: readonly Unit[], key: string, point: Vec2i, formation: FormationType, interval: number): boolean;
}

const square = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const distance = (a: Vec2i, b: Vec2i) => distMilli(a.x, a.y, b.x, b.y);

function center(units: readonly Unit[]): Vec2i {
  let x = 0, y = 0;
  for (const unit of units) { x += unit.x; y += unit.y; }
  return { x: Math.trunc(x / units.length), y: Math.trunc(y / units.length) };
}

function bounded(frame: AIFrame, x: number, y: number): Vec2i {
  return {
    x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, x)),
    y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, y))
  };
}

function best(units: readonly Unit[], rating: (unit: Unit) => number): Unit | undefined {
  let result: Unit | undefined, score = -Infinity;
  for (const unit of units) {
    const value = rating(unit);
    if (value > score || (result && value === score && unit.id < result.id)) {
      result = unit; score = value;
    }
  }
  return result;
}

function isRanged(d: EntityDef): boolean {
  return d.tags.some(t => t === 'ranged' || t === 'archer' || t === 'gunpowder') ||
    (d.combat?.weapons[0]?.maxRangeMilli ?? 0) >= 2500;
}

function isMobile(d: EntityDef): boolean {
  return d.tags.some(t => t === 'cavalry' || t === 'light_cavalry' || t === 'camel') ||
    (d.locomotion?.speedMilliPerTick ?? 0) >= 130;
}

function soft(d: EntityDef): number {
  if (d.tags.includes('siege')) return 5;
  if (d.tags.includes('monk')) return 4;
  if (d.gatherer) return 2;
  return d.kind === 'unit' && isRanged(d) ? 3 : 0;
}

/** Estimate one burst from the public definitions at equal elevation, before transient buffs. */
function shot(attacker: EntityDef, target: EntityDef): number {
  const weapon = attacker.combat?.weapons[0];
  if (!weapon) return 0;
  const armor: Readonly<Record<string, number>> = target.health?.armorByClass ?? {};
  let hit = 0;
  for (const [kind, damage] of Object.entries(weapon.damageByClass)) {
    if (kind === 'building' && target.kind !== 'building') continue;
    if (kind === 'siege' && !target.tags.includes('siege')) continue;
    if ((kind === 'stone_defense' || kind === 'wall') && armor[kind] === undefined) continue;
    hit += Math.max(0, damage - (armor[kind] ?? 0));
  }
  return weapon.burstCount * Math.max(1, hit);
}

/** Current HP times burst damage per reload, scaled up before integer division. */
function localPower(units: readonly Unit[], defs: Catalogue, foes: readonly Unit[], enemyDefs: Catalogue): number {
  let total = 0;
  for (const unit of units) {
    const d = defs.get(unit.defId), weapon = d?.combat?.weapons[0];
    if (!d || !weapon) continue;
    const foe = best(foes, e => -square(unit, e));
    const mark = foe && enemyDefs.get(foe.defId);
    if (mark) total += Math.trunc(unit.hp * shot(d, mark) * 100 / weapon.reloadTicks);
  }
  return total;
}

function clearsSpears(from: Vec2i, to: Vec2i, spears: readonly Unit[]): boolean {
  const dx = to.x - from.x, dy = to.y - from.y, length = Math.max(1, dx * dx + dy * dy);
  return spears.every(s => {
    const dot = (s.x - from.x) * dx + (s.y - from.y) * dy;
    // A horse already inside the screen may move out through the open side.
    if (dot <= 0) return true;
    const t = Math.min(1000, Math.trunc(dot * 1000 / length));
    return square(s, { x: from.x + Math.trunc(dx * t / 1000), y: from.y + Math.trunc(dy * t / 1000) }) >= 2100 ** 2;
  });
}

export class CombinedArms {
  private readonly regrouping = new Map<number, { until: number; point: Vec2i }>();

  regroup(frame: AIFrame, group: readonly Unit[], orders: BattleOrders): void {
    const home = frame.home;
    if (!home || !frame.rules.microDepth) return;
    const now = frame.view.tick;
    const live = new Set(group.map(u => u.id));
    for (const [id, order] of this.regrouping) {
      if (now >= order.until || !live.has(id)) this.regrouping.delete(id);
    }
    const available = group.filter(u => frame.budget.available(u.id) && frame.defs.get(u.defId)?.locomotion);
    for (const u of available) {
      const previous = this.regrouping.get(u.id);
      if (!previous) continue;
      if (square(u, previous.point) <= 2000 ** 2) this.regrouping.delete(u.id);
      else frame.budget.hold([u.id]);
    }
    const enemy = frame.view.visibleEnemies.filter(e => {
      const d = frame.enemyDefs.get(e.defId);
      return d?.kind === 'unit' && d.combat?.weapons.length && !d.gatherer;
    });
    if (!enemy.length) return;
    const forts = frame.own.filter(u => {
      const d = frame.defs.get(u.defId);
      return d?.kind === 'building' && d.combat?.weapons.length && (u.constructionProgress ?? 1) >= 1;
    });
    const covered = (unit: Unit) => square(unit, home) <= 6500 ** 2 || forts.some(f => {
      const d = frame.defs.get(f.defId)!;
      return square(unit, f) <= ((d.combat!.weapons[0]!.maxRangeMilli) + 500 * (d.footprint.tilesX ?? 1)) ** 2;
    });
    const seen = new Set<number>();
    for (const lead of available) {
      if (seen.has(lead.id) || !frame.budget.available(lead.id) || covered(lead)) continue;
      const threats = enemy.filter(e => square(lead, e) <= 6800 ** 2);
      if (!threats.length) continue;
      const allies = frame.army.filter(u => square(lead, u) <= 5500 ** 2);
      for (const u of allies) seen.add(u.id);
      const strength = localPower(allies, frame.defs, threats, frame.enemyDefs);
      if (strength * 100 >= localPower(threats, frame.enemyDefs, allies, frame.defs) * 68) continue;
      const retreat = available.filter(u => square(lead, u) <= 5500 ** 2 && !covered(u) &&
        frame.budget.available(u.id) && !frame.defs.get(u.defId)?.tags.includes('siege'));
      if (!retreat.length) continue;
      const from = center(retreat);
      const shelter = best([home, ...forts], fort => frame.safeLeg(from, fort) ? -square(from, fort) : -Infinity);
      const foe = center(threats);
      const offset = normalizeMilli(from.x - foe.x || (from.y === foe.y ? 1 : 0), from.y - foe.y);
      const point = shelter ?? bounded(frame, from.x + offset.x * 4, from.y + offset.y * 4);
      if (!frame.safeLeg(from, point)) continue;
      if (orders.move(retreat, 'regroup-' + (shelter?.id ?? lead.id), point, 'box', 48)) {
        for (const unit of retreat) {
          const speed = frame.defs.get(unit.defId)!.locomotion!.speedMilliPerTick;
          const travel = Math.ceil(distance(unit, point) / Math.max(1, speed));
          this.regrouping.set(unit.id, { until: now + travel + 60, point });
        }
      }
      frame.budget.hold(retreat.map(u => u.id));
    }
  }

  engage(frame: AIFrame, group: readonly Unit[], targets: readonly Unit[], orders: BattleOrders, defending = false): void {
    const available = group.filter(u => frame.budget.available(u.id) && frame.defs.get(u.defId)?.combat?.weapons.length);
    const enemies = targets.filter(u => u.hp > 0 && frame.enemyDefs.has(u.defId));
    if (!available.length || !enemies.length) return;
    const bows: Unit[] = [], cavalry: Unit[] = [], infantry: Unit[] = [];
    for (const unit of available) {
      const d = frame.defs.get(unit.defId)!;
      if (isRanged(d)) bows.push(unit);
      else if (isMobile(d)) cavalry.push(unit);
      else infantry.push(unit);
    }
    const shots = new Map<number, Unit[]>(), marks = new Map(enemies.map(u => [u.id, u]));
    const assign = (unit: Unit, target: Unit) => {
      const squad = shots.get(target.id);
      if (squad) squad.push(unit); else shots.set(target.id, [unit]);
    };
    const line = center(bows.length ? bows : available), guard: Unit[] = [];
    const contacts = new Map<number, number>();
    for (const unit of infantry) {
      const spear = frame.defs.get(unit.defId)!.tags.includes('anti_cavalry');
      const mark = best(enemies, e => {
        const d = frame.enemyDefs.get(e.defId)!;
        const fighters = contacts.get(e.id) ?? 0;
        const capacity = d.kind === 'building' ? 4 * (d.footprint.tilesX ?? 2) : 3;
        if (fighters >= capacity) return -Infinity;
        const closing = !!d.combat?.weapons.length && !isRanged(d) && !d.gatherer && d.kind === 'unit';
        const guarded = distance(line, e);
        if (bows.length && !closing && guarded > 4600) return -Infinity;
        return (closing ? 8000 : 0) + (spear && isMobile(d) ? 8500 : 0) -
          Math.trunc(guarded / 2) - distance(unit, e) - fighters * 600;
      });
      if (mark) { assign(unit, mark); contacts.set(mark.id, (contacts.get(mark.id) ?? 0) + 1); }
      else guard.push(unit);
    }
    if (guard.length) {
      const threat = best(enemies, e => -square(line, e))!;
      const dir = normalizeMilli(threat.x - line.x, threat.y - line.y);
      const point = bounded(frame, line.x + dir.x * 2, line.y + dir.y * 2);
      const moving = guard.filter(u => square(u, point) > 1400 ** 2 || u.action === 'attacking');
      if (moving.length && frame.safeLeg(center(moving), point)) orders.move(moving, 'screen-' + threat.id, point, 'line', 80);
    }
    const remaining = new Map(enemies.map(e => [e.id, e.hp]));
    // Reserve the armor-adjusted first volley. A unit outside range should not
    // reserve a kill ahead of an archer who can release a shot immediately.
    const nearestShot = (u: Unit) => {
      const w = frame.defs.get(u.defId)!.combat!.weapons[0]!;
      const near = best(enemies, e => -square(u, e))!;
      return Math.max(0, distance(u, near) - w.maxRangeMilli);
    };
    const arrival = new Map(bows.map(u => [u.id, nearestShot(u)]));
    bows.sort((a, b) => arrival.get(a.id)! - arrival.get(b.id)! || a.id - b.id);
    const reserve: Unit[] = [];
    for (const unit of bows) {
      const own = frame.defs.get(unit.defId)!, w = own.combat!.weapons[0]!;
      const mark = best(enemies, e => {
        if (remaining.get(e.id)! <= 0) return -Infinity;
        const d = frame.enemyDefs.get(e.defId)!, dist = distance(unit, e);
        const outside = Math.max(0, dist - w.maxRangeMilli - (d.footprint.radiusMilli ?? 350));
        return soft(d) * 1300 + (d.kind === 'unit' ? 3000 : 0) +
          Math.trunc((e.maxHp - e.hp) * 2000 / Math.max(1, e.maxHp)) - Math.trunc(dist / 3) - 3 * outside;
      });
      if (!mark) {
        reserve.push(unit);
        continue;
      }
      assign(unit, mark);
      remaining.set(mark.id, remaining.get(mark.id)! - shot(own, frame.enemyDefs.get(mark.defId)!));
    }
    for (const [id, squad] of shots) orders.focus(squad, marks.get(id)!);
    if (cavalry.length) this.flank(frame, cavalry, enemies, orders, defending);
    if (reserve.length) {
      // A plain move cancels any old focus. Extra bows form a second line
      // while the first volley is in flight, ready to retarget next decision.
      const rear = center(reserve);
      const foe = best(enemies, e => -square(rear, e))!;
      const range = Math.min(...reserve.map(u => frame.defs.get(u.defId)!.combat!.weapons[0]!.maxRangeMilli));
      const dir = normalizeMilli(rear.x - foe.x || (rear.y === foe.y ? 1 : 0), rear.y - foe.y);
      const point = bounded(frame, foe.x + Math.trunc(dir.x * range / 1000), foe.y + Math.trunc(dir.y * range / 1000));
      orders.move(reserve, 'reserve-' + foe.id, frame.safeLeg(rear, point) ? point : rear, 'line', 72);
    }
  }

  private flank(frame: AIFrame, cavalry: Unit[], foes: Unit[], orders: BattleOrders, defending: boolean): void {
    const from = center(cavalry);
    const spears = foes.filter(u => frame.enemyDefs.get(u.defId)?.tags.includes('anti_cavalry'));
    const mark = best(foes, e => {
      const d = frame.enemyDefs.get(e.defId)!;
      const exposed = !spears.some(s => square(s, e) <= 2000 ** 2);
      const rank = soft(d);
      return (rank ? 14000 + rank * 1200 : 0) + (rank && exposed ? 15000 : 0) -
        (spears.includes(e) ? 8000 : 0) - distance(from, e);
    });
    if (!mark) return;
    if (clearsSpears(from, mark, spears) && frame.safeLeg(from, mark)) {
      orders.focus(cavalry, mark);
      return;
    }
    const screen = best(spears.filter(s => !clearsSpears(from, mark, [s])), s => -square(from, s));
    if (!screen) return;
    const dir = normalizeMilli(mark.x - from.x, mark.y - from.y);
    let goal: Vec2i | undefined, cost = Infinity;
    // Require a clear second leg as well. Circling a permanently guarded
    // endpoint would keep the horses occupied without ever reaching it.
    for (const sign of [-1, 1]) for (const width of [3, 5]) {
      const p = bounded(frame, screen.x - sign * dir.y * width, screen.y + sign * dir.x * width);
      if (!clearsSpears(from, p, spears) || !clearsSpears(p, mark, spears) ||
        !frame.safeLeg(from, p) || !frame.safeLeg(p, mark)) continue;
      if (defending && frame.home && square(p, frame.home) > 10000 ** 2) continue;
      const price = distance(from, p) + distance(p, mark);
      if (price < cost) { cost = price; goal = p; }
    }
    if (goal) {
      orders.move(cavalry, 'flank-' + mark.id + '-' + screen.id, goal, 'flank', 52);
    } else {
      const away = normalizeMilli(from.x - screen.x || (from.y === screen.y ? 1 : 0), from.y - screen.y);
      const rally = bounded(frame, screen.x + away.x * 3, screen.y + away.y * 3);
      if (frame.safeLeg(from, rally)) orders.move(cavalry, 'wait-screen-' + screen.id, rally, 'line', 80);
    }
  }
}

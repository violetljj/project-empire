import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, distMilli, normalizeMilli, sinDegMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

type Unit = VisibleEntityView;
export type HullRole = 'galley' | 'fire' | 'demolition' | 'bombard';
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

export function hullRole(d: EntityDef): HullRole {
  const w = d.combat!.weapons;
  if (d.tags.includes('demolisher') || w.some(k => k.selfDestructOnHit)) return 'demolition';
  if (w.some(k => k.damageByClass.building && k.maxRangeMilli >= 8000)) return 'bombard';
  if (d.tags.includes('fire_ship') || w.some(k => k.damageByClass.fire)) return 'fire';
  return 'galley';
}

/** Counter orders need an exact weapon role. Patrols can mix in a signature hull
 * and add a long-range battery once a screen is afloat or already on order. */
export function selectWarship(options: EntityDef[], fleet: EntityDef[], uniques: ReadonlySet<string>,
  mission: HullRole | 'patrol'): EntityDef | undefined {
  const roles = fleet.map(hullRole);
  const hasScreen = roles.some(role => role === 'galley' || role === 'fire');
  let best: EntityDef | undefined, bestScore = -Infinity;
  for (const def of options) {
    const role = hullRole(def);
    let fit = 0;
    if (mission === 'patrol') {
      if (role === 'demolition' || (role === 'bombard' && !hasScreen)) continue;
      fit = (role === 'galley' ? 30 : role === 'fire' ? 10 : 0) - 12 * roles.filter(r => r === role).length;
    } else if (role !== mission) continue;
    const signature = uniques.has(def.id) ? (fleet.some(h => h.id === def.id) ? 16 : 48) : 0;
    const score = fit + signature;
    if (score > bestScore || (score === bestScore && best && def.id < best.id)) {
      best = def;
      bestScore = score;
    }
  }
  return best;
}

export function isPort(d?: EntityDef): boolean {
  return d?.kind === 'building' && (d.tags.includes('dock') || d.footprint.placementRule === 'coastal') && !!d.production;
}

function coastal(d?: EntityDef): boolean {
  return !!d && (isPort(d) || d.footprint.placementRule === 'shore_land');
}

interface Order { key: string; tick: number; from: Vec2i }
interface Voyage { goal: Vec2i; bearing: number; until: number; start: Vec2i }

export class NavalFleet {
  private readonly orders = new Map<number, Order>();
  private readonly voyages = new Map<number, Voyage>();

  run(f: AIFrame, memory: ScoutMemory, docks: Unit[], fish: Unit[], ships: Unit[]): void {
    const living = new Set(ships.map(s => s.id));
    for (const id of this.orders.keys()) if (!living.has(id)) this.orders.delete(id);
    for (const id of this.voyages.keys()) if (!living.has(id)) this.voyages.delete(id);
    if (!ships.length) return;
    const waterEnemies = f.view.visibleEnemies.filter(e => f.enemyDefs.get(e.defId)?.tags.includes('ship'));
    const protectedWaters = [...docks, ...fish];
    const invaders = waterEnemies.filter(e => protectedWaters.some(p => sq(e, p) <= 11000 ** 2));
    const signatures = memory.campaignContacts.filter(e => !e.vacated && coastal(f.enemyDefs.get(e.defId)));
    const available = ships.filter(s => f.budget.available(s.id));
    const defense = invaders.length > 0;
    const lonePatrol = available.length === 1 && Math.trunc(f.view.tick / 360) % 3 !== 2;
    const guards = defense ? available.length : fish.length && (available.length > 1 || lonePatrol) ? 1 : 0;
    const engagements = new Map<Unit, Unit[]>(), marches: { ship: Unit; key: string; point: Vec2i }[] = [];
    for (const [index, ship] of available.entries()) {
      const def = f.defs.get(ship.defId)!, role = hullRole(def);
      const reach = Math.max(...def.combat!.weapons.map(w => w.maxRangeMilli));
      const near = waterEnemies.filter(e => sq(ship, e) <= 12500 ** 2 || invaders.includes(e));
      const maritime = f.view.visibleEnemies.filter(e => {
        const d = f.enemyDefs.get(e.defId);
        return d?.kind === 'building' && (coastal(d) || sq(ship, e) <= reach ** 2);
      });
      const targets = role === 'bombard' ? [...maritime, ...near] : near;
      const score = (e: Unit) => {
        const d = f.enemyDefs.get(e.defId)!;
        const hostileRole = d.kind === 'unit' && d.combat?.weapons.length ? hullRole(d) : undefined;
        const counter = role === 'fire' && hostileRole === 'galley' || role === 'demolition' && hostileRole === 'fire';
        const clustered = role === 'demolition' ? near.filter(n => sq(n, e) < 2400 ** 2).length : 0;
        return (role === 'bombard' && coastal(d) ? 27000 : 0) + (counter ? 12000 : 0) + clustered * 3000 +
          (d.combat ? 2400 : 0) - distMilli(ship.x, ship.y, e.x, e.y);
      };
      const target = targets.sort((a, b) => score(b) - score(a) || a.id - b.id)[0];
      if (target) {
        const key = 'target/' + target.id;
        if (this.ready(f, ship, key)) {
          const group = engagements.get(target) ?? [];
          group.push(ship);
          engagements.set(target, group);
        }
        continue;
      }
      const mark = [...signatures].sort((a, b) => sq(ship, a) - sq(ship, b) || a.id - b.id)[0];
      if (mark && (role === 'bombard' || index >= guards)) {
        // A remembered dock is a destination only. Approach on the waterward
        // side and acquire the structure by ID when it is actually visible.
        const dir = normalizeMilli(ship.x - mark.x, ship.y - mark.y);
        const stand = Math.min(4500, Math.max(1500, reach - 800));
        const point = { x: mark.x + Math.trunc(dir.x * stand / 1000), y: mark.y + Math.trunc(dir.y * stand / 1000) };
        marches.push({ ship, key: 'coast/' + mark.id, point });
      } else if (index < guards && fish.length) {
        const port = docks[0] ?? ship;
        const lane = [...fish].sort((a, b) => sq(a, port) - sq(b, port) || a.id - b.id)[0]!;
        marches.push({ ship, key: 'cover/' + lane.id, point: lane });
      } else {
        const point = this.explore(f, memory, ship, docks[0] ?? f.home ?? ship);
        marches.push({ ship, key: 'scout/' + point.x + ',' + point.y, point });
      }
    }
    for (const [target, group] of engagements) {
      if (f.budget.issue({ type: 'attack_target', playerId: f.view.playerId, entityIds: group.map(s => s.id),
        targetEntityId: target.id })) for (const ship of group) this.remember(f, ship, 'target/' + target.id);
    }
    for (const { ship, key, point } of marches) this.sail(f, ship, key, point);
    f.budget.hold(available.map(s => s.id));
  }

  private ready(f: AIFrame, unit: Unit, key: string): boolean {
    const prior = this.orders.get(unit.id);
    return prior?.key !== key || (unit.action === 'idle' && f.view.tick - prior.tick >= 80) ||
      (f.view.tick - prior.tick > 260 && sq(unit, prior.from) < 900 ** 2 && unit.action !== 'attacking');
  }
  private remember(f: AIFrame, unit: Unit, key: string): void {
    this.orders.set(unit.id, { key, tick: f.view.tick, from: { x: unit.x, y: unit.y } });
  }
  private sail(f: AIFrame, ship: Unit, key: string, goal: Vec2i): void {
    // On loss of sight always clear a persistent entity lock, even if the
    // ship is already at the observed position.
    if (sq(ship, goal) < 1600 ** 2 && !this.orders.get(ship.id)?.key.startsWith('target/')) return;
    if (this.ready(f, ship, key) && f.budget.issue({ type: 'move', playerId: f.view.playerId, entityIds: [ship.id],
      target: { x: Math.max(500, Math.min(f.view.mapWidth * 1000 - 500, goal.x)),
        y: Math.max(500, Math.min(f.view.mapHeight * 1000 - 500, goal.y)) }, formation: 'line' })) this.remember(f, ship, key);
  }
  private explore(f: AIFrame, memory: ScoutMemory, ship: Unit, origin: Vec2i): Vec2i {
    const last = this.voyages.get(ship.id);
    if (last && f.view.tick < last.until && sq(last.goal, ship) > 1400 ** 2) return last.goal;
    const blocked = last && sq(ship, last.start) < 1500 ** 2;
    const bearing = blocked ? (last.bearing + 75) % 360 : 0;
    const sector = memory.frontier(f.view, ship, origin);
    const forward = sector?.point ?? { x: ship.x + 1000, y: ship.y };
    const dir = normalizeMilli(forward.x - ship.x, forward.y - ship.y);
    const dx = Math.trunc((dir.x * cosDegMilli(bearing) - dir.y * sinDegMilli(bearing)) / 1000);
    const dy = Math.trunc((dir.x * sinDegMilli(bearing) + dir.y * cosDegMilli(bearing)) / 1000);
    const goal = { x: Math.max(500, Math.min(f.view.mapWidth * 1000 - 500, ship.x + dx * 6)),
      y: Math.max(500, Math.min(f.view.mapHeight * 1000 - 500, ship.y + dy * 6)) };
    this.voyages.set(ship.id, { goal, bearing, until: f.view.tick + 150, start: { x: ship.x, y: ship.y } });
    return goal;
  }
}

import { type EntityDef, type FormationType, type Vec2i } from '@empire/contracts';
import { cosDegMilli, milliToTile, sinDegMilli, tileToMilliCenter } from '@empire/math';
import type { SimEntity } from '../types.js';
import { clearShortcut, standingPoint, type TravelProfile } from './clearance.js';
import { findClearancePath } from './clearance-path.js';
import { FlowFieldCache, type FlowField } from './flow-field.js';
import { FormationPlanner } from './formation.js';
import { planDrawnLine } from './line-deploy.js';
import type { NavGrid } from './nav-grid.js';

export function centroid(units: readonly Vec2i[]): Vec2i {
  let x = 0;
  let y = 0;
  for (const u of units) { x += u.x; y += u.y; }
  return { x: Math.trunc(x / units.length), y: Math.trunc(y / units.length) };
}

interface MarchGroup {
  size: number;
  target: Vec2i;
  facing: Vec2i;
  arrivalFacingMilliDeg?: number;
  attackMove: boolean;
}
export interface MarchOrder {
  group: MarchGroup;
  profile: TravelProfile;
  goal: Vec2i;
  shared: boolean;
  revision: number;
}

export function planRoute(nav: NavGrid, start: Vec2i, goal: Vec2i, profile: TravelProfile, field?: FlowField | null): Vec2i[] {
  if (clearShortcut(nav, start, goal, profile)) return [goal];
  return routeAroundObstacle(nav, start, goal, profile, field);
}

/** Continue a route after its direct shortcut has already failed. */
export function routeAroundObstacle(nav: NavGrid, start: Vec2i, goal: Vec2i, profile: TravelProfile,
                                    field?: FlowField | null): Vec2i[] {
  let raw: Vec2i[] = [];
  if (field && field.distance(start) >= 0) {
    let tile: Vec2i = start;
    // Costs strictly decrease. Branch from the shared gradient as soon as the
    // individual berth is visible, instead of making everyone visit its centre.
    while (true) {
      const next = field.next(tile, false);
      if (!next) break;
      raw.push(next);
      if ((next.x === goal.x && next.y === goal.y) || clearShortcut(nav, next, goal, profile)) {
        raw.push(goal);
        break;
      }
      tile = next;
    }
  }
  if (raw.at(-1) !== goal) {
    raw = nav.findPath(start, goal, profile.mask, undefined, profile.team, false);
  }
  return raw.length ? findClearancePath(nav, start, goal, profile, raw) : [];
}

interface Reserved extends Vec2i { radius: number }

function freeBerth(nav: NavGrid, goal: Vec2i, profile: TravelProfile, reserved: readonly Reserved[], field?: FlowField | null): Vec2i | null {
  const resolved = nav.resolveGoal(goal, profile.mask, profile.team);
  if (!resolved) return null;
  function available(p: Vec2i): Vec2i | null {
    const candidate = standingPoint(nav, p, profile);
    if (!candidate || (field && field.distance(candidate) < 0)) return null;
    for (const other of reserved) {
      const dx = other.x - candidate.x;
      const dy = other.y - candidate.y;
      if (dx * dx + dy * dy < (other.radius + profile.radius + 20) ** 2) return null;
    }
    return candidate;
  }
  const direct = available(resolved);
  if (direct) return direct;
  const tx = milliToTile(resolved.x);
  const ty = milliToTile(resolved.y);
  for (let r = 1; r <= Math.max(nav.width, nav.height); r++) {
    for (let dy = -r; dy <= r; dy++) {
      for (let dx = -r; dx <= r; dx++) {
        if (Math.abs(dx) !== r && Math.abs(dy) !== r) continue;
        if (!nav.isWalkable(tx + dx, ty + dy, profile.mask, profile.team)) continue;
        const berth = available({ x: tileToMilliCenter(tx + dx), y: tileToMilliCenter(ty + dy) });
        if (berth) return berth;
      }
    }
  }
  return null;
}

export class MarchPlanner {
  readonly orders = new Map<number, MarchOrder>();
  readonly fields: FlowFieldCache;
  constructor(readonly nav: NavGrid) { this.fields = new FlowFieldCache(nav); }

  issue(units: SimEntity[], target: Vec2i, formation: FormationType, attackMove: boolean,
        team: number, getDef: (e: SimEntity) => EntityDef, facing?: Vec2i,
        deployment?: { facingMilliDeg: number; lineEnd?: Vec2i }): void {
    if (units.length === 0) return;
    const center = centroid(units);
    const end = deployment?.lineEnd;
    const group: MarchGroup = { size: units.length, target: end ? centroid([target, end]) : target,
      attackMove, facing: facing ?? { x: target.x - center.x, y: target.y - center.y } };
    if (deployment) {
      group.arrivalFacingMilliDeg = deployment.facingMilliDeg;
      const deg = deployment.facingMilliDeg / 1000;
      group.facing = { x: cosDegMilli(deg), y: sinDegMilli(deg) };
    }
    const counts = new Map<number, number>();
    const members = units.map(e => {
      const def = getDef(e);
      const mask = def.footprint.passabilityMask;
      counts.set(mask, (counts.get(mask) ?? 0) + 1);
      return { id: e.id, x: e.x, y: e.y, rank: def.formationRank, radius: def.footprint.radiusMilli ?? 300 };
    });
    const slots = end && deployment ? planDrawnLine(members, target, end, deployment.facingMilliDeg)
      : FormationPlanner.plan(members, target, formation, group.facing);
    const reservations = new Map<number, Reserved[]>();
    for (const e of units) {
      const def = getDef(e);
      const mask = def.footprint.passabilityMask;
      const profile = { mask, team, radius: def.footprint.radiusMilli ?? 300 };
      const shared = counts.get(mask)! >= 12;
      const field = shared ? this.fields.get(group.target, mask, team) : null;
      const reserved = reservations.get(mask) ?? [];
      reservations.set(mask, reserved);
      const requested = slots.get(e.id)!;
      const berth = freeBerth(this.nav, requested, profile, reserved, field);
      const goal = berth ?? requested;
      if (berth) reserved.push({ ...berth, radius: profile.radius });
      this.orders.set(e.id, { group, shared, profile, goal, revision: this.nav.revision });
      e.formation = formation;
      e.gatherTargetId = undefined;
      e.targetEntityId = undefined;
      e.attackMoveTarget = attackMove ? goal : undefined;
      e.action = 'moving';
      e.waypoints = berth ? planRoute(this.nav, e, berth, profile, field) : [];
    }
  }

  reform(units: SimEntity[], formation: FormationType, team: number, getDef: (e: SimEntity) => EntityDef): void {
    const groups = new Map<MarchGroup | undefined, SimEntity[]>();
    for (const e of units) {
      e.formation = formation;
      if (e.action !== 'moving' && e.action !== 'idle') continue;
      const group = e.action === 'moving' ? this.orders.get(e.id)?.group : undefined;
      const batch = groups.get(group) ?? [];
      batch.push(e);
      groups.set(group, batch);
    }
    // Batches were inserted in sorted entity order by the command dispatcher.
    for (const [group, batch] of groups) {
      const lastFacing = this.orders.get(batch[0]!.id)?.group.facing;
      this.issue(batch, group?.target ?? centroid(batch), formation, group?.attackMove ?? false,
        team, getDef, group?.facing ?? lastFacing);
    }
  }

  refresh(e: SimEntity, order: MarchOrder): void {
    const { profile } = order;
    const field = order.shared ? this.fields.get(order.group.target, profile.mask, profile.team) : null;
    const candidate = this.nav.resolveGoal(order.goal, profile.mask, profile.team);
    const berth = candidate && standingPoint(this.nav, candidate, profile);
    order.revision = this.nav.revision;
    if (berth) order.goal = berth;
    e.waypoints = berth ? planRoute(this.nav, e, berth, profile, field) : [];
  }
}

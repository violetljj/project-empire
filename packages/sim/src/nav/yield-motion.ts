import type { Vec2i } from '@empire/contracts';
import { isqrt, type SpatialHashGrid } from '@empire/math';
import type { SimEntity } from '../types.js';
import { clearSweep, type TravelProfile } from './clearance.js';
import type { MarchOrder } from './march.js';
import type { NavGrid } from './nav-grid.js';
import type { OrcaAgent } from './orca.js';

// Q1000 rotations, rounded inward so a slide cannot exceed the input speed.
const slides = [[906, 422], [642, 766], [258, 965], [0, 1000]] as const;

function swept(nav: NavGrid, a: Vec2i, v: Vec2i, p: TravelProfile): boolean {
  return clearSweep(nav, a, { x: a.x + v.x, y: a.y + v.y }, p);
}

export function terrainVelocity(nav: NavGrid, a: OrcaAgent, v: Vec2i, p: TravelProfile, preferred = v): Vec2i {
  if ((!v.x && !v.y) || swept(nav, a, v, p)) return v;
  // Try the direction leading back toward the waypoint first. At exact
  // symmetry traffic consistently keeps to its own right, even head-on.
  const side = v.x * preferred.y - v.y * preferred.x < 0 ? -1 : 1;
  const x = { x: v.x, y: 0 }, y = { x: 0, y: v.y };
  const axes = Math.abs(v.x) >= Math.abs(v.y) ? [x, y] : [y, x];
  // A nearly axial velocity touching a straight face should keep travelling
  // parallel to it, rather than bounce a full angular step off the wall.
  for (const axis of axes) {
    if ((axis.x ** 2 + axis.y ** 2) * 10 >= (v.x ** 2 + v.y ** 2) * 9 && swept(nav, a, axis, p)) return axis;
  }
  for (const [cos, sin] of slides) {
    for (const sign of [side, -side]) {
      const tangent = {
        x: Math.trunc((v.x * cos - v.y * sign * sin) / 1000),
        y: Math.trunc((v.y * cos + v.x * sign * sin) / 1000),
      };
      if ((tangent.x || tangent.y) && swept(nav, a, tangent, p)) return tangent;
    }
  }
  for (const axis of axes) if ((axis.x || axis.y) && swept(nav, a, axis, p)) return axis;
  return { x: 0, y: 0 };
}

interface Request {
  distanceSq: number;
  walker: OrcaAgent;
  dx: number;
  dy: number;
  length: number;
  cross: number;
}

class YieldWorkspace {
  readonly requests = new Map<number, Request>();
  readonly pool: Request[] = [];
}

const workspaces = new WeakMap<ReadonlyMap<number, OrcaAgent>, YieldWorkspace>();

/** Offer just the next step of a sidestep. A new request is required on each
 * tick, so a guard never chases a temporary waypoint or loses its stance. */
function sidestep(nav: NavGrid, parked: OrcaAgent, p: TravelProfile, r: Request): Vec2i | undefined {
  const { walker, dx, dy, length, cross } = r;
  const distance = parked.radius + walker.radius + 30 - Math.trunc(Math.abs(cross) / length);
  const speed = Math.min(distance, Math.max(1, Math.trunc(parked.speed * 2 / 3)));
  if (speed < 1) return;
  // Continue to the nearer side of the marching line. An exactly centred
  // blocker yields opposite the walker's ORCA passing side.
  const side = cross > 0 ? 1 : -1;
  const tangent = (sign: number, step: number) => ({
    x: Math.trunc(-dy * sign * step / length), y: Math.trunc(dx * sign * step / length),
  });
  for (const sign of [side, -side]) {
    const travel = sign === side ? distance : distance + 2 * Math.trunc(Math.abs(cross) / length);
    if (swept(nav, parked, tangent(sign, travel), p)) return tangent(sign, speed);
  }
  // Even a partial step toward the wall can leave enough space for the
  // walker to pass on its other side. Never reverse that partial yield.
  const partial = tangent(side, speed);
  if (swept(nav, parked, partial, p)) return partial;
}

export function yieldToTraffic(
  nav: NavGrid, agents: ReadonlyMap<number, OrcaAgent>, profiles: ReadonlyMap<number, TravelProfile>,
  spatial: Pick<SpatialHashGrid, 'queryRadius'>, velocities: Map<number, Vec2i>, entities: ReadonlyMap<number, SimEntity>,
  orders: ReadonlyMap<number, MarchOrder>, maxParkedRadius?: number,
): void {
  if (maxParkedRadius === 0) return;
  let largest = maxParkedRadius ?? 0, hasIdle = false;
  for (const a of agents.values()) {
    if (a.moving) continue;
    if (maxParkedRadius === undefined) largest = Math.max(largest, a.radius);
    if (!hasIdle && a.speed && !velocities.has(a.id)) {
      const other = entities.get(a.id)!;
      hasIdle = other.action === 'idle' && other.targetEntityId === undefined;
      if (hasIdle && maxParkedRadius !== undefined) break;
    }
  }
  // Busy stationary gatherers and attackers never yield. Avoid a spatial query
  // per stalled walker when the frame has nobody who can respond.
  if (!largest || !hasIdle) return;
  let work = workspaces.get(agents);
  if (!work) workspaces.set(agents, work = new YieldWorkspace());
  const {requests, pool} = work;
  requests.clear();
  for (const walker of agents.values()) {
    if (!walker.moving) continue;
    const unit = entities.get(walker.id)!;
    const goal = unit.waypoints[0];
    if (!goal) continue;
    const dx = goal.x - walker.x, dy = goal.y - walker.y;
    const sq = dx * dx + dy * dy;
    if (sq <= walker.speed ** 2) continue;
    const length = isqrt(sq - 1) + 1;
    const v = velocities.get(walker.id);
    // Also consider the last applied step, which may have been contact-limited.
    const threshold = 4 * walker.speed * length;
    if (v && 5 * (v.x * dx + v.y * dy) >= threshold &&
        5 * (walker.vx * dx + walker.vy * dy) >= threshold) continue;
    const order = orders.get(walker.id);
    const group = order?.group;
    const team = profiles.get(walker.id)!.team;
    const lookahead = 4 * walker.speed;
    for (const id of spatial.queryRadius(walker.x, walker.y, walker.radius + largest + lookahead)) {
      const parked = agents.get(id);
      if (!parked || parked.moving || !parked.speed || parked.layer !== walker.layer || velocities.has(id)) continue;
      const other = entities.get(id)!;
      const teammate = group && group === orders.get(id)?.group;
      if (other.action !== 'idle' || other.targetEntityId !== undefined || unit.targetEntityId === id ||
          (unit.ownerId !== other.ownerId && (team === undefined || profiles.get(id)!.team !== team)) ||
          (teammate && !(nav.streetTraffic && order?.shared))) continue;
      const px = parked.x - walker.x, py = parked.y - walker.y;
      const along = px * dx + py * dy, cross = dx * py - dy * px;
      const clearance = walker.radius + parked.radius + 30;
      const covers = teammate && (dx - px) ** 2 + (dy - py) ** 2 < clearance ** 2;
      if (along <= 0 || (along >= sq && !covers) || Math.abs(cross) >= clearance * length) continue;
      const distanceSq = px * px + py * py;
      if (distanceSq > (clearance + lookahead) ** 2) continue;
      let r = requests.get(id);
      if (r && (distanceSq > r.distanceSq || (distanceSq === r.distanceSq && walker.id >= r.walker.id))) continue;
      if (!r) {
        const index = requests.size;
        r = pool[index] ?? (pool[index] = { distanceSq, walker, dx, dy, length, cross });
        requests.set(id, r);
      }
      r.distanceSq = distanceSq; r.walker = walker; r.dx = dx; r.dy = dy; r.length = length; r.cross = cross;
    }
  }
  for (const [id, request] of requests) {
    const v = sidestep(nav, agents.get(id)!, profiles.get(id)!, request);
    if (v) velocities.set(id, v);
  }
}

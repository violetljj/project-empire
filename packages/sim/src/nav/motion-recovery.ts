import type { Vec2i } from '@empire/contracts';
import { distMilli, isqrt } from '@empire/math';
import type { MovementContext } from '../systems/movement.js';
import type { SimEntity } from '../types.js';
import { siegeApproach } from './building-approach.js';
import { clearShortcut, clearSweep, type TravelProfile } from './clearance.js';
import { findClearancePath } from './clearance-path.js';
import type { OrcaAgent } from './orca.js';
import { aroundParked, type ParkedAgent, type ParkedQuery } from './parked-path.js';
import { workApproach, workTargetId, type WorkCrews } from './work-approach.js';

export interface Motion {
  vx: number;
  vy: number;
  route?: Vec2i[];
  checkpoint?: Vec2i;
  remaining: number;
  since: number;
  attempts: number;
  parkedFailures: number;
  revision: number;
  engaged: boolean;
  lastTravel: number;
  docking?: boolean;
  job?: Vec2i;
  jobId?: number;
  escape?: Vec2i;
  exit?: Vec2i;
  side?: number;
}

export function toward(a: Vec2i, b: Vec2i, speed: number): Vec2i {
  const dx = b.x - a.x, dy = b.y - a.y;
  const squared = dx * dx + dy * dy;
  if (squared <= speed * speed) return { x: dx, y: dy };
  const floor = isqrt(squared);
  const length = floor * floor === squared ? floor : floor + 1;
  return { x: Math.trunc(dx * speed / length), y: Math.trunc(dy * speed / length) };
}

type Agents = ReadonlyMap<number, ParkedAgent>;
const turns = [[707, 707], [707, -707], [0, 1000], [0, -1000], [-707, 707], [-707, -707]] as const;
/** Only build the parked list when a stalled unit actually requests it. The
 * mobile roster is ID-ordered and the borrowed results preserve that order. */
export class RecoveryFrame {
  readonly restingRadius: [number, number] = [0, 0];
  readonly occupiedRadius: [number, number] = [0, 0];
  readonly query: ParkedQuery = { includeStalled: false, blocked: false, empty: [] };
  private frame?: readonly ParkedAgent[];
  private readonly candidates: ParkedAgent[] = [];
  private readonly result: number[] = [];

  begin(frame: readonly ParkedAgent[]): void {
    this.frame = frame;
    this.restingRadius.fill(0);
    this.occupiedRadius.fill(0);
  }

  queryRadius(x: number, y: number, radius: number): number[] {
    if (this.frame) {
      this.candidates.length = 0;
      for (const a of this.frame) if (!a.moving || a.stalled) this.candidates.push(a);
      this.frame = undefined;
    }
    // Use the same inclusive 4-tile cell bounds as the engine's movement grid.
    const left = Math.floor((x - radius) / 4000) * 4000, right = (Math.floor((x + radius) / 4000) + 1) * 4000;
    const top = Math.floor((y - radius) / 4000) * 4000, bottom = (Math.floor((y + radius) / 4000) + 1) * 4000;
    const result = this.result;
    result.length = 0;
    for (const a of this.candidates) {
      if (a.x >= left && a.x < right && a.y >= top && a.y < bottom) result.push(a.id);
    }
    return result;
  }
}

function bypass(ctx: MovementContext, a: OrcaAgent, target: Vec2i, p: TravelProfile, state: Motion, agents: Agents) {
  const axis = toward(a, target, 1000);
  if (!axis.x && !axis.y) return;
  const reach = Math.max(1050, 3 * p.radius);
  const neighbors = ctx.spatial.queryRadius(a.x, a.y, 2 * reach);
  let best: Vec2i | undefined;
  let bestSide = state.side ?? 1;
  let bestScore = -Infinity;
  for (const [forward, lateral] of turns) {
    const point = {
      x: a.x + Math.trunc((axis.x * forward - axis.y * lateral) * reach / 1_000_000),
      y: a.y + Math.trunc((axis.y * forward + axis.x * lateral) * reach / 1_000_000),
    };
    if (!clearSweep(ctx.nav, a, point, p)) continue;
    let space = 2 * reach;
    for (const id of neighbors) {
      const other = agents.get(id);
      if (!other || id === a.id || other.layer !== a.layer) continue;
      space = Math.min(space, distMilli(point.x, point.y, other.x, other.y) - a.radius - other.radius);
    }
    const side = Math.sign(lateral);
    const score = space + Math.trunc(forward / 3) + (side === state.side ? p.radius : 0);
    if (space >= 0 && score > bestScore) { bestScore = score; best = point; bestSide = side; }
  }
  if (best) state.side = bestSide;
  return best;
}

/** A traffic hold never calls this function. Each escalation preserves the final order. */
export function recoverMotion(ctx: MovementContext, e: SimEntity, state: Motion, p: TravelProfile,
                              a: OrcaAgent, agents: Agents, crews: WorkCrews, frame: RecoveryFrame): void {
  state.since = ctx.tick;
  state.attempts++;
  state.escape = undefined;
  const end = e.waypoints.at(-1)!;
  // A turning point that was free when planned may now lie inside a parked
  // rank. Re-enter from the final berth instead of searching for that lost point.
  if (e.waypoints.length > 1 && ctx.march.orders.has(e.id) && !state.engaged && clearShortcut(ctx.nav, e, end, p)) {
    e.waypoints = [end];
    state.docking = false;
  }
  const head = e.waypoints[0]!;
  const look = toward(e, head, 18_000);
  const local = { x: e.x + look.x, y: e.y + look.y };
  const workId = workTargetId(e);
  const target = state.jobId === undefined ? undefined : ctx.entities.get(state.jobId);
  const nearJob = target && distMilli(e.x, e.y, end.x, end.y) <= 4200;
  let replacement: Vec2i[] = [];
  if (nearJob && state.attempts % 3 === 2) {
    if (target.id === workId) replacement = workApproach(ctx, e, target, p, crews, state.attempts);
    else if (ctx.getDef(target).footprint.shape === 'grid' && ctx.getDef(e).combat) {
      replacement = siegeApproach(ctx, e, target, p, crews.get(target.id) ?? [], true);
    }
  }
  if (!replacement.length && state.attempts % 3 === 0 && !clearShortcut(ctx.nav, e, end, p)) {
    replacement = findClearancePath(ctx.nav, e, end, p);
  }
  if (replacement.length) {
    e.waypoints = replacement;
    state.docking = false;
    state.parkedFailures = 0;
  } else {
    // Moving bodies can open a sub-tile gap without changing the terrain revision.
    // Allow an occasional full probe if the unit has made no progress at all.
    const skipFineOnExhaustion = state.parkedFailures >= 3 && (state.parkedFailures + 1) % 8 !== 0;
    const query = frame.query;
    query.includeStalled = e.waypoints.length === 1 || state.attempts >= 2;
    const largest = (query.includeStalled ? frame.occupiedRadius : frame.restingRadius)[a.layer ? 1 : 0];
    const detour = aroundParked(ctx.nav, a, local, p, frame, agents, largest, skipFineOnExhaustion, query);
    if (detour.length) {
      state.parkedFailures = 0;
      e.waypoints.splice(0, local.x === head.x && local.y === head.y ? 1 : 0, ...detour);
      state.docking = true;
    } else {
      // An empty route can also mean the straight line is free of parked bodies.
      // Keep the short recovery cadence for traffic that is still moving.
      state.parkedFailures = query.blocked ? state.parkedFailures + 1 : 0;
      state.escape = bypass(ctx, a, head, p, state, agents);
    }
  }
  state.route = e.waypoints;
  state.checkpoint = state.escape ?? e.waypoints[0];
  if (state.checkpoint) state.remaining = distMilli(e.x, e.y, state.checkpoint.x, state.checkpoint.y);
}

/** Precision is retained on open ground; a blocked rank can settle against its own line. */
export function reachedMarchSlot(ctx: MovementContext, e: SimEntity, p: TravelProfile, state: Motion, distance: number): boolean {
  const order = ctx.march.orders.get(e.id);
  // At a wall a parked front rank can seal the last one or two body widths.
  const blockedRank = state.attempts >= 2;
  const reach = blockedRank ? 4 * p.radius + 480 : 2 * p.radius + 160;
  if (e.action !== 'moving' || state.engaged || !order || order.group.size < 2 || e.targetEntityId !== undefined ||
      distance > reach || (!blockedRank && ctx.tick - state.since < 6)) return false;
  if (distance <= Math.min(160, p.radius >> 1)) return true;
  if (clearSweep(ctx.nav, order.goal, order.goal, { ...p, radius: p.radius + 650 }) ||
      !clearSweep(ctx.nav, e, order.goal, p)) return false;
  for (const id of ctx.spatial.queryRadius(e.x, e.y, 2 * p.radius + 800)) {
    const peer = ctx.entities.get(id)!;
    if (peer.action !== 'idle' || ctx.march.orders.get(id)?.group !== order.group) continue;
    const clearance = p.radius + (ctx.getDef(peer).footprint.radiusMilli ?? 300) + 120;
    const dx = peer.x - e.x, dy = peer.y - e.y;
    if (dx * dx + dy * dy <= clearance ** 2 &&
        dx * (order.goal.x - e.x) + dy * (order.goal.y - e.y) > 0) return true;
  }
  return false;
}

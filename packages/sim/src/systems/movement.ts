import { PassabilityDomain, type EntityDef, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SpatialHashGrid, StateHasher, atan2MilliDeg, distMilli, milliToTile, tileToMilliCenter } from '@empire/math';
import { clearSweep, exitPoint, standingPoint, type TravelProfile } from '../nav/clearance.js';
import { siegeApproach, inBuildingStrikeRange } from '../nav/building-approach.js';
import { MarchPlanner, planRoute, type MarchOrder } from '../nav/march.js';
import type { NavGrid } from '../nav/nav-grid.js';
import { DeploymentPlanner } from '../nav/deployment.js';
import { ChokeTraffic } from '../nav/choke.js';
import { resolveContacts, restingPush } from '../nav/contact.js';
import { recoverMotion, reachedMarchSlot, toward, type Motion } from '../nav/motion-recovery.js';
import { workApproach, workTargetId, type WorkCrews } from '../nav/work-approach.js';
import { terrainVelocity, yieldToTraffic } from '../nav/yield-motion.js';
import { OrcaSolver, type OrcaAgent } from '../nav/orca.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { abilityEffects, edictEffects } from './abilities-edicts.js';
import { computeInteractReach, isWithinInteractReach } from './economy.js';

export interface MovementContext {
  mobile: readonly SimEntity[];
  tick: number;
  registry: ContentRegistry;
  entities: Map<EntityId, SimEntity>;
  players: Map<PlayerId, SimPlayerState>;
  spatial: SpatialHashGrid;
  march: MarchPlanner;
  nav: NavGrid;
  elevation: readonly number[];
  mapWidth: number;
  mapHeight: number;
  getDef: (entity: SimEntity) => EntityDef;
}

function jobTarget(ctx: MovementContext, e: SimEntity, def: EntityDef): SimEntity | undefined {
  // Repair orders already carry a perimeter route and can also follow a damaged siege unit.
  if (e.action === 'repairing') return;
  const working = e.action === 'gathering' || e.action === 'returning' || e.action === 'building';
  const id = working ? workTargetId(e) : e.targetEntityId;
  const t = id !== undefined ? ctx.entities.get(id) : undefined;
  if (!t || t.action === 'dead') return;
  const td = ctx.getDef(t);
  if (working && def.gatherer) {
    // Finish the docking route even after crossing the outer interaction radius.
    return e.waypoints.length || !isWithinInteractReach(e, def, t, td) ? t : undefined;
  }
  const weapon = def.combat?.weapons[0];
  if (!working && weapon && td.kind === 'building' && td.footprint.shape === 'grid') {
    if (e.stance !== 'stand_ground' && !inBuildingStrikeRange(e, t, td.footprint, weapon, def.footprint.radiusMilli ?? 300)) return t;
    return;
  }
  const half =
    td.footprint.shape === 'grid'
      ? Math.max(td.footprint.tilesX ?? 1, td.footprint.tilesY ?? 1) * 500
      : (td.footprint.radiusMilli ?? 300);
  let reach: number;
  if (working) reach = computeInteractReach(td);
  else if (def.combat && e.stance !== 'stand_ground') reach = half + (def.combat.weapons[0]?.maxRangeMilli ?? 0);
  else return;
  const dx = t.x - e.x;
  const dy = t.y - e.y;
  if (dx * dx + dy * dy > reach * reach) return t;
}

/** If the requested tile is inside a building, try approachable faces in distance order. */
function approach(ctx: MovementContext, e: SimEntity, target: Vec2i, p: TravelProfile): Vec2i[] {
  const tx = milliToTile(target.x);
  const ty = milliToTile(target.y);
  if (ctx.nav.isWalkable(tx, ty, p.mask, p.team)) {
    const goal = standingPoint(ctx.nav, target, p);
    return goal ? planRoute(ctx.nav, e, goal, p) : [];
  }
  for (let r = 1; r <= 8; r++) {
    const candidates: Vec2i[] = [];
    for (let y = ty - r; y <= ty + r; y++) {
      for (let x = tx - r; x <= tx + r; x++) {
        if (Math.max(Math.abs(tx - x), Math.abs(ty - y)) !== r || !ctx.nav.isWalkable(x, y, p.mask, p.team)) continue;
        const c = standingPoint(ctx.nav, { x: tileToMilliCenter(x), y: tileToMilliCenter(y) }, p);
        if (c) candidates.push(c);
      }
    }
    // Prefer a face over a diagonal corner: workers must finish in interaction range.
    const score = (c: Vec2i) => (c.x - target.x) ** 2 + (c.y - target.y) ** 2;
    const travel = (c: Vec2i) => (c.x - e.x) ** 2 + (c.y - e.y) ** 2;
    candidates.sort((a, b) => score(a) - score(b) || travel(a) - travel(b) || a.y - b.y || a.x - b.x);
    for (const c of candidates) {
      const path = planRoute(ctx.nav, e, c, p);
      if (path.length) return path;
    }
    if (candidates.length) break;
  }
  return [];
}

export class MovementSystem {
  private readonly orca = new OrcaSolver();
  private readonly dockingOrca = new OrcaSolver();
  private readonly deployment = new DeploymentPlanner();
  private traffic?: ChokeTraffic;
  private readonly memory = new Map<number, Motion>();

  hashEntity(h: StateHasher, e: SimEntity, order?: MarchOrder): void {
    const state = this.memory.get(e.id);
    this.deployment.hashOrder(h, order);
    h.writeInt(e.facingMilliDeg);
    h.writeString(e.formation);
    h.writeInt(e.waypoints.length);
    for (const point of e.waypoints) { h.writeInt(point.x); h.writeInt(point.y); }
    h.writeInt(order?.group.target.x ?? -1);
    h.writeInt(order?.group.target.y ?? -1);
    h.writeInt(order?.group.size ?? 0);
    h.writeInt(order?.goal.x ?? -1);
    h.writeInt(order?.goal.y ?? -1);
    h.writeInt(order?.group.facing.x ?? 0);
    h.writeInt(order?.group.facing.y ?? 0);
    h.writeInt(order?.shared ? 1 : 0);
    h.writeInt(order?.group.attackMove ? 1 : 0);
    h.writeInt(order?.revision ?? -1);
    h.writeInt(state?.revision ?? -1);
    h.writeInt(state?.engaged ? 1 : 0);
    h.writeInt(state?.lastTravel ?? -1);
    h.writeInt(state?.docking ? 1 : 0);
    h.writeInt(state?.checkpoint === e.waypoints[0] ? 1 : 0);
    h.writeInt(state?.jobId ?? -1);
    h.writeInt(state?.side ?? 0);
    h.writeInt(state?.checkpoint !== undefined && state.checkpoint === state.escape ? 1 : 0);
    h.writeInt(state?.job?.x ?? -1);
    h.writeInt(state?.job?.y ?? -1);
    h.writeInt(state?.exit?.x ?? -1);
    h.writeInt(state?.exit?.y ?? -1);
    h.writeInt(state?.vx ?? 0);
    h.writeInt(state?.vy ?? 0);
    h.writeInt(state?.since ?? 0);
    h.writeInt(state?.remaining ?? 0);
    h.writeInt(state?.attempts ?? 0);
    h.writeInt(state?.escape?.x ?? -1);
    h.writeInt(state?.escape?.y ?? -1);
  }

  step(ctx: MovementContext): void {
    this.deployment.update(ctx);
    const mobiles: SimEntity[] = [];
    for (const e of ctx.mobile) {
      if (e.action !== 'dead' && e.garrisonedInId === undefined) mobiles.push(e);
      else this.memory.delete(e.id);
    }
    const agents = new Map<number, OrcaAgent>();
    const profiles = new Map<number, TravelProfile>();
    let largestRadius = 0;
    const approachers: Parameters<ChokeTraffic['schedule']>[0][number][] = [];
    const crews = new Map<EntityId, EntityId[]>();
    // All current positions must be visible before the lowest-ID worker picks a berth.
    ctx.spatial.clear();
    for (const e of mobiles) {
      ctx.spatial.insertOrUpdate(e.id, e.x, e.y);
      const targetId = workTargetId(e) ?? e.targetEntityId;
      if (targetId === undefined) continue;
      const crew = crews.get(targetId);
      if (crew) crew.push(e.id);
      else crews.set(targetId, [e.id]);
    }
    for (const e of mobiles) {
      const id = e.id;
      const def = ctx.getDef(e);
      const baseSpeed = def.locomotion!.speedMilliPerTick;
      if (!baseSpeed) {
        this.memory.delete(id);
        continue;
      }
      const owner = ctx.players.get(e.ownerId);
      const skillPct = abilityEffects(ctx.registry, e)?.speedPct ?? 0;
      const edictPct = def.tags.includes('military') ? edictEffects(ctx.registry, owner)?.unitSpeedPct ?? 0 : 0;
      const crewPct = (def.garrison?.speedBonusPerUnitPercent ?? 0) * e.garrisonedIds.length;
      const speed = Math.trunc(baseSpeed * (100 + crewPct) * Math.max(0, 100 + skillPct + edictPct) / 10_000);
      const p = { mask: def.footprint.passabilityMask, team: owner?.team, radius: def.footprint.radiusMilli ?? 300 };
      const state = this.memory.get(id) ?? { vx: 0, vy: 0, remaining: 0, since: ctx.tick, attempts: 0, revision: -1, engaged: false, lastTravel: ctx.tick };
      this.memory.set(id, state);
      if (state.revision !== ctx.nav.revision) {
        state.exit = clearSweep(ctx.nav, e, e, p) ? undefined : exitPoint(ctx.nav, e, p);
      }
      if (state.exit) state.revision = ctx.nav.revision;
      else this.prepare(ctx, e, state, p, def, crews);
      agents.set(id, { id, x: e.x, y: e.y, vx: state.vx, vy: state.vy, speed, radius: p.radius, layer: p.mask & PassabilityDomain.AIR, moving: speed > 0 && (!!state.exit || e.waypoints.length > 0) });
      const march = ctx.march.orders.get(id);
      if (march && !state.engaged && !state.exit && e.action === 'moving' && e.waypoints.length) {
        approachers.push({ id, position: e, route: e.waypoints, order: march });
      }
      profiles.set(id, p);
      largestRadius = Math.max(largestRadius, p.radius);
    }
    this.traffic ??= new ChokeTraffic(ctx.nav);
    for (const id of this.traffic.schedule(approachers)) {
      agents.get(id)!.moving = false;
      this.memory.get(id)!.since = ctx.tick;
    }
    // A wedged unit can still have a live order. It occupies real space, just
    // like a parked body, when planning a short recovery path through the ranks.
    const occupied = new Map<number, OrcaAgent>();
    for (const [id, a] of agents) {
      const paused = a.moving && ctx.tick - this.memory.get(id)!.lastTravel >= 12;
      occupied.set(id, paused ? { ...a, moving: false } : a);
    }
    this.orca.beginFrame(agents);
    const moving = new Map([...agents].filter(([, a]) => a.moving));
    this.dockingOrca.beginFrame(moving);
    const velocities = new Map<number, Vec2i>();
    for (const [id, a] of agents) {
      const e = ctx.entities.get(id)!;
      const state = this.memory.get(id)!;
      const p = profiles.get(id)!;
      state.vx = 0;
      state.vy = 0;
      if (!a.moving) {
        const push = a.speed > 0 && restingPush(a, agents, ctx.spatial, largestRadius);
        if (push) {
          let v = terrainVelocity(ctx.nav, a, push, p);
          // If the outward normal points straight into a wall, use its tangent.
          if (!v.x && !v.y) v = terrainVelocity(ctx.nav, a, { x: -push.y, y: push.x }, p);
          velocities.set(id, v);
        }
        continue;
      }
      if (state.exit) {
        // Only actors embedded by a topology edit may leave solid ground. Progress
        // is bounded by speed and stops at the first legal position.
        velocities.set(id, toward(e, state.exit, a.speed));
        continue;
      }
      const lane = this.traffic.guide(id);
      if (lane && !state.escape && ctx.tick - state.lastTravel < 12) {
        state.since = ctx.tick;
        state.escape = undefined;
        const preferred = toward(e, lane, a.speed);
        const v = this.orca.solve(a, preferred, ctx.spatial, agents);
        velocities.set(id, terrainVelocity(ctx.nav, a, v, p, preferred));
        continue;
      }
      const aimPoint = state.escape ?? e.waypoints[0]!;
      const distance = distMilli(e.x, e.y, aimPoint.x, aimPoint.y);
      if (aimPoint !== state.checkpoint || distance + Math.max(12, a.speed >> 1) < state.remaining) {
        state.checkpoint = aimPoint;
        state.remaining = distance;
        state.since = ctx.tick;
      } else if (ctx.tick - state.since >= 12) {
        recoverMotion(ctx, e, state, p, a, agents, occupied, crews);
      }
      if (!e.waypoints.length) continue;
      const aim = state.escape ?? e.waypoints[0]!;
      const desired = toward(e, aim, a.speed);
      // A docking path already skirts stationary discs and has explicit turning
      // points. Extrapolating the current leg beyond its turn can seal a legal aisle.
      const v = state.docking && !state.escape
        ? this.dockingOrca.solve(a, desired, ctx.spatial, moving)
        : this.orca.solve(a, desired, ctx.spatial, agents);
      velocities.set(id, terrainVelocity(ctx.nav, a, v, p, desired));
    }

    yieldToTraffic(ctx.nav, agents, profiles, ctx.spatial, velocities, ctx.entities, ctx.march.orders);
    resolveContacts(agents, velocities, ctx.spatial);
    for (const [id, a] of agents) {
      const e = ctx.entities.get(id)!;
      const state = this.memory.get(id)!;
      const p = profiles.get(id)!;
      const velocity = velocities.get(id);
      if (velocity && (velocity.x || velocity.y)) this.apply(ctx, e, velocity, a.moving ? state : undefined);
      if (!a.moving) continue;
      if (state.exit) {
        if (clearSweep(ctx.nav, e, e, p)) {
          state.exit = undefined;
          state.route = undefined;
          state.revision = -1;
          const order = ctx.march.orders.get(id);
          if (order && e.action === 'moving') ctx.march.refresh(e, order);
        }
        continue;
      }
      if (state.escape && distMilli(e.x, e.y, state.escape.x, state.escape.y) <= a.speed + 40) state.escape = undefined;
      const head = e.waypoints[0];
      if (!head) continue;
      const dist = distMilli(e.x, e.y, head.x, head.y);
      const next = e.waypoints[1];
      if (next ? dist <= (state.docking ? 18 : Math.max(2 * a.speed, p.radius)) && clearSweep(ctx.nav, e, next, p)
               : dist <= Math.min(24, a.speed) || reachedMarchSlot(ctx, e, p, state, dist)) {
        e.waypoints.shift();
        state.escape = undefined;
        if (!e.waypoints.length && e.action === 'moving' && !state.engaged) {
          e.action = 'idle';
          e.attackMoveTarget = undefined;
        }
      }
    }
  }

  private prepare(ctx: MovementContext, e: SimEntity, state: Motion, p: TravelProfile, def: EntityDef, crews: WorkCrews): void {
    const order = ctx.march.orders.get(e.id);
    const chasing = e.attackMoveTarget !== undefined && e.targetEntityId !== undefined;
    if (order && !chasing && (e.action === 'moving' || state.engaged && e.attackMoveTarget)) {
      if (order.revision !== ctx.nav.revision || state.engaged) {
        if (!e.waypoints.length || state.engaged || !clearSweep(ctx.nav, e, e.waypoints[0]!, p)) ctx.march.refresh(e, order);
        order.revision = ctx.nav.revision;
      }
      e.action = 'moving';
      state.engaged = false;
      state.job = undefined;
      state.jobId = undefined;
    } else {
      const job = jobTarget(ctx, e, def);
      const sameJob = job && state.jobId === job.id;
      const newRoute = state.route !== e.waypoints;
      const head = e.waypoints[0];
      // Compare to the position used to plan the route, not the preceding tick.
      const slop = Math.max(160, p.radius);
      const drifted = job && state.job &&
        (job.x - state.job.x) ** 2 + (job.y - state.job.y) ** 2 > slop ** 2;
      const invalidHead = head && state.revision !== ctx.nav.revision && !clearSweep(ctx.nav, e, head, p);
      const retry = !head && (ctx.tick + e.id) % 12 === 0;
      const moved = drifted && !state.escape;
      const reopened = !head && state.revision !== ctx.nav.revision;
      if (job && (!sameJob || newRoute || invalidHead || retry || moved || reopened)) {
        const target = ctx.getDef(job);
        const path = def.gatherer && workTargetId(e) === job.id ? workApproach(ctx, e, job, p, crews)
          : def.combat && target.kind === 'building' && target.footprint.shape === 'grid'
            ? siegeApproach(ctx, e, job, p, crews.get(job.id) ?? []) : approach(ctx, e, job, p);
        e.waypoints = path;
        state.job = { x: job.x, y: job.y };
        const validEscape = state.escape && clearSweep(ctx.nav, e, state.escape, p);
        if (sameJob && path.length && (validEscape || !invalidHead && !newRoute)) {
          // A moving target can update its endpoint without cancelling a stall timer.
          state.route = path;
          state.docking = false;
          state.checkpoint = state.escape ?? path[0];
          if (state.checkpoint) state.remaining = distMilli(e.x, e.y, state.checkpoint.x, state.checkpoint.y);
        }
      } else if (chasing && !job && e.waypoints.length) e.waypoints = [];
      if (!job) state.job = undefined;
      state.jobId = job?.id;
      state.engaged = chasing;
    }
    if (state.route !== e.waypoints) {
      state.route = e.waypoints;
      state.escape = undefined;
      state.checkpoint = undefined;
      state.docking = false;
      state.since = ctx.tick;
      state.attempts = 0;
      state.side = undefined;
    }
    state.revision = ctx.nav.revision;
  }

  private apply(ctx: MovementContext, e: SimEntity, v: Vec2i, state?: Motion): void {
    e.x += v.x;
    e.y += v.y;
    e.z = (ctx.elevation[milliToTile(e.y) * ctx.mapWidth + milliToTile(e.x)] ?? 1) * 750;
    for (const id of e.garrisonedIds) {
      const rider = ctx.entities.get(id)!;
      rider.x = e.x;
      rider.y = e.y;
      rider.z = e.z;
    }
    if (!state) return;
    e.facingMilliDeg = atan2MilliDeg(v.y, v.x);
    state.vx = v.x;
    state.vy = v.y;
    if (Math.abs(v.x) + Math.abs(v.y) >= 15) state.lastTravel = ctx.tick;
  }
}

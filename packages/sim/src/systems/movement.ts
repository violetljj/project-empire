import { PassabilityDomain, type EntityDef, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SpatialHashGrid, StateHasher, atan2MilliDeg, distMilli, isqrt, milliToTile, tileToMilliCenter } from '@empire/math';
import { clearSweep, exitPoint, standingPoint, type TravelProfile } from '../nav/clearance.js';
import { buildingAttackPath, inBuildingStrikeRange } from '../nav/building-approach.js';
import { MarchPlanner, planRoute, type MarchOrder } from '../nav/march.js';
import type { NavGrid } from '../nav/nav-grid.js';
import { DeploymentPlanner } from '../nav/deployment.js';
import { ChokeTraffic } from '../nav/choke.js';
import { resolveContacts, restingPush } from '../nav/contact.js';
import { aroundParked } from '../nav/parked-path.js';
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

interface Motion {
  vx: number;
  vy: number;
  route?: Vec2i[];
  checkpoint?: Vec2i;
  remaining: number;
  since: number;
  attempts: number;
  revision: number;
  engaged: boolean;
  lastTravel: number;
  docking?: boolean;
  job?: Vec2i;
  escape?: Vec2i;
  exit?: Vec2i;
}

function toward(a: Vec2i, b: Vec2i, speed: number): Vec2i {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const sq = dx * dx + dy * dy;
  if (sq <= speed * speed) return { x: dx, y: dy };
  const length = isqrt(sq);
  const ceiling = length * length === sq ? length : length + 1;
  return { x: Math.trunc(dx * speed / ceiling), y: Math.trunc(dy * speed / ceiling) };
}

function workTargetId(e: SimEntity): EntityId | undefined {
  if (e.action === 'gathering') return e.gatherTargetId;
  if (e.action === 'returning') return e.dropOffTargetId;
  if (e.action === 'building') return e.targetEntityId;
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

const workSlots = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]] as const;

type WorkCrews = ReadonlyMap<EntityId, EntityId[]>;

function workApproach(ctx: MovementContext, e: SimEntity, target: SimEntity, p: TravelProfile,
                      crews: WorkCrews, rotate = 0): Vec2i[] {
  const def = ctx.getDef(target);
  const fp = def.footprint;
  const halfX = (fp.tilesX ?? 1) * 500, halfY = (fp.tilesY ?? 1) * 500;
  const gap = p.radius + 70;
  const blockers: { position: Vec2i; radius: number }[] = [];
  let hasCoworker = false;
  const checkRadiusSq = (Math.max(halfX, halfY) + gap + 1200) ** 2;
  const nearby = ctx.spatial.queryRadius(target.x, target.y, Math.max(halfX, halfY) + gap + 2000);
  // A worker still crossing the map reserves its final waypoint at this job.
  const crew = crews.get(target.id);
  const ids = crew && crew.length > 1 ? [...new Set(nearby.concat(crew))].sort((a, b) => a - b) : nearby;
  for (const id of ids) {
    if (id === e.id) continue;
    const other = ctx.entities.get(id)!;
    const sameJob = workTargetId(other) === target.id;
    if (sameJob) hasCoworker = true;
    const position = sameJob ? (other.waypoints.at(-1) ?? other) : other;
    if (!sameJob && (position.x - target.x) ** 2 + (position.y - target.y) ** 2 > checkRadiusSq) continue;
    blockers.push({ position, radius: ctx.getDef(other).footprint.radiusMilli ?? 300 });
  }
  const candidates: { point: Vec2i; rank: number; travel: number; taken: boolean }[] = [];
  for (let rank = 0; rank < workSlots.length; rank++) {
    const [dx, dy] = workSlots[(e.id + rank + rotate) % workSlots.length]!;
    const add = (x: number, y: number) => {
      const point = { x: target.x + x, y: target.y + y };
      if (!clearSweep(ctx.nav, point, point, p)) return false;
      const taken = blockers.some(({ position, radius }) =>
        (point.x - position.x) ** 2 + (point.y - position.y) ** 2 < (p.radius + radius) ** 2);
      candidates.push({ point, rank, travel: (point.x - e.x) ** 2 + (point.y - e.y) ** 2, taken });
      return true;
    };
    if (def.resourceNode?.isFarm) {
      add(dx * 450, dy * 450);
    } else if (fp.shape === 'circle') {
      const distance = (fp.radiusMilli ?? 300) + gap;
      const offset = dx && dy ? Math.trunc(distance * 707 / 1000) : distance;
      add(dx * offset, dy * offset);
    } else if (dx && dy) {
      // 7-24-25 gives a close, slightly off-axis berth around the corner.
      // Two solid neighbouring faces require the full disc clearance on both axes.
      const near = Math.trunc(gap * 7 / 25), far = Math.trunc(gap * 24 / 25);
      if (!add(dx * (halfX + far), dy * (halfY + near)) &&
          !add(dx * (halfX + near), dy * (halfY + far))) add(dx * (halfX + gap), dy * (halfY + gap));
    } else {
      const half = dx ? halfY : halfX;
      for (let along = 500 - half; along < half; along += 1000) {
        add(dx ? dx * (halfX + gap) : along, dy ? dy * (halfY + gap) : along);
      }
    }
  }
  const share = def.resourceNode?.isFarm || hasCoworker;
  candidates.sort((a, b) => Number(a.taken) - Number(b.taken)
    || (share ? a.rank - b.rank : 0) || a.travel - b.travel || a.rank - b.rank);
  for (const { point } of candidates) {
    const path = planRoute(ctx.nav, e, point, p);
    if (path.length) return path;
  }
  return [];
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

const turns = [[0, 1000], [707, 707], [707, -707], [0, -1000], [-707, 707], [-707, -707]] as const;

/** Short, deterministic give-way manoeuvre around a queue or a parked neighbour. */
function bypass(ctx: MovementContext, e: SimEntity, target: Vec2i, p: TravelProfile, state: Motion,
                agents: ReadonlyMap<number, OrcaAgent>): Vec2i | undefined {
  const axis = toward(e, target, 1000);
  if (!axis.x && !axis.y) return;
  const reach = Math.max(1050, 3 * p.radius);
  const neighbors = ctx.spatial.queryRadius(e.x, e.y, 2 * reach);
  let best: Vec2i | undefined;
  let bestScore = -Infinity;
  for (const [f, s] of turns) {
    const side = (state.attempts % 2 ? 1 : -1) * s;
    const point = {
      x: e.x + Math.trunc((axis.x * f - axis.y * side) * reach / 1_000_000),
      y: e.y + Math.trunc((axis.y * f + axis.x * side) * reach / 1_000_000),
    };
    if (!clearSweep(ctx.nav, e, point, p)) continue;
    let space = 2 * reach;
    for (const id of neighbors) {
      const agent = agents.get(id);
      if (!agent || id === e.id || agent.layer !== agents.get(e.id)?.layer) continue;
      space = Math.min(space, distMilli(point.x, point.y, agent.x, agent.y) - p.radius - agent.radius);
    }
    const score = space + Math.trunc(f / 3);
    if (score > bestScore) { bestScore = score; best = point; }
  }
  return best;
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
      const targetId = workTargetId(e);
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
      if (march?.shared && !state.engaged && !state.exit && e.action === 'moving' && e.waypoints.length) {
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
          let v = this.terrainVelocity(ctx.nav, a, push, p);
          // If the outward normal points straight into a wall, use its tangent.
          if (!v.x && !v.y) v = this.terrainVelocity(ctx.nav, a, { x: -push.y, y: push.x }, p);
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
      const wp = e.waypoints[0]!;
      const distance = distMilli(e.x, e.y, wp.x, wp.y);
      if (wp !== state.checkpoint || distance + a.speed < state.remaining) {
        state.checkpoint = wp;
        state.remaining = distance;
        state.since = ctx.tick;
      } else if (ctx.tick - state.since >= 26) {
        state.attempts++;
        if (state.escape) {
          state.escape = undefined;
        } else {
          const order = ctx.march.orders.get(id);
          if (order && e.action === 'moving' && !state.engaged) ctx.march.refresh(e, order);
          const next = e.waypoints[0];
          if (next) {
            const look = toward(e, next, 18_000);
            const local = { x: e.x + look.x, y: e.y + look.y };
            const detour = aroundParked(
              ctx.nav, a, local, p, ctx.spatial,
              e.waypoints.length === 1 || state.attempts >= 2 ? occupied : agents,
            );
            if (detour.length) {
              const reached = local.x === next.x && local.y === next.y;
              e.waypoints.splice(0, reached ? 1 : 0, ...detour);
              state.docking = true;
            } else {
              const nearBerth = e.waypoints.length === 1 && distMilli(e.x, e.y, next.x, next.y) <= 3000;
              const workId = nearBerth && state.attempts % 2 === 0 && ctx.getDef(e).gatherer ? workTargetId(e) : undefined;
              const workTarget = workId !== undefined ? ctx.entities.get(workId) : undefined;
              const alt = workTarget && workTarget.action !== 'dead'
                ? workApproach(ctx, e, workTarget, p, crews, state.attempts) : [];
              if (alt.length) {
                e.waypoints = alt;
                state.docking = false;
              } else {
                state.escape = bypass(ctx, e, next, p, state, agents);
              }
            }
            state.route = e.waypoints;
            state.checkpoint = e.waypoints[0];
            state.remaining = e.waypoints[0] ? distMilli(e.x, e.y, e.waypoints[0].x, e.waypoints[0].y) : 0;
          }
        }
        state.since = ctx.tick;
      }
      if (!e.waypoints.length) continue;
      const aim = state.escape ?? e.waypoints[0]!;
      const desired = toward(e, aim, a.speed);
      // A docking path already skirts stationary discs and has explicit turning
      // points. Extrapolating the current leg beyond its turn can seal a legal aisle.
      const v = state.docking && !state.escape
        ? this.dockingOrca.solve(a, desired, ctx.spatial, moving)
        : this.orca.solve(a, desired, ctx.spatial, agents);
      velocities.set(id, this.terrainVelocity(ctx.nav, a, v, p));
    }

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
               : dist <= Math.min(24, a.speed)) {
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
    } else {
      const job = jobTarget(ctx, e, def);
      const changedJob = job && (!state.job || job.x !== state.job.x || job.y !== state.job.y);
      if (job && (state.route !== e.waypoints || changedJob || state.revision !== ctx.nav.revision)) {
        const target = ctx.getDef(job);
        if (def.gatherer && workTargetId(e) === job.id) e.waypoints = workApproach(ctx, e, job, p, crews);
        else if (def.combat && target.kind === 'building' && target.footprint.shape === 'grid') {
          e.waypoints = buildingAttackPath(ctx.nav, e, job, target.footprint, p);
        } else e.waypoints = approach(ctx, e, job, p);
      } else if (chasing && !job) e.waypoints = [];
      state.job = job && { x: job.x, y: job.y };
      state.engaged = chasing;
    }
    if (state.route !== e.waypoints) {
      state.route = e.waypoints;
      state.escape = undefined;
      state.checkpoint = undefined;
      state.docking = false;
      state.since = ctx.tick;
    }
    state.revision = ctx.nav.revision;
  }

  private terrainVelocity(nav: NavGrid, a: OrcaAgent, v: Vec2i, p: TravelProfile): Vec2i {
    // If ORCA steers into a static obstacle, slide along a legal axis or brake.
    // Each candidate sweeps the full physical disc. A waypoint is never snapped across a wall.
    const candidates = [v];
    if (v.x && v.y) {
      const x = { x: v.x, y: 0 };
      const y = { x: 0, y: v.y };
      candidates.push(...(Math.abs(v.x) >= Math.abs(v.y) ? [x, y] : [y, x]));
    }
    for (const c of candidates) {
      if (!c.x && !c.y) continue;
      const end = { x: a.x + c.x, y: a.y + c.y };
      if (clearSweep(nav, a, end, p)) return c;
    }
    return { x: 0, y: 0 };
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

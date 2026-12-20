import { MILLI_TILE, PassabilityDomain, type EntityDef, type EntityId, type PlayerId, type Vec2i } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SpatialHashGrid, StateHasher, atan2MilliDeg, distMilli, milliToTile, tileToMilliCenter } from '@empire/math';
import { clearSweep, exitPoint, hullSeparationRadius, standingPoint, type TravelProfile } from '../nav/clearance.js';
import { holdSiegePosition } from './siege-deployment.js';
import { siegeApproach, inBuildingStrikeRange } from '../nav/building-approach.js';
import { MarchPlanner, planRoute, type MarchOrder } from '../nav/march.js';
import type { NavGrid } from '../nav/nav-grid.js';
import { DeploymentPlanner } from '../nav/deployment.js';
import type { ChokeTraffic } from '../nav/choke.js';
import { resolveContacts, restingPush } from '../nav/contact.js';
import { recoverMotion, reachedMarchSlot, RecoveryFrame, toward, type Motion } from '../nav/motion-recovery.js';
import { workApproach, workTargetId, type WorkCrews } from '../nav/work-approach.js';
import { terrainVelocity, yieldToTraffic } from '../nav/yield-motion.js';
import { OrcaSolver, type ContactNeighbors, type OrcaAgent } from '../nav/orca.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { abilityEffects, edictEffects } from './abilities-edicts.js';
import { computeInteractReach, isWithinInteractReach } from './economy.js';
import { canHideInForest, forestGrid, updateConcealment, wading } from './tactics-m10b.js';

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
  seasonSpeedPct?: (e: SimEntity, def: EntityDef) => number;
}

type Approacher = Parameters<ChokeTraffic['schedule']>[0][number];

// The ORCA velocity is a pre-move snapshot, independent of motion.vx/vy written during solving.
interface FrameAgent extends OrcaAgent {
  entity: SimEntity;
  motion: Motion;
  travel: TravelProfile;
  noRestingPush: boolean;
  stalled: boolean;
  approacher?: Approacher;
  contacts?: ContactNeighbors;
}

// A resting body outside every changed disc's old and new bounds has exactly the same
// penetration sum as last frame. Mark its swept bounding rectangle conservatively.
function markContactCells(cells: Uint8Array, ax: number, ay: number, bx: number, by: number,
                          reach: number, stride: number, rows: number): void {
  const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - reach) / MILLI_TILE));
  const x1 = Math.min(stride - 1, Math.floor((Math.max(ax, bx) + reach) / MILLI_TILE));
  const y0 = Math.max(0, Math.floor((Math.min(ay, by) - reach) / MILLI_TILE));
  const y1 = Math.min(rows - 1, Math.floor((Math.max(ay, by) + reach) / MILLI_TILE));
  for (let cy = y0; cy <= y1; cy++) {
    for (let cx = x0; cx <= x1; cx++) cells[cy * stride + cx] = 1;
  }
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
      : hullSeparationRadius(td);
  const hullExtra = td.footprint.shape === 'grid' ? 0 : hullSeparationRadius(def) - (def.footprint.radiusMilli ?? 300);
  let reach: number;
  if (working) reach = computeInteractReach(td);
  else if (def.combat && e.stance !== 'stand_ground') reach = half + hullExtra + (def.combat.weapons[0]?.maxRangeMilli ?? 0);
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

// A failed route on an empty map of mobile bodies also fails with any crew reservations.
// Keep the proof only while the worker, deposit, travel profile and terrain match.
interface FailedWorkRoute {
  x: number; y: number; target: SimEntity; tx: number; ty: number; def: EntityDef;
  revision: number; mask: number; radius: number; team?: number; blocked?: boolean;
}
function sweepChanged(nav: NavGrid, since: number, from: Vec2i, to: Vec2i, radius: number): boolean {
  return nav.areaRevision(Math.min(from.x, to.x) - radius, Math.min(from.y, to.y) - radius,
    Math.max(from.x, to.x) + radius, Math.max(from.y, to.y) + radius) > since;
}
const noWorkers = new SpatialHashGrid();
const noReservations: WorkCrews = new Map();

export class MovementSystem {
  private readonly failedWork = new WeakMap<SimEntity, FailedWorkRoute>();
  private readonly orca = new OrcaSolver();
  private readonly dockingOrca = new OrcaSolver();
  private readonly deployment = new DeploymentPlanner();
  private traffic?: ChokeTraffic;
  private readonly memory = new Map<number, FrameAgent>();
  private readonly agents = new Map<number, FrameAgent>();
  private readonly indexed: (FrameAgent | undefined)[] = [];
  private readonly profiles = new Map<number, TravelProfile>();
  private readonly frame: FrameAgent[] = [];
  private readonly mobiles: SimEntity[] = [];
  private readonly velocities = new Map<number, Vec2i>();
  private readonly moving = new Map<number, OrcaAgent>();
  private readonly recovery = new RecoveryFrame();
  private readonly approachers: Approacher[] = [];
  private readonly crews = new Map<EntityId, EntityId[]>();
  private readonly crewLists: EntityId[][] = [];
  private contactCells = new Uint8Array(0);
  private lastRadius = 0;
  private readonly restingIds: number[] = [];
  private readonly contactNeighbors = (id: number) => this.agents.get(id)?.contacts;
  private trafficQuery?: { grid: SpatialHashGrid; queryRadius(x: number, y: number, radius: number): number[] };

  // Predict the new heading for reciprocal avoidance on the command tick.
  // The solver still bounds the actual step against bodies and terrain.
  redirectMarch(units: readonly SimEntity[], march: MarchPlanner): void {
    for (const unit of units) {
      const m = this.memory.get(unit.id)?.motion;
      const order = march.orders.get(unit.id);
      if (!m || !order || order.afterPassage || !unit.waypoints.length) continue;
      const dx = order.goal.x - unit.x, dy = order.goal.y - unit.y;
      if (dx * m.vx + dy * m.vy >= 0) continue;
      const v = toward(unit, order.goal, distMilli(0, 0, m.vx, m.vy));
      m.vx = v.x;
      m.vy = v.y;
    }
  }

  previousVelocity(id: EntityId): Readonly<Pick<Motion, 'vx' | 'vy'>> | undefined {
    return this.memory.get(id)?.motion;
  }

  hashEntity(h: StateHasher, e: SimEntity, order?: MarchOrder): void {
    const state = this.memory.get(e.id)?.motion;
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
    if (order?.group.arrivalFacingMilliDeg !== undefined) {
      h.writeString('lineFacing');
      h.writeInt(order.group.arrivalFacingMilliDeg);
    }
    h.writeInt(order?.shared ? 1 : 0);
    h.writeInt(order?.group.attackMove ? 1 : 0);
    h.writeInt(order?.revision ?? -1);
    if (order?.afterPassage) {
      const { gate, order: next } = order.afterPassage;
      h.writeString('afterPassage');
      h.writeString(gate.key);
      this.deployment.hashOrder(h, next);
      h.writeInt(next.group.target.x);
      h.writeInt(next.group.target.y);
      h.writeInt(next.group.size);
      h.writeInt(next.group.facing.x);
      h.writeInt(next.group.facing.y);
      h.writeInt(next.group.arrivalFacingMilliDeg ?? -1);
      h.writeInt(next.goal.x);
      h.writeInt(next.goal.y);
      h.writeInt(next.shared ? 1 : 0);
      h.writeInt(next.revision);
    }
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
    if (state?.parkedFailures) h.writeInt(state.parkedFailures);
  }

  step(ctx: MovementContext): void {
    this.deployment.update(ctx);
    const forest = forestGrid(ctx.nav);
    const { seasonSpeedPct } = ctx;
    const { hasShallows } = ctx.nav;
    const mobiles = this.mobiles;
    mobiles.length = 0;
    const { agents, frame, velocities } = this;
    let count = 0, membershipChanged = false;
    const stride = ctx.mapWidth, rows = ctx.mapHeight;
    let checkAllContacts = false;
    if (this.contactCells.length !== stride * rows) this.contactCells = new Uint8Array(stride * rows);
    else this.contactCells.fill(0);
    let largestRadius = 0;
    const { restingRadius, occupiedRadius } = this.recovery;
    this.recovery.begin(frame);
    let fastest = 0;
    const { approachers, crews } = this;
    approachers.length = 0;
    crews.clear();
    // All current positions must be visible before the lowest-ID worker picks a berth.
    ctx.spatial.clear();
    for (const e of ctx.mobile) {
      if (e.action === 'dead' || e.garrisonedInId !== undefined) { this.memory.delete(e.id); continue; }
      mobiles.push(e);
      ctx.spatial.insertOrUpdate(e.id, e.x, e.y);
      const targetId = workTargetId(e) ?? e.targetEntityId;
      if (targetId === undefined) continue;
      let crew = crews.get(targetId);
      if (!crew) {
        crew = this.crewLists[crews.size] ??= [];
        crew.length = 0;
        crews.set(targetId, crew);
      }
      crew.push(e.id);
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
      let speed = baseSpeed;
      if (e.activeAbilityTicks || owner?.activeEdictTicks || e.garrisonedIds.length) {
        const skillPct = abilityEffects(ctx.registry, e)?.speedPct ?? 0;
        const edictPct = def.tags.includes('military') ? edictEffects(ctx.registry, owner)?.unitSpeedPct ?? 0 : 0;
        const crewPct = (def.garrison?.speedBonusPerUnitPercent ?? 0) * e.garrisonedIds.length;
        speed = Math.trunc(baseSpeed * (100 + crewPct) * Math.max(0, 100 + skillPct + edictPct) / 10_000);
      }
      const formation = e.tacticalFormation;
      const stakeSlow = e.stakeSlowTicks;
      if (seasonSpeedPct || hasShallows || formation || stakeSlow) {
        let tacticsPct = seasonSpeedPct?.(e, def) ?? 0;
        if (formation === 'box') tacticsPct -= 8;
        else if (formation === 'flank') tacticsPct += 8;
        if (stakeSlow) tacticsPct -= 35;
        if (hasShallows && wading(ctx.nav, e, def)) tacticsPct -= 20;
        if (tacticsPct) speed = Math.trunc(speed * Math.max(0, 100 + tacticsPct) / 100);
      }
      let a = this.memory.get(id);
      if (!a) {
        const motion: Motion = { vx: 0, vy: 0, remaining: 0, since: ctx.tick, attempts: 0,
          parkedFailures: 0, revision: -1, engaged: false, lastTravel: ctx.tick };
        const travel: TravelProfile = { mask: 0, team: undefined, radius: 0 };
        a = { id, entity: e, motion, travel, x: 0, y: 0, vx: 0, vy: 0, speed: 0, radius: 0, layer: 0,
          moving: false, stalled: false, noRestingPush: false, approacher: undefined };
        this.memory.set(id, a);
      }
      if (frame[count] !== a) { frame[count] = a; membershipChanged = true; }
      count++;
      a.entity = e;
      if (a.contacts) a.contacts.radius = -1;
      const mask = def.footprint.passabilityMask;
      const travelRadius = def.footprint.radiusMilli ?? 300;
      const radius = hullSeparationRadius(def), layer = mask & PassabilityDomain.AIR;
      a.travel.mask = mask;
      a.travel.team = owner?.team;
      a.travel.radius = travelRadius;
      if (a.radius !== radius || a.layer !== layer) checkAllContacts = true;
      if (!checkAllContacts && (a.x !== e.x || a.y !== e.y)) {
        markContactCells(this.contactCells, a.x, a.y, e.x, e.y, radius + this.lastRadius, stride, rows);
      }
      a.radius = radius;
      const state = a.motion;
      if (e.frozenLocked) {
        // Keep the hull in contact solving as an immovable obstacle until thaw.
        speed = 0;
        state.exit = undefined;
      } else {
        if (state.revision !== ctx.nav.revision && (state.exit || sweepChanged(ctx.nav, state.revision, e, e, a.travel.radius))) {
          state.parkedFailures = 0;
          state.exit = clearSweep(ctx.nav, e, e, a.travel) ? undefined : exitPoint(ctx.nav, e, a.travel);
        } else if (e.action === 'idle' && !e.waypoints.length && state.jobId === undefined) {
          state.revision = ctx.nav.revision;
        }
        if (state.exit) state.revision = ctx.nav.revision;
        else if (e.action !== 'idle' || e.targetEntityId !== undefined || e.waypoints.length ||
                 state.route !== e.waypoints || state.revision !== ctx.nav.revision || state.engaged || state.jobId !== undefined) {
          this.prepare(ctx, e, state, a.travel, def, crews);
        }
      }
      if (e.siegeDeployment && holdSiegePosition(e, ctx.tick, !!state.exit || e.waypoints.length > 0)) speed = 0;
      a.x = e.x; a.y = e.y;
      a.vx = state.vx; a.vy = state.vy;
      a.speed = speed;
      fastest = Math.max(fastest, speed);
      a.layer = layer;
      a.moving = speed > 0 && (!!state.exit || e.waypoints.length > 0);
      a.stalled = a.moving && ctx.tick - state.lastTravel >= 12;
      const band = layer ? 1 : 0;
      if (!a.moving) restingRadius[band] = Math.max(restingRadius[band], radius);
      if (!a.moving || a.stalled) occupiedRadius[band] = Math.max(occupiedRadius[band], radius);
      const march = a.moving && e.action === 'moving' && e.waypoints.length && !state.engaged && !state.exit
        ? ctx.march.orders.get(id) : undefined;
      if (march) {
        const entry = a.approacher ??= { id, position: e, route: e.waypoints, order: march };
        entry.position = e;
        entry.route = e.waypoints;
        entry.order = march;
        approachers.push(entry);
      }
      largestRadius = Math.max(largestRadius, a.radius);
    }
    // Rebuild on membership/order changes only. Map iteration must follow this phase's entity-ID order.
    if (membershipChanged || frame.length !== count) {
      checkAllContacts = true;
      frame.length = count;
      agents.clear();
      this.indexed.length = 0;
      velocities.clear();
      this.profiles.clear();
      for (const a of frame) {
        agents.set(a.id, a);
        if (a.id >= 0 && a.id < 65536) this.indexed[a.id] = a;
        this.profiles.set(a.id, a.travel);
      }
    }
    this.lastRadius = largestRadius;
    this.traffic ??= ctx.march.traffic;
    for (const id of this.traffic.schedule(approachers)) {
      const held = agents.get(id)!;
      held.moving = false;
      held.motion.since = ctx.tick;
      const band = held.layer ? 1 : 0;
      restingRadius[band] = Math.max(restingRadius[band], held.radius);
      occupiedRadius[band] = Math.max(occupiedRadius[band], held.radius);
    }
    // A wedged unit can still have a live order. It occupies real space, just
    // like a parked body, when planning a short recovery path through the ranks.
    let dockingReady = false, hasMoving = false;
    // Moving agents overwrite last tick's entries. Drop IDs that skip this solve.
    for (const a of frame) {
      const { id, entity: e, motion: state, travel: p } = a;
      state.vx = 0;
      state.vy = 0;
      if (!a.moving) {
        velocities.delete(id);
        if (a.speed <= 0) { a.noRestingPush = false; continue; }
        if (a.noRestingPush && !checkAllContacts) {
          const col = milliToTile(a.x), row = milliToTile(a.y);
          if (col >= 0 && col < stride && row >= 0 && row < rows && !this.contactCells[row * stride + col]) continue;
        }
        const push = restingPush(a, agents, ctx.spatial, largestRadius, this.restingIds);
        a.noRestingPush = !push;
        if (push) {
          let v = terrainVelocity(ctx.nav, a, push, p);
          // If the outward normal points straight into a wall, use its tangent.
          if (!v.x && !v.y) v = terrainVelocity(ctx.nav, a, { x: -push.y, y: push.x }, p);
          velocities.set(id, v);
        }
        continue;
      }
      a.noRestingPush = false;
      if (!hasMoving) { this.orca.beginFrame(agents, fastest, largestRadius, this.indexed); hasMoving = true; }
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
        const v = this.orca.solve(a, preferred, ctx.spatial, agents, a.contacts ??= { ids: [], radius: -1 });
        velocities.set(id, terrainVelocity(ctx.nav, a, v, p, preferred));
        continue;
      }
      const aimPoint = state.escape ?? e.waypoints[0]!;
      const distance = distMilli(e.x, e.y, aimPoint.x, aimPoint.y);
      if (aimPoint !== state.checkpoint || distance + Math.max(12, a.speed >> 1) < state.remaining) {
        state.checkpoint = aimPoint;
        state.remaining = distance;
        state.since = ctx.tick;
        state.parkedFailures = 0;
      } else if (ctx.tick - state.since >= 12 * (1 + Math.max(0, Math.min(3, state.parkedFailures - 2)))) {
        recoverMotion(ctx, e, state, p, a, agents, crews, this.recovery);
      }
      if (!e.waypoints.length) { velocities.delete(id); continue; }
      const aim = state.escape ?? e.waypoints[0]!;
      const desired = toward(e, aim, a.speed);
      // A docking path already skirts stationary discs and has explicit turning
      // points. Extrapolating the current leg beyond its turn can seal a legal aisle.
      const dock = state.docking && !state.escape;
      if (dock && !dockingReady) {
        this.moving.clear();
        for (const body of frame) if (body.moving) this.moving.set(body.id, body);
        this.dockingOrca.beginFrame(this.moving, fastest, largestRadius);
        dockingReady = true;
      }
      const v = dock
        ? this.dockingOrca.solve(a, desired, ctx.spatial, this.moving)
        : this.orca.solve(a, desired, ctx.spatial, agents, a.contacts ??= { ids: [], radius: -1 });
      velocities.set(id, terrainVelocity(ctx.nav, a, v, p, desired));
    }

    if (hasMoving) {
      const grid = ctx.spatial;
      if (this.trafficQuery?.grid !== grid) {
        this.trafficQuery = { grid, queryRadius: (x, y, r) => grid.queryRadiusInto(x, y, r, this.restingIds) };
      }
      yieldToTraffic(ctx.nav, agents, this.profiles, this.trafficQuery, velocities, ctx.entities, ctx.march.orders,
        Math.max(restingRadius[0], restingRadius[1]));
    }
    if (velocities.size) resolveContacts(agents, velocities, ctx.spatial, largestRadius, this.contactNeighbors);
    else if (!hasMoving) return;
    for (const a of frame) {
      const { id, entity: e, motion: state, travel: p } = a;
      const velocity = velocities.get(id);
      if (velocity && (velocity.x || velocity.y)) this.apply(ctx, e, velocity, a.moving ? state : undefined, forest);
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
          const order = ctx.march.orders.get(id);
          if (order?.afterPassage) {
            ctx.march.continueMarch(e, order);
            if (e.waypoints.length) continue;
          }
          e.action = 'idle';
          e.attackMoveTarget = undefined;
          const facing = ctx.march.orders.get(id)?.group.arrivalFacingMilliDeg;
          if (facing !== undefined) e.facingMilliDeg = facing;
        }
      }
    }
  }

  private prepare(ctx: MovementContext, e: SimEntity, state: Motion, p: TravelProfile, def: EntityDef, crews: WorkCrews): void {
    let order = ctx.march.orders.get(e.id);
    const chasing = e.attackMoveTarget !== undefined && e.targetEntityId !== undefined;
    if (order && !chasing && (e.action === 'moving' || state.engaged && e.attackMoveTarget)) {
      if (order.afterPassage) order = ctx.march.continueMarch(e, order);
      if (order.revision !== ctx.nav.revision || state.engaged) {
        const head = e.waypoints[0];
        if (!head || state.engaged || (sweepChanged(ctx.nav, order.revision, e, head, p.radius) && !clearSweep(ctx.nav, e, head, p))) {
          ctx.march.refresh(e, order);
        }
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
      const invalidHead = head && state.revision !== ctx.nav.revision &&
        sweepChanged(ctx.nav, state.revision, e, head, p.radius) && !clearSweep(ctx.nav, e, head, p);
      const retry = !head && (ctx.tick + e.id) % 12 === 0;
      const moved = drifted && !state.escape;
      const reopened = !head && state.revision !== ctx.nav.revision;
      if (job && (!sameJob || newRoute || invalidHead || retry || moved || reopened)) {
        const target = ctx.getDef(job);
        const path = def.gatherer && workTargetId(e) === job.id ? this.workerRoute(ctx, e, job, target, p, crews)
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
      state.parkedFailures = 0;
      state.side = undefined;
    }
    state.revision = ctx.nav.revision;
  }

  private workerRoute(ctx: MovementContext, e: SimEntity, job: SimEntity, def: EntityDef,
                      p: TravelProfile, crews: WorkCrews): Vec2i[] {
    if (p.excludedTiles) return workApproach(ctx, e, job, p, crews);
    const prior = this.failedWork.get(e);
    const unchanged = prior && prior.x === e.x && prior.y === e.y && prior.target === job && prior.def === def &&
      prior.tx === job.x && prior.ty === job.y && prior.revision === ctx.nav.revision &&
      prior.mask === p.mask && prior.radius === p.radius && prior.team === p.team;
    if (unchanged) {
      prior.blocked ??= !workApproach({ ...ctx, spatial: noWorkers }, e, job, p, noReservations).length;
      if (prior.blocked) return [];
    }
    const path = workApproach(ctx, e, job, p, crews);
    if (!path.length && !unchanged) {
      this.failedWork.set(e, { x: e.x, y: e.y, target: job, tx: job.x, ty: job.y, def, revision: ctx.nav.revision,
        mask: p.mask, radius: p.radius, team: p.team });
    }
    return path;
  }

  private apply(ctx: MovementContext, e: SimEntity, v: Vec2i, state?: Motion, forest?: Uint8Array): void {
    const previousTile = forest ? milliToTile(e.y) * ctx.mapWidth + milliToTile(e.x) : -1;
    e.x += v.x;
    e.y += v.y;
    const tile = milliToTile(e.y) * ctx.mapWidth + milliToTile(e.x);
    e.z = (ctx.elevation[tile] ?? 1) * 750;
    if (forest && tile !== previousTile && (e.stealthed || ((forest[tile] ?? 0) >= 2 && canHideInForest(ctx.getDef(e))))) {
      updateConcealment(ctx.nav, forest, e, ctx.tick);
    }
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
    if (Math.abs(v.x) + Math.abs(v.y) >= 15) {
      state.lastTravel = ctx.tick;
      state.parkedFailures = 0;
    }
  }
}

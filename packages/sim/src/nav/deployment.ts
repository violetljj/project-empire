import type { EntityDef, Vec2i } from '@empire/contracts';
import type { StateHasher } from '@empire/math';
import type { SimEntity } from '../types.js';
import type { ChokePassage } from './choke.js';
import { clearShortcut, clearSweep } from './clearance.js';
import { distribute } from './crossing.js';
import { planRoute, type MarchOrder, type MarchPlanner } from './march.js';

interface Context {
  entities: ReadonlyMap<number, SimEntity>;
  march: MarchPlanner;
  getDef: (e: SimEntity) => EntityDef;
  tick: number;
}

interface Member {
  entity: SimEntity;
  order: MarchOrder;
  passage?: ChokePassage;
}

interface Deployment {
  entry: Vec2i;
  claimed: WeakSet<MarchOrder>;
}

function distanceSq(a: Vec2i, b: Vec2i): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

function deploymentFor(members: readonly Member[]): Deployment | null {
  if (members.length < 24) return null;
  const gate = members.find(member => member.passage)?.passage;
  if (gate) {
    const entry = gate.axis === 'x' ? { x: gate.exit, y: gate.middle } : { x: gate.middle, y: gate.exit };
    return { entry, claimed: new WeakSet<MarchOrder>() };
  }
  // An unobstructed march can keep its initial lateral order. A common last
  // bend indicates that the formation had to funnel through a detour.
  const bends: Vec2i[] = [];
  for (const { entity } of members) {
    const bend = entity.waypoints.at(-2);
    if (bend) bends.push(bend);
  }
  if (bends.length * 4 < members.length) return null;
  const mid = Math.floor(bends.length / 2);
  const x = bends.map(p => p.x).sort((a, b) => a - b)[mid]!;
  const y = bends.map(p => p.y).sort((a, b) => a - b)[mid]!;
  return { entry: { x, y }, claimed: new WeakSet<MarchOrder>() };
}

function assign(member: Member, goal: Vec2i, route?: Vec2i[]): void {
  member.order.goal = goal;
  if (route) member.entity.waypoints = route;
  if (member.order.group.attackMove) member.entity.attackMoveTarget = member.order.afterPassage?.order.goal ?? goal;
}

/** Keep the donor's approach to the gate and replace only its final leg when possible. */
function redirectedRoute(march: MarchPlanner, { entity, order }: Member, goal: Vec2i): Vec2i[] {
  const route = entity.waypoints;
  const lastBend = route.at(-2) ?? entity;
  if (clearShortcut(march.nav, lastBend, goal, order.profile)) {
    return [...route.slice(0, -1), goal];
  }
  const field = march.fields.get(order.group.target, order.profile.mask, order.profile.team);
  return planRoute(march.nav, entity, goal, order.profile, field);
}

export class DeploymentPlanner {
  private readonly groups = new WeakMap<MarchOrder['group'], Deployment | null>();

  hashOrder(hash: StateHasher, order?: MarchOrder): void {
    const state = order && this.groups.get(order.group);
    hash.writeInt(state?.entry.x ?? -1);
    hash.writeInt(state?.entry.y ?? -1);
    hash.writeInt(order && state?.claimed.has(order) ? 1 : 0);
  }

  update(ctx: Context): void {
    const batches = new Map<MarchOrder['group'], Member[]>();
    const add = (entity: SimEntity, order: MarchOrder, passage?: ChokePassage) => {
      const batch = batches.get(order.group) ?? [];
      batch.push({ entity, order, passage });
      batches.set(order.group, batch);
    };
    for (const id of [...ctx.march.orders.keys()].sort((a, b) => a - b)) {
      const order = ctx.march.orders.get(id)!;
      const deferred = order.afterPassage;
      const active = order.shared && this.groups.get(order.group) !== null;
      const future = deferred?.order.shared && this.groups.get(deferred.order.group) !== null ? deferred : undefined;
      if (!active && !future) continue;
      const entity = ctx.entities.get(id);
      if (!entity || entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
      if (active) add(entity, order);
      if (future) add(entity, future.order, future.gate);
    }

    for (const [group, members] of batches) {
      if (ctx.march.nav.streetTraffic && !this.groups.has(group) && members.length >= 12 && members.every(m => !m.passage)) {
        const incoming = distribute(ctx.march.nav, members.map(m => m.entity), ctx.march.orders, ctx.entities);
        const peers = incoming && batches.get(incoming);
        if (incoming && peers && this.groups.has(incoming) && peers.length >= 12 && peers.every(m => !m.passage)) {
          distribute(ctx.march.nav, peers.map(m => m.entity), ctx.march.orders, ctx.entities, true);
        }
      }
    }
    for (const [group, members] of batches) {
      let state = this.groups.get(group);
      if (state === undefined) {
        state = deploymentFor(members);
        this.groups.set(group, state);
      }
      if (!state) continue;
      const mobile = members.filter(({ entity, order }) => entity.action === 'moving'
        && entity.targetEntityId === undefined && entity.waypoints.length && order.revision === ctx.march.nav.revision);
      if (!mobile.length) continue;

      // Rank, disc size, locomotion mask and gate permissions must agree before a swap.
      const pools = new Map<string, Member[]>();
      for (const m of mobile) {
        const p = m.order.profile;
        const rank = ctx.getDef(m.entity).formationRank;
        const key = [rank, p.radius, p.mask, p.team].join('/');
        const pool = pools.get(key) ?? [];
        pool.push(m);
        pools.set(key, pool);
      }
      for (const pool of pools.values()) this.fill(ctx.march, pool, state);
    }
  }

  private fill(march: MarchPlanner, members: readonly Member[], state: Deployment): void {
    const free = members.filter(m => !state.claimed.has(m.order));
    if (!free.length) return;
    const target = free[0]!.order.group.target;
    const axisX = target.x - state.entry.x;
    const axisY = target.y - state.entry.y;
    const ready = free.filter(({ entity, order, passage }) =>
      !passage && entity.waypoints.length === 1 &&
      (entity.x - state.entry.x) * axisX + (entity.y - state.entry.y) * axisY >= 0 &&
      clearSweep(march.nav, entity, order.goal, order.profile));
    // A tie in arrival tick goes to the unit already furthest into the destination area.
    ready.sort((a, b) => distanceSq(a.entity, target) - distanceSq(b.entity, target) || a.entity.id - b.entity.id);

    for (const arriving of ready) {
      // An earlier arrival in this tick may have exchanged this unit's original destination.
      if (arriving.entity.waypoints.length !== 1 ||
          !clearSweep(march.nav, arriving.entity, arriving.order.goal, arriving.order.profile)) continue;
      const available = free.filter(m => !state.claimed.has(m.order));
      // Translate the arriving unit's own exit by the mean final leg of
      // unassigned members. Project one more entry-to-target vector ahead
      // to fill deep rows first without sending both wings to the same corner.
      let aim = state.entry;
      if (march.nav.streetTraffic) {
        let sx = 0, sy = 0;
        for (const { entity, order, passage } of available) {
          const exit = entity.waypoints.at(-2) ?? entity;
          const x = passage ? (passage.axis === 'x' ? passage.exit : passage.middle) : exit.x;
          const y = passage ? (passage.axis === 'y' ? passage.exit : passage.middle) : exit.y;
          sx += order.goal.x - x;
          sy += order.goal.y - y;
        }
        aim = {
          x: arriving.entity.x + axisX + Math.trunc(sx / available.length),
          y: arriving.entity.y + axisY + Math.trunc(sy / available.length),
        };
      }
      // Legacy columns filled the farthest radial shell first.
      const direction = march.nav.streetTraffic ? 1 : -1;
      available.sort((a, b) => direction * (distanceSq(a.order.goal, aim) - distanceSq(b.order.goal, aim))
        || distanceSq(a.order.goal, arriving.entity) - distanceSq(b.order.goal, arriving.entity)
        || a.entity.id - b.entity.id);
      for (const donor of available) {
        if (arriving === donor) { state.claimed.add(arriving.order); break; }
        const far = donor.order.goal;
        if (!clearShortcut(march.nav, arriving.entity, far, arriving.order.profile)) continue;
        const old = arriving.order.goal;
        if (donor.passage) {
          // Exchange the reserved berth without touching the route still feeding the gate.
          const gate = donor.passage;
          if (gate.sign * (old[gate.axis] - gate.exit) < donor.order.profile.radius) continue;
          assign(donor, old);
        } else {
          const route = redirectedRoute(march, donor, old);
          if (!route.length) continue;
          assign(donor, old, route);
        }
        assign(arriving, far, [far]);
        state.claimed.add(arriving.order);
        break;
      }
    }
  }
}

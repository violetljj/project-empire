import type { EntityDef, Vec2i } from '@empire/contracts';
import type { StateHasher } from '@empire/math';
import type { SimEntity } from '../types.js';
import { clearShortcut, clearSweep } from './clearance.js';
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

function assign(member: Member, goal: Vec2i, route: Vec2i[]): void {
  member.order.goal = goal;
  member.entity.waypoints = route;
  if (member.order.group.attackMove) member.entity.attackMoveTarget = goal;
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
    for (const id of [...ctx.march.orders.keys()].sort((a, b) => a - b)) {
      const order = ctx.march.orders.get(id)!;
      if (!order.shared || this.groups.get(order.group) === null) continue;
      const entity = ctx.entities.get(id);
      if (!entity || entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
      const batch = batches.get(order.group) ?? [];
      batch.push({ entity, order });
      batches.set(order.group, batch);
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
    const ready = free.filter(({ entity, order }) =>
      entity.waypoints.length === 1 &&
      (entity.x - state.entry.x) * axisX + (entity.y - state.entry.y) * axisY >= 0 &&
      clearSweep(march.nav, entity, order.goal, order.profile));
    // A tie in arrival tick goes to the unit already furthest into the destination area.
    ready.sort((a, b) => distanceSq(a.entity, target) - distanceSq(b.entity, target) || a.entity.id - b.entity.id);

    for (const arriving of ready) {
      // An earlier arrival in this tick may have exchanged this unit's original destination.
      if (arriving.entity.waypoints.length !== 1 ||
          !clearSweep(march.nav, arriving.entity, arriving.order.goal, arriving.order.profile)) continue;
      const available = free.filter(m => !state.claimed.has(m.order));
      // Fill far radial shells first. A late unit then has no parked units
      // between its entrance and a closer empty slot on the same ray.
      available.sort((a, b) => distanceSq(b.order.goal, state.entry) - distanceSq(a.order.goal, state.entry)
        || distanceSq(a.order.goal, arriving.entity) - distanceSq(b.order.goal, arriving.entity)
        || a.entity.id - b.entity.id);
      for (const donor of available) {
        if (arriving === donor) { state.claimed.add(arriving.order); break; }
        const far = donor.order.goal;
        if (!clearShortcut(march.nav, arriving.entity, far, arriving.order.profile)) continue;
        const old = arriving.order.goal;
        const route = redirectedRoute(march, donor, old);
        if (!route.length) continue;
        assign(donor, old, route);
        assign(arriving, far, [far]);
        state.claimed.add(arriving.order);
        break;
      }
    }
  }
}

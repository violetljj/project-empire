// A shared gradient can send an entire formation into one opening. Assign
// short crossings once, then use the ordinary collision and route machinery.
import { MILLI_TILE as TILE, PassabilityDomain, type Vec2i } from '@empire/contracts';
import { distMilli, milliToTile } from '@empire/math';
import type { SimEntity } from '../types.js';
import { clearShortcut, type TravelProfile } from './clearance.js';
import { centroid, type MarchOrder } from './march.js';
import type { NavGrid } from './nav-grid.js';

const REACH = 8;
const APPROACH_BUFFER = 660;
const QUEUE_COST = 1500;
interface Lane { across: number; pressure: number; merge: number }

function row(nav: NavGrid, center: Vec2i, target: Vec2i, profile: TravelProfile) {
  const axis = Math.abs(target.x - center.x) > Math.abs(target.y - center.y) ? 'x' : 'y';
  const other = axis === 'x' ? 'y' : 'x';
  const start = center[axis];
  const delta = target[axis] - start;
  if (Math.abs(delta) < 4 * TILE) return;
  const sign = Math.sign(delta);
  const right = axis === 'x' ? sign : -sign;
  const point = (a: number, b: number) => axis === 'x' ? { x: a, y: b } : { x: b, y: a };
  const walk = (a: number, b: number) => {
    const p = point(a, b);
    return nav.isWalkable(p.x, p.y, profile.mask, profile.team);
  };
  const along = (p: Vec2i) => p[axis];
  const across = (p: Vec2i) => p[other];
  // Probe only the local approach, even for a distant destination.
  for (let step = 1; step <= Math.min(Math.trunc(Math.abs(delta) / TILE) - 1, 12); step++) {
    const a = milliToTile(start) + step * sign;
    const middle = milliToTile(center[other] + Math.trunc((target[other] - center[other]) * (step * TILE) / Math.abs(delta)));
    if ([-2, -1, 0, 1, 2].every(i => walk(a, middle + i))) continue;
    const lanes: Lane[] = [];
    let openings = 0;
    let near = false;
    let last = middle - REACH - 5;
    for (let b = middle - REACH; b <= middle + REACH; b++) {
      if (walk(a, b)) continue;
      const width = b - last - 1;
      if (width >= 1 && width <= 3 && walk(a - sign, last) && walk(a - sign, b)
          && walk(a + sign * 2, last) && walk(a + sign * 2, b)) {
        const mid = (b + last + 1) * 500;
        const span = width * TILE;
        const pitch = 2 * profile.radius + 100;
        if (span >= pitch) {
          const n = Math.trunc(span / Math.max(pitch, TILE));
          for (let j = 0; j < n; j++) {
            lanes.push({ across: mid + Math.trunc((2 * j + 1 - n) * span / (2 * n)), pressure: 0, merge: 0 });
          }
          openings++;
          near ||= Math.abs(mid - middle * TILE - 500) <= 2500;
        }
      }
      last = b;
    }
    if (lanes.length < 2 || !near) continue;
    const entrance = (a + Number(sign < 0)) * TILE;
    const exit = entrance + sign * 2 * TILE;
    if (right < 0) lanes.reverse();
    return { along, across, point, sign, right, entrance, exit, lanes, openings };
  }
}

export function distribute(nav: NavGrid, units: SimEntity[], orders: ReadonlyMap<number, MarchOrder>,
                           entities: ReadonlyMap<number, SimEntity>, earlier = false): MarchOrder['group'] | undefined {
  const first = orders.get(units[0]!.id)!;
  const { group } = first;
  const { mask, team } = first.profile;
  let radius = 0;
  if (!(mask & PassabilityDomain.LAND) || mask & PassabilityDomain.AIR) return;
  for (const unit of units) {
    const order = orders.get(unit.id)!;
    if (unit.action !== 'moving' || !unit.waypoints.length || unit.targetEntityId !== undefined ||
        order.afterPassage || order.revision !== nav.revision || order.profile.mask !== mask) return;
    radius = Math.max(radius, order.profile.radius);
  }
  const profile = { mask, team, radius };
  const center = centroid(units);
  const crossing = row(nav, center, group.target, profile);
  if (!crossing) return;
  const { along, across, point, sign, right, entrance, exit, lanes } = crossing;
  // Count friendly orders projected through this frontage before units move.
  const left = lanes[0]!.across, last = lanes[lanes.length - 1]!.across;
  let count = 0;
  let incoming: MarchOrder['group'] | undefined;
  // The sixth approaching unit identifies the earlier column. Match the
  // native ordered map even after an order is replaced or cancelled.
  for (const id of [...orders.keys()].sort((a,b) => a - b)) {
    const other = orders.get(id)!;
    if (!other.shared || other.profile.team !== team || other.profile.mask !== mask) continue;
    const unit = entities.get(id);
    if (!unit || unit.action !== 'moving' || !unit.waypoints.length || unit.garrisonedInId !== undefined) continue;
    const from = along(unit), to = along(other.group.target);
    const depth = sign * (from - exit);
    if (depth < 0 || depth > 12 * TILE || sign * (to - entrance) >= 0) continue;
    const side = across(unit);
    const intercept = side + Math.trunc((across(other.group.target) - side) * (exit - from) / (to - from));
    if (intercept >= Math.min(left, last) - TILE && intercept <= Math.max(left, last) + TILE && ++count >= 6) {
      incoming = other.group;
      break;
    }
  }
  const opposed = count >= 6;
  if (opposed && crossing.openings === 1) return;
  if (opposed) {
    const split = Math.trunc((lanes.length + Number(sign < 0)) / 2);
    lanes.splice(0, split);
    // Leave a way out for bodies already in the doorway, but only if a
    // checked path past the outside post can absorb the displaced traffic.
    let occupied = false;
    if (!earlier) {
      for (const [id, o] of orders) {
        if (o.group !== incoming) continue;
        const u = entities.get(id);
        if (!u || u.action !== 'moving' || !u.waypoints.length || u.garrisonedInId !== undefined) continue;
        const depth = sign * (along(u) - exit);
        const side = across(u);
        if (depth < -2 * TILE || depth >= radius * 2 + APPROACH_BUFFER ||
            side < Math.min(left, last) - TILE || side > Math.max(left, last) + TILE) continue;
        occupied = true;
        // Cap the head start at three ranks, regardless of the queue behind them.
        for (const lane of lanes) if (Math.abs(lane.across - side) < TILE) lane.pressure = 3 * QUEUE_COST;
      }
    }
    // Offer both columns an overflow path before their leaders meet.
    const edge = lanes.at(-1)!.across;
    const size = lanes.length;
    const narrow = size === 1 || Math.abs(lanes[size - 2]!.across - edge) > TILE;
    for (let i = 1; i <= (narrow ? 5 : 4); i++) {
      const b = edge + right * i * TILE;
      if (clearShortcut(nav, point(entrance - sign * TILE, b), point(exit + sign * TILE, b), profile)) {
        lanes.push({ across: b, pressure: 0, merge: 0 });
      }
    }
    if (occupied && size > 1 && lanes.length > size) lanes.shift();
    // A lone file has no sideways room at the jamb. Align up to a body earlier.
    for (let i = 0; i < lanes.length; i++) {
      const lane = lanes[i]!;
      if ((!i || Math.abs(lanes[i - 1]!.across - lane.across) > TILE)
          && (i + 1 === lanes.length || Math.abs(lanes[i + 1]!.across - lane.across) > TILE)) {
        lane.merge = 2 * radius;
      }
    }
  }
  const approach = entrance - sign * (radius + (opposed ? APPROACH_BUFFER : 500));
  const leave = exit + sign * (radius + (opposed ? 1120 : 1000));
  // Don't brake a full queue at a redundant waypoint in a clear lane.
  const through = !opposed && units.length * (2 * radius + 100) > lanes.length * Math.abs(approach - along(center));
  const queue = units.sort((a, b) => sign * (along(b) - along(a)) || a.id - b.id);
  for (const from of queue) {
    const goal = orders.get(from.id)!.goal;
    const enter = opposed && sign * (approach - along(from)) < 0 ? along(from) : approach;
    const cutoff = opposed ? entrance : approach;
    if (sign * (cutoff - along(from)) < radius || sign * (along(goal) - leave) < radius) continue;
    let best: { lane: Lane; p: Vec2i; q: Vec2i } | undefined;
    let cost = Number.MAX_SAFE_INTEGER;
    const limit = distMilli(from.x, from.y, goal.x, goal.y) + (opposed ? 9100 : 3200);
    for (const lane of lanes) {
      const turn = lane.across - across(from);
      if (Math.abs(turn) > (opposed ? 8500 : 4500)) continue;
      const lead = Math.min(lane.merge, Math.abs(turn), sign * (enter - along(from)));
      const p = point(enter - sign * lead, lane.across);
      const q = point(leave, lane.across);
      // Credit the straight merge run as queue space, but sweep the entire segment.
      const path = distMilli(from.x, from.y, p.x, p.y) + distMilli(q.x, q.y, goal.x, goal.y) + Math.abs(leave - enter);
      if (path > limit) continue;
      const score = path + lane.pressure + Math.trunc(Math.abs(turn) / 2) - Math.trunc(right * turn / 5);
      if (score < cost && clearShortcut(nav, from, p, profile) && clearShortcut(nav, p, q, profile)
          && clearShortcut(nav, q, goal, profile)) {
        best = { lane, p, q };
        cost = score;
      }
    }
    if (best) {
      best.lane.pressure += opposed ? QUEUE_COST : 1000;
      from.waypoints = through && Math.abs(across(from) - best.lane.across) <= radius
        && clearShortcut(nav, from, best.q, profile) ? [best.q, goal] : [best.p, best.q, goal];
    }
  }
  return incoming;
}

import type { Vec2i } from '@empire/contracts';
import { isqrt, type SpatialHashGrid } from '@empire/math';

export interface OrcaAgent {
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  speed: number;
  moving: boolean;
  layer?: number;
}

// Standalone solvers accept the original query-only view; the simulation reuses buffers.
export type NeighborIndex = Pick<SpatialHashGrid, 'queryRadius'> & Partial<Pick<SpatialHashGrid, 'queryRadiusInto'>>;

export function queryNeighbors(index: NeighborIndex, x: number, y: number, radius: number, out: number[]): number[] {
  return index.queryRadiusInto ? index.queryRadiusInto(x, y, radius, out) : index.queryRadius(x, y, radius);
}

/** Sorted subset of this frame's neighbors within a conservative swept-contact distance. */
export interface ContactNeighbors {
  radius: number;
  ids: number[];
}

// Each feasible velocity satisfies nx * vx + ny * vy >= offset.
// Positions and velocities are integer milli-tiles; normals are Q10.
interface HalfPlane {
  nx: number;
  ny: number;
  offset: number;
}

interface StoppedSolution {
  speed: number;
  goalX: number;
  goalY: number;
  planes: number[];
  x: number;
  y: number;
}

const Q = 1024;
const HORIZON = 6;
const MARGIN = 2;
const compass = [
  [Q, 0], [724, 724], [0, Q], [-724, 724],
  [-Q, 0], [-724, -724], [0, -Q], [724, -724],
] as const;

function pairPlane(out: HalfPlane, a: OrcaAgent, b: OrcaAgent, px: number, py: number, distanceSq: number): void {
  const radius = a.radius + b.radius + MARGIN;
  const rvx = a.vx - (b.moving ? b.vx : 0);
  const rvy = a.vy - (b.moving ? b.vy : 0);
  // Overlapping discs have one tick to separate. Outside a collision, project
  // relative velocity onto the cutoff circle or a tangent leg of the finite VO.
  const overlapping = distanceSq <= radius * radius;
  const horizon = overlapping ? 1 : HORIZON;
  const wx = horizon * rvx - px;
  const wy = horizon * rvy - py;
  const wLength = isqrt(wx * wx + wy * wy);
  const dot = wx * px + wy * py;
  let nx: number;
  let ny: number;
  let correction: number;
  if (overlapping || dot < -radius * wLength) {
    if (wLength > 0) {
      nx = Math.trunc(wx * Q / wLength);
      ny = Math.trunc(wy * Q / wLength);
    } else if (distanceSq > 0) {
      const length = isqrt(distanceSq);
      nx = Math.trunc(-px * Q / length);
      ny = Math.trunc(-py * Q / length);
    } else {
      // Coincident discs need opposite normals even when both are stationary.
      const lo = Math.min(a.id, b.id);
      const hi = Math.max(a.id, b.id);
      const axis = compass[(Math.imul(lo, 19) ^ Math.imul(hi, 37)) & 7]!;
      const sign = a.id === lo ? 1 : -1;
      nx = sign * axis[0];
      ny = sign * axis[1];
    }
    correction = Math.ceil((radius * Q - nx * wx - ny * wy) / horizon);
  } else {
    const leg = isqrt(distanceSq - radius * radius);
    const side = px * wy - py * wx > 0 ? 1 : -1;
    nx = Math.trunc((-radius * px - side * leg * py) * Q / distanceSq);
    ny = Math.trunc((-radius * py + side * leg * px) * Q / distanceSq);
    correction = -(nx * rvx + ny * rvy);
  }
  // A parked unit cannot take its half of the correction.
  const share = b.moving ? Math.ceil(correction / 2) : correction;
  out.nx = nx;
  out.ny = ny;
  out.offset = nx * a.vx + ny * a.vy + share;
}

function speedLimit(v: Vec2i, speed: number): Vec2i {
  const squared = v.x * v.x + v.y * v.y;
  if (squared <= speed * speed) return v;
  const floor = isqrt(squared);
  const length = floor * floor === squared ? floor : floor + 1;
  return { x: Math.trunc(v.x * speed / length), y: Math.trunc(v.y * speed / length) };
}

const COLUMN_BLOCK = 32;
const origin = { x: 0, y: 0 };

export class OrcaSolver {
  private snapshot?: ReadonlyMap<number, OrcaAgent>;
  private indexed?: readonly (OrcaAgent | undefined)[];
  private maxSpeed = 0;
  private maxRadius = 0;
  private readonly circles = new Map<number, Int32Array>();
  private readonly planes: HalfPlane[] = [];
  private readonly blockPlanes: HalfPlane[] = [];
  private readonly witness: Vec2i = { x: 0, y: 0 };
  private readonly projection = { x: 0, y: 0, den: 1 };
  private provenSlack = 0;
  private readonly stopped = new WeakMap<OrcaAgent, StoppedSolution>();
  private readonly neighbors: number[] = [];

  /** Call explicitly when recycling a snapshot Map across ticks. */
  beginFrame(agents: ReadonlyMap<number, OrcaAgent>, maxSpeed?: number, maxRadius?: number,
             indexed?: readonly (OrcaAgent | undefined)[]): void {
    this.snapshot = agents;
    this.indexed = indexed;
    if (maxSpeed !== undefined && maxRadius !== undefined) {
      this.maxSpeed = maxSpeed;
      this.maxRadius = maxRadius;
      return;
    }
    this.maxSpeed = 0;
    this.maxRadius = 0;
    // Both reductions are order independent. Candidate solutions use sorted IDs.
    for (const agent of agents.values()) {
      this.maxSpeed = Math.max(this.maxSpeed, agent.speed);
      this.maxRadius = Math.max(this.maxRadius, agent.radius);
    }
    this.maxSpeed = maxSpeed ?? this.maxSpeed;
    this.maxRadius = maxRadius ?? this.maxRadius;
  }

  solve(a: OrcaAgent, preferred: Vec2i, spatial: NeighborIndex, agents: ReadonlyMap<number, OrcaAgent>,
        contacts?: ContactNeighbors): Vec2i {
    if (!a.moving || a.speed <= 0) return { x: 0, y: 0 };
    if (agents !== this.snapshot) this.beginFrame(agents);
    const queryRadius = a.radius + this.maxRadius + MARGIN + HORIZON * (a.speed + this.maxSpeed);
    // The L1 travel of a speed-limited disc is at most twice its speed. Keep the
    // next pass's small swept neighborhood while these positions are already hot.
    if (contacts) {
      contacts.radius = a.radius + this.maxRadius + 2 * (a.speed + this.maxSpeed);
      contacts.ids.length = 0;
    }
    const contactSq = contacts ? contacts.radius * contacts.radius : -1, indexed = this.indexed;
    const goal = speedLimit(preferred, a.speed);
    const planes = this.planes;
    let count = 0;
    let minSlack = 0, maxSlack = 0;
    let constrained = false;
    let sidestep = false;
    for (const id of queryNeighbors(spatial, a.x, a.y, queryRadius, this.neighbors)) {
      const b = indexed && id >= 0 && id < indexed.length ? indexed[id] : agents.get(id);
      if (!b || b.id === a.id || b.layer !== a.layer) continue;
      const px = b.x - a.x;
      const py = b.y - a.y;
      const distanceSq = px * px + py * py;
      if (contacts && distanceSq <= contactSq) contacts.ids.push(id);
      const radius = a.radius + b.radius + MARGIN;
      const reach = radius + HORIZON * (a.speed + (b.moving ? b.speed : 0));
      if (distanceSq > reach * reach) continue;
      const plane = planes[count] ?? (planes[count] = { nx: 0, ny: 0, offset: 0 });
      pairPlane(plane, a, b, px, py, distanceSq);
      const support = a.speed * (Math.abs(plane.nx) + Math.abs(plane.ny));
      // This plane contains the entire speed square, including every relaxed solve.
      if (plane.offset <= -support) continue;
      count++;
      maxSlack = Math.max(maxSlack, plane.offset);
      // Outside the velocity disc's bounding square no candidate can satisfy this plane.
      minSlack = Math.max(minSlack, plane.offset - support);
      if (plane.nx * goal.x + plane.ny * goal.y >= plane.offset) continue;
      constrained = true;
      // Exact head-on symmetry otherwise makes both agents brake to rest.
      if (px * goal.x + py * goal.y > 0 &&
          Math.abs(px * goal.y - py * goal.x) < radius * a.speed &&
          (b.vx * goal.x + b.vy * goal.y <= 0 || !b.moving)) sidestep = true;
    }
    if (!constrained) return goal;
    const desired = sidestep
      ? speedLimit({ x: goal.x - Math.trunc(goal.y / 2), y: goal.y + Math.trunc(goal.x / 2) }, a.speed)
      : goal;
    if (a.vx || a.vy || count > 64) return this.constrainedVelocity(desired, a.speed, count, minSlack, maxSlack);

    // Parked traffic can leave exactly the same integer program for successive ticks.
    // Keep just one bounded input per stopped actor and return an independently owned velocity.
    let saved = this.stopped.get(a);
    if (saved && saved.speed === a.speed && Object.is(desired.x, saved.goalX) &&
        Object.is(desired.y, saved.goalY) && saved.planes.length === 3 * count) {
      let i = 0;
      for (; i < count; i++) {
        const p = planes[i]!, k = i * 3;
        if (!Object.is(saved.planes[k], p.nx) || !Object.is(saved.planes[k + 1], p.ny) ||
            !Object.is(saved.planes[k + 2], p.offset)) break;
      }
      if (i === count) return { x: saved.x, y: saved.y };
    }
    const result = this.constrainedVelocity(desired, a.speed, count, minSlack, maxSlack);
    if (!saved) {
      saved = { speed: 0, goalX: 0, goalY: 0, planes: [], x: 0, y: 0 };
      this.stopped.set(a, saved);
    }
    saved.speed = a.speed; saved.goalX = desired.x; saved.goalY = desired.y;
    saved.x = result.x; saved.y = result.y; saved.planes.length = 3 * count;
    for (let i = 0; i < count; i++) {
      const p = planes[i]!, k = i * 3;
      saved.planes[k] = p.nx; saved.planes[k + 1] = p.ny; saved.planes[k + 2] = p.offset;
    }
    return result;
  }

  private constrainedVelocity(desired: Vec2i, speed: number, count: number, minSlack: number, maxSlack: number): Vec2i {
    const planes = this.planes;
    const spans = this.circleSpans(speed);
    this.provenSlack = 0;
    if (!minSlack) {
      const feasible = this.closestVelocity(desired, speed, spans, planes, 0, false, count);
      if (feasible) return feasible;
    }

    // Spawn overlaps or overconstrained crowds can make the intersection empty.
    // Relax every unit normal by the same velocity until the smallest integer
    // maximum violation is feasible, then minimize distance to desired velocity.
    // Adding two opposing inequalities cancels most of their velocity term.
    // A unit squeezed between two neighbours often gets the exact slack bound here.
    let anchor = planes[0]!;
    for (let i = 1; i < count && anchor.offset !== maxSlack; i++) anchor = planes[i]!;
    for (let i = 0; i < count; i++) {
      const b = planes[i]!;
      const reach = speed * (Math.abs(anchor.nx + b.nx) + Math.abs(anchor.ny + b.ny));
      minSlack = Math.max(minSlack, Math.ceil((anchor.offset + b.offset - reach) / 2));
    }
    let high = Math.ceil(maxSlack / Q);
    let low = Math.max(1, Math.ceil(Math.max(minSlack, this.provenSlack) / Q));
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      if (this.closestVelocity(desired, speed, spans, planes, mid * Q, true, count)) high = mid;
      else low = Math.max(mid + 1, Math.ceil(this.provenSlack / Q));
    }
    return this.closestVelocity(desired, speed, spans, planes, low * Q, false, count) ?? { x: 0, y: 0 };
  }

  private circleSpans(speed: number): Int32Array | undefined {
    if (speed > 2048) return undefined; // Avoid allocating a large table for modded stats.
    let spans = this.circles.get(speed);
    if (spans) return spans;
    spans = new Int32Array(speed + 1);
    let y = speed;
    for (let x = 0; x <= speed; x++) {
      while (x * x + y * y > speed * speed) y--;
      spans[x] = y;
    }
    this.circles.set(speed, spans);
    return spans;
  }

  /** Exact rational projection onto the continuous half-plane intersection. When a
   * new plane cuts off the old nearest point, its boundary contains the new one. */
  private project(goal: Vec2i, planes: readonly HalfPlane[], slack: number, count: number): boolean {
    let x = goal.x, y = goal.y, den = 1;
    for (let i = 0; i < count; i++) {
      const a = planes[i]!, limit = a.offset - slack;
      if (a.nx * x + a.ny * y >= limit * den) continue;
      den = a.nx * a.nx + a.ny * a.ny;
      if (!den) return false;
      const gap = limit - a.nx * goal.x - a.ny * goal.y;
      x = goal.x * den + a.nx * gap; y = goal.y * den + a.ny * gap;
      let side = 0, last = 0;
      for (let j = 0; j < i; j++) {
        const b = planes[j]!, bound = b.offset - slack;
        if (b.nx * x + b.ny * y >= bound * den) continue;
        // Clip the line in its tangent direction. Opposite cuts past the
        // current endpoint imply an empty interval, as does a parallel miss.
        const cross = a.nx * b.ny - a.ny * b.nx, sign = Math.sign(cross);
        if (!sign || side && side !== sign) return this.conflict(a, b, sign ? planes[last] : undefined, slack);
        side = sign; last = j; den = Math.abs(cross);
        x = sign * (limit * b.ny - bound * a.ny);
        y = sign * (a.nx * bound - b.nx * limit);
      }
      for (let j = 0; j < last; j++) {
        const b = planes[j]!;
        if (b.nx * x + b.ny * y < (b.offset - slack) * den) return this.conflict(a, b, planes[last], slack);
      }
    }
    this.projection.x = x; this.projection.y = y; this.projection.den = den;
    return true;
  }

  /** A positive combination cancelling the normals proves a minimum slack,
   * independent of velocity. Jump directly over impossible binary-search trials. */
  private conflict(a: HalfPlane, b: HalfPlane, c: HalfPlane | undefined, slack: number): false {
    let wa: number, wb: number, wc = 0;
    if (c) {
      wa = b.nx * c.ny - b.ny * c.nx;
      wb = c.nx * a.ny - c.ny * a.nx;
      wc = a.nx * b.ny - a.ny * b.nx;
      if (Math.min(wa, wb, wc) < 0 && Math.max(wa, wb, wc) > 0) return false;
    } else {
      if (a.nx * b.nx + a.ny * b.ny >= 0) return false;
      wa = Math.abs(b.nx || b.ny); wb = Math.abs(a.nx || a.ny);
    }
    const sum = wa + wb + wc;
    const deficit = wa * (a.offset - slack) + wb * (b.offset - slack) + wc * ((c?.offset ?? slack) - slack);
    if (sum) this.provenSlack = Math.max(this.provenSlack, slack + Math.ceil(deficit / sum));
    return false;
  }

  /**
   * Solve directly on the integer velocity lattice. Each x-column intersects
   * the speed disc and all half-planes in a single (possibly empty) y-interval.
   * First discard whole blocks whose bounding rectangle is empty or too far
   * from the goal. Then evaluate the surviving columns exactly.
   */
  private closestVelocity(
    goal: Vec2i, speed: number, spans: Int32Array | undefined, planes: readonly HalfPlane[], slack: number,
    feasibilityOnly = false, count = planes.length,
  ): Vec2i | undefined {
    let minX = -speed, maxX = speed, minY = -speed, maxY = speed;
    let goalFeasible = (goal.y !== 0 || feasibilityOnly) && goal.x * goal.x + goal.y * goal.y <= speed * speed;
    let small = speed <= 2048 && goal.x * goal.x + goal.y * goal.y <= speed * speed;
    for (let i = 0; i < count; i++) {
      const { nx, ny, offset } = planes[i]!;
      if (goalFeasible && nx * goal.x + ny * goal.y < offset - slack) goalFeasible = false;
      if (Math.abs(nx) > 2048 || Math.abs(ny) > 2048 || Math.abs(offset - slack) > 0x1000000) small = false;
      // Even y = +/- speed cannot satisfy this plane outside its projected x range.
      const remaining = offset - slack - Math.abs(ny) * speed;
      if (nx > 0) minX = Math.max(minX, Math.ceil(remaining / nx));
      else if (nx < 0) maxX = Math.min(maxX, Math.floor(remaining / nx));
      else if (remaining > 0) return;
      if (minX > maxX) return;
    }
    if (goalFeasible) return feasibilityOnly ? goal : { x: goal.x, y: goal.y };
    let bestX = 0, bestY = 0;
    let bestSq = Number.MAX_SAFE_INTEGER;
    let bestDx = Infinity;
    if (small) {
      const from = feasibilityOnly ? origin : goal;
      if (!this.project(from, planes, slack, count)) return;
      const { x: px, y: py, den } = this.projection;
      const center = Math.floor(px / den), centerY = Math.floor(py / den);
      const dx = Math.abs(px - from.x * den), dy = Math.abs(py - from.y * den);
      const qx = Math.floor(dx / den), qy = Math.floor(dy / den);
      // Any feasible velocity is at least as far from the goal as the projection.
      if (qx > 2 * speed || qy > 2 * speed) return;
      const lower = qx * qx + qy * qy + Math.floor(2 * (qx * (dx - den * qx) + qy * (dy - den * qy)) / den);
      if (feasibilityOnly) {
        // Projecting from zero makes the speed circle itself an objective bound.
        if (lower > speed * speed) return;
        const reach = 1 + isqrt(speed * speed - lower);
        minX = Math.max(minX, center - reach); maxX = Math.min(maxX, center + reach);
        minY = Math.max(minY, centerY - reach); maxY = Math.min(maxY, centerY + reach);
      }
      const trial = Math.max(minX, Math.min(maxX, center));
      for (let x = trial; x <= Math.min(trial + 1, maxX); x++) {
        const span = spans?.[Math.abs(x)] ?? isqrt(speed * speed - x * x);
        let low = -span, high = span;
        for (let i = 0; i < count && low <= high; i++) {
          const p = planes[i]!, rest = p.offset - slack - p.nx * x;
          if (p.ny > 0) low = Math.max(low, Math.ceil(rest / p.ny));
          else if (p.ny < 0) high = Math.min(high, Math.floor(rest / p.ny));
        }
        if (low > high) continue;
        const y = Math.max(low, Math.min(high, goal.y));
        if (feasibilityOnly) { this.witness.x = x; this.witness.y = y; return this.witness; }
        bestSq = (x - goal.x) ** 2 + (y - goal.y) ** 2;
        // Every candidate within bestSq is in this circle around the projection.
        const reach = 1 + isqrt(Math.max(0, bestSq - lower));
        minX = Math.max(minX, center - reach); maxX = Math.min(maxX, center + reach);
        minY = Math.max(minY, centerY - reach); maxY = Math.min(maxY, centerY + reach);
        break;
      }
    }
    const blockPlanes = this.blockPlanes;
    const maxDistanceX = Math.max(goal.x - minX, maxX - goal.x);
    const nearest = Math.max(0, minX - goal.x - 1, goal.x - maxX);
    for (let d = nearest - nearest % COLUMN_BLOCK; d <= maxDistanceX && d * d <= bestSq; d += COLUMN_BLOCK) {
      for (let sign = -1; sign <= 1; sign += 2) {
        let near = sign < 0 ? goal.x - d : goal.x + d + 1;
        const far = sign < 0 ? Math.max(minX, near - COLUMN_BLOCK + 1) : Math.min(maxX, near + COLUMN_BLOCK - 1);
        // Rounding a constraint can produce -0; stepping into column zero produces +0.
        if (sign < 0 && near > maxX) near = maxX + 0;
        if (sign > 0 && near < minX) near = minX + 0;
        if (sign < 0 ? near < far : near > far) continue;
        const left = Math.min(near, far), right = Math.max(near, far);
        const center = Math.max(left, Math.min(0, right));
        const span = spans?.[Math.abs(center)] ?? isqrt(speed * speed - center * center);
        let bottom = Math.max(minY, -span), top = Math.min(maxY, span), active = 0;
        for (let i = 0; i < count; i++) {
          const plane = planes[i]!, { nx, ny, offset } = plane;
          const limit = offset - slack;
          const favourableX = nx >= 0 ? right : left;
          const remaining = limit - nx * favourableX;
          if (ny > 0) bottom = Math.max(bottom, Math.ceil(remaining / ny));
          else if (ny < 0) top = Math.min(top, Math.floor(remaining / ny));
          // Vertical constraints were already applied to minX / maxX.
          if (bottom > top) break;
          // Only planes touching or crossing the remaining rectangle need exact per-column clipping.
          if (ny !== 0 && nx * (nx >= 0 ? left : right) + ny * (ny > 0 ? bottom : top) <= limit) {
            blockPlanes[active++] = plane;
          }
        }
        if (bottom > top) continue;
        const minDy = Math.max(0, bottom - goal.y, goal.y - top);
        const minDySq = minDy * minDy;
        for (let x = near; sign < 0 ? x >= far : x <= far; x += sign) {
          const dx = Math.abs(x - goal.x), dxSq = dx * dx;
          if (dxSq + minDySq > bestSq) break;
          const height = spans?.[Math.abs(x)] ?? isqrt(speed * speed - x * x);
          let min = Math.max(bottom, -height), max = Math.min(top, height);
          for (let i = 0; i < active && min <= max; i++) {
            const { nx, ny, offset } = blockPlanes[i]!;
            const remaining = offset - slack - nx * x;
            if (ny > 0) min = Math.max(min, Math.ceil(remaining / ny));
            else max = Math.min(max, Math.floor(remaining / ny));
          }
          if (min > max) continue;
          const y = Math.max(min, Math.min(goal.y, max));
          if (feasibilityOnly) {
            this.witness.x = x; this.witness.y = y;
            return this.witness;
          }
          const dy = goal.y - y, sq = dxSq + dy * dy;
          // Preserve the original order for equal distances: smallest |dx|, then smallest x.
          if (sq < bestSq || (sq === bestSq && (dx < bestDx || (dx === bestDx && x < bestX)))) {
            bestSq = sq; bestDx = dx; bestX = x; bestY = y;
          }
        }
      }
    }
    return bestDx === Infinity ? undefined : { x: bestX, y: bestY };
  }
}

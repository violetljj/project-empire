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

export class OrcaSolver {
  private snapshot?: ReadonlyMap<number, OrcaAgent>;
  private maxSpeed = 0;
  private maxRadius = 0;
  private readonly circles = new Map<number, Int32Array>();
  private readonly planes: HalfPlane[] = [];
  private readonly blockPlanes: HalfPlane[] = [];
  private readonly witness: Vec2i = { x: 0, y: 0 };
  private readonly stopped = new WeakMap<OrcaAgent, StoppedSolution>();

  /** Call explicitly when recycling a snapshot Map across ticks. */
  beginFrame(agents: ReadonlyMap<number, OrcaAgent>, maxSpeed?: number, maxRadius?: number): void {
    this.snapshot = agents;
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

  solve(a: OrcaAgent, preferred: Vec2i, spatial: Pick<SpatialHashGrid, 'queryRadius'>, agents: ReadonlyMap<number, OrcaAgent>): Vec2i {
    if (!a.moving || a.speed <= 0) return { x: 0, y: 0 };
    if (agents !== this.snapshot) this.beginFrame(agents);
    const queryRadius = a.radius + this.maxRadius + MARGIN + HORIZON * (a.speed + this.maxSpeed);
    const goal = speedLimit(preferred, a.speed);
    const planes = this.planes;
    let count = 0;
    let minSlack = 0, maxSlack = 0;
    let constrained = false;
    let sidestep = false;
    for (const id of spatial.queryRadius(a.x, a.y, queryRadius)) {
      const b = agents.get(id);
      if (!b || b.id === a.id || b.layer !== a.layer) continue;
      const px = b.x - a.x;
      const py = b.y - a.y;
      const distanceSq = px * px + py * py;
      const radius = a.radius + b.radius + MARGIN;
      const reach = radius + HORIZON * (a.speed + (b.moving ? b.speed : 0));
      if (distanceSq > reach * reach) continue;
      const plane = planes[count] ?? (planes[count] = { nx: 0, ny: 0, offset: 0 });
      count++;
      pairPlane(plane, a, b, px, py, distanceSq);
      maxSlack = Math.max(maxSlack, plane.offset);
      // Outside the velocity disc's bounding square no candidate can satisfy this plane.
      minSlack = Math.max(minSlack, plane.offset - a.speed * (Math.abs(plane.nx) + Math.abs(plane.ny)));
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
    if (!minSlack) {
      const feasible = this.closestVelocity(desired, speed, spans, planes, 0, false, count);
      if (feasible) return feasible;
    }

    // Spawn overlaps or overconstrained crowds can make the intersection empty.
    // Relax every unit normal by the same velocity until the smallest integer
    // maximum violation is feasible, then minimize distance to desired velocity.
    let high = Math.ceil(maxSlack / Q);
    let low = Math.max(1, Math.ceil(minSlack / Q));
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      if (this.closestVelocity(desired, speed, spans, planes, mid * Q, true, count)) high = mid;
      else low = mid + 1;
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
    let minX = -speed, maxX = speed;
    for (let i = 0; i < count; i++) {
      const { nx, ny, offset } = planes[i]!;
      // Even y = +/- speed cannot satisfy this plane outside its projected x range.
      const remaining = offset - slack - Math.abs(ny) * speed;
      if (nx > 0) minX = Math.max(minX, Math.ceil(remaining / nx));
      else if (nx < 0) maxX = Math.min(maxX, Math.floor(remaining / nx));
      else if (remaining > 0) return;
      if (minX > maxX) return;
    }
    let bestX = 0, bestY = 0;
    let bestSq = Number.MAX_SAFE_INTEGER;
    let bestDx = Infinity;
    const blockPlanes = this.blockPlanes;
    const maxDistanceX = Math.max(goal.x - minX, maxX - goal.x);
    for (let d = 0; d <= maxDistanceX && d * d <= bestSq; d += COLUMN_BLOCK) {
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
        let bottom = -span, top = span, active = 0;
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
          if (sq < bestSq || (sq === bestSq && bestDx !== Infinity && (dx < bestDx || (dx === bestDx && x < bestX)))) {
            bestSq = sq; bestDx = dx; bestX = x; bestY = y;
          }
        }
      }
    }
    return bestDx === Infinity ? undefined : { x: bestX, y: bestY };
  }
}

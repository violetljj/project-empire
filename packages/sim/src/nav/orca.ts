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

const Q = 1024;
const HORIZON = 6;
const MARGIN = 2;
const compass = [
  [Q, 0], [724, 724], [0, Q], [-724, 724],
  [-Q, 0], [-724, -724], [0, -Q], [724, -724],
] as const;

function pairPlane(a: OrcaAgent, b: OrcaAgent, px: number, py: number, distanceSq: number): HalfPlane {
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
  return { nx, ny, offset: nx * a.vx + ny * a.vy + share };
}

function speedLimit(v: Vec2i, speed: number): Vec2i {
  const squared = v.x * v.x + v.y * v.y;
  if (squared <= speed * speed) return v;
  const floor = isqrt(squared);
  const length = floor * floor === squared ? floor : floor + 1;
  return { x: Math.trunc(v.x * speed / length), y: Math.trunc(v.y * speed / length) };
}

const COLUMN_BLOCK = 32;

/** Bound all feasible integer y at columns [left, right]. For a single column the bound is exact. */
function clipColumns(
  min: number, max: number, left: number, right: number, planes: readonly HalfPlane[], slack: number,
): { min: number; max: number } | undefined {
  for (const { nx, ny, offset } of planes) {
    // The most favourable x for this plane gives a necessary bound throughout the block.
    const remaining = offset - slack - nx * (nx >= 0 ? right : left);
    if (ny > 0) min = Math.max(min, Math.ceil(remaining / ny));
    else if (ny < 0) max = Math.min(max, Math.floor(remaining / ny));
    else if (remaining > 0) return;
    if (min > max) return;
  }
  return { min, max };
}

export class OrcaSolver {
  private snapshot?: ReadonlyMap<number, OrcaAgent>;
  private maxSpeed = 0;
  private maxRadius = 0;
  private readonly circles = new Map<number, Int32Array>();

  /** Call explicitly when recycling a snapshot Map across ticks. */
  beginFrame(agents: ReadonlyMap<number, OrcaAgent>): void {
    this.snapshot = agents;
    this.maxSpeed = 0;
    this.maxRadius = 0;
    // Both reductions are order independent. Candidate solutions use sorted IDs.
    for (const agent of agents.values()) {
      this.maxSpeed = Math.max(this.maxSpeed, agent.speed);
      this.maxRadius = Math.max(this.maxRadius, agent.radius);
    }
  }

  solve(a: OrcaAgent, preferred: Vec2i, spatial: SpatialHashGrid, agents: ReadonlyMap<number, OrcaAgent>): Vec2i {
    if (!a.moving || a.speed <= 0) return { x: 0, y: 0 };
    if (agents !== this.snapshot) this.beginFrame(agents);
    const queryRadius = a.radius + this.maxRadius + MARGIN + HORIZON * (a.speed + this.maxSpeed);
    const goal = speedLimit(preferred, a.speed);
    const planes: HalfPlane[] = [];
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
      const plane = pairPlane(a, b, px, py, distanceSq);
      planes.push(plane);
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
    const spans = this.circleSpans(a.speed);
    const feasible = this.closestVelocity(desired, a.speed, spans, planes, 0);
    if (feasible) return feasible;

    // Spawn overlaps or overconstrained crowds can make the intersection empty.
    // Relax every unit normal by the same velocity until the smallest integer
    // maximum violation is feasible, then minimize distance to desired velocity.
    let high = 0;
    for (const plane of planes) high = Math.max(high, Math.ceil(plane.offset / Q));
    let low = 1;
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      if (this.closestVelocity(desired, a.speed, spans, planes, mid * Q, true)) high = mid;
      else low = mid + 1;
    }
    return this.closestVelocity(desired, a.speed, spans, planes, low * Q) ?? { x: 0, y: 0 };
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
    feasibilityOnly = false,
  ): Vec2i | undefined {
    let best: Vec2i | undefined;
    let bestSq = Number.MAX_SAFE_INTEGER;
    let bestDx = Infinity;
    for (let d = 0; d <= speed + Math.abs(goal.x) && d * d <= bestSq; d += COLUMN_BLOCK) {
      for (const sign of [-1, 1]) {
        const near = sign < 0 ? goal.x - d : goal.x + d + 1;
        if (Math.abs(near) > speed) continue;
        const far = Math.max(-speed, Math.min(speed, near + sign * (COLUMN_BLOCK - 1)));
        const left = Math.min(near, far), right = Math.max(near, far);
        const center = Math.max(left, Math.min(0, right));
        const span = spans?.[Math.abs(center)] ?? isqrt(speed * speed - center * center);
        const block = clipColumns(-span, span, left, right, planes, slack);
        if (!block) continue;
        const minDy = Math.max(0, block.min - goal.y, goal.y - block.max);
        const minDySq = minDy * minDy;
        for (let x = near; sign < 0 ? x >= far : x <= far; x += sign) {
          const dx = Math.abs(x - goal.x), dxSq = dx * dx;
          if (dxSq + minDySq > bestSq) break;
          const height = spans?.[Math.abs(x)] ?? isqrt(speed * speed - x * x);
          const column = clipColumns(Math.max(block.min, -height), Math.min(block.max, height), x, x, planes, slack);
          if (!column) continue;
          const y = Math.max(column.min, Math.min(goal.y, column.max));
          if (feasibilityOnly) return { x, y };
          const dy = goal.y - y, sq = dxSq + dy * dy;
          // Preserve the original order for equal distances: smallest |dx|, then smallest x.
          if (sq < bestSq || (sq === bestSq && best && (dx < bestDx || (dx === bestDx && x < best.x)))) {
            bestSq = sq; bestDx = dx; best = { x, y };
          }
        }
      }
    }
    return best;
  }
}

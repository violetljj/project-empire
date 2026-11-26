import type { Vec2i } from '@empire/contracts';
import { cosDegMilli, isqrt, sinDegMilli, type SpatialHashGrid } from '@empire/math';
import type { OrcaAgent } from './orca.js';

interface Motion {
  agent: OrcaAgent;
  // steps * (dx,dy) stays exactly on the already terrain-tested integer segment.
  dx: number;
  dy: number;
  steps: number;
  stride: number;
  edges: Contact[];
}

interface Contact {
  a: Motion;
  b: Motion;
  px: number;
  py: number;
  initialSq: number;
  radiusSq: number;
  queued: boolean;
}

/** Resting bodies yield only to actual penetration. Equal centres get independent,
 * stable directions so a newly spawned group can spread in two dimensions. */
export function restingPush(
  a: OrcaAgent, agents: ReadonlyMap<number, OrcaAgent>, spatial: SpatialHashGrid, maxRadius: number,
): Vec2i | undefined {
  let x = 0, y = 0;
  for (const id of spatial.queryRadius(a.x, a.y, a.radius + maxRadius)) {
    const b = agents.get(id);
    if (!b || a.id === id || a.layer !== b.layer) continue;
    let dx = a.x - b.x, dy = a.y - b.y;
    const squared = dx * dx + dy * dy;
    const diameter = a.radius + b.radius;
    if (squared >= diameter * diameter) continue;
    let distance = isqrt(squared);
    // Leave two milli-tiles for integer rounding when several neighbours share pressure.
    const push = Math.ceil((diameter - distance + 2) / 2);
    if (distance === 0) {
      const angleA = a.id * 137 % 360, angleB = b.id * 137 % 360;
      dx = cosDegMilli(angleA) - cosDegMilli(angleB);
      dy = sinDegMilli(angleA) - sinDegMilli(angleB);
      if (!dx && !dy) dx = a.id < b.id ? 1 : -1;
      distance = isqrt(dx * dx + dy * dy);
    }
    x += Math.sign(dx) * Math.round(Math.abs(dx) * push / distance);
    y += Math.sign(dy) * Math.round(Math.abs(dy) * push / distance);
  }
  if (!x && !y) return;
  const limit = Math.max(1, Math.trunc(a.speed / 2));
  const squared = x * x + y * y;
  if (squared <= limit * limit) return { x, y };
  const length = isqrt(squared - 1) + 1;
  return { x: Math.trunc(x * limit / length), y: Math.trunc(y * limit / length) };
}

function gcd(a: number, b: number): number {
  while (b !== 0) {
    const r = a % b;
    a = b;
    b = r;
  }
  return a;
}

/** Test the closest point along the entire relative motion, including both endpoints. */
function clear(c: Contact, aSteps: number, bSteps: number): boolean {
  const vx = c.b.dx * bSteps - c.a.dx * aSteps;
  const vy = c.b.dy * bSteps - c.a.dy * aSteps;
  const closing = -(c.px * vx + c.py * vy);
  if (closing <= 0) return true;
  // Already intersecting at spawn: the squared distance must never decrease.
  if (c.initialSq <= c.radiusSq) return false;
  const speedSq = vx * vx + vy * vy;
  if (closing >= speedSq) {
    const ex = c.px + vx;
    const ey = c.py + vy;
    return ex * ex + ey * ey >= c.radiusSq;
  }
  const cross = c.px * vy - c.py * vx;
  const left = cross * cross;
  const right = speedSq * c.radiusSq;
  if (Number.isSafeInteger(left) && Number.isSafeInteger(right)) return left >= right;
  return BigInt(cross) ** 2n >= BigInt(speedSq) * BigInt(c.radiusSq);
}

/** The forbidden finite-horizon velocity obstacle is convex. Along one velocity
 * ray with an unsafe upper endpoint, all feasible integer steps precede it. */
function lastClear(c: Contact, varyA: boolean, fixed: number): number {
  const pass = (count: number) => varyA ? clear(c, count, fixed) : clear(c, fixed, count);
  let high = varyA ? c.a.steps : c.b.steps;
  if (pass(high)) return high;
  let low = 0; // callers always supply a fixed motion clear against this parked unit
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    if (pass(mid)) low = mid;
    else high = mid;
  }
  return low;
}

/**
 * Reconcile ORCA outputs *after* terrain sliding. Slowing one actor can affect a
 * follower, so revisit only incident swept pairs. Every repair removes at least
 * one integer step, and zero motion is feasible for every pair.
 */
export function resolveContacts(
  agents: ReadonlyMap<number, OrcaAgent>, velocities: Map<number, Vec2i>, spatial: SpatialHashGrid,
): void {
  const motions = new Map<number, Motion>();
  const active: Motion[] = [];
  let maxRadius = 0;
  let maxTravel = 0;
  for (const id of Array.from(agents.keys()).sort((a, b) => a - b)) {
    const agent = agents.get(id)!;
    const v = velocities.get(id);
    const vx = v?.x ?? 0;
    const vy = v?.y ?? 0;
    const steps = gcd(Math.abs(vx), Math.abs(vy));
    const dx = steps ? vx / steps : 0;
    const dy = steps ? vy / steps : 0;
    const motion = { agent, dx, dy, steps, stride: Math.abs(dx) + Math.abs(dy), edges: [] };
    motions.set(id, motion);
    maxRadius = Math.max(maxRadius, agent.radius);
    maxTravel = Math.max(maxTravel, motion.stride * steps);
    if (steps) active.push(motion);
  }

  const queue: Contact[] = [];
  for (const a of active) {
    const p = a.agent;
    const ownTravel = a.stride * a.steps;
    for (const id of spatial.queryRadius(p.x, p.y, p.radius + maxRadius + ownTravel + maxTravel)) {
      const b = motions.get(id);
      if (!b || id === p.id || (b.steps > 0 && id < p.id) || b.agent.layer !== p.layer) continue;
      const px = b.agent.x - p.x;
      const py = b.agent.y - p.y;
      const radius = p.radius + b.agent.radius;
      const reach = radius + ownTravel + b.steps * b.stride;
      const initialSq = px * px + py * py;
      if (initialSq > reach * reach) continue;
      // Resting pushes must transmit pressure through a packed line. Marching
      // units still treat both walkers and resting neighbours as swept obstacles.
      if (!p.moving && !b.agent.moving) continue;
      if (px * a.dx + py * a.dy <= 0 && px * b.dx + py * b.dy >= 0) continue;
      const c: Contact = { a, b, px, py, initialSq, radiusSq: radius * radius, queued: false };
      a.edges.push(c);
      b.edges.push(c);
      if (!clear(c, a.steps, b.steps)) {
        c.queued = true;
        queue.push(c);
      }
    }
  }

  const shorten = (m: Motion, count: number, repaired: Contact) => {
    if (m.steps === count) return;
    m.steps = count;
    velocities.set(m.agent.id, count ? { x: count * m.dx, y: count * m.dy } : { x: 0, y: 0 });
    for (const edge of m.edges) {
      if (edge !== repaired && !edge.queued) {
        edge.queued = true;
        queue.push(edge);
      }
    }
  };

  for (let i = 0; i < queue.length; i++) {
    const c = queue[i]!;
    c.queued = false;
    if (clear(c, c.a.steps, c.b.steps)) continue;
    // Try both right-of-way choices. Preserve the most total L1 travel, so a
    // follower normally brakes while the lead unit is free to clear the gate.
    const aFirst = lastClear(c, true, 0);
    const bAfterA = lastClear(c, false, aFirst);
    const bFirst = lastClear(c, false, 0);
    const aAfterB = lastClear(c, true, bFirst);
    const preferA = aFirst * c.a.stride + bAfterA * c.b.stride
      >= aAfterB * c.a.stride + bFirst * c.b.stride;
    shorten(c.a, preferA ? aFirst : aAfterB, c);
    shorten(c.b, preferA ? bAfterA : bFirst, c);
  }
}

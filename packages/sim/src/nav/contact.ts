import type { Vec2i } from '@empire/contracts';
import { cosDegMilli, isqrt, sinDegMilli } from '@empire/math';
import { queryNeighbors, type ContactNeighbors, type NeighborIndex, type OrcaAgent } from './orca.js';

interface Motion {
  id: number;
  agent: OrcaAgent;
  // steps * (dx,dy) stays exactly on the already terrain-tested integer segment.
  dx: number;
  dy: number;
  steps: number;
  initialSteps: number;
  stride: number;
  edgeCount: number;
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
  a: OrcaAgent, agents: ReadonlyMap<number, OrcaAgent>, spatial: NeighborIndex, maxRadius: number, scratch: number[] = [],
): Vec2i | undefined {
  let x = 0, y = 0;
  for (const id of queryNeighbors(spatial, a.x, a.y, a.radius + maxRadius, scratch)) {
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
  let high = varyA ? c.a.steps : c.b.steps;
  if (varyA ? clear(c, high, fixed) : clear(c, fixed, high)) return high;
  let low = 0; // callers always supply a fixed motion clear against this parked unit
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    if (varyA ? clear(c, mid, fixed) : clear(c, fixed, mid)) low = mid;
    else high = mid;
  }
  return low;
}

class ContactWorkspace {
  // Typical match IDs fit directly; keep modded / long-running IDs sparse.
  readonly local: (Motion | undefined)[] = [];
  readonly distant = new Map<number, Motion>();
  readonly frame: Motion[] = [];
  readonly active: Motion[] = [];
  readonly pairs: Contact[] = [];
  readonly queue: Contact[] = [];
  readonly neighbors: number[] = [];
}

const workspaces = new WeakMap<ReadonlyMap<number, OrcaAgent>, ContactWorkspace>();

function shorten(m: Motion, count: number, repaired: Contact, queue: Contact[]): void {
  if (m.steps === count) return;
  m.steps = count;
  for (let i = 0; i < m.edgeCount; i++) {
    const edge = m.edges[i]!;
    if (edge !== repaired && !edge.queued) {
      edge.queued = true;
      queue.push(edge);
    }
  }
}

/**
 * Reconcile ORCA outputs *after* terrain sliding. Slowing one actor can affect a
 * follower, so revisit only incident swept pairs. Every repair removes at least
 * one integer step, and zero motion is feasible for every pair.
 */
export function resolveContacts(
  agents: ReadonlyMap<number, OrcaAgent>, velocities: Map<number, Vec2i>, spatial: NeighborIndex,
  knownRadius?: number, earlierNeighbors?: (id: number) => ContactNeighbors | undefined,
): void {
  let work = workspaces.get(agents);
  if (!work) workspaces.set(agents, work = new ContactWorkspace());
  const { local, distant, frame, active, queue, pairs } = work;
  active.length = queue.length = 0;
  let maxTravel = 0, maxRadius = knownRadius ?? 0, count = 0;
  let ordered = true, changed = frame.length !== agents.size;
  for (const agent of agents.values()) {
    const id = agent.id;
    let m = frame[count++];
    if (!m) {
      m = { id, agent, dx: 0, dy: 0, steps: 0, initialSteps: 0, stride: 0, edgeCount: 0, edges: [] };
      frame.push(m);
    }
    if (m.id !== id) changed = true;
    m.id = id;
    m.agent = agent;
    m.edgeCount = 0;
    if (knownRadius === undefined) maxRadius = Math.max(maxRadius, agent.radius);
    const v = velocities.get(id);
    if (!v || (!v.x && !v.y)) {
      m.dx = m.dy = m.steps = m.stride = 0;
      continue;
    }
    const vx = v.x, vy = v.y;
    const steps = gcd(Math.abs(vx), Math.abs(vy));
    m.steps = m.initialSteps = steps;
    m.dx = vx / steps; m.dy = vy / steps;
    m.stride = Math.abs(m.dx) + Math.abs(m.dy);
    maxTravel = Math.max(maxTravel, Math.abs(vx) + Math.abs(vy));
    if (active.length && id < active[active.length - 1]!.id) ordered = false;
    active.push(m);
  }
  if (changed) {
    frame.length = count;
    local.length = 0;
    distant.clear();
    for (const m of frame) {
      if (m.id >= 0 && m.id < 65536) local[m.id] = m;
      else distant.set(m.id, m);
    }
  }
  if (!active.length) return;
  if (!ordered) active.sort((a, b) => a.id - b.id);

  let pairCount = 0;
  for (const a of active) {
    const p = a.agent;
    const ownTravel = a.stride * a.steps;
    const radius = p.radius + maxRadius + ownTravel + maxTravel;
    const earlier = earlierNeighbors?.(p.id);
    const neighbors = earlier && earlier.radius >= radius
      ? earlier.ids : queryNeighbors(spatial, p.x, p.y, radius, work.neighbors);
    for (const id of neighbors) {
      const b = local[id] ?? distant.get(id);
      if (!b || id === p.id || (b.steps > 0 && id < p.id) || b.agent.layer !== p.layer) continue;
      const other = b.agent;
      const px = other.x - p.x;
      const py = other.y - p.y;
      const radius = p.radius + other.radius;
      const reach = radius + ownTravel + b.steps * b.stride;
      const initialSq = px * px + py * py;
      if (initialSq > reach * reach) continue;
      // A guard stepping aside still sweeps its full disc against other guards.
      if (px * a.dx + py * a.dy <= 0 && px * b.dx + py * b.dy >= 0) continue;
      let c = pairs[pairCount++];
      if (c) {
        c.a = a; c.b = b; c.px = px; c.py = py; c.initialSq = initialSq; c.radiusSq = radius * radius;
      } else {
        c = { a, b, px, py, initialSq, radiusSq: radius * radius, queued: false };
        pairs.push(c);
      }
      a.edges[a.edgeCount++] = c;
      if (b.steps) b.edges[b.edgeCount++] = c;
      if (!clear(c, a.steps, b.steps)) {
        c.queued = true;
        queue.push(c);
      }
    }
  }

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
    shorten(c.a, preferA ? aFirst : aAfterB, c, queue);
    shorten(c.b, preferA ? bAfterA : bFirst, c, queue);
  }
  for (const m of active) {
    if (m.steps !== m.initialSteps) {
      velocities.set(m.id, m.steps ? { x: m.steps * m.dx, y: m.steps * m.dy } : { x: 0, y: 0 });
    }
  }
}

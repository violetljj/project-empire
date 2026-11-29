import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { clearSweep } from './clearance.js';
import type { MarchOrder } from './march.js';
import type { NavGrid } from './nav-grid.js';

interface Entry {
  id: number;
  position: Vec2i;
  route: Vec2i[];
  order: MarchOrder;
}

export interface ChokePassage {
  axis: 'x' | 'y';
  entrance: number;
  exit: number;
  middle: number;
  width: number;
  sign: number;
  key: string;
}

interface Lane {
  gate: ChokePassage;
  members: Entry[];
}

interface RouteScan {
  revision: number;
  route: Vec2i[];
  left: number; right: number; top: number; bottom: number;
  gate?: ChokePassage;
}

const MAX_WIDTH = 3;
const PRESSURE_PER_TILE = 20;

/** Find the first enclosed cross-section actually traversed by a route. */
export class ChokeTraffic {
  private readonly routes = new WeakMap<MarchOrder, RouteScan>();
  private readonly peaks = new WeakMap<MarchOrder['group'], Map<string, number>>();
  private readonly guides = new Map<number, Vec2i>();

  constructor(private readonly nav: NavGrid) {}

  guide(id: number): Vec2i | undefined {
    return this.guides.get(id);
  }

  queuedPassage(order: MarchOrder, position: Vec2i): ChokePassage | undefined {
    const scan = this.routes.get(order);
    const gate = scan?.gate;
    if (!gate || scan.revision !== this.nav.revision || gate.sign * (position[gate.axis] - gate.exit) >= 0) return;
    if ((this.peaks.get(order.group)?.get(gate.key) ?? 0) > gate.width * PRESSURE_PER_TILE) return gate;
  }

  /** Opposite directions retain disjoint lanes across a long enclosed aisle.
   * Look through the exit where possible so a whole column never queues at
   * the exact same entrance waypoint. Short gates retain deployment's width. */
  private guideLane(entry: Entry, gate: ChokePassage): void {
    const p = entry.order.profile;
    const length = Math.abs(gate.exit - gate.entrance);
    if (length < 3 * MILLI_TILE || gate.width < 2 || 4 * p.radius + 80 > gate.width * MILLI_TILE) return;
    const across = gate.axis === 'x' ? 'y' : 'x';
    const sign = gate.sign;
    const depth = sign * (gate.entrance - entry.position[gate.axis]);
    if (depth < -length) {
      // The lane and the original tile path can use opposite halves of the
      // opening. Retire bypassed portal centres once their onward leg is clear.
      const head = entry.route[0]!;
      if (sign * (head[gate.axis] - gate.exit) <= 0) {
        const next = entry.route.findIndex((pt, i) => i > 0 && sign * (pt[gate.axis] - gate.exit) >= 0 &&
          clearSweep(this.nav, entry.position, pt, p));
        if (next > 0) entry.route.splice(0, next);
      }
      this.routes.delete(entry.order);
      return;
    }
    if (depth > 3 * MILLI_TILE) return;
    const side = gate.axis === 'x' ? sign : -sign;
    const middle = gate.middle + side * Math.trunc(gate.width * MILLI_TILE / 4);
    const point = (along: number) => gate.axis === 'x' ? { x: along, y: middle } : { x: middle, y: along };
    // Join the lane before the wall. Already in the passage, realign over a
    // short distance, not by cutting from one wall to the other over its length.
    const ahead = entry.position[gate.axis] + sign * MILLI_TILE;
    const merge = Math.abs(entry.position[across] - middle) > 80;
    const end = gate.exit + sign * (p.radius + 300);
    const aim = point(merge && (end - ahead) * sign > 0 ? ahead : end);
    if (clearSweep(this.nav, entry.position, aim, p)) this.guides.set(entry.id, aim);
    else if (depth > 0) {
      const entrance = point(gate.entrance - sign * (p.radius + 100));
      if (clearSweep(this.nav, entry.position, entrance, p)) this.guides.set(entry.id, entrance);
    }
  }

  private section(entry: Entry, x: number, y: number, axis: 'x' | 'y', sign: number, scan: RouteScan): ChokePassage | undefined {
    const { mask, team } = entry.order.profile;
    const along = axis === 'x' ? x : y;
    const across = axis === 'x' ? y : x;
    const open = (a: number, b: number) => {
      const tx = axis === 'x' ? a : b, ty = axis === 'x' ? b : a;
      scan.left = Math.min(scan.left, tx); scan.right = Math.max(scan.right, tx);
      scan.top = Math.min(scan.top, ty); scan.bottom = Math.max(scan.bottom, ty);
      return this.nav.isWalkable(tx, ty, mask, team);
    };
    let lo = across;
    let hi = across;
    while (across - lo < MAX_WIDTH && open(along, lo - 1)) lo--;
    if (across - lo >= MAX_WIDTH) return;
    while (hi - lo < MAX_WIDTH && open(along, hi + 1)) hi++;
    const width = hi - lo + 1;
    if (width > MAX_WIDTH) return;
    const same = (a: number) => {
      if (open(a, lo - 1) || open(a, hi + 1)) return false;
      for (let b = lo; b <= hi; b++) if (!open(a, b)) return false;
      return true;
    };
    let first = along;
    let last = along;
    while (same(first - 1)) first--;
    while (same(last + 1)) last++;
    const entrance = (sign > 0 ? first : last + 1) * MILLI_TILE;
    const exit = (sign > 0 ? last + 1 : first) * MILLI_TILE;
    const middle = (lo + hi + 1) * (MILLI_TILE / 2);
    // An order ending inside the opening must be able to take up its berth.
    if (sign * (entry.order.goal[axis] - exit) < 0) return;
    return { axis, sign, entrance, exit, middle, width, key: [axis, sign, entrance, exit, lo, hi].join('/') };
  }

  private locate(entry: Entry, scan: RouteScan): ChokePassage | undefined {
    let from = entry.position;
    const sample = MILLI_TILE / 2;
    for (const to of entry.route) {
      const dx = to.x - from.x;
      const dy = to.y - from.y;
      const steps = Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / sample);
      for (let i = 1; i <= steps; i++) {
        const x = milliToTile(from.x + Math.trunc(dx * i / steps));
        const y = milliToTile(from.y + Math.trunc(dy * i / steps));
        // A diagonal approach can enter a gate almost parallel to its wall.
        if (dx) {
          const gate = this.section(entry, x, y, 'x', Math.sign(dx), scan);
          if (gate) return gate;
        }
        if (dy) {
          const gate = this.section(entry, x, y, 'y', Math.sign(dy), scan);
          if (gate) return gate;
        }
      }
      from = to;
    }
  }

  schedule(entries: readonly Entry[]): Set<number> {
    const held = new Set<number>();
    this.guides.clear();
    const batches = new Map<MarchOrder['group'], Map<string, Lane>>();
    for (const e of entries) {
      if (!e.route.length) continue;
      let memo = this.routes.get(e.order);
      if (!memo || (memo.revision !== this.nav.revision && (memo.route !== e.route ||
          this.nav.areaRevision(memo.left * MILLI_TILE, memo.top * MILLI_TILE,
            memo.right * MILLI_TILE, memo.bottom * MILLI_TILE) > memo.revision))) {
        const x = milliToTile(e.position.x), y = milliToTile(e.position.y);
        memo = { revision: this.nav.revision, route: e.route, left: x, right: x, top: y, bottom: y };
        memo.gate = this.locate(e, memo);
        this.routes.set(e.order, memo);
      } else memo.revision = this.nav.revision;
      const gate = memo.gate;
      if (!gate) continue;
      this.guideLane(e, gate);
      if (!e.order.shared || entries.length <= PRESSURE_PER_TILE) continue;
      const lanes = batches.get(e.order.group) ?? new Map<string, Lane>();
      const lane = lanes.get(gate.key) ?? { gate, members: [] };
      lane.members.push(e);
      lanes.set(gate.key, lane);
      batches.set(e.order.group, lanes);
    }
    for (const [group, lanes] of batches) {
      const history = this.peaks.get(group) ?? new Map<string, number>();
      this.peaks.set(group, history);
      for (const [key, { gate, members }] of lanes) {
        const peak = Math.max(history.get(key) ?? 0, members.length);
        history.set(key, peak);
        if (peak <= gate.width * PRESSURE_PER_TILE) continue;
        const side = gate.axis === 'x' ? 'y' : 'x';
        const pending: Array<{ id: number; distanceSq: number }> = [];
        let atEntrance = 0;
        let spacing = 0;
        for (const e of members) {
          spacing = Math.max(spacing, 2 * e.order.profile.radius + 90);
          const depth = gate.sign * (gate.entrance - e.position[gate.axis]);
          if (depth <= 0) {
            if (-depth < 2 * e.order.profile.radius) atEntrance++;
            continue;
          }
          const offset = e.position[side] - gate.middle;
          const distanceSq = depth * depth + offset * offset;
          pending.push({ id: e.id, distanceSq });
        }
        pending.sort((a, b) => a.distanceSq - b.distanceSq || a.id - b.id);
        for (let i = 0; i < pending.length; i++) {
          const candidate = pending[i]!;
          // Admit only as many approach rows as physically fit between this unit
          // and the entrance. The rest remain solid, behind the advancing rows.
          const row = Math.floor((i + atEntrance) / gate.width);
          if (row > 0 && (row * spacing) ** 2 > candidate.distanceSq) held.add(candidate.id);
        }
      }
    }
    return held;
  }
}

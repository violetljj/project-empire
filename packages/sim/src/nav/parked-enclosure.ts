import type { Vec2i } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { clearSweep, type TravelProfile } from './clearance.js';
import type { NavGrid } from './nav-grid.js';
import type { ParkedWorkspace } from './parked-workspace.js';

const RADIUS = 28;
const SIDE = 2 * RADIUS + 1;
const CENTER = RADIUS * SIDE + RADIUS;
const OFFSETS = [-1, 1, -SIDE, SIDE, -SIDE - 1, -SIDE + 1, SIDE - 1, SIDE + 1];

/** The fine search grows backwards from the goal. Before it floods an open
 * field, check whether any of its possible start nodes can even leave a small
 * pocket. Ignoring edge collisions deliberately *adds* possible connections. */
export class StartEnclosure {
  private readonly seen = new Uint32Array(SIDE * SIDE);
  private readonly stack = new Uint16Array(SIDE * SIDE);
  private stamp = 0;
  private count = 0;
  private readonly point = { x: 0, y: 0 };

  sealed(nav: NavGrid, work: ParkedWorkspace, profile: TravelProfile, x0: number, y0: number,
         targetX: number, targetY: number, width: number, height: number, step: number, goal: Vec2i): boolean {
    if (++this.stamp > 0xffffffff) { this.seen.fill(0); this.stamp = 1; }
    this.count = 0;
    // These are exactly the indices considered by the goal-side stopping rule.
    for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) {
      this.stack[this.count++] = CENTER + x + SIDE * y;
      this.seen[CENTER + x + SIDE * y] = this.stamp;
    }
    // A small pocket has few free centres. In a large room stop as soon as a
    // route might lead out, or the proof's own work allowance is spent.
    for (let visited = 0; this.count; visited++) {
      if (visited === 512) return false;
      const pos = this.stack[--this.count]!;
      const localX = pos % SIDE, localY = Math.floor(pos / SIDE);
      const x = targetX + localX - RADIUS, y = targetY + localY - RADIUS;
      if (x < 0 || x >= width || y < 0 || y >= height) continue;
      const p = this.point;
      p.x = x0 + x * step; p.y = y0 + y * step;
      const key = milliToTile(p.y) * nav.width + milliToTile(p.x);
      const bucket = work.bucket(key);
      let blocked = false;
      if (bucket) for (const disc of bucket) {
        const dx = p.x - disc.x, dy = p.y - disc.y;
        // An overlapping start may escape monotonically, but can never move
        // closer than its starting distance. Otherwise it must stay outside.
        if (dx * dx + dy * dy < disc.reachableRadiusSq) { blocked = true; break; }
      }
      if (blocked || !clearSweep(nav, p, p, profile)) continue;
      if ((p.x === goal.x && p.y === goal.y) || !localX || !localY ||
          localX === SIDE - 1 || localY === SIDE - 1) return false;
      for (const delta of OFFSETS) {
        const next = pos + delta;
        if (this.seen[next] === this.stamp) continue;
        this.seen[next] = this.stamp;
        this.stack[this.count++] = next;
      }
    }
    return true;
  }
}

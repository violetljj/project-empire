import type { EntityDef, VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';

/** Distances between docking lanes on the observed building and forest grid.
 * A worker cannot unload through the wall of trees separating two close tiles. */
export class HarvestRoutes {
  private width = 0;
  private height = 0;
  private blocked = new Set<number>();
  private fields = new Map<number, Int32Array>();

  observe(width: number, height: number, blocked: Set<number>): void {
    if (this.width === width && this.height === height && blocked.size === this.blocked.size &&
        [...blocked].every(cell => this.blocked.has(cell))) return;
    this.width = width;
    this.height = height;
    this.blocked = blocked;
    this.fields.clear();
  }

  private faces(site: VisibleEntityView, def: EntityDef): number[] {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const left = milliToTile(site.x - w * 500), top = milliToTile(site.y - h * 500);
    const faces: number[] = [];
    const add = (x: number, y: number) => {
      if (x < 0 || y < 0 || x >= this.width || y >= this.height) return;
      const i = y * this.width + x;
      if (!this.blocked.has(i)) faces.push(i);
    };
    for (let x = left; x < left + w; x++) { add(x, top - 1); add(x, top + h); }
    for (let y = top; y < top + h; y++) { add(left - 1, y); add(left + w, y); }
    return faces;
  }

  distance(depot: VisibleEntityView, depotDef: EntityDef, tree: VisibleEntityView, treeDef: EntityDef): number {
    let field = this.fields.get(depot.id);
    if (!field) {
      const size = this.width * this.height;
      const steps = new Int32Array(size).fill(-1), queue = new Int32Array(size);
      let read = 0, write = 0;
      for (const face of this.faces(depot, depotDef)) { steps[face] = 0; queue[write++] = face; }
      const visit = (i: number, depth: number) => {
        if (steps[i] !== -1 || this.blocked.has(i)) return;
        steps[i] = depth;
        queue[write++] = i;
      };
      while (read < write) {
        const i = queue[read++]!, depth = steps[i]! + 1, x = i % this.width;
        if (x > 0) visit(i - 1, depth);
        if (x + 1 < this.width) visit(i + 1, depth);
        if (i >= this.width) visit(i - this.width, depth);
        if (i + this.width < size) visit(i + this.width, depth);
      }
      this.fields.set(depot.id, steps);
      field = steps;
    }
    let best = Infinity;
    for (const face of this.faces(tree, treeDef)) {
      const n = field[face]!;
      if (n >= 0 && n < best) best = n;
    }
    // Four-neighbour steps overestimate diagonal walks. Scale the lane
    // estimate before comparing it with the direct physical lower bound.
    return Math.max(0, best * 800 - 350);
  }
}

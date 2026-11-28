import type { EntityDef, VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';

// Covers the standard 16-tile work district plus room to walk around its edge.
export const HAUL_RADIUS = 22;
type Blocked = (worldIndex: number) => boolean;

/** Reusable lazy breadth-first distances from any exterior face of one depot.
 * Local indices keep both town buffers compact even on a 224 x 224 map. */
export class HaulField {
  left = 0;
  right = 0;
  top = 0;
  bottom = 0;
  dirty = true;
  clipped = false;
  private stride = 0;
  private worldWidth = 0;
  private worldHeight = 0;
  private read = 0;
  private write = 0;
  private originX = -1;
  private originY = -1;
  private depotWidth = 0;
  private depotHeight = 0;
  private queue: Uint16Array | Uint32Array = new Uint16Array(0);
  private depth: Uint16Array | Uint32Array = new Uint16Array(0);

  constructor(private readonly radius: number) {}

  prepare(depot: VisibleEntityView, def: EntityDef, width: number, height: number, blocked: Blocked): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(depot.x - w * 500), y = milliToTile(depot.y - h * 500);
    if (!this.dirty && x === this.originX && y === this.originY && w === this.depotWidth && h === this.depotHeight) return;
    this.originX = x;
    this.originY = y;
    this.depotWidth = w;
    this.depotHeight = h;
    this.worldWidth = width;
    this.worldHeight = height;
    this.left = Math.max(0, x - this.radius);
    this.top = Math.max(0, y - this.radius);
    this.right = Math.min(width - 1, x + w - 1 + this.radius);
    this.bottom = Math.min(height - 1, y + h - 1 + this.radius);
    this.stride = this.right + 1 - this.left;
    this.clipped = this.left > 0 || this.top > 0 || this.right < width - 1 || this.bottom < height - 1;
    this.read = this.write = 0;
    this.dirty = false;
    const size = this.stride * (this.bottom + 1 - this.top);
    if (size > this.depth.length) {
      const Buffer = size < 65_535 ? Uint16Array : Uint32Array;
      this.depth = new Buffer(size);
      this.queue = new Buffer(size);
    } else this.depth.fill(0, 0, size);
    const seed = (sx: number, sy: number) => {
      if (sx < this.left || sy < this.top || sx > this.right || sy > this.bottom || blocked(sy * width + sx)) return;
      const i = (sy - this.top) * this.stride + sx - this.left;
      this.queue[this.write++] = i;
      this.depth[i] = 1;
    };
    for (let sx = x; sx < x + w; sx++) { seed(sx, y - 1); seed(sx, y + h); }
    for (let sy = y; sy < y + h; sy++) { seed(x - 1, sy); seed(x + w, sy); }
  }

  /** A long dogleg inside the district can be beaten by leaving it. Each
   * bound prices a trip from depot face to outside edge and back to tree face. */
  couldShortenOutside(tree: VisibleEntityView, def: EntityDef, depth: number): boolean {
    if (!this.clipped || depth <= this.radius) return false;
    if (depth === Infinity) return true;
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(tree.x - w * 500), y = milliToTile(tree.y - h * 500);
    const a = this.originX, b = this.originY, aw = this.depotWidth, bh = this.depotHeight;
    const dx = Math.max(0, x - 1 - (a + aw), a - 1 - (x + w));
    const dy = Math.max(0, y - 1 - (b + bh), b - 1 - (y + h));
    const steps = depth - 1;
    return (this.left > 0 && a + x - 2 * this.left + dy < steps) ||
      (this.right + 1 < this.worldWidth && 2 * (this.right + 1) - (a + aw + x + w) + dy < steps) ||
      (this.top > 0 && b + y - 2 * this.top + dx < steps) ||
      (this.bottom + 1 < this.worldHeight && 2 * (this.bottom + 1) - (b + bh + y + h) + dx < steps);
  }

  distance(tree: VisibleEntityView, def: EntityDef, blocked: Blocked): number {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(tree.x - w * 500) - this.left, y = milliToTile(tree.y - h * 500) - this.top;
    const stride = this.stride, rows = this.bottom + 1 - this.top;
    if (x < 0 || y < 0 || x + w > stride || y + h > rows) return Infinity;
    const depth = this.depth, queue = this.queue;
    const first = y * stride + x;
    const nearest = () => {
      if (w === 1 && h === 1 && x > 0 && x + 1 < stride && y > 0 && y + 1 < rows) {
        return Math.min(depth[first - 1] || Infinity, depth[first + 1] || Infinity,
          depth[first - stride] || Infinity, depth[first + stride] || Infinity);
      }
      let best = Infinity;
      for (let dx = 0; dx < w; dx++) {
        if (y > 0) best = Math.min(best, depth[first - stride + dx] || Infinity);
        if (y + h < rows) best = Math.min(best, depth[first + h * stride + dx] || Infinity);
      }
      for (let dy = 0; dy < h; dy++) {
        if (x > 0) best = Math.min(best, depth[first + dy * stride - 1] || Infinity);
        if (x + w < stride) best = Math.min(best, depth[first + dy * stride + w] || Infinity);
      }
      return best;
    };
    const visit = (index: number, world: number, value: number) => {
      if (depth[index] || blocked(world)) return;
      depth[index] = value;
      queue[this.write++] = index;
    };
    let best = nearest();
    while (this.read < this.write && best === Infinity) {
      const end = this.write;
      while (this.read < end) {
        const i = queue[this.read++]!, value = depth[i]! + 1;
        const col = i % stride, row = Math.floor(i / stride);
        const world = (this.top + row) * this.worldWidth + this.left + col;
        if (col > 0) visit(i - 1, world - 1, value);
        if (col + 1 < stride) visit(i + 1, world + 1, value);
        if (row > 0) visit(i - stride, world - this.worldWidth, value);
        if (row + 1 < rows) visit(i + stride, world + this.worldWidth, value);
      }
      best = nearest();
    }
    return best;
  }
}

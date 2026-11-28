import type { EntityDef, PlayerView, Vec2i } from '@empire/contracts';
import { milliToTile } from '@empire/math';

const discs: number[][] = [];
const noRows: number[] = [];

// The half-width of each horizontal span in the integer circle.
function disc(radius: number): number[] {
  if (radius < 0) return noRows;
  if (discs[radius]) return discs[radius]!;
  const rows: number[] = [];
  let x = radius;
  for (let y = 0; y <= radius; y++) {
    while (x * x + y * y > radius * radius) x--;
    rows.push(x);
  }
  return discs[radius] = rows;
}

function span(bits: Uint32Array, row: number, left: number, right: number): void {
  if (right < left) return;
  const first = row + (left >>> 5), last = row + (right >>> 5);
  const from = -1 << (left & 31), to = 0xffffffff >>> (31 - (right & 31));
  if (first === last) {
    bits[first] = bits[first]! | (from & to);
  } else {
    bits[first] = bits[first]! | from;
    for (let word = first + 1; word < last; word++) bits[word] = 0xffffffff;
    bits[last] = bits[last]! | to;
  }
}

/** One raster per seat and decision. The three bits answer different questions:
 * normal sight for exploration, an inner rim for disproving contacts, and
 * conservative mobile sight for resource reports between fog refreshes. */
export class SightGrid {
  private full = new Uint32Array(0);
  private inner = new Uint32Array(0);
  private conservative = new Uint32Array(0);
  private width = 0;
  private height = 0;
  private stride = 0;
  private stale = false;

  observe(view: PlayerView, defs: ReadonlyMap<string, EntityDef>): this {
    this.width = view.mapWidth;
    this.height = view.mapHeight;
    this.stride = Math.ceil(this.width / 32);
    this.stale = view.tick > 0 && view.tick % 2 === 0;
    const size = this.stride * this.height;
    if (this.full.length !== size) {
      this.full = new Uint32Array(size);
      this.inner = new Uint32Array(size);
      this.conservative = new Uint32Array(size);
    } else {
      this.full.fill(0);
      this.inner.fill(0);
      if (this.stale) this.conservative.fill(0);
    }
    for (const eye of view.ownEntities) {
      const def = defs.get(eye.defId);
      if (!def || def.visionRadiusTiles <= 0 || eye.action === 'dead') continue;
      const r = def.visionRadiusTiles;
      const x = milliToTile(eye.x), y = milliToTile(eye.y);
      const full = disc(r), inner = r > 1 ? disc(r - 1) : noRows;
      const resource = this.stale && (def.locomotion || def.tags.includes('herdable')) ? disc(r - 2) : full;
      const last = Math.min(this.height - 1, y + r);
      for (let row = Math.max(0, y - r); row <= last; row++) {
        const dy = Math.abs(row - y), offset = row * this.stride;
        const half = full[dy]!;
        const left = Math.max(0, x - half), right = Math.min(this.width - 1, x + half);
        if (left > right) continue;
        span(this.full, offset, left, right);
        const rim = inner[dy];
        if (rim !== undefined) span(this.inner, offset, Math.max(0, x - rim), Math.min(this.width - 1, x + rim));
        if (this.stale) {
          const reach = resource[dy];
          if (reach === half) span(this.conservative, offset, left, right);
          else if (reach !== undefined) span(this.conservative, offset, Math.max(0, x - reach), Math.min(this.width - 1, x + reach));
        }
      }
    }
    return this;
  }

  private contains(bits: Uint32Array, point: Vec2i): boolean {
    const x = milliToTile(point.x), y = milliToTile(point.y);
    return x >= 0 && x < this.width && y >= 0 && y < this.height &&
      (bits[y * this.stride + (x >>> 5)]! & (1 << (x & 31))) !== 0;
  }

  sees(point: Vec2i): boolean { return this.contains(this.stale ? this.conservative : this.full, point); }
  seesInner(point: Vec2i): boolean { return this.contains(this.inner, point); }
  seesSector(point: Vec2i): boolean { return this.contains(this.full, point); }
}

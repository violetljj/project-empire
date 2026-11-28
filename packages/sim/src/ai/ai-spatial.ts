import { MILLI_TILE, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

const CELL = 8 * MILLI_TILE;
// A row stride in buckets, well beyond the largest supported map.
const STRIDE = 65536;
type Group = 'own' | 'enemies' | 'resources' | 'buildings' | 'workers' | 'army' | 'defenses';

/** Integer, circular queries on the observations supplied by this seat. */
export class SpatialBuckets<T extends Vec2i> {
  private readonly buckets = new Map<number, T[]>();

  constructor(private readonly items: readonly T[]) {
    if (items.length <= 12) return;
    for (const item of items) {
      const key = Math.floor(item.y / CELL) * STRIDE + Math.floor(item.x / CELL);
      const bucket = this.buckets.get(key);
      if (bucket) bucket.push(item);
      else this.buckets.set(key, [item]);
    }
  }

  any(center: Vec2i, radius: number, accept: (item: T) => boolean): boolean {
    const r2 = radius * radius;
    const left = Math.floor((center.x - radius) / CELL), right = Math.floor((center.x + radius) / CELL);
    const top = Math.floor((center.y - radius) / CELL), bottom = Math.floor((center.y + radius) / CELL);
    if (!this.buckets.size || (right - left + 1) * (bottom - top + 1) > this.items.length) {
      for (const item of this.items) {
        if ((item.x - center.x) ** 2 + (item.y - center.y) ** 2 <= r2 && accept(item)) return true;
      }
      return false;
    }
    for (let row = top; row <= bottom; row++) for (let col = left; col <= right; col++) {
      const bucket = this.buckets.get(row * STRIDE + col);
      if (!bucket) continue;
      for (const item of bucket) {
        if ((item.x - center.x) ** 2 + (item.y - center.y) ** 2 <= r2 && accept(item)) return true;
      }
    }
    return false;
  }

  near(center: Vec2i, radius: number): T[] {
    const found: T[] = [];
    this.any(center, radius, item => { found.push(item); return false; });
    return found;
  }

  nearest(center: Vec2i, accept: (item: T) => boolean, radius: number, tie: (a: T, b: T) => boolean): T | undefined {
    let best: T | undefined, distance = radius * radius;
    const visit = (items?: readonly T[]) => {
      if (!items) return;
      for (const item of items) {
        const d = (item.x - center.x) ** 2 + (item.y - center.y) ** 2;
        if (d <= distance && (!best || d < distance || tie(item, best)) && accept(item)) {
          best = item;
          distance = d;
        }
      }
    };
    const x = Math.floor(center.x / CELL), y = Math.floor(center.y / CELL);
    for (let r = 0; this.buckets.size && (2 * r + 1) ** 2 <= this.items.length; r++) {
      const left = x - r, right = x + r, top = y - r, bottom = y + r;
      for (let col = left; col <= right; col++) {
        visit(this.buckets.get(top * STRIDE + col));
        if (r) visit(this.buckets.get(bottom * STRIDE + col));
      }
      for (let row = top + 1; row < bottom; row++) {
        visit(this.buckets.get(row * STRIDE + left));
        visit(this.buckets.get(row * STRIDE + right));
      }
      const toOutside = Math.min(center.x - left * CELL, (right + 1) * CELL - center.x,
        center.y - top * CELL, (bottom + 1) * CELL - center.y);
      if (toOutside * toOutside > distance) return best;
    }
    // A sparse category or a map-wide search is cheaper to finish in source order.
    visit(this.items);
    return best;
  }
}

export class AISpatialIndex {
  private readonly groups = new Map<Group, SpatialBuckets<VisibleEntityView>>();
  constructor(private readonly frame: AIFrame) {}

  private group(group: Group): SpatialBuckets<VisibleEntityView> {
    let index = this.groups.get(group);
    if (index) return index;
    const f = this.frame;
    const items = group === 'enemies' ? f.view.visibleEnemies : group === 'resources' ? f.view.visibleResources :
      group === 'buildings' ? f.own.filter(e => f.defs.get(e.defId)?.kind === 'building') :
      group === 'defenses' ? f.view.visibleEnemies.filter(e => {
        const d = f.enemyDefs.get(e.defId);
        return d?.kind === 'building' && !!d.combat?.weapons.length;
      }) : f[group];
    index = new SpatialBuckets(items);
    this.groups.set(group, index);
    return index;
  }

  near(group: Group, center: Vec2i, radius: number): VisibleEntityView[] {
    return this.group(group).near(center, radius).sort((a, b) => a.id - b.id);
  }

  any(group: Group, center: Vec2i, radius: number, accept: (item: VisibleEntityView) => boolean): boolean {
    return this.group(group).any(center, radius, accept);
  }

  nearest(group: Group, center: Vec2i, accept: (item: VisibleEntityView) => boolean, maxRadius = Infinity): VisibleEntityView | undefined {
    return this.group(group).nearest(center, accept, maxRadius, (a, b) => a.id < b.id);
  }
}

export function spatialFor(frame: AIFrame): AISpatialIndex {
  return frame.spatial ??= new AISpatialIndex(frame);
}

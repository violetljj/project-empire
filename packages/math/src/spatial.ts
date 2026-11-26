import type { EntityId } from '@empire/contracts';

/**
 * Deterministic integer spatial hash grid for fast neighborhood queries (ORCA, combat aggro, gathering).
 * Always returns entity IDs sorted ascending so downstream iteration order is 100% deterministic.
 */
export class SpatialHashGrid {
  private readonly cellSizeMilli: number;
  private readonly cells = new Map<number, EntityId[]>();
  private readonly entityCell = new Map<EntityId, number>();

  constructor(cellSizeMilli = 4000) {
    this.cellSizeMilli = cellSizeMilli;
  }

  private packKey(cx: number, cy: number): number {
    return ((cx + 32768) << 16) | ((cy + 32768) & 0xffff);
  }

  clear(): void {
    this.cells.clear();
    this.entityCell.clear();
  }

  insertOrUpdate(id: EntityId, xMilli: number, yMilli: number): void {
    const cx = Math.floor(xMilli / this.cellSizeMilli);
    const cy = Math.floor(yMilli / this.cellSizeMilli);
    const key = this.packKey(cx, cy);
    const prevKey = this.entityCell.get(id);
    if (prevKey === key) return;

    if (prevKey !== undefined) {
      const prevBucket = this.cells.get(prevKey);
      if (prevBucket) {
        const idx = prevBucket.indexOf(id);
        if (idx >= 0) prevBucket.splice(idx, 1);
        if (prevBucket.length === 0) this.cells.delete(prevKey);
      }
    }

    let bucket = this.cells.get(key);
    if (!bucket) {
      bucket = [];
      this.cells.set(key, bucket);
    }
    bucket.push(id);
    this.entityCell.set(id, key);
  }

  remove(id: EntityId): void {
    const prevKey = this.entityCell.get(id);
    if (prevKey === undefined) return;
    const prevBucket = this.cells.get(prevKey);
    if (prevBucket) {
      const idx = prevBucket.indexOf(id);
      if (idx >= 0) prevBucket.splice(idx, 1);
      if (prevBucket.length === 0) this.cells.delete(prevKey);
    }
    this.entityCell.delete(id);
  }

  queryRadius(xMilli: number, yMilli: number, radiusMilli: number): EntityId[] {
    const minCx = Math.floor((xMilli - radiusMilli) / this.cellSizeMilli);
    const maxCx = Math.floor((xMilli + radiusMilli) / this.cellSizeMilli);
    const minCy = Math.floor((yMilli - radiusMilli) / this.cellSizeMilli);
    const maxCy = Math.floor((yMilli + radiusMilli) / this.cellSizeMilli);

    const out: EntityId[] = [];
    for (let cy = minCy; cy <= maxCy; cy++) {
      for (let cx = minCx; cx <= maxCx; cx++) {
        const bucket = this.cells.get(this.packKey(cx, cy));
        if (!bucket) continue;
        for (let i = 0; i < bucket.length; i++) {
          const eid = bucket[i];
          if (eid !== undefined) out.push(eid);
        }
      }
    }
    out.sort((a, b) => a - b);
    return out;
  }
}

import type { EntityId } from '@empire/contracts';

// Most tactical queries fit in a small rectangle near the map origin. Keep these buckets
// directly indexable; the sparse map handles other cells without allocating a map-sized grid.
const SIDE = 32;
const LOCAL_CELLS = SIDE * SIDE;
const DIRECT_IDS = 4096;

function cellKey(cx: number, cy: number): number {
  // Preserve the original 16-bit cell coordinates, including wraparound.
  const x = cx & 0xffff;
  const y = cy & 0xffff;
  if (x < SIDE && y < SIDE) return y * SIDE + x;
  return LOCAL_CELLS + y * 65536 + x;
}

function sortIds(ids: EntityId[]): void {
  if (ids.length > 24) {
    ids.sort((a, b) => a - b);
    return;
  }
  for (let i = 1; i < ids.length; i++) {
    const id = ids[i]!;
    let j = i;
    while (j > 0 && ids[j - 1]! > id) {
      ids[j] = ids[j - 1]!;
      j--;
    }
    ids[j] = id;
  }
}

/** Integer broad phase. Results include every ID in intersected cells, sorted ascending. */
export class SpatialHashGrid {
  private readonly local: (EntityId[] | undefined)[] = [];
  private readonly localBuckets: EntityId[][] = [];
  private distant?: Map<number, EntityId[]>;
  private readonly directId: (number | undefined)[] = [];
  private otherIds?: Map<EntityId, number>;

  constructor(private readonly cellSizeMilli = 4000) {}

  clear(): void {
    for (const bucket of this.localBuckets) bucket.length = 0;
    this.directId.length = 0;
    this.distant?.clear();
    this.otherIds?.clear();
  }

  private erase(id: EntityId, key: number): void {
    const bucket = key < LOCAL_CELLS ? this.local[key]! : this.distant!.get(key)!;
    bucket.splice(bucket.indexOf(id), 1);
    if (key >= LOCAL_CELLS && bucket.length === 0) this.distant!.delete(key);
  }

  insertOrUpdate(id: EntityId, xMilli: number, yMilli: number): void {
    const key = cellKey(Math.floor(xMilli / this.cellSizeMilli), Math.floor(yMilli / this.cellSizeMilli));
    const direct = Number.isInteger(id) && id >= 0 && id < DIRECT_IDS;
    const prev = direct ? this.directId[id] : this.otherIds?.get(id);
    if (prev === key) return;
    if (prev !== undefined) this.erase(id, prev);
    if (direct) this.directId[id] = key;
    else (this.otherIds ??= new Map()).set(id, key);

    if (key < LOCAL_CELLS) {
      let bucket = this.local[key];
      if (!bucket) {
        this.local[key] = bucket = [];
        this.localBuckets.push(bucket);
      }
      bucket.push(id);
    } else {
      const distant = this.distant ?? (this.distant = new Map());
      const bucket = distant.get(key);
      if (bucket) bucket.push(id);
      else distant.set(key, [id]);
    }
  }

  remove(id: EntityId): void {
    const direct = Number.isInteger(id) && id >= 0 && id < DIRECT_IDS;
    const key = direct ? this.directId[id] : this.otherIds?.get(id);
    if (key === undefined) return;
    this.erase(id, key);
    if (direct) this.directId[id] = undefined;
    else this.otherIds!.delete(id);
  }

  queryRadius(xMilli: number, yMilli: number, radiusMilli: number): EntityId[] {
    const minX = Math.floor((xMilli - radiusMilli) / this.cellSizeMilli);
    const maxX = Math.floor((xMilli + radiusMilli) / this.cellSizeMilli);
    const minY = Math.floor((yMilli - radiusMilli) / this.cellSizeMilli);
    const maxY = Math.floor((yMilli + radiusMilli) / this.cellSizeMilli);
    const local = minX >= 0 && minY >= 0 && maxX < SIDE && maxY < SIDE;
    const ids: EntityId[] = [];
    for (let y = minY; y <= maxY; y++) {
      for (let x = minX; x <= maxX; x++) {
        const key = local ? y * SIDE + x : cellKey(x, y);
        const bucket = key < LOCAL_CELLS ? this.local[key] : this.distant?.get(key);
        if (bucket) for (let i = 0; i < bucket.length; i++) ids.push(bucket[i]!);
      }
    }
    sortIds(ids);
    return ids;
  }
}

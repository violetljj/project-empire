import type { EntityId } from '@empire/contracts';

// Default 4,000-millitile cells span the entire 256-tile map in each dimension.
const SIDE = 64;
const LOCAL_CELLS = SIDE * SIDE;
const INITIAL_ID_CAPACITY = 256;
const MAX_DENSE_ID_CAPACITY = 1 << 20;
const UNUSED_ID = -1;
const REMOVED_ID = -2;
const MAX_INDEXED_CELL_KEY = 0x7fff_ffff;
const MAX_CACHED_IDS = 128;
interface CachedRange {
  key: number;
  revision: number;
  ids: EntityId[];
}

function copyIds(from: EntityId[], to: EntityId[]): EntityId[] {
  for (let i = 0; i < from.length; i++) to[i] = from[i]!;
  if (to.length !== from.length) to.length = from.length;
  return to;
}

function cellKey(cx: number, cy: number): number {
  // Preserve the original 16-bit cell coordinates, including wraparound.
  const x = cx & 0xffff;
  const y = cy & 0xffff;
  if (x < SIDE && y < SIDE) return y * SIDE + x;
  return LOCAL_CELLS + y * 65536 + x;
}

// Most grid rebuilds already visit ID-ordered rosters and only append.
function insertSorted(bucket: EntityId[], id: EntityId, i = bucket.length): void {
  while (i > 0 && bucket[i - 1]! > id) {
    bucket[i] = bucket[i - 1]!;
    i--;
  }
  bucket[i] = id;
}

/** Integer broad phase. Results include every ID in intersected cells, sorted ascending. */
export class SpatialHashGrid {
  private readonly local: (EntityId[] | undefined)[] = new Array(LOCAL_CELLS);
  private readonly activeBuckets: number[] = [];
  private readonly active = new Uint8Array(LOCAL_CELLS);
  private distant?: Map<number, EntityId[]>;
  private idCells = new Int32Array(INITIAL_ID_CAPACITY).fill(UNUSED_ID);
  private readonly usedIds: EntityId[] = [];
  private readonly runEnds: number[] = [];
  private readonly mergeScratch: EntityId[] = [];
  private ranges?: (CachedRange | undefined)[];
  private revision = 1;
  private queriesSinceChange = 0;
  // Keep unusually sparse IDs and unsigned off-map keys addressable without giant arrays.
  private overflowCells?: Map<EntityId, number>;

  constructor(private readonly cellSizeMilli = 4000) {}

  private invalidateRanges(): void {
    if (this.queriesSinceChange !== 0) {
      this.revision++;
      this.queriesSinceChange = 0;
    }
  }

  clear(): void {
    this.invalidateRanges();
    for (const key of this.activeBuckets) {
      this.local[key]!.length = 0;
      this.active[key] = 0;
    }
    this.activeBuckets.length = 0;
    for (const id of this.usedIds) this.idCells[id] = UNUSED_ID;
    this.usedIds.length = 0;
    this.distant?.clear();
    this.overflowCells?.clear();
  }

  private erase(id: EntityId, key: number): void {
    const bucket = key < LOCAL_CELLS ? this.local[key]! : this.distant!.get(key)!;
    for (let i = bucket.indexOf(id) + 1; i < bucket.length; i++) bucket[i - 1] = bucket[i]!;
    bucket.pop();
    if (key >= LOCAL_CELLS && bucket.length === 0) this.distant!.delete(key);
  }

  insertOrUpdate(id: EntityId, xMilli: number, yMilli: number): void {
    const key = cellKey(Math.floor(xMilli / this.cellSizeMilli), Math.floor(yMilli / this.cellSizeMilli));
    const indexed = this.idCells[id] ?? UNUSED_ID;
    const previous = indexed >= 0 ? indexed : this.overflowCells?.get(id);
    if (previous === key) return;
    this.invalidateRanges();
    if (previous !== undefined) this.erase(id, previous);
    if (key <= MAX_INDEXED_CELL_KEY && id >= 0 && id < MAX_DENSE_ID_CAPACITY && Number.isInteger(id)) {
      if (id >= this.idCells.length) this.growIdCells(id);
      if (indexed === UNUSED_ID) this.usedIds.push(id);
      this.idCells[id] = key;
      if (indexed < 0 && previous !== undefined) this.overflowCells!.delete(id);
    } else {
      if (indexed >= 0) this.idCells[id] = REMOVED_ID;
      (this.overflowCells ??= new Map()).set(id, key);
    }

    if (key < LOCAL_CELLS) {
      if (!this.active[key]) {
        this.active[key] = 1;
        this.activeBuckets.push(key);
      }
      insertSorted(this.local[key] ??= [], id);
    } else {
      const distant = this.distant ?? (this.distant = new Map());
      const bucket = distant.get(key);
      if (bucket) insertSorted(bucket, id);
      else distant.set(key, [id]);
    }
  }

  private growIdCells(id: EntityId): void {
    let capacity = this.idCells.length;
    while (id >= capacity) capacity *= 2;
    const cells = new Int32Array(capacity);
    cells.set(this.idCells);
    cells.fill(UNUSED_ID, this.idCells.length);
    this.idCells = cells;
  }

  remove(id: EntityId): void {
    const indexed = this.idCells[id] ?? UNUSED_ID;
    const key = indexed >= 0 ? indexed : this.overflowCells?.get(id);
    if (key === undefined) return;
    this.invalidateRanges();
    this.erase(id, key);
    // Keep the ID in usedIds if it is removed and reinserted before clear().
    if (indexed >= 0) this.idCells[id] = REMOVED_ID;
    else this.overflowCells!.delete(id);
  }

  queryRadius(xMilli: number, yMilli: number, radiusMilli: number): EntityId[] {
    return this.queryRadiusInto(xMilli, yMilli, radiusMilli, []);
  }

  private bucketAt(cx: number, cy: number): EntityId[] | undefined {
    const key = cellKey(cx, cy);
    return key < LOCAL_CELLS ? this.local[key] : this.distant?.get(key);
  }

  /** Overwrite caller-owned storage with the same ID-ordered broad phase as queryRadius. */
  queryRadiusInto(xMilli: number, yMilli: number, radiusMilli: number, out: EntityId[]): EntityId[] {
    const minX = Math.floor((xMilli - radiusMilli) / this.cellSizeMilli);
    const maxX = Math.floor((xMilli + radiusMilli) / this.cellSizeMilli);
    const minY = Math.floor((yMilli - radiusMilli) / this.cellSizeMilli);
    const maxY = Math.floor((yMilli + radiusMilli) / this.cellSizeMilli);
    const local = minX >= 0 && minY >= 0 && maxX < SIDE && maxY < SIDE;
    if (minX === maxX && minY === maxY) {
      const bucket = local ? this.local[minY * SIDE + minX] : this.bucketAt(minX, minY);
      if (bucket) return copyIds(bucket, out);
      out.length = 0;
      return out;
    }
    // A formation often probes the same rectangle many times between membership changes.
    // A single bucket is already ordered. A continuously mutating grid skips the cache.
    let slot = -1, rangeKey = 0;
    const ranges = this.ranges;
    if (ranges && ++this.queriesSinceChange >= 4 && local && minX <= maxX && minY <= maxY) {
      rangeKey = minX | minY << 6 | maxX << 12 | maxY << 18;
      slot = Math.imul(rangeKey, 0x9e3779b1) >>> 24;
      const cached = ranges[slot];
      if (cached?.revision === this.revision && cached.key === rangeKey) return copyIds(cached.ids, out);
    }
    const ends = this.runEnds;
    let count = 0, runs = 0;
    for (let y = minY; y <= maxY; y++) {
      const row = y * SIDE;
      for (let x = minX; x <= maxX; x++) {
        const bucket = local ? this.local[row + x] : this.bucketAt(x, y);
        if (!bucket?.length) continue;
        if (count && out[count - 1]! > bucket[0]!) ends[runs++] = count;
        for (let i = 0; i < bucket.length; i++) out[count++] = bucket[i]!;
      }
    }
    if (out.length !== count) out.length = count;
    if (runs) {
      if (count <= 16) {
        for (let i = ends[0]!; i < count; i++) insertSorted(out, out[i]!, i);
      } else {
        ends[runs++] = count;
        this.mergeRuns(out, runs, count);
        if (!ranges && count >= 24 && count <= MAX_CACHED_IDS && local) this.ranges = [];
        if (ranges && slot >= 0 && count <= MAX_CACHED_IDS) {
          const cached = ranges[slot] ??= { key: 0, revision: 0, ids: [] };
          cached.key = rangeKey;
          cached.revision = this.revision;
          copyIds(out, cached.ids);
        }
      }
    }
    return out;
  }

  /** Buckets are already sorted. Merge adjacent runs without allocating an array per bucket or query. */
  private mergeRuns(out: EntityId[], runs: number, count: number): void {
    const ends = this.runEnds;
    let src = out, dst = this.mergeScratch;
    while (runs > 1) {
      if (runs === 2 && src === out) {
        // Only the right run needs temporary space when merging directly back into out.
        const mid = ends[0]!;
        for (let i = mid; i < count; i++) dst[i - mid] = out[i]!;
        let left = mid - 1, right = count - mid - 1, write = count - 1;
        while (right >= 0 && left >= 0) {
          out[write--] = out[left]! > dst[right]! ? out[left--]! : dst[right--]!;
        }
        while (right >= 0) out[write--] = dst[right--]!;
        return;
      }
      let start = 0, merged = 0;
      for (let run = 0; run < runs; run += 2) {
        const mid = ends[run]!;
        const end = run + 1 < runs ? ends[run + 1]! : mid;
        let left = start, right = mid, write = start;
        while (left < mid && right < end) {
          dst[write++] = src[left]! <= src[right]! ? src[left++]! : src[right++]!;
        }
        while (left < mid) dst[write++] = src[left++]!;
        while (right < end) dst[write++] = src[right++]!;
        ends[merged++] = end;
        start = end;
      }
      const swap = src;
      src = dst;
      dst = swap;
      runs = merged;
    }
  }
}

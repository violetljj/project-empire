import type { EntityId } from '@empire/contracts';

// Default 4,000-millitile cells span the entire 256-tile map in each dimension.
const SIDE = 64;
const LOCAL_CELLS = SIDE * SIDE;
const INITIAL_ID_CAPACITY = 256;
const MAX_DENSE_ID_CAPACITY = 1 << 20;
const UNUSED_ID = -1;
const REMOVED_ID = -2;
const MAX_INDEXED_CELL_KEY = 0x7fff_ffff;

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
  private readonly local: (EntityId[] | undefined)[] = new Array(LOCAL_CELLS);
  private readonly activeBuckets: number[] = [];
  private readonly active = new Uint8Array(LOCAL_CELLS);
  private distant?: Map<number, EntityId[]>;
  private idCells = new Int32Array(INITIAL_ID_CAPACITY).fill(UNUSED_ID);
  private readonly usedIds: EntityId[] = [];
  // Keep unusually sparse IDs and unsigned off-map keys addressable without giant arrays.
  private overflowCells?: Map<EntityId, number>;

  constructor(private readonly cellSizeMilli = 4000) {}

  clear(): void {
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
    bucket.splice(bucket.indexOf(id), 1);
    if (key >= LOCAL_CELLS && bucket.length === 0) this.distant!.delete(key);
  }

  insertOrUpdate(id: EntityId, xMilli: number, yMilli: number): void {
    const key = cellKey(Math.floor(xMilli / this.cellSizeMilli), Math.floor(yMilli / this.cellSizeMilli));
    const indexed = this.idCells[id] ?? UNUSED_ID;
    const previous = indexed >= 0 ? indexed : this.overflowCells?.get(id);
    if (previous === key) return;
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
      (this.local[key] ??= []).push(id);
    } else {
      const distant = this.distant ?? (this.distant = new Map());
      const bucket = distant.get(key);
      if (bucket) bucket.push(id);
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
    this.erase(id, key);
    // Keep the ID in usedIds if it is removed and reinserted before clear().
    if (indexed >= 0) this.idCells[id] = REMOVED_ID;
    else this.overflowCells!.delete(id);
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

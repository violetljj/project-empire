import type { NavGrid } from './nav-grid.js';
import { CHUNK_SIZE } from './hpa-pathfinder.js';

/** A loan belongs to exactly one reverse search; an evicted field detaches before reuse. */
export class FlowBuffers {
  readonly stride: number;
  readonly costs: Int32Array;
  readonly settled: Uint8Array;
  readonly wading?: Uint8Array;
  readonly loaded: Uint8Array;
  // Dijkstra finalizes tiles in nondecreasing cost order. Rewind only the outer wave after an edit.
  readonly expanded: Uint32Array;
  expandedCount = 0;
  readonly buckets = Array.from({ length: 29 }, (): number[] => []);

  constructor(nav: NavGrid) {
    this.stride = nav.width + 2;
    const cells = this.stride * (nav.height + 2);
    this.costs = new Int32Array(cells).fill(-1);
    this.settled = new Uint8Array(cells);
    this.expanded = new Uint32Array(cells);
    if (nav.hasShallows) this.wading = new Uint8Array(cells);
    this.loaded = new Uint8Array(Math.ceil(nav.width / CHUNK_SIZE) * Math.ceil(nav.height / CHUNK_SIZE));
  }

  reset(): void {
    this.loaded.fill(0);
    this.expandedCount = 0;
    for (const bucket of this.buckets) bucket.length = 0;
    // Padded border cells stay blocked. Interior cells are reset as their chunks are loaded.
  }
}

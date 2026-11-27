export const PARKED_FINE_BUDGET = 16384;
export const PARKED_COARSE_BUDGET = 8192;

/** Scratch for the two local searches. Bucket tops and links use zero as the
 * empty sentinel, so equal-priority nodes are popped last-in, first-out. */
export class ParkedWorkspace {
  private parents = new Uint8Array(0);
  private lastDense = false;
  private used = 0;
  private heads = new Uint32Array(0);
  // At most eight insertions per expansion, plus the home node and sentinel.
  readonly nodes = new Uint32Array(8 * PARKED_FINE_BUDGET + 2);
  readonly next = new Uint32Array(this.nodes.length);

  begin(area: number, width: number, height: number, targetX: number, targetY: number) {
    if (this.lastDense) {
      for (let i = 1; i <= this.used; i++) this.parents[this.nodes[i]!] = 0;
    }
    // Only one parent direction byte per lattice node. Very large diagonal
    // orders keep the bounded visited subset instead of indexing the whole map.
    this.lastDense = area <= 4_194_304;
    if (this.lastDense && this.parents.length < area) this.parents = new Uint8Array(2 ** (32 - Math.clz32(area - 1)));
    // The farthest lattice corner gives the exact maximum Manhattan rank,
    // including when rounding puts the target outside either lattice edge.
    const ranks = 1 + Math.max(targetX, width - 1 - targetX) + Math.max(targetY, height - 1 - targetY);
    if (this.heads.length < ranks) this.heads = new Uint32Array(ranks);
    else this.heads.fill(0, 0, ranks);
    this.used = 0;
    return { parents: this.lastDense ? this.parents : undefined, heads: this.heads };
  }

  push(node: number, rank: number): void {
    const slot = ++this.used;
    this.nodes[slot] = node;
    this.next[slot] = this.heads[rank]!;
    this.heads[rank] = slot;
  }
}

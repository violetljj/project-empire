import type { NavGrid } from './nav-grid.js';

interface Layer {
  revision: number;
  components: Uint32Array;
  nextComponent: number;
}

/** Negative proofs for HPA. Its portal graph is built from cardinal tile
 * edges, so disjoint tile components cannot be joined by a portal route. */
export class DisconnectedRoutes {
  private readonly layers = new Map<string, Layer>();
  private readonly queue: Uint32Array;

  constructor(private readonly grid: NavGrid) {
    this.queue = new Uint32Array(grid.width * grid.height);
  }

  separates(key: string, from: number, to: number): boolean {
    const layer = this.layers.get(key);
    if (!layer || layer.revision !== this.grid.revision) return false;
    // Zero means unknown. Each known component was visited in full, so it
    // cannot contain an unknown tile.
    return layer.components[from] !== layer.components[to];
  }

  learn(key: string, from: number, to: number, mask: number, team?: number): void {
    const grid = this.grid;
    let layer = this.layers.get(key);
    if (!layer) {
      layer = { revision: grid.revision, components: new Uint32Array(this.queue.length), nextComponent: 1 };
      this.layers.set(key, layer);
    } else if (layer.revision !== grid.revision) {
      layer.components.fill(0);
      layer.revision = grid.revision;
      layer.nextComponent = 1;
    }

    const { components } = layer;
    if (components[from] || components[to]) return;
    const component = layer.nextComponent++;
    const { width, height, hasBridgeRailings } = grid;
    const queue = this.queue;
    // Failed destinations are often small pockets around a building or wall.
    queue[0] = to;
    components[to] = component;
    let end = 1;
    const visit = (index: number, x: number, y: number): void => {
      if (components[index] || !grid.isWalkable(x, y, mask, team)) return;
      components[index] = component;
      queue[end++] = index;
    };
    for (let i = 0; i < end; i++) {
      const tile = queue[i]!;
      const x = tile % width, y = Math.floor(tile / width);
      const rails = hasBridgeRailings ? grid.edgeBlockMask(x, y) : 0;
      if (y > 0 && !(rails & 1)) visit(tile - width, x, y - 1);
      if (x > 0 && !(rails & 2)) visit(tile - 1, x - 1, y);
      if (x + 1 < width && !(rails & 4)) visit(tile + 1, x + 1, y);
      if (y + 1 < height && !(rails & 8)) visit(tile + width, x, y + 1);
    }
  }
}

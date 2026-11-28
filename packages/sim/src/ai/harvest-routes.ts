import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { HaulField, HAUL_RADIUS } from './haul-distance-field.js';

const RESOURCE_WALL = 0xffffffff;
const PREVIOUS_RESOURCE_WALL = 0xfffffffe;

interface ResourceFootprint {
  width: number;
  height: number;
  tree: boolean;
}

interface ResourceSite {
  frozen?: VisibleEntityView;
  defId: string;
  x: number;
  y: number;
  blocks: boolean;
}

function resourceFootprint(def: EntityDef | undefined): ResourceFootprint {
  const fp = def?.footprint;
  if (fp?.shape !== 'grid' || !fp.blocksMovement) return { width: 0, height: 0, tree: false };
  return { width: fp.tilesX ?? 1, height: fp.tilesY ?? 1, tree: def?.resourceNode?.resourceType === 'wood' };
}

/** Only observed static footprints obstruct the planners' docking lanes. */
export class HarvestRoutes {
  private width = 0;
  private height = 0;
  private blocked = new Uint32Array(0);
  private generation = 0;
  private buildingCells: number[] = [];
  private previousBuildings: number[] = [];
  private dirtyBins = new Uint8Array(0);
  private readonly fields = new Map<number, HaulField>();
  // One shared overflow buffer preserves routes to isolated groves outside town.
  private remote?: HaulField;
  private resourceCells: number[] = [];
  private nextResourceCells: number[] = [];
  private readonly resourceSites: ResourceSite[] = [];
  private readonly resourceTypes = new Map<string, ResourceFootprint>();
  private treeBins: number[][] = [];
  private readonly otherResources: number[] = [];
  private workAreas = new Uint8Array(0);
  private columns = 0;

  begin(width: number, height: number): void {
    if (this.width !== width || this.height !== height || this.generation + 1 === PREVIOUS_RESOURCE_WALL) {
      this.width = width;
      this.height = height;
      this.blocked = new Uint32Array(width * height);
      this.resourceCells.length = 0;
      this.nextResourceCells.length = 0;
      this.columns = Math.ceil(width / 8);
      this.workAreas = new Uint8Array(this.columns * Math.ceil(height / 8));
      this.dirtyBins = new Uint8Array(this.workAreas.length);
      this.previousBuildings.length = this.buildingCells.length = 0;
      this.remote = undefined;
      this.treeBins = Array.from({ length: this.workAreas.length }, () => []);
      this.resourceSites.length = 0;
      this.resourceTypes.clear();
      this.otherResources.length = 0;
      this.generation = 0;
      this.fields.clear();
    }
    this.generation++;
    const old = this.previousBuildings;
    this.previousBuildings = this.buildingCells;
    this.buildingCells = old;
    this.buildingCells.length = 0;
    this.dirtyBins.fill(0);
    this.workAreas.fill(0);
  }

  /** Reuse the resource raster while its geometry is unchanged. A mining or
   * logging delivery can change a node's amount without invalidating routes. */
  observeResources(nodes: readonly VisibleEntityView[], defs: ReadonlyMap<string, EntityDef>): void {
    if (this.sameResources(nodes, defs)) return;
    const previous = this.resourceCells, next = this.nextResourceCells;
    for (const cell of previous) this.blocked[cell] = PREVIOUS_RESOURCE_WALL;
    next.length = 0;
    this.resourceTypes.clear();
    this.otherResources.length = 0;
    for (const bin of this.treeBins) bin.length = 0;
    this.resourceSites.length = nodes.length;
    for (let i = 0; i < nodes.length; i++) {
      const node = nodes[i]!;
      let shape = this.resourceTypes.get(node.defId);
      if (!shape) {
        shape = resourceFootprint(defs.get(node.defId));
        this.resourceTypes.set(node.defId, shape);
      }
      const site = this.resourceSites[i] ??= { defId: node.defId, x: node.x, y: node.y, blocks: false };
      site.frozen = Object.isFrozen(node) ? node : undefined;
      site.x = node.x;
      site.y = node.y;
      site.defId = node.defId;
      site.blocks = shape.width > 0;
      if (shape.tree) this.treeBins[this.workBin(node)]?.push(i);
      else this.otherResources.push(i);
      if (!shape.width) continue;
      const left = milliToTile(node.x - shape.width * 500), top = milliToTile(node.y - shape.height * 500);
      const fromX = Math.max(0, left), toX = Math.min(this.width, left + shape.width);
      if (fromX >= toX) continue;
      for (let y = Math.max(0, top); y < Math.min(this.height, top + shape.height); y++) {
        for (let i = y * this.width + fromX; i < y * this.width + toX; i++) {
          const cell = this.blocked[i];
          if (cell === RESOURCE_WALL) continue;
          if (cell !== PREVIOUS_RESOURCE_WALL) this.markChanged(i);
          this.blocked[i] = RESOURCE_WALL;
          next.push(i);
        }
      }
    }
    for (const cell of previous) if (this.blocked[cell] === PREVIOUS_RESOURCE_WALL) {
      this.blocked[cell] = 0;
      this.markChanged(cell);
    }
    this.resourceCells = next;
    this.nextResourceCells = previous;
  }

  private sameResources(nodes: readonly VisibleEntityView[], defs: ReadonlyMap<string, EntityDef>): boolean {
    if (nodes.length !== this.resourceSites.length) return false;
    for (const [id, shape] of this.resourceTypes) {
      const next = resourceFootprint(defs.get(id));
      if (shape.width !== next.width || shape.height !== next.height || shape.tree !== next.tree) return false;
    }
    for (let i = 0; i < nodes.length; i++) {
      const node = nodes[i]!, previous = this.resourceSites[i]!;
      if (node === previous.frozen) continue;
      if (node.defId !== previous.defId || (previous.blocks && (node.x !== previous.x || node.y !== previous.y))) return false;
      if (Object.isFrozen(node)) previous.frozen = node;
    }
    return true;
  }

  /** Visit only wood bins that can service current workers and depots. The
   * fallback below uses the opposite bins after local capacity is exhausted. */
  visitResources(nodes: readonly VisibleEntityView[], visit: (node: VisibleEntityView) => void, remoteWood: boolean): void {
    if (!remoteWood) for (const i of this.otherResources) visit(nodes[i]!);
    for (let bin = 0; bin < this.treeBins.length; bin++) {
      if ((this.workAreas[bin] === 0) !== remoteWood) continue;
      for (const i of this.treeBins[bin]!) visit(nodes[i]!);
    }
  }

  block(site: Vec2i, fp: EntityDef['footprint']): void {
    const w = fp.tilesX ?? 1, h = fp.tilesY ?? 1;
    const left = milliToTile(site.x - w * 500), top = milliToTile(site.y - h * 500);
    for (let y = Math.max(0, top); y < Math.min(this.height, top + h); y++) {
      for (let x = Math.max(0, left); x < Math.min(this.width, left + w); x++) {
        const i = y * this.width + x;
        const last = this.blocked[i];
        if (last === this.generation || last === RESOURCE_WALL) continue;
        if (last !== this.generation - 1) this.markChanged(i);
        this.blocked[i] = this.generation;
        this.buildingCells.push(i);
      }
    }
  }

  private markChanged(i: number): void {
    this.dirtyBins[(Math.floor(i / this.width) >> 3) * this.columns + ((i % this.width) >> 3)] = 1;
  }

  finish(): void {
    for (const cell of this.previousBuildings) {
      if (this.blocked[cell] === this.generation - 1) this.markChanged(cell);
    }
    if (!this.dirtyBins.includes(1)) return;
    for (const field of this.fields.values()) {
      for (let row = field.top >> 3; !field.dirty && row <= (field.bottom >> 3); row++) {
        for (let col = field.left >> 3; col <= (field.right >> 3); col++) {
          if (this.dirtyBins[row * this.columns + col]) { field.dirty = true; break; }
        }
      }
    }
    if (this.remote) this.remote.dirty = true;
  }

  /** Keep trees near every crew and depot, including workers operating on a different island.
   * Eight-tile bins conservatively include the whole fringe of each known working district. */
  markWorkArea(at: Vec2i, radius: number): void {
    const x = milliToTile(at.x), y = milliToTile(at.y);
    const left = Math.max(0, (x - radius) >> 3);
    const right = Math.min(this.columns - 1, (x + radius) >> 3);
    const bottom = Math.min((this.height - 1) >> 3, (y + radius) >> 3);
    for (let row = Math.max(0, (y - radius) >> 3); row <= bottom; row++) {
      this.workAreas.fill(1, row * this.columns + left, row * this.columns + right + 1);
    }
  }

  inWorkArea(at: Vec2i): boolean {
    return this.workAreas[this.workBin(at)] === 1;
  }

  private workBin(at: Vec2i): number {
    return (milliToTile(at.y) >> 3) * this.columns + (milliToTile(at.x) >> 3);
  }

  openFaces(at: Vec2i): number {
    const x = milliToTile(at.x), y = milliToTile(at.y), i = y * this.width + x;
    return Number(x > 0 && !this.isBlocked(i - 1)) + Number(x + 1 < this.width && !this.isBlocked(i + 1)) +
      Number(y > 0 && !this.isBlocked(i - this.width)) + Number(y + 1 < this.height && !this.isBlocked(i + this.width));
  }

  private isBlocked(i: number): boolean {
    const cell = this.blocked[i];
    return cell === this.generation || cell === RESOURCE_WALL;
  }

  /** Keep only small district fields. Evicted depots reuse the oldest buffer;
   * very distant or obstructed groves share one lazily allocated overflow field. */
  distance(depot: VisibleEntityView, depotDef: EntityDef, tree: VisibleEntityView, treeDef: EntityDef): number {
    let field = this.fields.get(depot.id);
    if (!field) {
      if (this.fields.size >= 16) {
        const oldest = this.fields.keys().next().value!;
        field = this.fields.get(oldest)!;
        this.fields.delete(oldest);
      } else field = new HaulField(HAUL_RADIUS);
      this.fields.set(depot.id, field);
    }
    const blocked = (i: number) => this.isBlocked(i);
    field.prepare(depot, depotDef, this.width, this.height, blocked);
    let depth = field.distance(tree, treeDef, blocked);
    if (field.couldShortenOutside(tree, treeDef, depth)) {
      this.remote ??= new HaulField(Math.max(this.width, this.height));
      this.remote.prepare(depot, depotDef, this.width, this.height, blocked);
      depth = this.remote.distance(tree, treeDef, blocked);
    }
    return Math.max(0, (depth - 1) * 800 - 350);
  }
}

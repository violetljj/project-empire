import { FogState, MILLI_TILE, PassabilityDomain, type EntityDef, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { NavGrid } from '@empire/sim';

export type PlacementRule = NonNullable<EntityDef['footprint']['placementRule']>;
interface Stamp { x: number; z: number; w: number; d: number; seen: number }

/** One preview grid mirrors the known obstacles; the worker owns the authoritative command check. */
export class BuildPlacement {
  private readonly stamps = new Map<number, Stamp>();
  private readonly wallOwners = new Map<number, number>();
  private readonly tileBuildings = new Map<number, { ownerId: number; defId: string; stamp: Stamp }>();
  private grid?: NavGrid;
  private snapshot?: RenderSnapshot;
  private generation = 0;

  constructor(private readonly map: MapDocument, private readonly registry: ContentRegistry) {}

  sync(state: RenderSnapshot): void {
    if (this.snapshot === state) return;
    this.snapshot = state;
    const nav = this.grid ??= new NavGrid(this.map);
    this.generation++;
    this.wallOwners.clear();
    this.tileBuildings.clear();
    for (const e of state.entities) {
      if (e.kind === 'unit') continue;
      const def = this.registry.entities.get(e.defId);
      if (!def?.footprint.blocksMovement || def.footprint.shape !== 'grid') continue;
      if (e.action === 'dead' && (e.kind === 'building' || def.resourceNode?.clearsObstacleOnDeplete)) continue;
      const w = e.footprintTilesX ?? def.footprint.tilesX ?? 1, d = e.footprintTilesY ?? def.footprint.tilesY ?? 1;
      const x = Math.floor(e.x / MILLI_TILE - w / 2), z = Math.floor(e.y / MILLI_TILE - d / 2);
      const prior = this.stamps.get(e.id);
      let stamp: Stamp;
      if (prior && prior.x === x && prior.z === z && prior.w === w && prior.d === d) {
        prior.seen = this.generation;
        stamp = prior;
      } else {
        if (prior) nav.stampObstacle(prior.x, prior.z, prior.w, prior.d, -1);
        nav.stampObstacle(x, z, w, d, 1);
        stamp = { x, z, w, d, seen: this.generation };
        this.stamps.set(e.id, stamp);
      }
      if (e.kind === 'building') {
        for (let j = z; j < z + d; j++) for (let i = x; i < x + w; i++) {
          if (i >= 0 && i < this.map.width && j >= 0 && j < this.map.height) {
            this.tileBuildings.set(j * this.map.width + i, { ownerId: e.ownerId, defId: e.defId, stamp });
          }
        }
      }
      if ((e.defId.endsWith('_wall') || e.defId.endsWith('_gate')) &&
          state.fogGrid[Math.floor(e.y / MILLI_TILE) * this.map.width + Math.floor(e.x / MILLI_TILE)] === FogState.VISIBLE)
        for (let j = z; j < z+d; j++) for (let i = x; i < x+w; i++) this.wallOwners.set(j * this.map.width + i, e.ownerId);
    }
    for (const [id, last] of this.stamps) {
      if (last.seen === this.generation) continue;
      nav.stampObstacle(last.x, last.z, last.w, last.d, -1);
      this.stamps.delete(id);
    }
  }

  wallAt(x: number, z: number, owner: number): number {
    return x >= 0 && x < this.map.width && z >= 0 && z < this.map.height &&
      this.wallOwners.get(z * this.map.width + x) === owner ? 1 : 0;
  }

  friendlyBuildingAt(x: number, z: number, owner: number): string | undefined {
    if (x < 0 || x >= this.map.width || z < 0 || z >= this.map.height) return undefined;
    const hit = this.tileBuildings.get(z * this.map.width + x);
    return hit?.ownerId === owner ? hit.defId : undefined;
  }

  private replaceableStamps(x: number, z: number, w: number, d: number, defId?: string, ownerId?: number): Stamp[] {
    if (!defId || ownerId === undefined) return [];
    const incomingGate = defId.endsWith('_gate');
    const incomingWall = defId.endsWith('_wall');
    if (!incomingGate && !incomingWall) return [];
    const seen = new Set<Stamp>();
    for (let j = z; j < z + d; j++) for (let i = x; i < x + w; i++) {
      if (i < 0 || i >= this.map.width || j < 0 || j >= this.map.height) continue;
      const hit = this.tileBuildings.get(j * this.map.width + i);
      if (!hit || hit.ownerId !== ownerId) continue;
      const canReplace = (incomingGate && hit.defId.endsWith('_wall')) ||
        (defId === 'stone_wall' && hit.defId === 'palisade_wall') ||
        (incomingWall && hit.defId.endsWith('_gate'));
      if (canReplace) seen.add(hit.stamp);
    }
    return [...seen];
  }

  issue(x: number, z: number, w: number, d: number, rule: PlacementRule = 'land', cells?: Uint8Array,
        defId?: string, ownerId?: number): 'blocked' | 'cliff' | undefined {
    const nav = this.grid ??= new NavGrid(this.map);
    cells?.fill(0);
    const replaceable = this.replaceableStamps(x, z, w, d, defId, ownerId);
    for (const s of replaceable) nav.stampObstacle(s.x, s.z, s.w, s.d, -1);
    try {
      if (nav.canPlaceBuilding(x, z, w, d, rule)) return undefined;

      // Localise the failed squares for the overlay. A missing shore or launch lane marks the whole site.
      const coastal = rule === 'coastal';
      const mask = coastal ? PassabilityDomain.LAND | PassabilityDomain.SHALLOW | PassabilityDomain.WATER : PassabilityDomain.LAND;
      let low = Infinity, blocked = false, cliff = false;
      for (let j = z; j < z+d; j++) for (let i = x; i < x+w; i++) {
        if (nav.inBounds(i,j)) low = Math.min(low, this.map.elevation[nav.index(i,j)]!);
      }
      for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) {
        const height = this.map.elevation[nav.index(x+i,z+j)]!;
        const collision = !nav.isWalkable(x+i,z+j,mask), slope = height - low > 1 || (coastal && height > 1);
        blocked ||= collision;
        cliff ||= slope;
        if (cells) cells[j*w+i] = Number(collision || slope);
      }
      if (!blocked && !cliff) cells?.fill(1);
      return !blocked && cliff ? 'cliff' : 'blocked';
    } finally {
      for (const s of replaceable) nav.stampObstacle(s.x, s.z, s.w, s.d, 1);
    }
  }
}

const maps = new WeakMap<MapDocument, BuildPlacement>();
export function placementFor(map: MapDocument, registry: ContentRegistry, state?: RenderSnapshot): BuildPlacement {
  let placement = maps.get(map);
  if (!placement) maps.set(map, placement = new BuildPlacement(map, registry));
  if (state) placement.sync(state);
  return placement;
}

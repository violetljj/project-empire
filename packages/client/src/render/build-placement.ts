import { FogState, MILLI_TILE, PassabilityDomain, type EntityDef, type EntityRenderState, type MapDocument, type RenderSnapshot, type ResourceBundle, type Vec2i } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { NavGrid, withEntityFootprint } from '@empire/sim';

import { Vector3 } from 'three';
import type { WorldRenderer } from './world-renderer.js';

export type PlacementRule = NonNullable<EntityDef['footprint']['placementRule']>;
export type GateAxis = 'x' | 'y';
export interface GateFootprint { tileX: number; tileY: number; width: number; height: number }

/** A click straddles the pointed cell. A drag includes its first and last cells, even when drawn backwards. */
export function gateFootprint(start: Vec2i, end?: Vec2i, axis?: GateAxis,
  policy?: EntityDef['footprint']['variableSpan']): GateFootprint {
  const dx = (end?.x ?? start.x) - start.x, dy = (end?.y ?? start.y) - start.y;
  const horizontal = axis ? axis === 'x' : Math.abs(dx) >= Math.abs(dy);
  const delta = horizontal ? dx : dy;
  const max = Math.min(5, policy?.max ?? 5), min = Math.min(max, Math.max(2, policy?.min ?? 2));
  const span = Math.max(min, Math.min(max, delta ? Math.abs(delta) + 1 : policy?.defaultSpan ?? 3));
  const offset = delta ? (delta < 0 ? span - 1 : 0) : Math.floor(span / 2);
  return { tileX: start.x - (horizontal ? offset : 0), tileY: start.y - (horizontal ? 0 : offset),
    width: horizontal ? span : 1, height: horizontal ? 1 : span };
}

export function gateBuildCost(def: EntityDef, span: number): ResourceBundle {
  return withEntityFootprint({ footprintTilesX: span, footprintTilesY: 1 }, def).cost ??
    { food: 0, wood: 0, gold: 0, stone: 0 };
}
interface Stamp { x: number; z: number; w: number; d: number; seen: number }

/** One preview grid mirrors the known obstacles; the worker owns the authoritative command check. */
export class BuildPlacement {
  private readonly stamps = new Map<number, Stamp>();
  private readonly wallOwners = new Map<number, number>();
  private readonly tileBuildings = new Map<number, { entity: EntityRenderState; stamp: Stamp }>();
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
        const hit = { entity: e, stamp };
        for (let j = z; j < z + d; j++) for (let i = x; i < x + w; i++) {
          if (i >= 0 && i < this.map.width && j >= 0 && j < this.map.height) {
            this.tileBuildings.set(j * this.map.width + i, hit);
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

  gateAxisAt(x: number, z: number, owner: number, span = 3): GateAxis {
    let horizontal = 0, vertical = 0;
    const reach = Math.ceil(span / 2);
    for (let distance = 1; distance <= reach; distance++) {
      const weight = reach + 1 - distance;
      horizontal += weight * (this.wallAt(x - distance, z, owner) + this.wallAt(x + distance, z, owner));
      vertical += weight * (this.wallAt(x, z - distance, owner) + this.wallAt(x, z + distance, owner));
    }
    return vertical > horizontal ? 'y' : 'x';
  }

  friendlyBuildingAt(x: number, z: number, owner: number): string | undefined {
    if (x < 0 || x >= this.map.width || z < 0 || z >= this.map.height) return undefined;
    const hit = this.tileBuildings.get(z * this.map.width + x);
    return hit?.entity.ownerId === owner ? hit.entity.defId : undefined;
  }

  /** Historical payments stay on the worker. Estimate salvage from the visible wall's condition. */
  gateReplacementQuote(site: GateFootprint, owner: number, cost: ResourceBundle, price: (id: string) => EntityDef) {
    const net = { ...cost }, walls = new Set<number>();
    for (let y = site.tileY; y < site.tileY + site.height; y++) for (let x = site.tileX; x < site.tileX + site.width; x++) {
      if (x < 0 || x >= this.map.width || y < 0 || y >= this.map.height) continue;
      const entity = this.tileBuildings.get(y * this.map.width + x)?.entity;
      if (!entity || entity.ownerId !== owner || walls.has(entity.id) || !entity.defId.endsWith('_wall')) continue;
      walls.add(entity.id);
      const paid = price(entity.defId).cost;
      const progress = entity.constructionProgress ?? 1;
      const fraction = progress < 1 ? 1 - progress : entity.hp / Math.max(1, entity.maxHp);
      if (paid) for (const key of ['food', 'wood', 'gold', 'stone'] as const) net[key] -= Math.floor(paid[key] * fraction);
    }
    return { net, replacing: walls.size > 0 };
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
      if (!hit || hit.entity.ownerId !== ownerId || hit.stamp.x < x || hit.stamp.z < z ||
          hit.stamp.x + hit.stamp.w > x + w || hit.stamp.z + hit.stamp.d > z + d) continue;
      const canReplace = (incomingGate && hit.entity.defId.endsWith('_wall')) ||
        (defId === 'stone_wall' && hit.entity.defId === 'palisade_wall') ||
        (incomingWall && hit.entity.defId.endsWith('_gate'));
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

/** Project the actual gate prism. Separating axes exclude empty corners of its screen-space bounding box. */
export function gateIntersectsMarquee(world: WorldRenderer, gate: EntityRenderState, rect: DOMRect,
  left: number, top: number, right: number, bottom: number): boolean {
  if ((gate.defId !== 'stone_gate' && gate.defId !== 'palisade_gate') || gate.hp <= 0 || gate.action === 'dead') return false;
  const pos = world.getEntityWorldPosition(gate.id);
  if (!pos) return false;
  const project = (x: number, y: number, z: number) => world.cameraRig.projectWorldToScreen(new Vector3(x, y, z), rect);
  const center = project(pos.x, pos.y + .5, pos.z);
  const axes = [project(pos.x + (gate.footprintTilesX ?? 1) / 2, pos.y + .5, pos.z),
    project(pos.x, pos.y + .5, pos.z + (gate.footprintTilesY ?? 1) / 2), project(pos.x, pos.y + 1, pos.z)];
  for (const axis of axes) { axis.x -= center.x; axis.y -= center.y; }
  const dx = (left + right) / 2 - center.x, dy = (top + bottom) / 2 - center.y;
  for (const { x, y } of [{ x: 0, y: 1 }, { x: 1, y: 0 }, ...axes]) {
    const radius = axes.reduce((sum, axis) => sum + Math.abs(axis.x * y - axis.y * x), 0);
    if (Math.abs(dx * y - dy * x) > radius + Math.abs(y) * (right - left) / 2 + Math.abs(x) * (bottom - top) / 2) return false;
  }
  return true;
}

const gateCandidates = new WeakMap<RenderSnapshot, EntityRenderState[]>();

export function pickGateInFootprint(world: WorldRenderer, snapshot: RenderSnapshot, x: number, y: number, rect: DOMRect): EntityRenderState | null {
  let gates = gateCandidates.get(snapshot);
  if (!gates) {
    gates = snapshot.entities.filter(gate => gate.defId === 'stone_gate' || gate.defId === 'palisade_gate');
    gateCandidates.set(snapshot, gates);
  }
  return gates.find(gate => gateIntersectsMarquee(world, gate, rect, x, y, x, y)) ?? null;
}

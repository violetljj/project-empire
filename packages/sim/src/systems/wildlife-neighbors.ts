import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type EntityDef, type EntityId, type Vec2i } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';

// Animals move much less than half a tile on most ticks. Keep a conservative
// contact list until a body leaves its reference box, instead of retesting
// every pair of animals every tick.
const DRIFT = MILLI_TILE / 2;

interface Body {
  animal: Vec2i & { resourceFelled?: boolean };
  radius: number;
  movable: boolean;
}

interface Reference {
  x: number;
  y: number;
  radius: number;
  candidates: number[];
  body: Body['animal'];
  lastX: number;
  lastY: number;
  movable: boolean;
  felled?: boolean;
  dirty: boolean;
}

export class WildlifeNeighbors {
  private readonly references: Reference[] = [];
  private readonly grid = new SpatialHashGrid();
  private readonly local: number[] = [];
  private maxRadius = 0;

  constructor(private readonly maxGap: number) {}

  candidates(index: number): readonly number[] {
    return this.references[index]!.candidates;
  }

  moved(index: number, animal: Vec2i): boolean {
    const ref = this.references[index]!;
    return Math.abs(animal.x - ref.x) > DRIFT || Math.abs(animal.y - ref.y) > DRIFT;
  }

  needsSeparation(index: number): boolean { return this.references[index]!.dirty; }
  settled(index: number): void { this.references[index]!.dirty = false; }

  wake(index: number): void {
    const ref = this.references[index]!;
    ref.dirty = true;
    for (const j of ref.candidates) this.references[j]!.dirty = true;
  }

  prepare(live: readonly Body[]): void {
    if (live.length !== this.references.length) return this.rebuild(live);
    for (let i = 0; i < live.length; i++) {
      const body = live[i]!;
      const ref = this.references[i]!, a = body.animal;
      if (a !== ref.body || body.radius !== ref.radius) return this.rebuild(live);
      if (this.moved(i, a)) this.relocate(i, a);
      if (a.x === ref.lastX && a.y === ref.lastY && ref.movable === body.movable && ref.felled === a.resourceFelled) continue;
      this.wake(i);
      ref.lastX = a.x;
      ref.lastY = a.y;
      ref.movable = body.movable;
      ref.felled = a.resourceFelled;
    }
  }

  relocate(index: number, animal: Vec2i): void {
    const ref = this.references[index]!;
    for (const j of ref.candidates) {
      const other = this.references[j]!;
      const slot = other.candidates.indexOf(index);
      other.candidates[slot] = other.candidates[other.candidates.length - 1]!;
      other.candidates.pop();
      other.dirty = true;
    }
    ref.candidates.length = 0;
    ref.x = animal.x;
    ref.y = animal.y;
    ref.dirty = true;
    this.grid.insertOrUpdate(index, ref.x, ref.y);
    this.link(index, false);
  }

  private link(i: number, laterOnly: boolean): void {
    const a = this.references[i]!;
    const padding = this.maxGap + 2 * DRIFT;
    this.grid.queryRadiusInto(a.x, a.y, a.radius + this.maxRadius + padding, this.local);
    for (const j of this.local) {
      if (laterOnly ? j <= i : j === i) continue;
      const b = this.references[j]!;
      const bound = a.radius + b.radius + padding;
      if (Math.abs(a.x - b.x) >= bound || Math.abs(a.y - b.y) >= bound) continue;
      a.candidates.push(j);
      b.candidates.push(i);
      b.dirty = true;
    }
  }

  rebuild(live: readonly Body[]): void {
    const refs = this.references;
    this.grid.clear();
    this.maxRadius = 0;
    for (let i = 0; i < live.length; i++) {
      const { animal, radius, movable } = live[i]!;
      const ref = refs[i] ??= { radius, x: 0, y: 0, candidates: [], body: animal, lastX: 0, lastY: 0, dirty: true, movable };
      ref.x = ref.lastX = animal.x;
      ref.y = ref.lastY = animal.y;
      ref.radius = radius;
      ref.body = animal;
      ref.movable = movable;
      ref.felled = animal.resourceFelled;
      ref.dirty = true;
      ref.candidates.length = 0;
      this.grid.insertOrUpdate(i, ref.x, ref.y);
      this.maxRadius = Math.max(this.maxRadius, radius);
    }
    refs.length = live.length;
    for (let i = 0; i < refs.length; i++) this.link(i, true);
  }
}

export interface AnimalArea {
  animal: SimEntity;
  radius: number;
  baseReach: number;
  contactReach: number;
  claimRadiusSq: number;
  aggroRadiusSq: number;
  nearbyOwner?: number;
  nearest?: SimEntity;
  nearestSq: number;
  active: boolean;
  contacts: NearbyUnit[];
}

export interface NearbyUnit {
  unit: SimEntity;
  owner?: SimPlayerState;
  ownerId: number;
  defId: string;
  radius: number;
}

// The army usually outnumbers the animals. Index each animal's area of interest
// once, then distribute nearby units in roster (ID) order. Nothing polls distant armies.
const CELL_SHIFT = 12; // 4096 millitiles
export class NearbyUnits {
  private readonly rows: (AnimalArea[][] | undefined)[] = [];
  private readonly buckets: AnimalArea[][] = [];
  private readonly centers: { entry: AnimalArea; x: number; y: number; reach: number }[] = [];
  private readonly colliders: (NearbyUnit | undefined)[] = [];
  private readonly claimFrame: number[] = [];
  private frame = 0;
  private version = -1;
  private maxRadius = 0;

  isClaimed(id: EntityId): boolean { return this.claimFrame[id] === this.frame; }
  animalsAt(point: Vec2i): readonly AnimalArea[] | undefined {
    return this.rows[point.y >> CELL_SHIFT]?.[point.x >> CELL_SHIFT];
  }

  private radiusOf(def: EntityDef): number {
    return def.kind === 'unit' && !def.tags.includes('herdable') && (def.footprint.passabilityMask & PassabilityDomain.LAND)
      ? def.footprint.radiusMilli ?? 300 : -1;
  }

  private indexAreas(live: readonly AnimalArea[], goalPadding: number): void {
    const refs = this.centers;
    let rebuild = refs.length !== live.length;
    for (let i = 0; i < live.length; i++) {
      const entry = live[i]!, a = entry.animal, ref = refs[i];
      entry.contacts.length = 0;
      entry.active = false;
      entry.nearbyOwner = undefined;
      entry.nearest = undefined;
      entry.nearestSq = entry.aggroRadiusSq;
      if (rebuild) continue;
      const reach = Math.max(entry.baseReach, entry.contactReach + Math.max(this.maxRadius, goalPadding));
      if (ref?.entry !== entry || reach !== ref.reach || Math.abs(a.x - ref.x) > DRIFT || Math.abs(a.y - ref.y) > DRIFT) rebuild = true;
    }
    if (!rebuild) return;
    for (const area of this.buckets) area.length = 0;
    for (let i = 0; i < live.length; i++) {
      const entry = live[i]!, { x, y } = entry.animal;
      const reach = Math.max(entry.baseReach, entry.contactReach + Math.max(this.maxRadius, goalPadding));
      const ref = refs[i] ??= { entry, x, y, reach };
      ref.entry = entry; ref.x = x; ref.y = y; ref.reach = reach;
      const pad = reach + DRIFT;
      const x0 = (x - pad) >> CELL_SHIFT, x1 = (x + pad) >> CELL_SHIFT;
      const y0 = (y - pad) >> CELL_SHIFT, y1 = (y + pad) >> CELL_SHIFT;
      for (let cy = y0; cy <= y1; cy++) {
        const row = this.rows[cy] ??= [];
        for (let cx = x0; cx <= x1; cx++) {
          let area = row[cx];
          if (!area) this.buckets.push(area = row[cx] = []);
          area.push(entry);
        }
      }
    }
    refs.length = live.length;
  }

  update(engine: SimEngine, live: readonly AnimalArea[], goalPadding: number): void {
    const version = engine.entities.buildingTopologyVersion;
    if (this.version !== version) {
      this.version = version;
      this.maxRadius = 0;
      this.colliders.length = 0;
      for (const def of engine.registry.entities.values()) this.maxRadius = Math.max(this.maxRadius, this.radiusOf(def));
      for (const player of engine.players.values()) for (const def of player.resolvedDefs.values()) {
        this.maxRadius = Math.max(this.maxRadius, this.radiusOf(def));
      }
    }
    this.indexAreas(live, goalPadding);
    this.frame++;
    for (const unit of engine.entities.roster.units) {
      if (unit.gatherTargetId !== undefined && unit.action !== 'dead' && unit.garrisonedInId === undefined) {
        this.claimFrame[unit.gatherTargetId] = this.frame;
      }
      const area = this.rows[unit.y >> CELL_SHIFT]?.[unit.x >> CELL_SHIFT];
      if (!area?.length || unit.ownerId === GAIA_PLAYER_ID || unit.hp <= 0 || unit.action === 'dead' || unit.garrisonedInId !== undefined) continue;
      let cached = this.colliders[unit.id];
      if (!cached || cached.unit !== unit || cached.ownerId !== unit.ownerId || cached.defId !== unit.defId) {
        const owner = engine.players.get(unit.ownerId), def = owner?.resolvedDefs.get(unit.defId) ?? engine.registry.getEntity(unit.defId);
        cached = this.colliders[unit.id] = { unit, owner, ownerId: unit.ownerId, defId: unit.defId, radius: this.radiusOf(def) };
      }
      if (cached.owner?.defeated || cached.radius < 0) continue;
      for (const entry of area) {
        // The contact radius includes one full gait step; separation uses the post-move center.
        const dx = unit.x - entry.animal.x, dy = unit.y - entry.animal.y;
        const sq = dx * dx + dy * dy;
        const contact = entry.contactReach + cached.radius, reach = Math.max(entry.baseReach, contact);
        if (sq > reach * reach) continue;
        entry.active = true;
        if (sq <= contact * contact) entry.contacts.push(cached);
        if (sq <= entry.claimRadiusSq) {
          if (entry.nearbyOwner === undefined) entry.nearbyOwner = unit.ownerId;
          else if (entry.nearbyOwner !== unit.ownerId) entry.nearbyOwner = GAIA_PLAYER_ID;
        }
        // Ascending roster ID breaks distance ties. Keep the boundary inclusive.
        if (sq < entry.nearestSq || (!entry.nearest && sq === entry.nearestSq)) {
          entry.nearest = unit;
          entry.nearestSq = sq;
        }
      }
    }
  }
}

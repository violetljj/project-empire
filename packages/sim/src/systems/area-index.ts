import type { Vec2i } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity } from '../types.js';

/** A system takes a position snapshot at its own phase boundary. The grid keys are
 * roster slots: a sorted roster therefore yields ID-ordered broad-phase candidates. */
export class EntityAreaIndex {
  private readonly grid = new SpatialHashGrid();
  private readonly members: SimEntity[] = [];
  private readonly slots: number[] = [];
  private readonly result: SimEntity[] = [];

  sync(entities: readonly SimEntity[]): this {
    for (let i = entities.length; i < this.members.length; i++) this.grid.remove(i);
    for (let i = 0; i < entities.length; i++) {
      const e = entities[i]!;
      this.members[i] = e;
      this.grid.insertOrUpdate(i, e.x, e.y);
    }
    this.members.length = entities.length;
    return this;
  }

  /** Spawns during a pulse have increasing IDs and must be visible to the next emitter. */
  append(entity: SimEntity): void {
    this.grid.insertOrUpdate(this.members.length, entity.x, entity.y);
    this.members.push(entity);
  }

  /** Borrowed until the next query on this index. Apply the effect's precise distance test. */
  around(point: Vec2i, radius: number): readonly SimEntity[] {
    this.grid.queryRadiusInto(point.x, point.y, radius, this.slots);
    for (let i = 0; i < this.slots.length; i++) this.result[i] = this.members[this.slots[i]!]!;
    this.result.length = this.slots.length;
    return this.result;
  }
}

const unitGrids = new WeakMap<SimEngine, EntityAreaIndex>();
const buildingGrids = new WeakMap<SimEngine, EntityAreaIndex>();

function area(engine: SimEngine, pool: WeakMap<SimEngine, EntityAreaIndex>, entities: readonly SimEntity[]): EntityAreaIndex {
  let index = pool.get(engine);
  if (!index) pool.set(engine, index = new EntityAreaIndex());
  return index.sync(entities);
}

export const unitArea = (engine: SimEngine): EntityAreaIndex => area(engine, unitGrids, engine.entities.roster.units);
export const buildingArea = (engine: SimEngine): EntityAreaIndex => area(engine, buildingGrids, engine.entities.roster.buildings);

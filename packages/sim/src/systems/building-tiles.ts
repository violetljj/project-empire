import type { SimEntity } from '../types.js';

const empty: readonly SimEntity[] = [];
const anchor = Symbol('building tile anchor');
interface Anchor {
  x?: number; y?: number; width: number; height: number; index?: BuildingTiles;
}
type AnchoredBuilding = SimEntity & { [anchor]: Anchor };

/** Building anchors and footprints use tiles; neighbouring walls query the outer
 * perimeter as well. Separate row keys keep off-map neighbours from wrapping. */
export class BuildingTiles {
  private readonly rows = new Map<number, Map<number, SimEntity[]>>();
  private static readonly descriptors = {
    tileX: { configurable: true, enumerable: true,
      get(this: AnchoredBuilding) { return this[anchor].x; },
      set(this: AnchoredBuilding, x: number | undefined) { BuildingTiles.relocate(this, x, this[anchor].y); } },
    tileY: { configurable: true, enumerable: true,
      get(this: AnchoredBuilding) { return this[anchor].y; },
      set(this: AnchoredBuilding, y: number | undefined) { BuildingTiles.relocate(this, this[anchor].x, y); } },
  };

  /** Install shared accessors before the ordinary data properties exist. This
   * keeps the common V8 object shape for all spawned buildings. */
  static initialize(entity: SimEntity, x: number | undefined, y: number | undefined): void {
    Object.defineProperty(entity, anchor, { value: { x, y, width: 0, height: 0 } satisfies Anchor });
    Object.defineProperties(entity, BuildingTiles.descriptors);
  }

  private static relocate(entity: AnchoredBuilding, x: number | undefined, y: number | undefined): void {
    const state = entity[anchor];
    if (state.x === x && state.y === y) return;
    state.index?.update(entity, state.x, state.y, state.width, state.height, false);
    state.x = x;
    state.y = y;
    state.index?.update(entity, x, y, state.width, state.height, true);
  }

  at(x: number, y: number): readonly SimEntity[] { return this.rows.get(y)?.get(x) ?? empty; }

  within(x: number, y: number, width: number, height: number): SimEntity[] {
    const found = new Set<SimEntity>();
    for (let row = y; row < y + height; row++) {
      const cells = this.rows.get(row);
      if (!cells) continue;
      for (let col = x; col < x + width; col++) {
        const entries = cells.get(col);
        if (entries) for (const building of entries) found.add(building);
      }
    }
    return [...found].sort((a, b) => a.id - b.id);
  }

  private update(entity: SimEntity, tileX: number | undefined, tileY: number | undefined,
    width: number, height: number, add: boolean): void {
    if (tileX === undefined || tileY === undefined) return;
    for (let y = tileY; y < tileY + height; y++) {
      let cells = this.rows.get(y);
      if (!cells) this.rows.set(y, cells = new Map());
      for (let x = tileX; x < tileX + width; x++) {
        const entries = cells.get(x);
        if (add) {
          if (entries) entries.push(entity);
          else cells.set(x, [entity]);
        } else if (entries) {
          entries.splice(entries.indexOf(entity), 1);
          if (!entries.length) cells.delete(x);
        }
      }
      if (!cells.size) this.rows.delete(y);
    }
  }

  track(entity: SimEntity, width: number, height: number): void {
    if (!(anchor in entity)) BuildingTiles.initialize(entity, entity.tileX, entity.tileY);
    const state = (entity as AnchoredBuilding)[anchor];
    state.width = width;
    state.height = height;
    state.index = this;
    this.update(entity, state.x, state.y, width, height, true);
  }

  untrack(entity: SimEntity): void {
    const state = (entity as AnchoredBuilding)[anchor];
    this.update(entity, state.x, state.y, state.width, state.height, false);
    state.index = undefined;
  }
}

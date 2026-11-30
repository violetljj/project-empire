import { MILLI_TILE, type EntityDef, type EntityRenderState, type MapDocument } from '@empire/contracts';

export function hasFixedCombatFacing(def: EntityDef | undefined): boolean {
  return def?.kind === 'building' && !!def.combat?.weapons.length &&
    !def.footprint.isGate && !def.tags.includes('wall');
}

const placementKey = (defId: string, x: number, y: number) => `${defId}:${x},${y}`;

/** Snapshot facing becomes weapon aim. The map still carries the original building heading. */
export class BuildingPlacementFacing {
  private readonly headings = new Map<string, number>();

  constructor(placements: MapDocument['placements'], defs: ReadonlyMap<string, EntityDef>) {
    for (const { defId, tileX, tileY, facingMilliDeg } of placements) {
      if (facingMilliDeg && hasFixedCombatFacing(defs.get(defId))) {
        this.headings.set(placementKey(defId, tileX, tileY), facingMilliDeg);
      }
    }
  }

  get(entity: EntityRenderState, def: EntityDef | undefined): number | undefined {
    if (!def || !hasFixedCombatFacing(def)) return undefined;
    const halfW = def.footprint.shape === 'grid' ? (entity.footprintTilesX ?? def.footprint.tilesX ?? 1) / 2 : .5;
    const halfH = def.footprint.shape === 'grid' ? (entity.footprintTilesY ?? def.footprint.tilesY ?? 1) / 2 : .5;
    const x = Math.floor(entity.x / MILLI_TILE - halfW);
    const y = Math.floor(entity.y / MILLI_TILE - halfH);
    return this.headings.get(placementKey(entity.defId, x, y)) ?? 0;
  }
}

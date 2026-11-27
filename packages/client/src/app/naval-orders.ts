import { MILLI_TILE, type EntityDef, type EntityRenderState, type MapDocument, type Vec2i } from '@empire/contracts';

export function isLoadedTransport(unit: EntityRenderState, def: EntityDef): boolean {
  return unit.kind === 'unit' && unit.action !== 'dead' && (unit.garrisonCount ?? 0) > 0 && def.tags.includes('transport');
}

export function isLandingGround(map: MapDocument | null, point: Vec2i, allowShallows = false): boolean {
  const x = Math.floor(point.x / MILLI_TILE), y = Math.floor(point.y / MILLI_TILE);
  if (!map || x < 0 || y < 0 || x >= map.width || y >= map.height) return false;
  const tile = map.terrain[y * map.width + x];
  return !!tile && tile !== 'deep_water' && (allowShallows || tile !== 'shallow_water');
}

export function economicAction(unit: EntityRenderState, unitDef: EntityDef, target: EntityRenderState, def: EntityDef) {
  if (unit.kind !== 'unit' || unit.action === 'dead' || target.action === 'dead') return;
  const boat = unitDef.tags.includes('fishing_boat');
  if (!boat && !unitDef.tags.includes('villager')) return;
  if ((target.constructionProgress ?? 1) < 1) {
    if (!boat && target.kind === 'building' && unit.ownerId === target.ownerId) return 'build';
    return;
  }
  if (def.resourceNode && (target.resourceRemaining ?? 1) > 0) {
    if (boat ? def.tags.includes('fish') : !def.tags.includes('deep_fish')) return 'gather';
  }
  if (target.ownerId === unit.ownerId && target.kind === 'building' && (unit.carryAmount ?? 0) > 0 &&
      unit.carryType && def.dropOffResources?.includes(unit.carryType) && (!boat || def.tags.includes('dock'))) return 'deposit';
}

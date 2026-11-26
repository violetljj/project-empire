import { MILLI_TILE, type EntityDef, type Vec2i, type WeaponDef } from '@empire/contracts';
import { clampInt } from '@empire/math';
import { clearSweep, type TravelProfile } from './clearance.js';
import { planRoute } from './march.js';
import type { NavGrid } from './nav-grid.js';

type Footprint = EntityDef['footprint'];
const DOCK_MARGIN = 80;

export function inBuildingStrikeRange(
  from: Vec2i, center: Vec2i, footprint: Footprint, weapon: WeaponDef, radius: number,
): boolean {
  const dx = Math.max(0, Math.abs(from.x - center.x) - (footprint.tilesX ?? 1) * MILLI_TILE / 2);
  const dy = Math.max(0, Math.abs(from.y - center.y) - (footprint.tilesY ?? 1) * MILLI_TILE / 2);
  const reach = Math.max(weapon.maxRangeMilli, radius + DOCK_MARGIN);
  return dx * dx + dy * dy <= reach * reach;
}

/** Approach the closest accessible face, including an exposed portion of a walled-in building. */
export function buildingAttackPath(
  nav: NavGrid, from: Vec2i, center: Vec2i, footprint: Footprint, profile: TravelProfile,
): Vec2i[] {
  const halfX = (footprint.tilesX ?? 1) * MILLI_TILE / 2;
  const halfY = (footprint.tilesY ?? 1) * MILLI_TILE / 2;
  const left = center.x - halfX, right = center.x + halfX;
  const top = center.y - halfY, bottom = center.y + halfY;
  const gap = profile.radius + DOCK_MARGIN;
  const x = clampInt(from.x, left, right), y = clampInt(from.y, top, bottom);
  const candidates = [{ x, y: top - gap }, { x, y: bottom + gap },
    { x: left - gap, y }, { x: right + gap, y }];
  for (let along = left + MILLI_TILE / 2; along < right; along += MILLI_TILE) {
    if (along !== x) candidates.push({ x: along, y: top - gap }, { x: along, y: bottom + gap });
  }
  for (let along = top + MILLI_TILE / 2; along < bottom; along += MILLI_TILE) {
    if (along !== y) candidates.push({ x: left - gap, y: along }, { x: right + gap, y: along });
  }
  const travel = (p: Vec2i) => (p.x - from.x) ** 2 + (p.y - from.y) ** 2;
  candidates.sort((a, b) => travel(a) - travel(b) || a.y - b.y || a.x - b.x);
  for (const goal of candidates) {
    if (!clearSweep(nav, goal, goal, profile)) continue;
    const path = planRoute(nav, from, goal, profile);
    if (path.length) return path;
  }
  return [];
}

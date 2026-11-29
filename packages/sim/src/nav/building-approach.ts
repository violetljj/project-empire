import { MILLI_TILE, type EntityDef, type EntityId, type Vec2i, type WeaponDef } from '@empire/contracts';
import { clampInt, type SpatialHashGrid } from '@empire/math';
import { entityFootprint, type SimEntity } from '../types.js';
import { clearSweep, type TravelProfile } from './clearance.js';
import { planRoute } from './march.js';
import type { NavGrid } from './nav-grid.js';

type Footprint = Pick<EntityDef['footprint'], 'tilesX' | 'tilesY'>;
const DOCK_MARGIN = 80;
const MELEE_BUILDING_MARGIN = 130;

export function buildingStrikeReach(weapon: WeaponDef, radius: number, extraRange = 0): number {
  const dock = radius + DOCK_MARGIN;
  if (weapon.projectileSpeedMilliPerTick <= 0) {
    return Math.max(dock, Math.min(weapon.maxRangeMilli + extraRange, radius + MELEE_BUILDING_MARGIN));
  }
  return Math.max(weapon.maxRangeMilli + extraRange, dock);
}

export function inBuildingStrikeRange(
  from: Vec2i, center: Vec2i, footprint: Footprint, weapon: WeaponDef, radius: number, extraRange = 0,
): boolean {
  const dx = Math.max(0, Math.abs(from.x - center.x) - (footprint.tilesX ?? 1) * MILLI_TILE / 2);
  const dy = Math.max(0, Math.abs(from.y - center.y) - (footprint.tilesY ?? 1) * MILLI_TILE / 2);
  const reach = buildingStrikeReach(weapon, radius, extraRange);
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

interface SiegeContext {
  nav: NavGrid;
  spatial: SpatialHashGrid;
  entities: ReadonlyMap<EntityId, SimEntity>;
  getDef: (entity: SimEntity) => EntityDef;
}

// Clockwise from the north face. The signed outward distance also picks the
// correct face for a rectangular (rather than necessarily square) footprint.
function edgeOf(x: number, y: number, hx: number, hy: number): number {
  const distances = [-y - hy, x - hx, y - hy, -x - hx];
  return distances.indexOf(Math.max(...distances));
}

function edgePoint(center: Vec2i, hx: number, hy: number, face: number, along: number, gap: number): Vec2i {
  if (face === 0) return { x: center.x + along, y: center.y - hy - gap };
  if (face === 1) return { x: center.x + hx + gap, y: center.y + along };
  if (face === 2) return { x: center.x + along, y: center.y + hy + gap };
  return { x: center.x - hx - gap, y: center.y + along };
}

interface Berth { point: Vec2i; face: number; along: number }
const squared = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** Stay outside strike range while walking around the corners. Combat stops a
 * melee attacker on its first legal hit, even before its assigned berth. */
function flankRoute(nav: NavGrid, from: Vec2i, center: Vec2i, hx: number, hy: number,
                    berth: Berth, profile: TravelProfile, reach: number): Vec2i[] {
  const outer = reach + 2 * profile.radius + DOCK_MARGIN;
  const rx = hx + outer, ry = hy + outer;
  const sx = from.x - center.x, sy = from.y - center.y;
  const near = edgeOf(sx, sy, hx, hy);
  const entry = edgePoint(center, hx, hy, near,
    near % 2 ? clampInt(sy, -ry, ry) : clampInt(sx, -rx, rx), outer);
  const stage = edgePoint(center, hx, hy, berth.face, berth.along, outer);
  const corners = [[rx, -ry], [rx, ry], [-rx, ry], [-rx, -ry]] as const;
  const paths = [1, -1].map(turn => {
    const points = [entry];
    for (let face = near; face !== berth.face; face = (face + turn + 4) % 4) {
      const [dx, dy] = corners[(face + (turn > 0 ? 0 : 3)) % 4]!;
      points.push({ x: center.x + dx, y: center.y + dy });
    }
    points.push(stage);
    // Length after entry is exact Manhattan distance on this rectangular ring.
    const length = points.slice(1).reduce((sum, pt, i) =>
      sum + Math.abs(pt.x - points[i]!.x) + Math.abs(pt.y - points[i]!.y), 0);
    return { points, length };
  }).sort((a, b) => a.length - b.length);

  for (const { points } of paths) {
    if (!clearSweep(nav, stage, berth.point, profile)) continue;
    // Enter at the last visible point on the current side. Skipping the
    // opposite corner would let a diagonal approach brush another face.
    let first = 0;
    if (points.length > 1 && clearSweep(nav, from, points[1]!, profile)) {
      const outsideNear = near === 0 ? -sy >= ry : near === 1 ? sx >= rx : near === 2 ? sy >= ry : -sx >= rx;
      if (outsideNear) first = 1;
    }
    const route = planRoute(nav, from, points[first]!, profile);
    if (!route.length) continue;
    let visible = true;
    for (let i = first + 1; i < points.length; i++) {
      if (!clearSweep(nav, points[i - 1]!, points[i]!, profile)) { visible = false; break; }
      route.push(points[i]!);
    }
    if (visible) return [...route, berth.point];
  }
  return [];
}

export function siegeApproach(ctx: SiegeContext, unit: SimEntity, target: SimEntity, profile: TravelProfile,
                              crew: readonly EntityId[], retry = false): Vec2i[] {
  const footprint = entityFootprint(target, ctx.getDef(target));
  const weapon = ctx.getDef(unit).combat?.weapons[0];
  if (!weapon || weapon.projectileSpeedMilliPerTick) {
    return buildingAttackPath(ctx.nav, unit, target, footprint, profile);
  }
  const hx = (footprint.tilesX ?? 1) * MILLI_TILE / 2, hy = (footprint.tilesY ?? 1) * MILLI_TILE / 2;
  const gap = profile.radius + DOCK_MARGIN;
  const reach = buildingStrikeReach(weapon, profile.radius);
  const parked: { position: Vec2i; radius: number }[] = [];
  const loads = [0, 0, 0, 0];
  const nearby = ctx.spatial.queryRadius(target.x, target.y, Math.max(hx, hy) + reach + 2 * MILLI_TILE);
  const others = [...new Set([...crew, ...nearby])].sort((a, b) => a - b);
  for (const id of others) {
    if (id === unit.id) continue;
    const other = ctx.entities.get(id)!;
    const def = ctx.getDef(other);
    const radius = def.footprint.radiusMilli ?? 300;
    const otherWeapon = def.combat?.weapons[0];
    let point: Vec2i = other;
    const fighting = other.action === 'attacking' || other.action === 'idle' || other.attackMoveTarget !== undefined;
    if (fighting && other.targetEntityId === target.id && otherWeapon && !otherWeapon.projectileSpeedMilliPerTick) {
      const goal = other.waypoints.at(-1);
      // The command dispatcher may still hold a provisional path to a nearby
      // tile. Only a real face berth, or a fighter already in range, reserves a lane.
      if (goal && Math.max(Math.abs(goal.x - target.x) - hx, Math.abs(goal.y - target.y) - hy) === radius + DOCK_MARGIN) point = goal;
      else if (!inBuildingStrikeRange(other, target, footprint, otherWeapon, radius)) continue;
      const dx = point.x - target.x, dy = point.y - target.y;
      const face = edgeOf(dx, dy, hx, hy);
      loads[face] = loads[face]! + 1;
      point = edgePoint(target, hx, hy, face, face % 2 ? dy : dx, gap);
    } else if (other.waypoints.length) continue;
    parked.push({ position: point, radius });
  }

  if (crew.length < 2 && !retry) {
    const direct = buildingAttackPath(ctx.nav, unit, target, footprint, profile);
    const end = direct.at(-1);
    if (end && !parked.some(p => squared(p.position, end) < (p.radius + profile.radius + 16) ** 2)) return direct;
  }
  const previous = retry ? unit.waypoints.at(-1) : undefined;
  const candidates: (Berth & { used: boolean; repeat: boolean })[] = [];
  for (let face = 0; face < 4; face++) {
    const half = face % 2 ? hy : hx;
    const count = Math.max(1, Math.floor(2 * half / (2 * profile.radius + DOCK_MARGIN)));
    for (let i = 0; i < count; i++) {
      const along = Math.floor((2 * i + 1) * half / count) - half;
      const point = edgePoint(target, hx, hy, face, along, gap);
      if (!clearSweep(ctx.nav, point, point, profile)) continue;
      const used = parked.some(p => squared(p.position, point) < (p.radius + profile.radius + 16) ** 2);
      candidates.push({ point, face, along, used, repeat: !!previous && squared(point, previous) < profile.radius ** 2 });
    }
  }
  candidates.sort((a, b) => Number(a.used) - Number(b.used) || Number(a.repeat) - Number(b.repeat) ||
    loads[a.face]! - loads[b.face]! || Math.abs(a.along) - Math.abs(b.along) ||
    squared(unit, a.point) - squared(unit, b.point) || a.face - b.face || a.along - b.along);
  for (const berth of candidates) {
    const route = flankRoute(ctx.nav, unit, target, hx, hy, berth, profile, reach);
    if (route.length) return route;
    // A walled-in face may have just one reachable strip and no staging lane.
    const direct = planRoute(ctx.nav, unit, berth.point, profile);
    if (direct.length) return direct;
  }
  return buildingAttackPath(ctx.nav, unit, target, footprint, profile);
}

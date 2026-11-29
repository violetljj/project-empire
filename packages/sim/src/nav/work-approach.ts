import type { EntityId, Vec2i } from '@empire/contracts';
import type { MovementContext } from '../systems/movement.js';
import type { SimEntity } from '../types.js';
import { clearSweep, type TravelProfile } from './clearance.js';
import { planRoute, routeAroundObstacle } from './march.js';

type WorkContext = Pick<MovementContext, 'nav' | 'spatial' | 'entities' | 'getDef'>;
export type WorkCrews = ReadonlyMap<EntityId, EntityId[]>;

export function workTargetId(e: SimEntity): EntityId | undefined {
  if (e.action === 'gathering') return e.gatherTargetId;
  if (e.action === 'returning') return e.dropOffTargetId;
  if (e.action === 'building') return e.targetEntityId;
}

const sectors = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]] as const;
interface Berth { point: Vec2i; rank: number; travel: number }
interface Body { position: Vec2i; radius: number }

/** Reserve actual work positions as well as the final berth of each en-route coworker. */
function occupied(ctx: WorkContext, worker: SimEntity, target: SimEntity, crew: readonly EntityId[],
                  distance: number): Body[] {
  const nearby = ctx.spatial.queryRadius(target.x, target.y, distance);
  const ids = [...new Set([...nearby, ...crew])].sort((a, b) => a - b);
  const bodies: Body[] = [];
  for (const id of ids) {
    if (id === worker.id || id === target.id) continue;
    const other = ctx.entities.get(id)!;
    const radius = ctx.getDef(other).footprint.radiusMilli ?? 300;
    bodies.push({ position: other, radius });
    const end = other.waypoints.at(-1);
    if (end && workTargetId(other) !== undefined) bodies.push({ position: end, radius });
  }
  return bodies;
}

export function workApproach(ctx: WorkContext, worker: SimEntity, target: SimEntity, profile: TravelProfile,
                             crews: WorkCrews, rotate = 0): Vec2i[] {
  const def = ctx.getDef(target);
  const fp = def.footprint;
  const halfX = (fp.tilesX ?? 1) * 500, halfY = (fp.tilesY ?? 1) * 500;
  const gap = profile.radius + 70;
  const crew = crews.get(target.id) ?? [];
  const bodies = occupied(ctx, worker, target, crew, Math.max(halfX, halfY) + gap + 2000);
  const berths: Berth[] = [];

  for (let rank = 0; rank < sectors.length; rank++) {
    const [dx, dy] = sectors[(worker.id + rank + rotate) % sectors.length]!;
    const add = (x: number, y: number) => {
      const point = { x: target.x + x, y: target.y + y };
      // Two workers can each stop 24 milli short of a reserved destination.
      if (bodies.some(({ position, radius }) =>
        (point.x - position.x) ** 2 + (point.y - position.y) ** 2 < (profile.radius + radius + 48) ** 2)) return;
      if (!clearSweep(ctx.nav, point, point, profile)) return;
      berths.push({ point, rank, travel: (point.x - worker.x) ** 2 + (point.y - worker.y) ** 2 });
    };
    if (def.resourceNode?.isFarm) {
      add(dx * 450, dy * 450);
    } else if (fp.shape === 'circle') {
      const distance = (fp.radiusMilli ?? 300) + gap;
      const offset = dx && dy ? Math.trunc(distance * 707 / 1000) : distance;
      add(dx * offset, dy * offset);
    } else if (dx && dy) {
      // Both shoulders of a rounded corner can be open, or only its diagonal pocket.
      const near = Math.trunc(gap * 7 / 25), far = Math.trunc(gap * 24 / 25);
      add(dx * (halfX + far), dy * (halfY + near));
      add(dx * (halfX + near), dy * (halfY + far));
      add(dx * (halfX + gap), dy * (halfY + gap));
    } else {
      // Sample the whole exposed face. Two workers can fit on a one-tile face
      // even when adjacent trees close both corners and the three other faces.
      const half = dx ? halfY : halfX;
      for (let along = -half; along <= half; along += 250) {
        add(dx ? dx * (halfX + gap) : along, dy ? dy * (halfY + gap) : along);
      }
    }
  }
  // Take a berth on the accessible side before routing around the deposit.
  // Reservations spread the crew without sending two incoming workers across
  // each other's paths just because their IDs prefer opposite sides.
  berths.sort((a, b) => (rotate ? a.rank - b.rank : 0) || a.travel - b.travel || a.rank - b.rank);
  for (const { point } of berths) {
    if (clearSweep(ctx.nav, worker, point, profile)) return [point];
  }
  // When the shortcut uses this exact mask, the first pass already ran the
  // same clearance sweep for every berth.
  const route = ctx.nav.shortcutMask(profile.mask) === profile.mask ? routeAroundObstacle : planRoute;
  for (const { point } of berths) {
    const path = route(ctx.nav, worker, point, profile);
    if (path.length) return path;
  }
  return [];
}

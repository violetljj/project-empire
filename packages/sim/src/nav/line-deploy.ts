import { MILLI_TILE, type Vec2i } from '@empire/contracts';
import { atan2MilliDeg, cosDegMilli, distMilli, normalizeMilli, sinDegMilli } from '@empire/math';
import type { FormationMember } from './formation.js';

/** Positive angles turn clockwise on the map (+x east, +y south). */
export function lineFacing(start: Vec2i, end?: Vec2i, facingMilliDeg?: number): number | undefined {
  if (!end || distMilli(start.x, start.y, end.x, end.y) < MILLI_TILE) return;
  const facing = facingMilliDeg ?? atan2MilliDeg(end.x - start.x, start.y - end.y);
  return ((facing % 360_000) + 360_000) % 360_000;
}

export function planDrawnLine(members: readonly FormationMember[], start: Vec2i, end: Vec2i,
                              facingMilliDeg: number): Map<number, Vec2i> {
  const dx = end.x - start.x, dy = end.y - start.y;
  const normal = normalizeMilli(-dy, dx);
  // The drag anchors the front rank. An explicit reverse facing puts the rear ranks on the other side.
  const side = normal.x * cosDegMilli(facingMilliDeg / 1000) + normal.y * sinDegMilli(facingMilliDeg / 1000) >= 0 ? 1 : -1;
  let radius = 0;
  for (const m of members) radius = Math.max(radius, m.radius);
  const pitch = Math.max(MILLI_TILE, 2 * radius + 300);
  const columns = 1 + Math.floor(distMilli(start.x, start.y, end.x, end.y) / pitch);
  const ordered = [...members].sort((a, b) => a.rank - b.rank ||
    (a.x - b.x) * dx + (a.y - b.y) * dy || a.id - b.id);
  const slots = new Map<number, Vec2i>();
  let depth = 0;
  for (let first = 0; first < ordered.length;) {
    let last = first + 1;
    while (last < ordered.length && ordered[last]!.rank === ordered[first]!.rank) last++;
    // A short drag wraps large ranks into rows with enough room for each unit's hull.
    const rowCount = Math.ceil((last - first) / columns);
    for (let row = 0; row < rowCount; row++, depth += pitch) {
      const begin = first + Math.floor(row * (last - first) / rowCount);
      const stop = first + Math.floor((row + 1) * (last - first) / rowCount);
      for (let i = begin; i < stop; i++) {
        const numerator = stop - begin === 1 ? 1 : i - begin;
        const denominator = stop - begin === 1 ? 2 : stop - begin - 1;
        slots.set(ordered[i]!.id, {
          x: start.x + Math.trunc(dx * numerator / denominator) - Math.trunc(normal.x * side * depth / MILLI_TILE),
          y: start.y + Math.trunc(dy * numerator / denominator) - Math.trunc(normal.y * side * depth / MILLI_TILE),
        });
      }
    }
    first = last;
  }
  return slots;
}

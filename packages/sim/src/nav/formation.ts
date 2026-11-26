import { MILLI_TILE, type FormationType, type Vec2i } from '@empire/contracts';
import { isqrt, normalizeMilli } from '@empire/math';

export interface FormationMember extends Vec2i {
  id: number;
  rank: number;
  radius: number;
}

interface ProjectedMember {
  id: number;
  rank: number;
  side: number;
  depth: number;
}

export class FormationPlanner {
  /** The target is the centroid of the slots. Facing is a direction, in map coordinates. */
  static plan(
    members: readonly FormationMember[],
    target: Vec2i,
    formation: FormationType,
    facing?: Vec2i,
  ): Map<number, Vec2i> {
    const result = new Map<number, Vec2i>();
    if (members.length === 0) return result;
    let sumX = 0;
    let sumY = 0;
    let largestRadius = 0;
    for (const member of members) {
      sumX += member.x;
      sumY += member.y;
      largestRadius = Math.max(largestRadius, member.radius);
    }
    const centerX = Math.trunc(sumX / members.length);
    const centerY = Math.trunc(sumY / members.length);
    let dx = facing?.x ?? target.x - centerX;
    let dy = facing?.y ?? target.y - centerY;
    if (dx === 0 && dy === 0) dy = MILLI_TILE;
    // Keep normalization accurate for a direction supplied as (1,1), for example.
    if (Math.max(Math.abs(dx), Math.abs(dy)) < MILLI_TILE) {
      dx *= MILLI_TILE;
      dy *= MILLI_TILE;
    }
    const forward = normalizeMilli(dx, dy);
    const ordered: ProjectedMember[] = members.map(m => ({
      id: m.id,
      rank: m.rank,
      side: (m.y - centerY) * forward.x - (m.x - centerX) * forward.y,
      depth: (m.x - centerX) * forward.x + (m.y - centerY) * forward.y,
    }));
    ordered.sort((a, b) => a.rank - b.rank || b.depth - a.depth || a.side - b.side || a.id - b.id);

    const squareWidth = isqrt(members.length - 1) + 1;
    const columns = formation === 'line' ? 2 * squareWidth : squareWidth;
    const compactPitch = Math.max(900, 2 * largestRadius + 300);
    // A late unit must fit between two parked neighbors with room for steering error.
    const lanePitch = Math.max(compactPitch, 4 * largestRadius + 120);
    const sidePitch = formation === 'staggered' ? Math.trunc(lanePitch * 7 / 4) : lanePitch;
    const stagger = formation === 'staggered' ? Math.trunc(sidePitch / 8) : 0;
    // Alternate rows shift by 2*stagger. Keep the actual nearest diagonal slot 1.75x out.
    const loosePitch = Math.trunc(compactPitch * 7 / 4);
    const depthPitch = formation === 'staggered'
      ? isqrt(loosePitch * loosePitch - 4 * stagger * stagger)
      : compactPitch;
    const slots: Array<{ id: number; side: number; depth: number }> = [];
    let row = 0;
    let sideSum = 0;
    let depthSum = 0;

    // Keep rank boundaries between rows and distribute the last short row evenly.
    for (let start = 0; start < ordered.length;) {
      let end = start + 1;
      while (end < ordered.length && ordered[end]!.rank === ordered[start]!.rank) end++;
      const count = end - start;
      const rows = Math.ceil(count / columns);
      for (let r = 0; r < rows; r++, row++) {
        const first = start + Math.floor(r * count / rows);
        const last = start + Math.floor((r + 1) * count / rows);
        const line = ordered.slice(first, last);
        line.sort((a, b) => a.side - b.side || b.depth - a.depth || a.id - b.id);
        const leftWing = Math.floor((line.length + (row % 2)) / 2);
        // Preserve columns across short rows. A half-cell shift would close the lane
        // in front of the next row, despite each individual row having enough clearance.
        const firstColumn = Math.floor((columns - line.length) / 2);
        for (let col = 0; col < line.length; col++) {
          let side = (firstColumn + col) * sidePitch;
          if (formation === 'staggered') {
            side += row % 2 === 0 ? -stagger : stagger;
          } else if (formation === 'flank') {
            // Keep the center clear, even when alternate wings receive an odd member.
            side = col < leftWing
              ? (col - leftWing) * sidePitch - Math.trunc(sidePitch / 2)
              : (col - leftWing + 1) * sidePitch + Math.trunc(sidePitch / 2);
          }
          const depth = -row * depthPitch;
          slots.push({ id: line[col]!.id, side, depth });
          sideSum += side;
          depthSum += depth;
        }
      }
      start = end;
    }

    const sideCenter = Math.trunc(sideSum / slots.length);
    const depthCenter = Math.trunc(depthSum / slots.length);
    for (const slot of slots) {
      const side = slot.side - sideCenter;
      const depth = slot.depth - depthCenter;
      result.set(slot.id, {
        x: target.x + Math.trunc((forward.x * depth - forward.y * side) / MILLI_TILE),
        y: target.y + Math.trunc((forward.y * depth + forward.x * side) / MILLI_TILE),
      });
    }
    return result;
  }
}

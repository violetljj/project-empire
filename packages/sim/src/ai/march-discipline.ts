import type { Vec2i, VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, normalizeMilli, sinDegMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';

const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** When a marching group has physically stalled, choose an open lane through its
 * own settlement. Only visible footprints and bodies contribute to the estimate. */
export function escapeLane(frame: AIFrame, lead: VisibleEntityView, goal: Vec2i): Vec2i | undefined {
  const box: { x: number; y: number; width: number; height: number }[] = [];
  const people: VisibleEntityView[] = [];
  const nearby = frame.own.filter(e => sq(e, lead) <= 10500 ** 2);
  if (!nearby.some(e => frame.defs.get(e.defId)?.kind === 'building')) return;
  for (const e of [...nearby, ...frame.view.visibleResources]) {
    if (sq(e, lead) > 10500 ** 2) continue;
    const d = frame.defs.get(e.defId);
    if (!d) continue;
    if (d.kind === 'unit') {
      if (e.id !== lead.id) people.push(e);
    } else if (d.footprint.blocksMovement) {
      const f = d.footprint;
      box.push({ x: e.x, y: e.y, width: (f.tilesX ?? 1) * 500, height: (f.tilesY ?? 1) * 500 });
    }
  }
  const heading = normalizeMilli(goal.x - lead.x, goal.y - lead.y);
  let best: Vec2i | undefined, score = -Infinity;
  for (let angle = 0; angle < 360; angle += 30) {
    const x = cosDegMilli(angle), y = sinDegMilli(angle);
    const end = { x: lead.x + 7 * x, y: lead.y + 7 * y };
    if (end.x < 650 || end.y < 650 || end.x > frame.view.mapWidth * 1000 - 650 ||
        end.y > frame.view.mapHeight * 1000 - 650 || !frame.safeLeg(lead, end)) continue;
    let value = Math.trunc((heading.x * x + heading.y * y) / 25000);
    for (let step = 1; step <= 7; step++) {
      const px = lead.x + x * step, py = lead.y + y * step;
      for (const p of box) {
        const gap = Math.max(Math.abs(px - p.x) - p.width, Math.abs(py - p.y) - p.height);
        value -= gap < 250 ? 120 : gap < 850 ? 12 : 0;
      }
      for (const p of people) if ((p.x - px) ** 2 + (p.y - py) ** 2 < 1150 ** 2) value -= 12;
    }
    if (value > score) { score = value; best = end; }
  }
  return best;
}

import { MILLI_TILE, SIM_TPS, type PlayerView, type Vec2i } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

const PREPARATION_TICKS = 30 * SIM_TPS;

export function treatyActive(view: PlayerView): boolean {
  return (view.treatyRemainingTicks ?? 0) > 0;
}

/** Wake for assembly and for the first legal attack even off the normal cadence. */
export function nextTreatyDecision(view: PlayerView): number | undefined {
  const remaining = view.treatyRemainingTicks ?? 0;
  if (remaining <= 0) return;
  return view.tick + remaining - (remaining > PREPARATION_TICKS ? PREPARATION_TICKS : 0);
}

const distance = (a: Vec2i, b: Vec2i): number => distMilli(a.x, a.y, b.x, b.y);

/** Assemble on our side of a known front. With no contacts, the center is only
 * a bearing: the march remains within the first few tiles from our settlement. */
export class TreatyMuster {
  private nextOrder = 0;
  private rally?: Vec2i;

  stage(frame: AIFrame, memory: ScoutMemory): void {
    const { view, home, budget } = frame;
    if (!home || (view.treatyRemainingTicks ?? 0) > PREPARATION_TICKS || view.tick < this.nextOrder) return;
    this.nextOrder = view.tick + Math.max(60, frame.rules.cadence);
    const enemy = memory.campaignObjective ?? memory.campaignContacts.find(e => !e.vacated);
    if (!this.rally || !frame.safeLeg(home, this.rally)) {
      const toward = enemy ?? { x: view.mapWidth * 500, y: view.mapHeight * 500 };
      const direction = normalizeMilli(toward.x - home.x, toward.y - home.y);
      const stride = Math.min(enemy ? 12_000 : 6300, Math.trunc(distance(home, toward) / 3));
      const point = { x: home.x + Math.trunc(direction.x * stride / MILLI_TILE),
        y: home.y + Math.trunc(direction.y * stride / MILLI_TILE) };
      this.rally = frame.safeLeg(home, point) ? point : { x: home.x, y: home.y };
    }
    const target = this.rally;
    const ids = frame.army.filter(u => u.action !== 'building' && budget.available(u.id) &&
      frame.defs.get(u.defId)?.locomotion && distance(u, target) > 2100 &&
      frame.safeLeg(u, target)).map(u => u.id);
    if (ids.length) budget.issue({ type: 'move', playerId: view.playerId, entityIds: ids, target, formation: 'box' });
  }
}

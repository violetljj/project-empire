import type { EntityDef, Vec2i } from '@empire/contracts';
import { resourceInterests, type AIFrame } from './ai-context.js';
import type { BasePlanner } from './base-planner.js';
import { landDefenseTimber } from './naval-ai.js';

const gap = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** On an unmarked island a scout's failed crossing can justify surveying the
 * shoreline. A failed march alone never establishes that the tile is water. */
export class CoastSurvey {
  private last?: { id: number; pos: Vec2i; since: number };
  private nextProbe = 0;

  run(frame: AIFrame, march: { id: number; target: Vec2i } | undefined, port: EntityDef | undefined,
    base: BasePlanner): void {
    if (!march || !port?.cost || !frame.home || frame.crisis || !frame.workers.length ||
        frame.budget.funds.wood < port.cost.wood + 100 || frame.view.tick < this.nextProbe ||
        frame.own.some(u => u.defId === port.id || frame.defs.get(u.defId)?.tags.includes('ship')) ||
        resourceInterests(frame, 'fish').some(u => frame.defs.get(u.defId)?.tags.includes('fish'))) {
      this.last = undefined; return;
    }
    const scout = frame.army.find(u => u.id === march.id);
    if (!scout || scout.hp !== scout.maxHp || scout.action === 'attacking' ||
        frame.view.visibleEnemies.length || gap(scout, march.target) < 3500 ** 2 ||
        !frame.workers.some(w => gap(w, scout) <= 18_000 ** 2)) { this.last = undefined; return; }
    if (this.last?.id !== scout.id || gap(scout, this.last.pos) > 800 ** 2) {
      this.last = { id: scout.id, pos: { x: scout.x, y: scout.y }, since: frame.view.tick }; return;
    }
    if (frame.view.tick - this.last.since < 80) return;
    const dx = march.target.x - scout.x, dy = march.target.y - scout.y;
    const span = Math.max(Math.abs(dx), Math.abs(dy));
    const aim = { x: scout.x + Math.trunc(1300 * dx / span), y: scout.y + Math.trunc(1300 * dy / span) };
    // Forests, buildings, borders and moving armies also stop scouts. Only
    // investigate an empty, locally visible approach away from the map edge.
    if (aim.x < 2500 || aim.y < 2500 || aim.x > frame.view.mapWidth * 1000 - 2500 ||
        aim.y > frame.view.mapHeight * 1000 - 2500 ||
        [...frame.own, ...frame.view.visibleResources].some(u => {
          const d = frame.defs.get(u.defId);
          return d?.footprint.blocksMovement && gap(aim, u) < (1300 + (d.footprint.tilesX ?? 1) * 500) ** 2;
        })) return;
    if (frame.budget.funds.wood >= port.cost.wood + landDefenseTimber(frame) &&
        base.build({ ...frame, scoutedShore: aim, buildings: [port] }, port)) {
      this.nextProbe = frame.view.tick + 1200;
      this.last = undefined;
    }
  }
}

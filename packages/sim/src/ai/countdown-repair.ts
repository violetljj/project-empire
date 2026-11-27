import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

const squared = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

/** The engine docks a repairer on the perimeter nearest its approach. Avoid
 * sending workers around to the attacking side of a building that still has cover. */
function safeApproach(frame: AIFrame, worker: Vec2i, site: Vec2i, def: EntityDef): boolean {
  const halfX = (def.footprint.tilesX ?? 1) * 500, halfY = (def.footprint.tilesY ?? 1) * 500;
  const dx = worker.x - site.x, dy = worker.y - site.y;
  const dock = { x: site.x + Math.max(-halfX, Math.min(halfX, dx)),
    y: site.y + Math.max(-halfY, Math.min(halfY, dy)) };
  if (Math.abs(dx) - halfX >= Math.abs(dy) - halfY) dock.x = site.x + (dx >= 0 ? 1 : -1) * (halfX + 500);
  else dock.y = site.y + (dy >= 0 ? 1 : -1) * (halfY + 500);
  if (!frame.safeLeg(worker, dock)) return false;
  const vx = dock.x - worker.x, vy = dock.y - worker.y;
  const length2 = Math.max(1, vx * vx + vy * vy);
  return frame.view.visibleEnemies.every(e => {
    const enemy = frame.enemyDefs.get(e.defId);
    if (!enemy?.combat || (enemy.gatherer && e.action !== 'attacking')) return true;
    const t = Math.max(0, Math.min(1000, Math.trunc(1000 * ((e.x - worker.x) * vx + (e.y - worker.y) * vy) / length2)));
    const nearest = { x: worker.x + Math.trunc(vx * t / 1000), y: worker.y + Math.trunc(vy * t / 1000) };
    return enemy.combat.weapons.every(w => squared(e, nearest) > (w.maxRangeMilli + 400) ** 2);
  });
}

export function repairCountdownDefense(frame: AIFrame, active: ReadonlyMap<number, number>,
  assignments: Map<number, number>): void {
  const anchor = frame.crisis?.anchor ?? frame.home;
  if (!anchor || frame.budget.funds.wood <= 0) return;
  const priority = (site: VisibleEntityView): number => {
    const def = frame.defs.get(site.defId);
    if (!def || def.kind !== 'building' || site.hp <= 0 || site.hp >= site.maxHp || (site.constructionProgress ?? 1) < 1 ||
        (def.cost && def.cost.stone > def.cost.wood && !frame.budget.funds.stone)) return 0;
    if (site.id === anchor.id) return 3;
    if (squared(site, anchor) > 15_000 ** 2) return 0;
    return def.tags.includes('defense') || def.production?.canAdvanceAge ? 2 : 0;
  };
  const sites = frame.own.map(site => ({ site, rank: priority(site) })).filter(p => p.rank).sort((a, b) =>
    b.rank - a.rank || a.site.hp * b.site.maxHp - b.site.hp * a.site.maxHp || a.site.id - b.site.id);
  for (const { site, rank } of sites) {
    const count = Math.min(rank === 3 ? 4 : 2, Math.ceil((site.maxHp - site.hp) / 100)) - (active.get(site.id) ?? 0);
    if (count <= 0) continue;
    const builders = frame.workers.filter(w => frame.budget.available(w.id) && w.action !== 'building' &&
      squared(w, site) <= 12_000 ** 2 && safeApproach(frame, w, site, frame.defs.get(site.defId)!))
      .sort((a, b) => squared(a, site) - squared(b, site) || a.id - b.id).slice(0, count).map(w => w.id);
    if (builders.length && frame.budget.issue({ type: 'repair', playerId: frame.view.playerId, entityIds: builders, targetEntityId: site.id })) {
      for (const id of builders) assignments.set(id, site.id);
    }
  }
}

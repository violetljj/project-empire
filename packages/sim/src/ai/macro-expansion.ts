import { AGE_ORDER, type EntityDef } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

/** Keep the castle and its first unique technology payable after a wonder starts. */
export function wonderStoneReserve(frame: AIFrame): number {
  if (!frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('castle') && (e.constructionProgress ?? 1) >= 1)) {
    return frame.buildings.find(d => d.tags.includes('castle'))?.cost?.stone ?? 0;
  }
  return !frame.uniqueTechs.size || [...frame.uniqueTechs].some(id => frame.researched.has(id)) ? 0 : 400;
}

export function fieldingFirstWave(frame: AIFrame): boolean {
  if (frame.rules.microDepth !== 1 || frame.view.age !== 'feudal' || frame.workers.length < 10 || frame.army.length >= 14) return false;
  const lines = frame.own.filter(e => frame.defs.get(e.defId)?.production?.trainableIds.some(id => {
    const unit = frame.defs.get(id);
    return unit?.combat && !unit.gatherer;
  }));
  return lines.length < 2;
}

/** Size the next production line from the workforce that can actually feed it.
 * Include unfinished yards so workers do not lay several foundations for one slot. */
export function extraMilitaryProducer(frame: AIFrame, ranked: readonly { def: EntityDef; value: number }[]): EntityDef | undefined {
  const rank = AGE_ORDER.indexOf(frame.view.age);
  if (!frame.rules.microDepth || rank < 1 || frame.workers.length < 12) return;
  const lines = ranked.filter(({ def }) => def.cost && !def.production?.canAdvanceAge &&
    !def.tags.some(t => t === 'castle' || t === 'age_landmark' || t === 'siege_production' || t === 'religious'));
  const ids = new Set(lines.map(p => p.def.id));
  const existing = frame.own.filter(e => ids.has(e.defId));
  const stock = frame.budget.funds;
  const broadEconomy = rank >= AGE_ORDER.indexOf('castle') &&
    (stock.food + stock.wood + stock.gold >= 1800 || frame.workers.length >= 32);
  const target = broadEconomy ? Math.min(8, Math.max(6, Math.ceil(frame.workers.length / 7))) :
    Math.min(4, Math.max(fieldingFirstWave(frame) ? 2 : rank, Math.floor(frame.workers.length / 8)));
  if (!existing.length || existing.length >= target || existing.some(e => (e.constructionProgress ?? 1) < 1)) return;
  if (stock.food < 150 && stock.gold < 600) return;
  // Signature districts contribute their training queue, but additional lines
  // use repeatable yards and leave the civilization's district plan intact.
  return lines.find(p => p.def.cost && !frame.uniqueBuildings.has(p.def.id) &&
    frame.budget.canAfford(p.def.cost))?.def;
}

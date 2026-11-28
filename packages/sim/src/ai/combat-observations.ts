import type { VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

interface CombatObservations {
  enemies: ReadonlyMap<number, VisibleEntityView>;
  reach: number;
  footprint: number;
  pursuit: number;
}

const observations = new WeakMap<AIFrame, CombatObservations>();

/** Conservative query bounds come from the units this seat can actually see. */
export function combatObservations(frame: AIFrame): CombatObservations {
  const cached = observations.get(frame);
  if (cached) return cached;
  const enemies = new Map<number, VisibleEntityView>();
  const types = new Set<string>();
  let reach = 0, footprint = 0, pursuit = 0;
  for (const e of frame.view.visibleEnemies) {
    enemies.set(e.id, e);
    if (types.has(e.defId)) continue;
    types.add(e.defId);
    const def = frame.enemyDefs.get(e.defId);
    if (!def) continue;
    const radius = def.footprint.radiusMilli ?? Math.max(def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1) * 500;
    footprint = Math.max(footprint, radius);
    const weapon = def.combat?.weapons[0];
    if (!weapon) continue;
    reach = Math.max(reach, weapon.maxRangeMilli);
    pursuit = Math.max(pursuit, weapon.maxRangeMilli + 3000,
      (def.combat?.aggroRangeMilli ?? 0) + (def.locomotion?.speedMilliPerTick ?? 0) * 18);
  }
  const result = { enemies, reach, footprint, pursuit };
  observations.set(frame, result);
  return result;
}

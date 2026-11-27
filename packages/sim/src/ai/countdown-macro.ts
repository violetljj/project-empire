import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import { rankMilitary, trainedUnits } from './civ-production.js';
import { resourcePriorities } from './resource-priorities.js';
import type { ScoutMemory } from './scout-memory.js';
import type { StrategyPlan } from './strategic-director.js';

function arrival(frame: AIFrame, from: Vec2i, unit: EntityDef): number {
  const target = frame.crisis?.target;
  const distance = target ? Math.max(Math.abs(target.x - from.x), Math.abs(target.y - from.y)) : 0;
  const reach = unit.combat?.weapons[0]?.maxRangeMilli ?? 2000;
  return unit.trainTicks + Math.ceil(Math.max(0, distance - reach) / Math.max(1, unit.locomotion?.speedMilliPerTick ?? 1));
}

/** Price only reinforcements that can reach the battle before the public clock runs out. */
export function countdownStrategy(frame: AIFrame, memory: ScoutMemory, threat?: VisibleEntityView): StrategyPlan | undefined {
  const crisis = frame.crisis, clock = frame.view.victoryCountdown;
  if (!crisis || !clock) return;
  const hold = crisis.mode === 'hold', sacred = crisis.kind === 'sacred_sites';
  const posture = hold ? 'defend' : sacred ? 'sacred' : 'siege';
  const fort = !sacred && !hold ? crisis.visibleTarget : undefined;
  const siegeGoal = !sacred && !hold ? 2 : 0;
  const ranked = rankMilitary(frame, memory, [], posture, siegeGoal, fort,
    frame.view.visibleEnemies.some(e => frame.enemyDefs.get(e.defId)?.tags.includes('siege')));
  const field = frame.own.filter(e => frame.defs.get(e.defId)?.kind === 'building');
  const paying = (u: EntityDef) => !!u.cost && ((sacred && u.tags.includes('monk')) || ranked.unitScores.has(u.id));
  const has = (tag: string) => frame.own.some(e => frame.defs.get(e.defId)?.tags.includes(tag));
  const importantTag = sacred && !has('monk') ? 'monk' : siegeGoal && !has('siege') ? 'siege' : undefined;
  let militaryBuilding: EntityDef | undefined;
  let best = -Infinity;
  const home = frame.home;
  const power = frame.workers[0] && frame.defs.get(frame.workers[0].defId)?.gatherer?.buildPowerPerTick;
  if (home && power) {
    const existing = new Set(field.map(e => e.defId));
    const open = field.flatMap(e => trainedUnits(frame.defs.get(e.defId)!, frame));
    for (const def of frame.buildings) {
      if (!def.cost || !frame.budget.canAfford(def.cost) || !def.production || def.tags.includes('age_landmark') ||
          def.production.canAdvanceAge || existing.has(def.id)) continue;
      const workTicks = Math.ceil(def.buildTicks / power);
      for (const unit of trainedUnits(def, frame)) {
        if (!paying(unit) || workTicks + arrival(frame, home, unit) >= clock.remainingTicks) continue;
        const special = importantTag && unit.tags.includes(importantTag);
        if (special ? open.some(u => u.tags.includes(importantTag!)) : open.some(paying)) continue;
        if (!resourceKeys.every(k => frame.budget.funds[k] >= def.cost![k] + unit.cost![k])) continue;
        const score = (special ? 150 : 0) + (ranked.unitScores.get(unit.id) ?? 0) - Math.ceil(workTicks / 10);
        if (score > best) { best = score; militaryBuilding = def; }
      }
    }
  }
  const bestUnits = [...ranked.unitScores].sort((a, b) => b[1] - a[1]).slice(0, 2);
  const demand = resourcePriorities(frame, { food: 45, wood: 35, gold: 20, stone: 0 }, [
    { cost: militaryBuilding?.cost, priority: 100 },
    ...bestUnits.map(([id]) => ({ cost: frame.defs.get(id)?.cost, copies: 3, priority: 80 })),
  ]);
  const { unitScores, counterUnits, vulnerableUnits } = ranked;
  return { posture, armyGoal: frame.view.populationCap, workerGoal: frame.workers.length, ageWorkers: 0,
    ageReady: false, threat, demand, unitScores, counterUnits, vulnerableUnits, militaryBuilding, siegeGoal, fort };
}

export function trainCountdownRelief(frame: AIFrame, plan: StrategyPlan, available: VisibleEntityView[],
  reservedPop: number, queued: readonly string[]): { host: VisibleEntityView; unit: EntityDef }[] {
  const crisis = frame.crisis!, clock = frame.view.victoryCountdown!;
  const againstBuilding = crisis.mode !== 'hold' && crisis.kind !== 'sacred_sites';
  const fielded = [...frame.own.map(e => e.defId), ...queued].map(id => frame.defs.get(id)!);
  let monks = fielded.filter(u => u.tags.includes('monk')).length;
  let siege = fielded.filter(u => u.tags.includes('siege')).length;
  const bids = available.flatMap(host => trainedUnits(frame.defs.get(host.defId)!, frame).flatMap(unit => {
    const monk = unit.tags.includes('monk') && crisis.kind === 'sacred_sites';
    if (!unit.cost || unit.gatherer || (!monk && !plan.unitScores.has(unit.id)) || arrival(frame, host, unit) >= clock.remainingTicks) return [];
    const machine = unit.tags.includes('siege') && againstBuilding;
    const damage = Math.max(0, ...(unit.combat?.weapons ?? []).map(w => w.damageByClass.building ?? 0));
    if (!againstBuilding && unit.tags.includes('siege') && unit.combat?.weapons.every(w =>
      !w.splashRadiusMilli && (w.damageByClass.building ?? 0) > 2 * Math.max(1, w.damageByClass.melee ?? 0, w.damageByClass.pierce ?? 0))) return [];
    const score = monk ? 400 : (plan.unitScores.get(unit.id) ?? 0) + (machine ? 200 + Math.min(100, damage) : 0);
    return [{ host, unit, score, monk, machine }];
  })).sort((a, b) => b.score - a.score || a.unit.trainTicks - b.unit.trainTicks || a.host.id - b.host.id ||
    (a.unit.id < b.unit.id ? -1 : a.unit.id > b.unit.id ? 1 : 0));
  const paid = [];
  for (const bid of bids) {
    const { host, unit, monk, machine } = bid;
    if ((monk && monks >= 2) || (machine && siege >= Math.max(2, Math.floor(frame.army.length / 5))) ||
        frame.view.population + reservedPop + unit.populationCost > frame.view.populationCap) continue;
    if (frame.budget.issue({ type: 'train', playerId: frame.view.playerId, buildingId: host.id, unitDefId: unit.id, count: 1 }, unit.cost)) {
      reservedPop += unit.populationCost;
      if (monk) monks++;
      if (machine) siege++;
      paid.push({ host, unit });
    }
  }
  return paid;
}

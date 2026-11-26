import {
  AGE_ORDER, type AgeDef, type AgeId, type CivilizationDef, type EntityDef, type ResourceBundle,
  type VisibleEntityView,
} from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { resourceKeys } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

type Strategy = CivilizationDef['aiPreferredStrategy'];
interface Opening {
  barracksWorkers: number;
  ageWorkers: number;
  firstArmy: number;
  preferredTags: readonly string[];
  weights: ResourceBundle;
}

const openings: Record<Strategy, Opening> = {
  feudal_scout_rush: { barracksWorkers: 3, ageWorkers: 7, firstArmy: 2, preferredTags: ['light_cavalry', 'cavalry'], weights: { food: 73, wood: 24, gold: 3, stone: 0 } },
  archer_push: { barracksWorkers: 4, ageWorkers: 8, firstArmy: 2, preferredTags: ['archer', 'ranged'], weights: { food: 62, wood: 28, gold: 10, stone: 0 } },
  fast_castle_knights: { barracksWorkers: 5, ageWorkers: 7, firstArmy: 2, preferredTags: ['heavy_cavalry', 'cavalry'], weights: { food: 70, wood: 25, gold: 5, stone: 0 } },
  boom_eco: { barracksWorkers: 6, ageWorkers: 10, firstArmy: 2, preferredTags: ['camel', 'siege'], weights: { food: 62, wood: 32, gold: 6, stone: 0 } },
};

function trainedUnits(building: EntityDef, frame: AIFrame): EntityDef[] {
  const result: EntityDef[] = [];
  for (const id of building.production?.trainableIds ?? []) {
    if (frame.disabled.has(id)) continue;
    const unit = frame.defs.get(id);
    if (unit?.cost && AGE_ORDER.indexOf(unit.age) <= AGE_ORDER.indexOf(frame.view.age)) result.push(unit);
  }
  return result;
}

export interface StrategyPlan {
  armyGoal: number;
  workerGoal: number;
  ageWorkers: number;
  advance?: AgeDef;
  ageReady: boolean;
  firstProducer?: EntityDef;
  militaryBuilding?: EntityDef;
  frontierDefense?: EntityDef;
  threat?: VisibleEntityView;
  demand: ResourceBundle;
  unitScores: Map<string, number>;
}

/** Objective is recomputed from completed infrastructure, sightings, and age, so losing a
 * producer or a new counter matchup can change the build order without a scripted tick. */
export class StrategicDirector {
  // PlayerView omits queue contents. Only remember our own paid orders and their advertised time.
  private readonly production = new Map<number, { until: number; pop: number }>();
  private age?: AgeId;
  private recruited = 0;

  plan(frame: AIFrame, strategy: Strategy, memory: ScoutMemory, nextAge?: AgeDef): StrategyPlan {
    const { view, defs, workers, army, home, rules } = frame;
    if (this.age !== view.age) {
      this.age = view.age;
      this.recruited = 0;
    }
    for (const [id, job] of this.production) {
      if (job.until <= view.tick || !frame.own.some(e => e.id === id)) this.production.delete(id);
    }
    const opening = openings[strategy];
    const rank = AGE_ORDER.indexOf(view.age);
    const buildings = frame.own.filter(e => defs.get(e.defId)?.kind === 'building');
    const builtThisAge = buildings.filter(e =>
      (e.constructionProgress ?? 1) >= 1 && defs.get(e.defId)?.age === view.age);
    const threat = view.visibleEnemies.find(e => home && frame.enemyDefs.get(e.defId)?.tags.includes('military') &&
      frame.enemyDefs.get(e.defId)?.kind === 'unit' && (home.x - e.x) ** 2 + (home.y - e.y) ** 2 < 9000 ** 2);
    const ageReady = !nextAge || builtThisAge.length >= nextAge.requiredPreviousAgeBuildings ||
      (view.age === 'castle' && builtThisAge.some(e => defs.get(e.defId)?.tags.includes('castle')));
    // A more economic opening invests a larger share of the eventual workforce immediately.
    const workerGoal = nextAge ? Math.min(rules.targetWorkers,
      Math.max(6, opening.ageWorkers + Math.trunc((rules.targetWorkers - 24) / 2)) + 6 * rank) : rules.targetWorkers;
    const ageWorkers = Math.min(workerGoal, opening.ageWorkers + 4 * rank);
    const armyGoal = nextAge ? Math.max(opening.firstArmy, rules.attackSize) + 1 + rank * 4 + (threat ? 4 : 0) : rules.targetWorkers * 2;
    const counts = new Map<string, number>();
    for (const unit of army) counts.set(unit.defId, (counts.get(unit.defId) ?? 0) + 1);
    // Key presence is meaningful: zero cavalry armor still identifies a cavalry target.
    const enemies = memory.contacts.map(e => frame.enemyDefs.get(e.defId)).filter(
      (d): d is EntityDef => !!d && !!d.health && (d.tags.includes('military') || d.tags.includes('wall') || d.tags.includes('landmark')),
    );
    const unitScores = new Map<string, number>();
    const producers: Array<{ def: EntityDef; value: number }> = [];
    for (const def of frame.buildings) {
      let best = -Infinity;
      for (const unit of trainedUnits(def, frame)) {
        if (!unit.combat || unit.gatherer) continue;
        const preference = opening.preferredTags.reduce((v, tag, index) =>
          v + (unit.tags.includes(tag) ? 24 - index * 10 : 0), 0);
        const weapon = unit.combat.weapons[0];
        if (!weapon) continue;
        let counter = 0;
        for (const enemy of enemies) {
          const armor = enemy.health!.armorByClass;
          for (const key of Object.keys(armor) as Array<keyof typeof armor>) {
            if (key === 'melee' || key === 'pierce') continue;
            const bonus = weapon.damageByClass[key];
            if (bonus) counter += Math.min(25, Math.max(0, bonus - (armor[key] ?? 0)));
          }
          if (weapon.splashRadiusMilli && enemy.tags.includes('archer')) counter += 8;
        }
        const value = 30 + preference + 8 * AGE_ORDER.indexOf(unit.age) +
          Math.trunc(counter * rules.counterWeight / Math.max(1, enemies.length)) -
          Math.trunc(36 * (counts.get(unit.id) ?? 0) / Math.max(1, army.length));
        unitScores.set(unit.id, value);
        best = Math.max(best, value);
      }
      if (best > -Infinity) producers.push({ def, value: best });
    }
    producers.sort((a, b) => b.value - a.value || (a.def.id < b.def.id ? -1 : a.def.id > b.def.id ? 1 : 0));
    const existing = new Set(buildings.map(e => e.defId));
    const bestExisting = producers.find(p => existing.has(p.def.id));
    const missing = (!ageReady && producers.find(p => !existing.has(p.def.id) && p.def.age === view.age)) ||
      producers.find(p => !existing.has(p.def.id));
    let militaryBuilding: EntityDef | undefined;
    if (missing && workers.length >= opening.barracksWorkers &&
      (!bestExisting || missing.value > bestExisting.value + 5 ||
       (!ageReady && missing.def.age === view.age))) {
      militaryBuilding = missing.def;
    }

    // Some ages have just one available military producer. A second useful workshop
    // also satisfies the previous-age building count and adds independent queue capacity.
    if (!militaryBuilding && nextAge && !ageReady && rank > 0 &&
        workers.length >= ageWorkers && buildings.filter(e => defs.get(e.defId)?.age === view.age).length <
        nextAge.requiredPreviousAgeBuildings) {
      militaryBuilding = producers.find(p => p.def.age === view.age)?.def;
    }

    const frontierDefense = (threat || (rank >= 1 && !ageReady && workers.length >= workerGoal)) ?
      frame.buildings.filter(d => d.tags.includes('defense') && d.combat && !existing.has(d.id))
        .sort((a, b) => AGE_ORDER.indexOf(b.age) - AGE_ORDER.indexOf(a.age))[0] : undefined;
    const demand = { ...opening.weights };
    // Stock targets reflect the actual pack prices of the next advance and army.
    const desired = producers[0] && trainedUnits(producers[0].def, frame)
      .sort((a, b) => (unitScores.get(b.id) ?? 0) - (unitScores.get(a.id) ?? 0))[0];
    for (const key of resourceKeys) {
      const need = (nextAge?.advanceCost[key] ?? 0) + (desired?.cost?.[key] ?? 0) * 2;
      if (rank > 0 || key === 'food') demand[key] += Math.min(38, Math.ceil(Math.max(0, need - view.resources[key]) / 15));
      if (militaryBuilding?.cost && view.resources[key] < militaryBuilding.cost[key]) demand[key] += 18;
      if (frontierDefense?.cost && view.resources[key] < frontierDefense.cost[key]) demand[key] += 12;
      if (key !== 'food' && view.resources[key] > Math.max(180, need * 2)) demand[key] = Math.ceil(demand[key] / 3);
    }
    return { armyGoal, workerGoal, ageWorkers, ageReady, advance: nextAge,
      firstProducer: bestExisting ? undefined : missing?.def,
      militaryBuilding, frontierDefense, threat, demand, unitScores };
  }

  produce(frame: AIFrame, plan: StrategyPlan): void {
    const { view, budget } = frame;
    let reservedPop = 0;
    for (const job of this.production.values()) reservedPop += job.pop;
    const available = frame.own.filter(e => !this.production.has(e.id) &&
      (e.constructionProgress ?? 1) >= 1 && frame.defs.get(e.defId)?.production);
    // Spend the age reserve first. During the advance other producers can still train.
    const center = available.find(e => frame.defs.get(e.defId)?.production?.canAdvanceAge);
    if (center && plan.advance && plan.ageReady && frame.workers.length >= plan.ageWorkers &&
      budget.issue({ type: 'advance_age', playerId: view.playerId, buildingId: center.id, targetAge: plan.advance.id }, plan.advance.advanceCost)) {
      this.production.set(center.id, { until: view.tick + plan.advance.advanceTicks, pop: 0 });
    }
    let workerCount = frame.workers.length, armyCount = frame.army.length;
    const workerFood = frame.workers.length ? frame.defs.get(frame.workers[0]!.defId)?.cost?.food ?? 0 : 0;
    for (const producer of available) {
      if (!budget.available(producer.id)) continue;
      const choices = trainedUnits(frame.defs.get(producer.defId)!, frame).filter(u =>
        u.gatherer ? workerCount < plan.workerGoal : plan.unitScores.has(u.id) && armyCount < plan.armyGoal);
      choices.sort((a, b) => (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0));
      for (const unit of choices) {
        if (view.population + reservedPop + unit.populationCost > view.populationCap) continue;
        if (!unit.gatherer && !plan.threat) {
          // Keep replacing field casualties after the next age is paid for. Before then,
          // repeated tower losses must not consume the same age-up food indefinitely.
          const advancing = [...this.production.values()].some(job => job.pop === 0);
          if (plan.advance && this.recruited >= plan.armyGoal && !advancing &&
              resourceKeys.some(k => (unit.cost?.[k] ?? 0) > 0 &&
                budget.funds[k] - (unit.cost?.[k] ?? 0) < plan.advance!.advanceCost[k])) continue;
          const investWorkers = Math.min(plan.workerGoal - 1, Math.trunc(frame.rules.targetWorkers / 4));
          if (workerCount < investWorkers && budget.funds.food < (unit.cost?.food ?? 0) + workerFood) continue;
        }
        if (!budget.issue({ type: 'train', playerId: view.playerId, buildingId: producer.id, unitDefId: unit.id, count: 1 }, unit.cost)) continue;
        this.production.set(producer.id, { until: view.tick + unit.trainTicks, pop: unit.populationCost });
        reservedPop += unit.populationCost;
        if (unit.gatherer) workerCount++;
        else { armyCount++; this.recruited++; }
        break;
      }
    }
  }
}

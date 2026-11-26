import {
  AGE_ORDER, SIM_TPS, type AgeDef, type AgeId, type CivilizationDef, type EntityDef, type PlayerView,
  type ResourceBundle, type RoyalEdictDef, type VisibleEntityView,
} from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { resourceKeys } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';
import { researchOptions, upgradeBuilding } from './research-planner.js';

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
  if (frame.disabled.has(building.id)) return [];
  const result: EntityDef[] = [];
  const ids = new Set(building.production?.trainableIds);
  if (frame.uniqueUnit && building.tags.includes('castle')) ids.add(frame.uniqueUnit);
  const age = AGE_ORDER.indexOf(frame.view.age);
  for (const id of ids) {
    if (frame.disabled.has(id)) continue;
    const unit = frame.defs.get(id);
    const early = building.tags.includes('unique_building') && age >= AGE_ORDER.indexOf('castle') &&
      building.production?.trainableIds.includes(id);
    if (unit?.kind === 'unit' && unit.cost && (early || AGE_ORDER.indexOf(unit.age) <= age)) result.push(unit);
  }
  return result;
}

/** Put resolved civilization and technology bonuses on the same scale as opening preferences. */
function efficiencyBonus(unit: EntityDef, base: EntityDef): number {
  const change = (actual: number, original: number) =>
    Math.max(-30, Math.min(40, Math.trunc(100 * (actual - original) / Math.max(1, original))));
  const basePrice = resourceKeys.reduce((n, key) => n + (base.cost?.[key] ?? 0), 0);
  const price = resourceKeys.reduce((n, key) => n + (unit.cost?.[key] ?? 0), 0);
  const weapon = unit.combat?.weapons[0], ordinary = base.combat?.weapons[0];
  const damage = (w: typeof weapon) => (w?.damageByClass.melee ?? 0) + (w?.damageByClass.pierce ?? 0);
  return Math.trunc((change(unit.health?.maxHp ?? 0, base.health?.maxHp ?? 0) +
    change(damage(weapon), damage(ordinary)) +
    change(weapon?.maxRangeMilli ?? 0, ordinary?.maxRangeMilli ?? 0) -
    change(unit.trainTicks, base.trainTicks) - change(price, basePrice)) / 2);
}

export interface StrategyPlan {
  armyGoal: number;
  workerGoal: number;
  ageWorkers: number;
  advance?: AgeDef;
  branchId?: string;
  ageReady: boolean;
  firstProducer?: EntityDef;
  militaryBuilding?: EntityDef;
  frontierDefense?: EntityDef;
  civicProject?: { def: EntityDef; anchor?: VisibleEntityView };
  threat?: VisibleEntityView;
  demand: ResourceBundle;
  unitScores: Map<string, number>;
  siegeGoal: number;
  fort?: VisibleEntityView;
}

function civicProject(frame: AIFrame, buildings: VisibleEntityView[], existing: Set<string>): StrategyPlan['civicProject'] {
  if (!frame.workers.length) return;
  const missing = frame.buildings.filter(d => !existing.has(d.id) && d.cost && frame.budget.canAfford(d.cost));
  const signature = missing.find(d => d.id === frame.uniqueBuilding);
  if (signature) return { def: signature };
  // Put support within reach of an actual beneficiary. New works also pay off
  // in a growing Castle-age town even between foundation placements.
  const farm = buildings.find(e => frame.defs.get(e.defId)?.resourceNode?.isFarm);
  const drillYard = buildings.find(e => frame.defs.get(e.defId)?.production?.trainableIds.some(id =>
    frame.defs.get(id)?.tags.includes('military')));
  for (const def of missing) {
    const aura = def.buildingAura;
    if (!aura) continue;
    if (aura.farmBonusPct && farm) return { def, anchor: farm };
    if (aura.militaryTrainPct && drillYard && frame.army.length >= frame.rules.attackSize) return { def, anchor: drillYard };
    if (aura.buildSpeedPct && frame.workers.length >= 12) return { def };
  }
}

type Job =
  | { kind: 'unit'; until: number; pop: number; unitId: string; previousId: number }
  | { kind: 'age'; until: number; age: AgeId; pop: 0 }
  | { kind: 'tech'; until: number; techId: string; pop: 0 };

/** Objective is recomputed from completed infrastructure, sightings, and age, so losing a
 * producer or a new counter matchup can change the build order without a scripted tick. */
export class StrategicDirector {
  // PlayerView omits queue contents. Only remember our own paid orders and their advertised time.
  private readonly production = new Map<number, Job>();
  readonly researched = new Set<string>();
  private age?: AgeId;
  private ageStart = 0;
  private recruited = 0;

  observe(view: PlayerView): void {
    // The AI leaves at most one paid job at each producer. Research advances each tick
    // while its building exists. Never use an incomplete or destroyed lab as a prerequisite.
    const finished: Array<{ tick: number; producer: number; tech: string }> = [];
    for (const [id, job] of this.production) {
      const host = view.ownEntities.find(e => e.id === id);
      if (!host || (host.constructionProgress ?? 1) < 1) {
        this.production.delete(id);
      } else if (view.tick >= job.until) {
        if (job.kind === 'age' && AGE_ORDER.indexOf(view.age) < AGE_ORDER.indexOf(job.age)) continue;
        if (job.kind === 'unit' && view.population + job.pop > view.populationCap &&
          !view.ownEntities.some(e => e.id > job.previousId && e.defId === job.unitId)) continue;
        if (job.kind === 'tech') finished.push({ tick: job.until, producer: id, tech: job.techId });
        this.production.delete(id);
      }
    }
    // Multipliers and additive bonuses can compose differently after rounding. Replay
    // the actual completion order even if several jobs finished between decisions.
    finished.sort((a, b) => a.tick - b.tick || a.producer - b.producer);
    for (const job of finished) this.researched.add(job.tech);
  }

  plan(frame: AIFrame, strategy: Strategy, memory: ScoutMemory, nextAge?: AgeDef): StrategyPlan {
    const { view, defs, workers, army, home, rules } = frame;
    if (this.age !== view.age) {
      this.age = view.age;
      this.ageStart = view.tick;
      this.recruited = 0;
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
    const secondCenter = buildings.filter(e => (e.constructionProgress ?? 1) >= 1 &&
      defs.get(e.defId)?.production?.canAdvanceAge).length >= 2;
    const workerGoal = (nextAge ? Math.min(rules.targetWorkers,
      Math.max(6, opening.ageWorkers + Math.trunc((rules.targetWorkers - 24) / 2)) + 6 * rank) : rules.targetWorkers) +
      (secondCenter ? 6 : 0);
    const ageWorkers = Math.min(workerGoal, opening.ageWorkers + 4 * rank);
    const armyGoal = nextAge ? Math.max(opening.firstArmy, rules.attackSize) + 1 + rank * 4 + (threat ? 4 : 0) : rules.targetWorkers * 2;
    const counts = new Map<string, number>();
    for (const unit of army) counts.set(unit.defId, (counts.get(unit.defId) ?? 0) + 1);
    const fort = memory.contacts.find(e => {
      const d = frame.enemyDefs.get(e.defId);
      return d?.kind === 'building' && (d.tags.includes('wall') || (d.combat && e.maxHp >= 1000));
    });
    const enemySiege = memory.contacts.some(e => frame.enemyDefs.get(e.defId)?.tags.includes('siege'));
    const stalled = view.tick - this.ageStart >= SIM_TPS * 60 && army.length >= rules.attackSize;
    const siegeGoal = rank >= AGE_ORDER.indexOf('castle') && rules.microDepth >= 2 && (fort || enemySiege || stalled) ?
      Math.min(3, 1 + Math.floor(army.length / 10)) : 0;
    // Key presence is meaningful: zero cavalry armor still identifies a cavalry target.
    const enemies = memory.contacts.map(e => frame.enemyDefs.get(e.defId)).filter(
      (d): d is EntityDef => !!d && !!d.health && (d.tags.includes('military') || d.tags.includes('wall') || d.tags.includes('landmark')),
    );
    const enemyArmy = enemies.filter(d => d.kind === 'unit');
    const counterUnits = new Set<string>();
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
        if (weapon.selfDestructOnHit && !fort) continue;
        // Early access is a field response: save expensive advanced troops
        // for an observed enemy army; siege handles an isolated fortification.
        if (AGE_ORDER.indexOf(unit.age) > rank && !enemyArmy.length) continue;
        let counter = 0;
        const counterTags = unit.tags.filter(t => t.startsWith('anti_')).map(t => t.slice(5));
        const matchups = enemyArmy.filter(enemy => counterTags.some(tag => enemy.tags.includes(tag))).length;
        const majority = matchups >= 2 && matchups * 2 >= enemyArmy.length;
        if (majority) counterUnits.add(unit.id);
        for (const enemy of enemies) {
          const armor = enemy.health!.armorByClass;
          for (const key of Object.keys(armor) as Array<keyof typeof armor>) {
            if (key === 'melee' || key === 'pierce') continue;
            const bonus = weapon.damageByClass[key];
            if (bonus) counter += Math.min(25, Math.max(0, bonus - (armor[key] ?? 0)));
          }
          if (weapon.splashRadiusMilli && enemy.tags.includes('archer')) counter += 8;
        }
        const elite = frame.uniqueUnits.has(unit.id) ? 24 : 0;
        const siege = siegeGoal && unit.tags.includes('siege') ? (fort && !weapon.splashRadiusMilli ? 24 : 14) : 0;
        const countersSiege = enemySiege && unit.tags.includes('anti_siege');
        const breaksForts = fort && view.age === 'imperial' && unit.tags.includes('gunpowder') && unit.tags.includes('siege');
        const specialist = countersSiege || breaksForts ? 12 + 5 * rules.counterWeight : 0;
        const value = 30 + preference + elite + siege + specialist + efficiencyBonus(unit, frame.enemyDefs.get(unit.id) ?? unit) +
          8 * AGE_ORDER.indexOf(unit.age) +
          Math.trunc(24 * rules.counterWeight * matchups / Math.max(1, enemyArmy.length)) +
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
    const potential = producers.filter(p => !existing.has(p.def.id) &&
      (!p.def.tags.includes('castle') || (p.def.cost && frame.budget.canAfford(p.def.cost))));
    const missing = (!ageReady && potential.find(p => p.def.age === view.age)) || potential[0];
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
      militaryBuilding = producers.find(p => p.def.age === view.age && !p.def.tags.includes('castle'))?.def;
    }

    const castle = rules.microDepth > 0 ? frame.buildings.find(d => d.tags.includes('castle') && !existing.has(d.id)) : undefined;
    const counterProducer = militaryBuilding && rules.counterWeight > 0 &&
      trainedUnits(militaryBuilding, frame).some(u => counterUnits.has(u.id)) &&
      !producers.some(p => existing.has(p.def.id) && trainedUnits(p.def, frame).some(u => counterUnits.has(u.id)));
    if (rules.microDepth > 0 && rank > 0 && bestExisting && (army.length >= 2 || workers.length >= ageWorkers)) {
      const smith = upgradeBuilding(frame, unitScores);
      // The first fighting producer of the new age opens the army. Its next support
      // building should improve that army before duplicating another production line.
      if (smith && !counterProducer && (!militaryBuilding || existing.has(militaryBuilding.id) ||
          buildings.some(e => defs.get(e.defId)?.age === view.age))) militaryBuilding = smith;
    }
    if (siegeGoal) {
      const workshop = producers.find(p => p.def.tags.includes('siege_production') &&
        trainedUnits(p.def, frame).some(u => u.tags.includes('siege')));
      if (workshop && !existing.has(workshop.def.id)) militaryBuilding = workshop.def;
    }
    const frontierDefense = castle?.cost && frame.budget.canAfford(castle.cost) ? castle :
      (threat || (rank >= 1 && !ageReady && workers.length >= workerGoal)) ?
      frame.buildings.filter(d => d.tags.includes('defense') && d.combat && !existing.has(d.id))
        .sort((a, b) => AGE_ORDER.indexOf(b.age) - AGE_ORDER.indexOf(a.age))[0] : undefined;
    const demand = { ...opening.weights };
    // Stock targets reflect the actual pack prices of the next advance and army.
    const desired = producers[0] && trainedUnits(producers[0].def, frame)
      .sort((a, b) => (unitScores.get(b.id) ?? 0) - (unitScores.get(a.id) ?? 0))[0];
    const shortOnMinerals = (['gold', 'stone'] as const).some(k => view.resources[k] < Math.max(
      (nextAge?.advanceCost[k] ?? 0) + (desired?.cost?.[k] ?? 0) * 2,
      militaryBuilding?.cost?.[k] ?? 0, castle?.cost?.[k] ?? 0));
    for (const key of resourceKeys) {
      const need = (nextAge?.advanceCost[key] ?? 0) + (desired?.cost?.[key] ?? 0) * 2;
      if (rank > 0 || key === 'food') demand[key] += Math.min(38, Math.ceil(Math.max(0, need - view.resources[key]) / 15));
      if (militaryBuilding?.cost && view.resources[key] < militaryBuilding.cost[key]) demand[key] += 18;
      if (frontierDefense?.cost && view.resources[key] < frontierDefense.cost[key]) demand[key] += 12;
      if (castle?.cost && castle.cost[key] > view.resources[key]) demand[key] += 18;
      if ((key !== 'food' || shortOnMinerals) && view.resources[key] > Math.max(180, need * 2)) demand[key] = Math.ceil(demand[key] / 3);
    }
    const focus = strategy === 'boom_eco' ? 'economy' : 'military';
    const branch = nextAge?.branches.find(b => b.focus === focus) ?? nextAge?.branches[0];
    return { armyGoal, workerGoal, ageWorkers, ageReady, advance: nextAge, branchId: branch?.id,
      firstProducer: bestExisting ? undefined : missing?.def,
      militaryBuilding, frontierDefense, civicProject: threat ? undefined : civicProject(frame, buildings, existing),
      threat, demand, unitScores, siegeGoal, fort };
  }

  enactEdict(frame: AIFrame, plan: StrategyPlan, edicts: Iterable<RoyalEdictDef>): void {
    const { view } = frame;
    const prestige = view.prestige ?? 0;
    if (prestige < 50 || view.activeEdictId || (view.edictCooldownTicks ?? 0) > 0) return;
    const affordable = [...edicts].filter(e => e.prestigeCost <= prestige);
    const mustering = frame.army.length >= 2 * frame.rules.attackSize;
    const edict = (plan.threat && affordable.find(e => e.spawnUnitsAtTc.length > 0)) ||
      (mustering && affordable.find(e => e.effects.trainSpeedPct > 0)) ||
      (prestige >= 70 && affordable.find(e => e.effects.goldIncomeMultiplierPct > 0));
    if (edict) frame.budget.issue({ type: 'enact_edict', playerId: view.playerId, edictId: edict.id });
  }

  private research(frame: AIFrame, host: VisibleEntityView, building: EntityDef, scores: Map<string, number>,
    pending: Set<string>, reserve?: AgeDef): boolean {
    const tech = researchOptions(frame, building, scores).find(t =>
      !pending.has(t.id) && frame.budget.canAfford(t.cost) && (!reserve || resourceKeys.every(k =>
        t.cost[k] === 0 || frame.budget.funds[k] - t.cost[k] >= reserve.advanceCost[k])));
    if (!tech || !frame.budget.issue({ type: 'research', playerId: frame.view.playerId,
      buildingId: host.id, techId: tech.id }, tech.cost)) return false;
    this.production.set(host.id, { kind: 'tech', until: frame.view.tick + tech.researchTicks, techId: tech.id, pop: 0 });
    pending.add(tech.id);
    return true;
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
      ![...this.production.values()].some(job => job.kind === 'age') &&
      budget.issue({ type: 'advance_age', playerId: view.playerId, buildingId: center.id,
        targetAge: plan.advance.id, branchId: plan.branchId }, plan.advance.advanceCost)) {
      this.production.set(center.id, { kind: 'age', until: view.tick + plan.advance.advanceTicks, age: plan.advance.id, pop: 0 });
    }
    const workerFood = frame.workers.length ? frame.defs.get(frame.workers[0]!.defId)?.cost?.food ?? 0 : 0;
    const jobs = [...this.production.values()];
    let workerCount = frame.workers.length + jobs.filter(j => j.kind === 'unit' && frame.defs.get(j.unitId)?.gatherer).length;
    let armyCount = frame.army.length;
    const advancing = jobs.some(j => j.kind === 'age');
    const pendingTechs = new Set(jobs.flatMap(j => j.kind === 'tech' ? [j.techId] : []));
    const fieldAndQueue = [...frame.army.map(e => e.defId), ...jobs.flatMap(j => j.kind === 'unit' ? [j.unitId] : [])];
    let siegeCount = fieldAndQueue.filter(id => frame.defs.get(id)?.tags.includes('siege')).length;
    const represented = new Set(fieldAndQueue);
    const previousId = frame.own.at(-1)?.id ?? 0;
    // Keep the center free while the final prerequisite building is going up as well.
    const savingForAge = plan.advance && !advancing && workerCount >= plan.ageWorkers &&
      resourceKeys.every(k => view.resources[k] * 4 >= plan.advance!.advanceCost[k] * 3);
    for (const producer of available) {
      if (!budget.available(producer.id)) continue;
      const building = frame.defs.get(producer.defId)!;
      if (frame.disabled.has(building.id)) continue;
      const roster = trainedUnits(building, frame);
      const needSpecialist = (u: EntityDef) =>
        (frame.uniqueUnits.has(u.id) && !represented.has(u.id)) || (u.tags.includes('siege') && siegeCount < plan.siegeGoal);
      const priorityUnit = roster.some(u => u.cost && needSpecialist(u) && budget.canAfford(u.cost) &&
        view.population + reservedPop + u.populationCost <= view.populationCap);
      const canResearch = frame.rules.microDepth > 0 && view.age !== 'dark' && !priorityUnit &&
        (!building.production?.canAdvanceAge || (!savingForAge && workerCount >= Math.min(8, plan.workerGoal))) &&
        (building.production?.researchableIds.length || building.tags.includes('castle') ||
          frame.techs.some(t => t.researchedAtIds.includes(building.id)));
      if (canResearch && this.research(frame, producer, building, plan.unitScores, pendingTechs,
        savingForAge ? plan.advance : undefined)) continue;
      const choices = roster.filter(u => u.gatherer ? workerCount < plan.workerGoal :
        plan.unitScores.has(u.id) && (armyCount < plan.armyGoal || needSpecialist(u)));
      choices.sort((a, b) => Number(needSpecialist(b)) - Number(needSpecialist(a)) ||
        (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0));
      for (const unit of choices) {
        if (view.population + reservedPop + unit.populationCost > view.populationCap) continue;
        if (!unit.gatherer && !plan.threat && !needSpecialist(unit)) {
          // Keep replacing field casualties after the next age is paid for. Before then,
          // repeated tower losses must not consume the same age-up food indefinitely.
          if (plan.advance && this.recruited >= plan.armyGoal && !advancing &&
              resourceKeys.some(k => (unit.cost?.[k] ?? 0) > 0 &&
                budget.funds[k] - (unit.cost?.[k] ?? 0) < plan.advance!.advanceCost[k])) continue;
          const investWorkers = Math.min(plan.workerGoal - 1, Math.trunc(frame.rules.targetWorkers / 4));
          if (workerCount < investWorkers && budget.funds.food < (unit.cost?.food ?? 0) + workerFood) continue;
        }
        if (!budget.issue({ type: 'train', playerId: view.playerId, buildingId: producer.id, unitDefId: unit.id, count: 1 }, unit.cost)) continue;
        this.production.set(producer.id, { kind: 'unit', until: view.tick + unit.trainTicks,
          pop: unit.populationCost, unitId: unit.id, previousId });
        reservedPop += unit.populationCost;
        if (unit.gatherer) workerCount++;
        else {
          armyCount++;
          this.recruited++;
          represented.add(unit.id);
          if (unit.tags.includes('siege')) siegeCount++;
        }
        break;
      }
    }
  }
}

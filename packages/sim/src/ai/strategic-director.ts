import {
  AGE_ORDER, SIM_TPS, type AgeDef, type AgeId, type CivilizationDef, type EntityDef, type PlayerView,
  type ResourceBundle, type RoyalEdictDef, type VisibleEntityView,
} from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { acceleratedOpening, isNavalBuilding, resourceInterests, resourceKeys } from './ai-context.js';
import { tradeDestination } from './trade-governance.js';
import type { ScoutMemory } from './scout-memory.js';
import { researchOptions, upgradeBuilding } from './research-planner.js';
import { chooseBranch, chooseEdict, homeIncursion, PostureDirector, type Posture } from './strategic-posture.js';
import { resourcePriorities } from './resource-priorities.js';
import type { ImperialGovernance } from './imperial-governance.js';
import { rankMilitary, trainedUnits } from './civ-production.js';
import { boomingWorkerGoal, expansionFund, expansionGoal, extraMilitaryProducer, fieldingFirstWave } from './macro-expansion.js';
import { breaksBuildings } from './siege-support.js';
import { countdownStrategy, trainCountdownRelief } from './countdown-macro.js';
import { additionalSignatureProject, signatureAnchor } from './civ-districts.js';
import { capitalWorks } from './capital-works.js';

type Strategy = CivilizationDef['aiPreferredStrategy'] | 'balanced';
interface Opening {
  barracksWorkers: number;
  ageWorkers: number;
  firstArmy: number;
  preferredTags: readonly string[];
  weights: ResourceBundle;
}

const openings: Record<Strategy, Opening> = {
  balanced: { barracksWorkers: 4, ageWorkers: 8, firstArmy: 2, preferredTags: [], weights: { food: 64, wood: 28, gold: 8, stone: 0 } },
  feudal_scout_rush: { barracksWorkers: 3, ageWorkers: 7, firstArmy: 2, preferredTags: ['light_cavalry', 'cavalry'], weights: { food: 73, wood: 24, gold: 3, stone: 0 } },
  archer_push: { barracksWorkers: 4, ageWorkers: 8, firstArmy: 2, preferredTags: ['archer', 'ranged'], weights: { food: 62, wood: 28, gold: 10, stone: 0 } },
  fast_castle_knights: { barracksWorkers: 5, ageWorkers: 7, firstArmy: 2, preferredTags: ['heavy_cavalry', 'cavalry'], weights: { food: 70, wood: 25, gold: 5, stone: 0 } },
  boom_eco: { barracksWorkers: 6, ageWorkers: 10, firstArmy: 2, preferredTags: ['camel', 'siege'], weights: { food: 62, wood: 32, gold: 6, stone: 0 } },
};


export interface StrategyPlan {
  posture: Posture;
  armyGoal: number;
  workerGoal: number;
  ageWorkers: number;
  advance?: AgeDef;
  advancing?: boolean;
  branchId?: string;
  ageReady: boolean;
  firstProducer?: EntityDef;
  militaryBuilding?: EntityDef;
  openingIndustry?: readonly EntityDef[];
  frontierDefense?: EntityDef;
  civicProject?: { def: EntityDef; anchor?: VisibleEntityView; capitalWork?: boolean };
  threat?: VisibleEntityView;
  demand: ResourceBundle;
  unitScores: Map<string, number>;
  counterUnits: ReadonlySet<string>;
  vulnerableUnits: ReadonlySet<string>;
  siegeGoal: number;
  screenYard?: EntityDef;
  signatureLab?: VisibleEntityView;
  raidWarning?: boolean;
  expansionFund?: ResourceBundle;
  siegeReserve?: ResourceBundle;
  fort?: VisibleEntityView;
}

function civicProject(frame: AIFrame, buildings: VisibleEntityView[], existing: Set<string>, posture: Posture): StrategyPlan['civicProject'] {
  if (!frame.workers.length) return;
  const missing = frame.buildings.filter(d => !existing.has(d.id) && d.cost && frame.budget.canAfford(d.cost) &&
    (d.id === frame.uniqueBuilding || !frame.uniqueBuildings.has(d.id)));
  const signature = missing.find(d => d.id === frame.uniqueBuilding);
  if (signature && posture !== 'sacred') return { def: signature };
  if (frame.rules.microDepth && needsMonk(frame)) {
    const monastery = missing.find(d => trainedUnits(d, frame).some(unit => unit.tags.includes('monk')));
    if (monastery) return { def: monastery };
  }
  if (signature) return { def: signature };
  const extra = additionalSignatureProject(frame, posture);
  if (extra) return extra;
  const investment = posture !== 'defend' && capitalWorks(frame, existing);
  if (investment) return { def: investment, anchor: signatureAnchor(frame, investment), capitalWork: true };
  if (frame.rules.microDepth > 0) {
    const markets = buildings.filter(e => frame.defs.get(e.defId)?.tags.includes('market'));
    const hub = markets.some(e => frame.defs.get(e.defId)?.buildingAura?.isDomesticTradeHub);
    const imbalanced = resourceKeys.some(k => frame.budget.funds[k] > 750) &&
      (['food', 'wood', 'gold'] as const).some(k => frame.budget.funds[k] < 120);
    if ((!markets.length && imbalanced) || (hub && markets.length === 1)) {
      const market = missing.find(d => d.tags.includes('market'));
      if (market) return { def: market };
    }
  }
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

function needsMonk(frame: AIFrame): boolean {
  if (frame.profile?.preferredUnitTags.includes('monk') && frame.army.length >= 2) return true;
  return [...resourceInterests(frame, 'sacred'), ...(frame.view.visibleObjectives ?? [])].some(e => {
    const tags = frame.enemyDefs.get(e.defId)?.tags;
    return tags?.includes('relic') || tags?.includes('sacred_site');
  }) || frame.army.length >= frame.rules.attackSize * 2 ||
    frame.army.some(u => u.hp * 100 < u.maxHp * 85);
}

type Job =
  | { kind: 'unit'; until: number; pop: number; unitId: string; previousId: number }
  | { kind: 'age'; until: number; age: AgeId; pop: 0 }
  | { kind: 'tech'; until: number; techId: string; exclusive: boolean; pop: 0 };

/** Objective is recomputed from completed infrastructure, sightings, and age, so losing a
 * producer or a new counter matchup can change the build order without a scripted tick. */
export class StrategicDirector {
  private readonly campaign = new PostureDirector();
  // PlayerView omits queue contents. Only remember our own paid orders and their advertised time.
  private readonly production = new Map<number, Job>();
  researched: ReadonlySet<string> = new Set();
  private lastSnapshot?: PlayerView;
  private age?: AgeId;
  private ageStart = 0;
  private recruited = 0;
  private agePurchaseUntil = -1;
  private lastWorkerCount = 0;
  private lastRaidTick = -10000;

  constructor(private readonly governance: ImperialGovernance) {}

  observe(view: PlayerView): void {
    this.governance.advancement.observe(view);
    const report = view.researchedTechIds;
    // A fresh immutable snapshot is authoritative, even when its unchanged list is shared.
    // Legacy callers can advance the clock on the very same snapshot between observations.
    const freshReport = report !== undefined && this.lastSnapshot !== view;
    if (report && ((freshReport && report.length !== this.researched.size) ||
        report.some(id => !this.researched.has(id)))) {
      this.researched = new Set(freshReport ? report : [...this.researched, ...report]);
    }
    this.lastSnapshot = view;
    for (const [id, job] of this.production) {
      const host = view.ownEntities.find(e => e.id === id);
      if (!host || (host.constructionProgress ?? 1) < 1) {
        this.production.delete(id);
      } else if (job.kind === 'tech' && this.researched.has(job.techId)) {
        this.production.delete(id);
      } else if (view.tick >= job.until) {
        if (job.kind === 'age' && AGE_ORDER.indexOf(view.age) < AGE_ORDER.indexOf(job.age)) continue;
        if (job.kind === 'unit' && view.population + job.pop > view.populationCap &&
          !view.ownEntities.some(e => e.id > job.previousId && e.defId === job.unitId)) continue;
        // Older callers can advance the clock without supplying a fresh research report.
        if (job.kind === 'tech' && !freshReport && !(job.exclusive && report)) {
          this.researched = new Set([...this.researched, job.techId]);
        }
        this.production.delete(id);
      }
    }
  }

  plan(frame: AIFrame, strategy: Strategy, memory: ScoutMemory, nextAge?: AgeDef): StrategyPlan {
    const { view, defs, workers, army, rules } = frame;
    if (this.age !== view.age) {
      this.age = view.age;
      this.ageStart = view.tick;
      this.recruited = 0;
      this.agePurchaseUntil = -1;
    }
    const opening = openings[strategy];
    const treaty = (view.treatyRemainingTicks ?? 0) > 0;
    const rapid = acceleratedOpening(view);
    const threat = treaty ? undefined : homeIncursion(frame);
    const crisis = countdownStrategy(frame, memory, threat);
    if (crisis) return crisis;
    const posture = treaty ? 'boom' : this.campaign.evaluate(frame, memory, strategy, threat);
    const rank = AGE_ORDER.indexOf(view.age);
    // Riders can leave sight between a scout report and the next food delivery.
    // Retain a short defensive screen after verified pressure on our own economy.
    if (rules.microDepth >= 2 && rank <= 1 && frame.home && !treaty) {
      let raiders = 0;
      for (const enemy of view.visibleEnemies) {
        const d = frame.enemyDefs.get(enemy.defId);
        if (!d || d.kind !== 'unit' || d.gatherer || (!d.combat && !d.tags.includes('transport'))) continue;
        const nearEconomy = (enemy.x - frame.home.x) ** 2 + (enemy.y - frame.home.y) ** 2 <= 18000 ** 2 ||
          workers.some(w => (enemy.x - w.x) ** 2 + (enemy.y - w.y) ** 2 <= 8500 ** 2);
        if (nearEconomy) raiders += d.tags.includes('transport') ? 3 : 1;
      }
      if (raiders >= 3 || workers.length < this.lastWorkerCount) this.lastRaidTick = view.tick;
    }
    this.lastWorkerCount = workers.length;
    const raidWarning = view.tick - this.lastRaidTick <= 2 * 60 * SIM_TPS;
    const buildings = frame.own.filter(e => defs.get(e.defId)?.kind === 'building');
    const builtThisAge = buildings.filter(e =>
      (e.constructionProgress ?? 1) >= 1 && defs.get(e.defId)?.age === view.age);
    const ageReady = !nextAge || builtThisAge.length >= nextAge.requiredPreviousAgeBuildings ||
      (view.age === 'castle' && builtThisAge.some(e => defs.get(e.defId)?.tags.includes('castle')));
    // A more economic opening invests a larger share of the eventual workforce immediately.
    const secondCenter = buildings.filter(e => (e.constructionProgress ?? 1) >= 1 &&
      defs.get(e.defId)?.production?.canAdvanceAge).length >= 2;
    let workerGoal = (nextAge ? Math.min(rules.targetWorkers,
      Math.max(6, opening.ageWorkers + Math.trunc((rules.targetWorkers - 24) / 2)) + 6 * rank) : rules.targetWorkers) +
      (secondCenter ? 6 : 0) + (posture === 'boom' && rank > 0 ? 2 : 0);
    if (rules.microDepth && rank > 0) {
      workerGoal = rules.targetWorkers + 4 * rank + (secondCenter ? 8 : 0);
    }
    if (treaty) workerGoal += rules.microDepth ? 10 : 4;
    workerGoal = boomingWorkerGoal(frame, workerGoal);
    // An economic charter brings its own new workers. In a peaceful opening
    // we can bank the age bill sooner while leaving a viable construction crew.
    const openingBranch = rank === 0 && rules.microDepth && !threat ?
      chooseBranch(frame, posture, nextAge, opening.weights) : undefined;
    const charter = nextAge?.branches.find(branch => branch.id === openingBranch);
    const charterWorkers = charter?.grantUnits.reduce((n, grant) => {
      const unit = defs.get(frame.disabled.has(grant.defId) ? charter.fallbackUnitDefId ?? '' : grant.defId);
      return n + (unit?.gatherer ? grant.count : 0);
    }, 0) ?? 0;
    const ageWorkers = Math.min(workerGoal, rapid && rank >= 2 ? 4 :
      Math.max(6, opening.ageWorkers - charterWorkers) + 4 * rank);
    let armyGoal = nextAge ? Math.max(opening.firstArmy, rules.attackSize) + 1 + rank * 4 +
      (posture === 'defend' ? 4 : posture === 'raid' ? 3 : 0) : rules.targetWorkers * 2;
    if (rules.microDepth && rank > 0) armyGoal = Math.max(armyGoal,
      rank === 1 ? 8 + Math.floor(workers.length / 5) : 18 + 6 * rank + Math.floor(workers.length / 4));
    const advancing = this.governance.advancement.pending(frame, nextAge) || [...this.production.values()].some(j => j.kind === 'age');
    // The Imperial bill is already paid during the long TC research. Existing
    // Castle yards can start filling the free military population immediately.
    if (rules.microDepth && (view.age === 'imperial' || (advancing && nextAge?.id === 'imperial'))) {
      armyGoal = Math.max(armyGoal, view.populationCap - workers.length);
    }
    if (advancing && rules.microDepth) workerGoal = Math.max(workerGoal, rules.targetWorkers);
    if (rapid || (treaty && rank > 0)) armyGoal = Math.max(armyGoal, view.populationCap - workers.length);
    // Bank an age behind a functioning food economy. Left unchecked, every
    // 50-food delivery goes straight back into the TC or an unneeded militia.
    const assault = threat && view.visibleEnemies.filter(e => defs.get(e.defId)?.combat && !defs.get(e.defId)?.gatherer &&
      (threat.x - e.x) ** 2 + (threat.y - e.y) ** 2 < 8000 ** 2).length >= Math.max(3, army.length + 2);
    const transition = rules.microDepth > 0 && rank === 0 && nextAge && ageReady && !advancing;
    if (transition && workers.length >= ageWorkers) {
      // A physical landmark ties up its construction crew while the TC stays
      // available. One additional worker keeps food deliveries going through the build.
      const fieldAdvance = rules.microDepth >= 2 && frame.placeLandmark && nextAge.branches.some(b => b.landmarkBuildingId);
      workerGoal = ageWorkers + (fieldAdvance ? 1 : 0);
    }
    const openingBank = transition && !assault && !rapid;
    if (openingBank) {
      const rush = strategy === 'feudal_scout_rush' || strategy === 'archer_push';
      const exposed = rush && memory.contacts.some(e => !e.vacated && view.tick - e.lastSeenTick < 300 &&
        defs.get(e.defId)?.gatherer && !memory.fortifications.some(f =>
          (e.x - f.x) ** 2 + (e.y - f.y) ** 2 < f.radius ** 2));
      armyGoal = exposed ? opening.firstArmy : army.length;
    }
    const fort = memory.campaignContacts.find(e => {
      const d = frame.enemyDefs.get(e.defId);
      return d?.kind === 'building' && (d.tags.includes('wall') || (d.combat && e.maxHp >= 1000));
    });
    const enemySiege = memory.campaignContacts.some(e => frame.enemyDefs.get(e.defId)?.tags.includes('siege'));
    const stalled = view.tick - this.ageStart >= SIM_TPS * 60 && army.length >= rules.attackSize;
    const artillery = frame.profile?.preferredUnitTags.includes('siege') && army.length >= 2 &&
      rank >= AGE_ORDER.indexOf(frame.profile.powerSpikeAge) && !threat;
    const siegeGoal = rank >= AGE_ORDER.indexOf('castle') && rules.microDepth && (fort || enemySiege || stalled || artillery || army.length >= 6) ?
      Math.min(5, 2 + Math.floor(army.length / 10)) : 0;
    const { producers, unitScores, counterUnits, vulnerableUnits } = rankMilitary(frame, memory, opening.preferredTags, posture, siegeGoal, fort, enemySiege);
    const existing = new Set(buildings.map(e => e.defId));
    // A scout or a fishing fleet cannot defend the first food and timber lines.
    // Choose the best recruitable land yard the workers can actually finance.
    const combatYards = rules.microDepth >= 2 && !treaty && rank > 0 && workers.length >= 8 ?
      producers.filter(p => p.def.cost && !p.def.production?.canAdvanceAge &&
        !p.def.tags.some(t => t === 'castle' || t === 'religious' || t === 'siege_production' || t === 'age_landmark') &&
        trainedUnits(p.def, frame).some(u => u.combat && !u.gatherer && !u.tags.includes('ship'))) : [];
    const yardCount = buildings.filter(e => combatYards.some(p => p.def.id === e.defId)).length;
    const screening = !yardCount || (workers.length >= 16 && yardCount < 2 && army.length < Math.floor(workers.length / 3));
    const screenYard = screening ? combatYards.sort((a, b) => {
      const strength = (p: typeof a) => p.value - (existing.has(p.def.id) ? 15 : 0) -
        Math.ceil(resourceKeys.reduce((sum, k) => sum + Math.max(0, p.def.cost![k] - frame.budget.funds[k]), 0) / 3);
      return strength(b) - strength(a);
    })[0]?.def : undefined;
    const bestExisting = producers.find(p => existing.has(p.def.id));
    const potential = producers.filter(p => !existing.has(p.def.id) &&
      (!p.def.tags.includes('castle') || (p.def.cost && frame.budget.canAfford(p.def.cost))));
    const missing = (!ageReady && potential.find(p => p.def.age === view.age)) || potential[0];
    // When the scout is the entire planned dark-age force, the first barracks has
    // no paid work. Spend its timber and builder time on a camp or housing first.
    const deferYard = openingBank && army.length >= armyGoal && !frame.budget.canAfford(nextAge.advanceCost);
    let militaryBuilding: EntityDef | undefined;
    if (missing && !deferYard && workers.length >= opening.barracksWorkers &&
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
    if (!militaryBuilding || fieldingFirstWave(frame)) militaryBuilding = extraMilitaryProducer(frame, producers) ?? militaryBuilding;
    let siegeReserve: ResourceBundle | undefined;
    if (siegeGoal) {
      const workshop = producers.find(p => p.def.tags.includes('siege_production') &&
        trainedUnits(p.def, frame).some(u => u.tags.includes('siege')));
      if (workshop && !existing.has(workshop.def.id) && (!fieldingFirstWave(frame) || (fort && army.length >= 5))) militaryBuilding = workshop.def;
      if (workshop && army.length >= 5 && !army.some(e => breaksBuildings(defs.get(e.defId))) &&
          ![...this.production.values()].some(j => j.kind === 'unit' && breaksBuildings(defs.get(j.unitId)))) {
        siegeReserve = !existing.has(workshop.def.id) ? workshop.def.cost : trainedUnits(workshop.def, frame)
          .filter(u => breaksBuildings(u) && u.cost)
          .sort((a, b) => resourceKeys.reduce((diff, k) => diff + a.cost![k] - b.cost![k], 0))[0]?.cost;
      }
    }
    const smith = rapid ? upgradeBuilding(frame, unitScores) : undefined;
    const trainable = rapid ? producers.filter(p => !existing.has(p.def.id) &&
      !frame.uniqueBuildings.has(p.def.id) && trainedUnits(p.def, frame).some(u =>
        u.combat && !u.gatherer && !u.tags.includes('monk'))).map(p => p.def) : [];
    const openingIndustry = rapid ? [...new Set([
      ...trainable.filter(d => !d.tags.includes('castle') && !d.tags.includes('siege_production')).slice(0, 2),
      smith, trainable.find(d => d.tags.includes('siege_production')), castle, ...trainable,
    ].filter((d): d is EntityDef => d !== undefined))] : undefined;
    // Give a slow power spike one screened approach while there is still time to
    // build. Once a staffed defense exists, invest the next timber in production.
    const screen = frame.profile && frame.profile.fortifyBias >= 70 && rank >= 1 &&
      rank <= AGE_ORDER.indexOf(frame.profile.powerSpikeAge) && workers.length >= 7 &&
      !buildings.some(e => {
        const d = defs.get(e.defId);
        return d?.tags.includes('defense') && d.combat && !d.production?.canAdvanceAge;
      });
    const frontierDefense = castle?.cost && frame.budget.canAfford(castle.cost) ? castle :
      (threat || screen || (rank >= 1 && !ageReady && workers.length >= workerGoal)) ?
      frame.buildings.filter(d => d.tags.includes('defense') && d.combat && !existing.has(d.id))
        .sort((a, b) => AGE_ORDER.indexOf(b.age) - AGE_ORDER.indexOf(a.age))[0] : undefined;
    const desired = producers[0] && trainedUnits(producers[0].def, frame)
      .filter(u => unitScores.has(u.id))
      .sort((a, b) => (unitScores.get(b.id) ?? 0) - (unitScores.get(a.id) ?? 0))[0];
    const civic = threat ? undefined : civicProject(frame, buildings, existing, posture);
    const lab = rank > 0 && buildings.find(e => (e.constructionProgress ?? 1) >= 1 && !this.production.has(e.id) &&
      defs.get(e.defId)?.tags.includes('tech'));
    const pendingTechs = this.pendingTechs();
    const tech = lab ? researchOptions(frame, defs.get(lab.defId)!, unitScores, undefined, pendingTechs)[0] : undefined;
    let signatureCost: ResourceBundle | undefined;
    let signatureLab: VisibleEntityView | undefined;
    if (rules.microDepth >= 2 && !threat && view.tick - this.ageStart < 120 * SIM_TPS &&
        [...frame.uniqueTechs].some(id => !pendingTechs.has(id) && !frame.researched.has(id))) {
      for (const host of buildings) {
        const def = defs.get(host.defId)!;
        if (!def.production || this.production.has(host.id) ||
            !frame.techs.some(t => frame.uniqueTechs.has(t.id) && t.researchedAtIds.includes(def.id))) continue;
        const options = researchOptions(frame, def, unitScores, undefined, pendingTechs).filter(t => frame.uniqueTechs.has(t.id));
        signatureCost ??= options[0]?.cost;
        if ((host.constructionProgress ?? 1) >= 1 && options.some(t => frame.budget.canAfford(t.cost))) {
          signatureLab = host;
          break;
        }
      }
    }
    const nextCenter = rules.microDepth >= 2 && rank >= 2 && !threat ? expansionGoal(frame) : undefined;
    const demand = resourcePriorities(frame, opening.weights, [
      { cost: workers.length < workerGoal && workers[0] ? defs.get(workers[0].defId)?.cost : undefined, copies: 2, priority: 80 },
      { cost: advancing ? undefined : nextAge?.advanceCost, priority: openingBank ? 110 : posture === 'boom' ? 95 : ageReady ? 68 : 38 },
      { cost: screenYard?.cost ?? militaryBuilding?.cost, priority: screenYard ? 128 : posture === 'defend' ? 105 : 70 },
      { cost: army.length < armyGoal ? desired?.cost : undefined, copies: posture === 'defend' || posture === 'raid' ? 4 : 2, priority: 82 },
      { cost: (frontierDefense ?? castle)?.cost, priority: threat ? 92 : 45 },
      { cost: civic?.def.cost, priority: posture === 'sacred' ? 83 : 40 },
      { cost: signatureCost ?? tech?.cost, priority: 52 },
      { cost: nextCenter?.cost, priority: 84 },
      { cost: siegeReserve, priority: fort ? 102 : 72 },
    ]);
    return { posture, armyGoal, workerGoal, ageWorkers, ageReady, advancing, advance: nextAge,
      branchId: openingBranch ?? chooseBranch(frame, posture, nextAge, demand),
      firstProducer: bestExisting || deferYard ? undefined : missing?.def,
      militaryBuilding, openingIndustry, frontierDefense, civicProject: civic,
      threat, demand, unitScores, counterUnits, vulnerableUnits, siegeGoal, siegeReserve, fort,
      expansionFund: expansionFund(frame, nextCenter), screenYard, signatureLab, raidWarning };
  }

  enactEdict(frame: AIFrame, plan: StrategyPlan, edicts: Iterable<RoyalEdictDef>): void {
    const { view } = frame;
    const edict = chooseEdict(frame, plan.posture, edicts, plan.advance);
    if (edict) frame.budget.issue({ type: 'enact_edict', playerId: view.playerId, edictId: edict.id });
  }

  private research(frame: AIFrame, host: VisibleEntityView, building: EntityDef, scores: Map<string, number>,
    pending: Set<string>, reserve?: AgeDef, signatureOnly = false): boolean {
    const tech = this.governance.startResearch(frame, host, building, scores, pending, reserve, signatureOnly);
    if (!tech) return false;
    this.production.set(host.id, { kind: 'tech', until: frame.view.tick + tech.researchTicks,
      techId: tech.id, exclusive: !!tech.exclusiveGroup, pop: 0 });
    return true;
  }

  private pendingTechs(): Set<string> {
    return new Set([...this.production.values()].flatMap(job => job.kind === 'tech' ? [job.techId] : []));
  }

  startPaidSignature(frame: AIFrame, plan: StrategyPlan): void {
    const lab = plan.signatureLab;
    if (!lab || plan.threat || plan.raidWarning || frame.crisis || frame.view.visibleEnemies.some(e => {
      const enemy = frame.enemyDefs.get(e.defId);
      return enemy?.kind === 'unit' && enemy.combat && !enemy.gatherer;
    })) return;
    this.research(frame, lab, frame.defs.get(lab.defId)!, plan.unitScores, this.pendingTechs(), undefined, true);
  }

  produce(frame: AIFrame, plan: StrategyPlan): void {
    const { view, budget } = frame;
    let reservedPop = 0;
    for (const job of this.production.values()) reservedPop += job.pop;
    const available = frame.own.filter(e => {
      const def = frame.defs.get(e.defId);
      return def?.production && !isNavalBuilding(def) && !this.production.has(e.id) &&
        (e.constructionProgress ?? 1) >= 1;
    });
    if (frame.crisis && view.victoryCountdown) {
      const queued = [...this.production.values()].flatMap(j => j.kind === 'unit' ? [j.unitId] : []);
      const previousId = frame.own.at(-1)?.id ?? 0;
      for (const { host, unit } of trainCountdownRelief(frame, plan, available, reservedPop, queued)) {
        this.production.set(host.id, { kind: 'unit', until: view.tick + unit.trainTicks, unitId: unit.id, pop: unit.populationCost, previousId });
      }
      return;
    }
    const pendingTechs = this.pendingTechs();
    const exposed = frame.army.filter(u => plan.vulnerableUnits.has(u.defId)).length;
    // A scout can see a formed enemy line before it reaches the home alarm radius.
    // Give an outnumbered army a counter screen before its yard starts optional research.
    const outnumbered = (view.age === 'castle' || view.age === 'imperial') && plan.counterUnits.size > 0 &&
      view.visibleEnemies.filter(e => {
        const d = frame.enemyDefs.get(e.defId);
        return d?.kind === 'unit' && !d.tags.includes('ship') && (d.tags.includes('military') || d.tags.includes('monk'));
      }).length >= Math.max(3, frame.army.length + 2);
    const counterGoal = frame.profile && (plan.threat || outnumbered || (exposed > 0 && 3 * exposed >= frame.army.length))
      ? Math.max(2, Math.ceil(frame.army.length / 2)) : 0;
    const fieldedCounters = counterGoal ? frame.army.filter(u => plan.counterUnits.has(u.defId)).length : 0;
    const responding = plan.counterUnits.size > 0 && fieldedCounters < counterGoal;
    // Trades settle in the engine after this decision. Give the purchased grain
    // time to reach the next age command instead of immediately spending it on tech.
    if (plan.advance && !plan.advancing && plan.ageReady && !plan.threat && frame.workers.length >= plan.ageWorkers &&
        view.resources.food < plan.advance.advanceCost.food &&
        view.resources.gold >= plan.advance.advanceCost.gold + 500 &&
        budget.commands.some(c => c.type === 'market_trade' && c.action === 'buy' && c.resource === 'food')) {
      this.agePurchaseUntil = view.tick + 120;
    }
    const payingAdvance = plan.advance && !plan.advancing && !plan.threat && plan.ageReady && view.tick < this.agePurchaseUntil &&
      view.resources.gold >= plan.advance.advanceCost.gold;
    const wantsSignature = frame.rules.microDepth >= 2 && !payingAdvance && !plan.threat && !responding &&
      [...frame.uniqueTechs].some(id => !pendingTechs.has(id) && !frame.researched.has(id));
    if (wantsSignature) {
      for (const host of frame.own) {
        const def = frame.defs.get(host.defId);
        if (!def?.production) continue;
        if (!def.tags.includes('castle') && !frame.techs.some(t => frame.uniqueTechs.has(t.id) && t.researchedAtIds.includes(def.id))) continue;
        if (!this.production.has(host.id) && (host.constructionProgress ?? 1) >= 1 &&
            this.research(frame, host, def, plan.unitScores, pendingTechs, undefined, true)) break;
      }
    }
    // Spend the age reserve first. During the advance other producers can still train.
    const center = available.find(e => frame.defs.get(e.defId)?.production?.canAdvanceAge) ??
      frame.own.find(e => (e.constructionProgress ?? 1) >= 1 && frame.defs.get(e.defId)?.production?.canAdvanceAge);
    const thinScreen = view.age === 'feudal' && plan.raidWarning && frame.army.length < Math.min(7, Math.floor(frame.workers.length / 3));
    const emergencyRoster = thinScreen ? available.flatMap(h => trainedUnits(frame.defs.get(h.defId)!, frame))
      .filter(u => u.combat && !u.gatherer && !u.tags.includes('ship') && u.cost) : [];
    const leavesDefenders = !plan.advance || !emergencyRoster.length || emergencyRoster.some(u =>
      resourceKeys.every(k => budget.funds[k] >= plan.advance!.advanceCost[k] + 2 * u.cost![k]));
    if (center && leavesDefenders && plan.advance && plan.ageReady && frame.workers.length >= plan.ageWorkers &&
      ![...this.production.values()].some(job => job.kind === 'age') && !this.governance.advancement.pending(frame, plan.advance) &&
      this.governance.advancement.start(frame, plan.advance, plan.branchId, center, !this.production.has(center.id)) === 'queue') {
      this.production.set(center.id, { kind: 'age', until: view.tick + plan.advance.advanceTicks, age: plan.advance.id, pop: 0 });
    }
    const workerFood = frame.workers.length ? frame.defs.get(frame.workers[0]!.defId)?.cost?.food ?? 0 : 0;
    const jobs = [...this.production.values()];
    let workerCount = frame.workers.length + jobs.filter(j => j.kind === 'unit' && frame.defs.get(j.unitId)?.gatherer).length;
    let armyCount = frame.army.length + jobs.filter(j => j.kind === 'unit' && plan.unitScores.has(j.unitId)).length;
    const advancing = jobs.some(j => j.kind === 'age') || this.governance.advancement.pending(frame, plan.advance);
    if (payingAdvance && !advancing) return;
    const fieldAndQueue = [...frame.army.map(e => e.defId), ...jobs.flatMap(j => j.kind === 'unit' ? [j.unitId] : [])];
    const fielded = [...frame.own.map(e => e.defId), ...jobs.flatMap(j => j.kind === 'unit' ? [j.unitId] : [])];
    const supportCount = (tag: string) => fielded.filter(id => frame.defs.get(id)?.tags.includes(tag)).length;
    let monks = supportCount('monk'), carts = supportCount('trade'), medics = supportCount('healer');
    const wounded = frame.army.filter(u => u.hp * 4 < u.maxHp * 3).length;
    // Keep a dressing station with each company; small groups only need one after taking casualties.
    const medicGoal = frame.rules.microDepth && frame.army.length >= 3
      ? Math.min(3, Math.max(Number(wounded >= 2), Math.floor((frame.army.length + 4) / 10))) : 0;
    const monkGoal = frame.profile?.preferredUnitTags.includes('monk') ? 2 : 1;
    const cartGoal = !plan.threat && (frame.profile?.tradeBias ?? 0) >= 70 ? 3 : 1;
    // Training progresses while a house is being built. Reserve that supply once
    // across all queues, provided its remaining work fits inside the unit's training time.
    const housing = frame.own.flatMap(e => {
      const progress = e.constructionProgress ?? 1;
      const def = frame.defs.get(e.defId);
      return def && progress < 1 && def.populationProvided > 0
        ? [{ slots: def.populationProvided, ticks: Math.ceil((1000 - Math.trunc(progress * 1000)) * def.buildTicks / 1000) }] : [];
    });
    const hasSupply = (unit: EntityDef) => view.population + reservedPop + unit.populationCost <=
      view.populationCap + housing.reduce((slots, site) => slots + (site.ticks <= unit.trainTicks ? site.slots : 0), 0);
    let siegeCount = fieldAndQueue.filter(id => breaksBuildings(frame.defs.get(id))).length;
    const represented = new Set(fieldAndQueue);
    // When the castle opens between observations, give its first specialist a slot
    // before common queues consume all remaining actions, food or population.
    let counterCount = fieldAndQueue.filter(id => plan.counterUnits.has(id)).length;
    const needsCounter = (u: EntityDef) => counterCount < counterGoal && plan.counterUnits.has(u.id);
    let counterInProduction = jobs.some(job => job.kind === 'unit' && plan.counterUnits.has(job.unitId));
    if (counterCount < counterGoal && plan.counterUnits.size) {
      const hosts = new Set(available.filter(host =>
        trainedUnits(frame.defs.get(host.defId)!, frame).some(u => needsCounter(u) && u.cost && budget.canAfford(u.cost))).map(host => host.id));
      available.sort((a, b) => Number(hosts.has(b.id)) - Number(hosts.has(a.id)) || a.id - b.id);
    } else if (frame.rules.microDepth >= 2 && frame.uniqueUnit && !represented.has(frame.uniqueUnit)) {
      const eliteHosts = new Set(available.filter(host =>
        trainedUnits(frame.defs.get(host.defId)!, frame).some(u => u.id === frame.uniqueUnit)).map(host => host.id));
      available.sort((a, b) => Number(eliteHosts.has(b.id)) - Number(eliteHosts.has(a.id)) || a.id - b.id);
    }
    const previousId = frame.own.at(-1)?.id ?? 0;
    const invaders = frame.home ? view.visibleEnemies.filter(e => {
      const enemy = frame.enemyDefs.get(e.defId);
      return enemy?.kind === 'unit' && enemy.combat && !enemy.gatherer &&
        (e.x - frame.home!.x) ** 2 + (e.y - frame.home!.y) ** 2 <= 8000 ** 2;
    }).length : 0;
    // Casualties are not a defensive screen. Size the force to actual workers and sightings
    // before banking food for Castle, and resume reinforcement when the screen is lost.
    const forming = view.age === 'feudal' && frame.rules.microDepth >= 2 && !advancing;
    const contested = !!plan.raidWarning || invaders >= Math.max(2, armyCount) || (invaders >= 3 && !!plan.threat);
    const firstWave = Math.min(plan.armyGoal, forming && !contested ? Math.max(4, frame.rules.attackSize) :
      Math.max(8, Math.ceil(workerCount / 3), invaders + 2));
    const underArms = frame.rules.microDepth >= 2 && view.age !== 'dark' && workerCount >= 14 && armyCount < firstWave;
    const recruit = underArms && available.flatMap(h => trainedUnits(frame.defs.get(h.defId)!, frame))
      .filter(u => u.cost && !u.gatherer && plan.unitScores.has(u.id) && !u.tags.includes('siege') && hasSupply(u) &&
        (['wood', 'gold', 'stone'] as const).every(k => budget.funds[k] >= u.cost![k]))
      .sort((a, b) => Number(budget.canAfford(b.cost!)) - Number(budget.canAfford(a.cost!)) ||
        (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0))[0];
    if (recruit) {
      const readyYards = new Set(available.filter(h => trainedUnits(frame.defs.get(h.defId)!, frame)
        .some(u => plan.unitScores.has(u.id) && !u.gatherer)).map(h => h.id));
      available.sort((a, b) => Number(readyYards.has(b.id)) - Number(readyYards.has(a.id)));
    }
    const castleDrive = frame.rules.microDepth && view.age === 'feudal' && !advancing && plan.ageReady &&
      workerCount >= plan.ageWorkers && invaders <= Math.max(2, frame.army.length);
    // Keep the center free while the final prerequisite building is going up as well.
    const savingForAge = plan.advance && !advancing && workerCount >= plan.ageWorkers &&
      resourceKeys.every(k => view.resources[k] * 4 >= plan.advance!.advanceCost[k] * 3);
    // A raid can keep two queues replacing the same casualties. Once a
    // staffed town is closing its last Castle bills, finish that deposit
    // before paying for replacements. Resume immediately after the advance
    // is purchased, or if the foragers are driven off the food line.
    const closeCastle = view.age === 'feudal' && !contested && frame.rules.microDepth >= 2 && savingForAge && plan.ageReady &&
      frame.workers.filter(w => frame.harvestJob?.(w.id) === 'food' &&
        (w.action === 'gathering' || w.action === 'returning')).length >= 2;
    for (const producer of available) {
      if (!budget.available(producer.id)) continue;
      const building = frame.defs.get(producer.defId)!;
      if (frame.disabled.has(building.id)) continue;
      const roster = trainedUnits(building, frame);
      const needsMedic = (u: EntityDef) => u.tags.includes('healer') && medics < medicGoal;
      const supportDuty = (u: EntityDef) =>
        (u.tags.includes('monk') && frame.rules.microDepth > 0 && monks < monkGoal && needsMonk(frame)) ||
        needsMedic(u) ||
        (u.tags.includes('trade') && frame.rules.microDepth > 0 && carts < cartGoal && !!tradeDestination(frame, producer));
      const needSpecialist = (u: EntityDef) =>
        (frame.uniqueUnits.has(u.id) && !represented.has(u.id) && !plan.vulnerableUnits.has(u.id)) ||
        (breaksBuildings(u) && siegeCount < plan.siegeGoal) || needsCounter(u) || needsMedic(u);
      const priorityUnit = roster.some(u => u.cost && needSpecialist(u) && budget.canAfford(u.cost) && hasSupply(u));
      // Once workers are banking for the first age, an idle TC can spend spare
      // gold on their survival. Compare the actual research duration with the
      // time still needed to gather the age price, just as for later eco upgrades.
      const earlyResearch = view.age === 'dark' && building.production?.canAdvanceAge &&
        workerCount >= plan.workerGoal && !advancing;
      const techQueues = Math.max(1, Math.floor(armyCount / 8));
      const fundedLabs = budget.funds.wood >= 350 && budget.funds.food >= 4 * workerFood;
      const canResearch = frame.rules.microDepth > 0 && (earlyResearch || view.age !== 'dark') && !priorityUnit &&
        !(underArms && roster.some(u => plan.unitScores.has(u.id))) &&
        !(underArms && (pendingTechs.size >= 1 || (plan.screenYard?.cost && budget.funds.wood < plan.screenYard.cost.wood))) &&
        !(frame.rules.microDepth >= 2 && !fundedLabs && pendingTechs.size >= techQueues) &&
        (earlyResearch || !building.production?.canAdvanceAge || (!savingForAge &&
          (workerCount >= plan.workerGoal || budget.funds.food < workerFood || workerCount >= 16))) &&
        (building.production?.researchableIds.length || building.tags.includes('castle') ||
          frame.techs.some(t => t.researchedAtIds.includes(building.id)));
      if (canResearch && this.research(frame, producer, building, plan.unitScores, pendingTechs,
        earlyResearch || savingForAge || (view.age === 'feudal' && !advancing) ? plan.advance : undefined)) continue;
      const choices = roster.filter(u => u.gatherer ? workerCount < plan.workerGoal :
        supportDuty(u) || (plan.unitScores.has(u.id) && (armyCount < plan.armyGoal || needSpecialist(u))));
      const breacherDue = frame.rules.microDepth >= 2 && !!plan.fort && !siegeCount;
      choices.sort((a, b) => (breacherDue ? Number(breaksBuildings(b)) - Number(breaksBuildings(a)) : 0) ||
        Number(needsCounter(b)) - Number(needsCounter(a)) ||
        Number(needSpecialist(b)) - Number(needSpecialist(a)) ||
        Number(b.id === frame.uniqueUnit && !represented.has(b.id)) - Number(a.id === frame.uniqueUnit && !represented.has(a.id)) ||
        Number(supportDuty(b)) - Number(supportDuty(a)) ||
        (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0));
      for (const unit of choices) {
        if (!hasSupply(unit)) continue;
        if (unit.gatherer && recruit && armyCount < firstWave && (recruit.cost?.food ?? 0) > 0 &&
            budget.funds.food < workerFood + recruit.cost!.food && workerCount >= 16) continue;
        if (breacherDue && plan.siegeReserve && unit.tags.includes('siege') && !breaksBuildings(unit)) continue;
        if (plan.expansionFund && unit.cost?.wood && !breaksBuildings(unit) && !needsCounter(unit) &&
            budget.funds.wood - unit.cost.wood < plan.expansionFund.wood && armyCount >= firstWave) continue;
        if (closeCastle && unit.cost && plan.advance && resourceKeys.some(k => unit.cost![k] > 0 &&
            plan.advance!.advanceCost[k] > 0 && budget.funds[k] - unit.cost![k] < plan.advance!.advanceCost[k])) continue;
        if (castleDrive && unit.gatherer && workerCount >= (forming && !contested ? Math.max(14, plan.ageWorkers) : 18) &&
            budget.funds.food < (plan.advance?.advanceCost.food ?? 0) + (unit.cost?.food ?? 0)) continue;
        if (plan.siegeReserve && unit.cost && !unit.tags.includes('siege') && !unit.gatherer &&
            resourceKeys.some(k => unit.cost![k] && budget.funds[k] < unit.cost![k] + plan.siegeReserve![k])) continue;
        if (castleDrive && (unit.cost?.food ?? 0) > 0 && !unit.gatherer &&
            armyCount >= firstWave && !(needsCounter(unit) && counterCount === 0) &&
            budget.funds.food < (plan.advance?.advanceCost.food ?? 0) + unit.cost!.food) continue;
        // Let the response reach the field before spending the next batch of food
        // on the very line it is meant to relieve. An isolated stable can still recruit.
        if (counterInProduction && fieldedCounters < counterGoal &&
            plan.vulnerableUnits.has(unit.id) && !plan.counterUnits.has(unit.id)) continue;
        if (!unit.gatherer && !plan.threat && !needSpecialist(unit)) {
          // Once a Feudal screen is in place, finance Castle before replenishing
          // every lost raider. A raid-sized army still leaves the TC working.
          if (frame.rules.microDepth && view.age === 'feudal' && !advancing && plan.advance && (unit.cost?.food ?? 0) > 0 &&
              armyCount >= firstWave && budget.funds.food < plan.advance.advanceCost.food + (unit.cost?.food ?? 0)) continue;
          // Keep replacing field casualties after the next age is paid for. Before then,
          // repeated tower losses must not consume the same age-up food indefinitely.
          if (plan.advance && armyCount >= firstWave && this.recruited >= plan.armyGoal && !advancing &&
              resourceKeys.some(k => (unit.cost?.[k] ?? 0) > 0 &&
                budget.funds[k] - (unit.cost?.[k] ?? 0) < plan.advance!.advanceCost[k])) continue;
          const investWorkers = frame.rules.microDepth && view.age !== 'dark' ? Math.min(30, plan.workerGoal) :
            Math.min(plan.workerGoal - 1, Math.trunc(frame.rules.targetWorkers / 4));
          const food = unit.cost?.food ?? 0;
          if (!underArms && food > 0 && workerCount < investWorkers && budget.funds.food < food + workerFood) continue;
        }
        if (!budget.issue({ type: 'train', playerId: view.playerId, buildingId: producer.id, unitDefId: unit.id, count: 1 }, unit.cost)) continue;
        this.production.set(producer.id, { kind: 'unit', until: view.tick + unit.trainTicks,
          pop: unit.populationCost, unitId: unit.id, previousId });
        reservedPop += unit.populationCost;
        if (unit.gatherer) workerCount++;
        else if (unit.tags.includes('monk')) monks++;
        else if (unit.tags.includes('healer')) medics++;
        else if (unit.tags.includes('trade')) carts++;
        else {
          armyCount++;
          this.recruited++;
          represented.add(unit.id);
          if (breaksBuildings(unit)) siegeCount++;
          if (plan.counterUnits.has(unit.id)) { counterCount++; counterInProduction = true; }
        }
        break;
      }
    }
  }
}

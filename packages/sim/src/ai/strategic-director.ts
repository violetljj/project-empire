import {
  AGE_ORDER, SIM_TPS, type AgeDef, type AgeId, type CivilizationDef, type EntityDef,
  type ResourceBundle, type RoyalEdictDef, type VisibleEntityView,
} from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { acceleratedOpening, isNavalBuilding, resourceKeys } from './ai-context.js';
import { needsMonk, StrategicProduction } from './strategic-production.js';
import type { ScoutMemory } from './scout-memory.js';
import type { StrategicOperation } from './strategic-intent.js';
import { hostTechs, upgradeBuilding } from './research-planner.js';
import { chooseBranch, chooseEdict, homeIncursion, PostureDirector, type Posture } from './strategic-posture.js';
import { protectInvestment, resourcePriorities } from './resource-priorities.js';
import { rankMilitary, trainedUnits } from './civ-production.js';
import { boomingWorkerGoal, expansionFund, expansionGoal, extraMilitaryProducer, fieldingFirstWave, hasIncome } from './macro-expansion.js';
import { breaksBuildings } from './siege-support.js';
import { countdownStrategy } from './countdown-macro.js';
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

/** Objective is recomputed from completed infrastructure, sightings, and age, so losing a
 * producer or a new counter matchup can change the build order without a scripted tick. */
export class StrategicDirector extends StrategicProduction {
  private readonly campaign = new PostureDirector();
  private age?: AgeId;
  private ageStart = 0;
  private lastWorkerCount = 0;
  private lastRaidTick = -10000;

  plan(frame: AIFrame, strategy: Strategy, memory: ScoutMemory, nextAge?: AgeDef, operation?: StrategicOperation): StrategyPlan {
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
    const campaign = frame.campaign;
    const threat = treaty ? undefined : campaign?.screen
      ? campaign.priority === 'defend' ? campaign.screen.enemy : undefined
      : homeIncursion(frame);
    const crisis = countdownStrategy(frame, memory, threat);
    if (crisis) return crisis;
    const baseline = treaty ? 'boom' : this.campaign.evaluate(frame, memory, strategy, threat);
    const recentRecall = !!operation?.recall && (!!threat || view.tick - operation.intent.sinceTick < 30 * SIM_TPS);
    const posture: Posture = recentRecall ? 'defend' : !threat && operation?.fieldKind === 'raid_economy' ? 'raid' :
      campaign?.priority === 'attack' && campaign.objective &&
      frame.enemyDefs.get(campaign.objective.defId)?.gatherer ? 'raid' : baseline;
    const rank = AGE_ORDER.indexOf(view.age);
    // Riders can leave sight between a scout report and the next food delivery.
    // Retain a short defensive screen after verified pressure on our own economy.
    if (campaign?.screen?.iceFlank && !treaty) this.lastRaidTick = view.tick;
    if (rules.microDepth >= 2 && rank <= 1 && frame.home && !treaty) {
      let raiders = 0;
      for (const enemy of view.visibleEnemies) {
        const d = frame.enemyDefs.get(enemy.defId);
        if (!d || d.kind !== 'unit' || d.gatherer || (!d.combat && !d.tags.includes('transport'))) continue;
        const nearEconomy = (enemy.x - frame.home.x) ** 2 + (enemy.y - frame.home.y) ** 2 <= 18000 ** 2 ||
          workers.some(w => (enemy.x - w.x) ** 2 + (enemy.y - w.y) ** 2 <= 8500 ** 2);
        if (nearEconomy) raiders += d.tags.includes('transport') ? 3 : 1;
      }
      // A screened probe at an outlying worksite does not justify changing the town's build order.
      if ((raiders >= 3 && !campaign?.screen?.secondary) || workers.length < this.lastWorkerCount) this.lastRaidTick = view.tick;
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
    const { producers, unitScores, counterUnits, vulnerableUnits, preferredYard } = rankMilitary(frame, memory, opening.preferredTags, posture, siegeGoal, fort, enemySiege);
    const existing = new Set(buildings.map(e => e.defId));
    const canInvest = rules.microDepth > 0 && !assault && !frame.campaign?.postponeAge;
    const paidScreen = army.length >= rules.attackSize || (!threat && workers.length >= (treaty ? 18 : 24));
    // Start saving while the required yards go up. Waiting until they are
    // complete lets recruits spend both the yard timber and the transition food.
    const needsYard = canInvest && rank === 1 && nextAge && !ageReady && paidScreen && workers.length >= ageWorkers &&
      buildings.filter(e => defs.get(e.defId)?.age === view.age).length < nextAge.requiredPreviousAgeBuildings;
    const newAgeYards = needsYard ? producers.filter(p => p.def.age === view.age && p.def.cost &&
      !p.def.tags.includes('age_landmark')) : [];
    const prerequisite = newAgeYards.find(p => !existing.has(p.def.id))?.def ?? newAgeYards[0]?.def;
    // A scout or a fishing fleet cannot defend the first food and timber lines.
    // Choose the best recruitable land yard the workers can actually finance.
    const combatYards = rules.microDepth >= 2 && !treaty && rank > 0 && workers.length >= 8 ?
      producers.filter(p => p.def.cost && !p.def.production?.canAdvanceAge &&
        !p.def.tags.some(t => t === 'castle' || t === 'religious' || t === 'siege_production' || t === 'age_landmark') &&
        trainedUnits(p.def, frame).some(u => u.combat && !u.gatherer && !u.tags.includes('ship'))) : [];
    const yardCount = buildings.filter(e => combatYards.some(p => p.def.id === e.defId)).length;
    const screening = !yardCount || (workers.length >= 16 && yardCount < 2 && army.length < Math.floor(workers.length / 3));
    const screenYard = (screening ? combatYards.sort((a, b) => {
      const strength = (p: typeof a) => p.value - (existing.has(p.def.id) ? 15 : 0) -
        Math.ceil(resourceKeys.reduce((sum, k) => sum + Math.max(0, p.def.cost![k] - frame.budget.funds[k]), 0) / 3);
      return strength(b) - strength(a);
    })[0]?.def : undefined) ?? (assault ? undefined : preferredYard) ?? prerequisite;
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
    const pendingTechs = this.pendingTechs();
    const labs = buildings.filter(host => !this.production.has(host.id) && hostTechs(frame, defs.get(host.defId)!).length);
    const readyLabs = labs.filter(host => (host.constructionProgress ?? 1) >= 1);
    const tech = rank > 0 ? this.bestResearch(frame, readyLabs, unitScores, pendingTechs)?.tech : undefined;
    let signatureCost: ResourceBundle | undefined;
    let signatureLab: VisibleEntityView | undefined;
    if (rules.microDepth >= 2 && !threat && view.tick - this.ageStart < 120 * SIM_TPS &&
        [...frame.uniqueTechs].some(id => !pendingTechs.has(id) && !frame.researched.has(id))) {
      const land = labs.filter(host => !isNavalBuilding(defs.get(host.defId)!));
      signatureCost = this.bestResearch(frame, land, unitScores, pendingTechs, undefined, true)?.tech.cost;
      signatureLab = this.bestResearch(frame, land.filter(host => (host.constructionProgress ?? 1) >= 1),
        unitScores, pendingTechs, undefined, true, t => frame.budget.canAfford(t.cost))?.host;
    }
    // A funded signature bastion *is* the planned defense. Don't reserve its
    // stone again for a generic castle and veto the project we just selected.
    const fortTarget = civic && frame.uniqueBuildings.has(civic.def.id) && civic.def.tags.includes('defense')
      ? civic.def : castle;
    const fortBill = canInvest && fortTarget?.cost && workers.length >= 10 &&
      (frame.budget.funds.stone >= fortTarget.cost.stone || hasIncome(frame, 'stone')) ? fortTarget : undefined;
    const nextCenter = rules.microDepth >= 2 && rank >= 1 && !threat ? expansionGoal(frame, nextAge?.advanceCost) : undefined;
    const signature = canInvest && frame.uniqueBuilding && !existing.has(frame.uniqueBuilding)
      ? frame.buildings.find(d => d.id === frame.uniqueBuilding) : undefined;
    const prerequisitesPlanned = ageReady || !!prerequisite || (!!nextAge &&
      buildings.filter(e => defs.get(e.defId)?.age === view.age).length >= nextAge.requiredPreviousAgeBuildings);
    const ageBill = canInvest && (nextAge?.id === 'imperial' || nextAge?.id === 'castle') && !advancing && prerequisitesPlanned &&
      workers.length >= ageWorkers && paidScreen &&
      resourceKeys.every(k => frame.budget.funds[k] >= nextAge.advanceCost[k] || hasIncome(frame, k))
      ? nextAge : undefined;
    const demand = resourcePriorities(frame, opening.weights, [
      { cost: workers.length < workerGoal && workers[0] ? defs.get(workers[0].defId)?.cost : undefined, copies: 2, priority: 80 },
      { cost: advancing ? undefined : nextAge?.advanceCost, priority: ageBill ? 135 : openingBank ? 110 :
        campaign?.postponeAge ? 55 : posture === 'boom' || campaign?.screen && campaign.priority === 'develop' ? 95 : ageReady ? 68 : 38,
        investment: !!ageBill },
      { cost: screenYard?.cost ?? militaryBuilding?.cost, priority: screenYard ? 128 : posture === 'defend' ? 105 : 70 },
      { cost: army.length < armyGoal ? desired?.cost : undefined, copies: posture === 'defend' || posture === 'raid' ? 4 : 2,
        priority: campaign?.priority === 'defend' ? 112 : campaign?.priority === 'attack' ? 102 : 82 },
      { cost: (fortBill ?? frontierDefense ?? castle)?.cost, priority: fortBill ? 132 : threat ? 92 : 45, investment: !!fortBill },
      { cost: civic?.def.cost ?? signature?.cost, priority: posture === 'sacred' ? 83 : 40, investment: !!signature && canInvest },
      { cost: signatureCost ?? tech?.cost, priority: 52 },
      { cost: nextCenter?.cost, priority: 84, investment: canInvest && !fortBill },
      { cost: siegeReserve, priority: fort ? 102 : 72 },
    ]);
    if (operation?.intent.goal === 'secure_gold' && operation.site && view.resources.gold < 120) {
      demand.gold += Math.ceil((120 - view.resources.gold) / 4);
    }
    protectInvestment(frame, fortBill ?? (prerequisite && screenYard), ageBill);
    return { posture, armyGoal, workerGoal, ageWorkers, ageReady, advancing, advance: nextAge,
      branchId: openingBranch ?? chooseBranch(frame, posture, nextAge, demand),
      firstProducer: bestExisting || deferYard ? undefined : missing?.def,
      militaryBuilding, openingIndustry, frontierDefense, civicProject: civic,
      threat, demand, unitScores, counterUnits, vulnerableUnits, siegeGoal, siegeReserve, fort,
      expansionFund: fortBill ? undefined : expansionFund(frame, nextCenter), screenYard, signatureLab, raidWarning };
  }

  enactEdict(frame: AIFrame, plan: StrategyPlan, edicts: Iterable<RoyalEdictDef>): void {
    const { view } = frame;
    const busyYards = [...this.production.values()].filter(job => job.kind === 'unit' &&
      frame.defs.get(job.unitId)?.tags.includes('military')).length;
    const edict = chooseEdict(frame, plan.posture, edicts, plan.advance, busyYards);
    if (edict) frame.budget.issue({ type: 'enact_edict', playerId: view.playerId, edictId: edict.id });
  }
}

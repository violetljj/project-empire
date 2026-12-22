import {
  AGE_ORDER, SIM_TPS, type AIDifficulty, type CivAIProfile, type IAIController,
  type PlayerView, type SimCommand, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, entitiesById, OrderBudget, type AIFrame } from './ai-context.js';
import { BasePlanner } from './base-planner.js';
import { AllyCoordination } from './ally-coordination.js';
import { AdaptiveCampaign } from './adaptive-campaign.js';
import { CampaignCommander } from './campaign-directives.js';
import { publishStrategicIntent, type SimPlayerView } from './seat-observation.js';
import { CivicMicro } from './civic-micro.js';
import { CoastSurvey } from './coast-survey.js';
import { CountdownBattle } from './countdown-battle.js';
import { CountdownStrategy, nextCountdownDecision } from './countdown-crisis.js';
import { resolveCivDoctrine } from './civ-doctrine.js';
import { developSettlement, marketInvestment } from './construction-priorities.js';
import { DiplomacyAgent, diplomacyObservations, type DiplomacyObservation } from './diplomacy-agent.js';
import { EconomyManager } from './economy-manager.js';
import { ImperialGovernance } from './imperial-governance.js';
import { NavalAI } from './naval-ai.js';
import { ScoutMemory } from './scout-memory.js';
import { ResourceMemory } from './resource-memory.js';
import { SeatRules } from './seat-rules.js';
import { AISpatialIndex } from './ai-spatial.js';
import { SightGrid } from './sight-grid.js';
import { StrategicDirector, type StrategyPlan } from './strategic-director.js';
import { StrategicIntentPlanner } from './strategic-intent.js';
import { homeIncursion } from './strategic-posture.js';
import { TacticalMicro } from './tactical-micro.js';
import { nextTreatyDecision, treatyActive } from './treaty-muster.js';
import { FieldDefenses } from './field-defenses.js';
import { WildlifeAI } from './wildlife-ai.js';

let defaultRuleset: ContentRegistry | undefined;

class Seat {
  readonly allies = new AllyCoordination();
  readonly diplomacy = new DiplomacyAgent();
  readonly campaign: AdaptiveCampaign;
  readonly commander = new CampaignCommander();
  readonly intent = new StrategicIntentPlanner();
  lastPlan?: StrategyPlan;
  readonly memory = new ScoutMemory();
  readonly resources = new ResourceMemory();
  readonly governance = new ImperialGovernance();
  readonly director = new StrategicDirector(this.governance);
  readonly economy = new EconomyManager();
  readonly civic = new CivicMicro();
  readonly base = new BasePlanner();
  readonly tactics = new TacticalMicro();
  readonly defenses = new FieldDefenses();
  readonly navy = new NavalAI();
  readonly coast = new CoastSurvey();
  readonly wildlife = new WildlifeAI();
  readonly countdown = new CountdownStrategy();
  readonly countdownBattle = new CountdownBattle();
  countdownPhase?: string;
  countdownWake?: number;
  treatyWake?: number;
  readonly history: number[] = [];
  readonly tacticalHistory: number[] = [];
  readonly sight = new SightGrid();
  readonly ruleset: SeatRules;
  profile?: CivAIProfile;

  constructor(registry: ContentRegistry, civId: string, difficulty: AIDifficulty) {
    this.ruleset = new SeatRules(registry, civId);
    this.campaign = new AdaptiveCampaign(difficulty === 'grandmaster');
  }
  lastTick = -1;
}

export class HierarchicalAIController implements IAIController {
  readonly id: string = 'hierarchical_ai';
  private readonly seats = new Map<number, Seat>();
  private readonly phases = new Set<number>();

  // Only static game rules enter here. Hosts using expansion packs can supply the same
  // public ruleset that was loaded at match creation, via the existing setAIController API.
  constructor(readonly difficulty: AIDifficulty = 'standard',
    private readonly registry = defaultRuleset ??= new ContentRegistry([BASE_CONTENT_PACK])) {}

  private phase(playerId: number): number {
    return Math.floor(playerId % 8 * DIFFICULTIES[this.difficulty].cadence / 8);
  }

  shouldDecide(tick: number, playerId?: number): boolean {
    const offset = tick % DIFFICULTIES[this.difficulty].cadence;
    if (playerId !== undefined) {
      const seat = this.seats.get(playerId);
      return offset === this.phase(playerId) || seat?.countdownWake === tick || seat?.treatyWake === tick ||
        !!seat?.tactics.urgentDecision(tick) || (this.difficulty === 'casual' && !!seat?.allies.wake(tick));
    }
    if (this.phases.size ? this.phases.has(offset) : offset === 0) return true;
    for (const seat of this.seats.values()) if (seat.countdownWake === tick || seat.treatyWake === tick || seat.tactics.urgentDecision(tick) ||
      (this.difficulty === 'casual' && seat.allies.wake(tick))) return true;
    return false;
  }

  decide(input: PlayerView): SimCommand[] {
    this.phases.add(this.phase(input.playerId));
    if (!this.shouldDecide(input.tick, input.playerId)) return [];
    const rules = DIFFICULTIES[this.difficulty];
    const civ = this.registry.civilizations.get(input.civId);
    let seat = this.seats.get(input.playerId);
    if (!seat || input.tick < seat.lastTick || seat.ruleset.civId !== input.civId) {
      seat = new Seat(this.registry, input.civId, this.difficulty);
      if (rules.microDepth >= 1 && civ) seat.profile = resolveCivDoctrine(civ, this.registry);
      this.seats.set(input.playerId, seat);
    }
    if (seat.lastTick === input.tick) return [];
    const firstDecision = seat.lastTick < 0;
    seat.lastTick = input.tick;
    seat.director.observe(input);
    const researched = seat.director.researched;
    const handoff = firstDecision && input.tick > this.phase(input.playerId);
    const catalog = seat.ruleset;
    catalog.update(input, researched);
    const { defs, nation } = catalog;
    const own = entitiesById(input.ownEntities);
    seat.sight.observe(input, defs);
    const view = { ...input, ownEntities: own, visibleEnemies: entitiesById(input.visibleEnemies),
      visibleResources: seat.resources.observe(input, defs, seat.sight, handoff) };
    const memory = seat.memory;
    memory.observe(view, defs, this.registry.entities, seat.sight);

    const workers: VisibleEntityView[] = [], army: VisibleEntityView[] = [];
    let capital: VisibleEntityView | undefined, drop: VisibleEntityView | undefined, gatherer: VisibleEntityView | undefined;
    for (const unit of own) {
      const def = defs.get(unit.defId);
      if (!def) continue;
      if (def.production?.canAdvanceAge) capital ??= unit;
      if (def.dropOffResources?.length) drop ??= unit;
      if (def.gatherer) {
        gatherer ??= unit;
        if (!def.tags.includes('ship')) workers.push(unit);
      } else if (def.kind === 'unit' && def.combat &&
          !def.tags.some(tag => tag === 'monk' || tag === 'healer' || tag === 'trade' || tag === 'ship')) army.push(unit);
    }
    const frame: AIFrame = {
      view, rules, defs, enemyDefs: this.registry.entities, buildings: catalog.landBuildings, disabled: nation.disabled,
      resourceInterests: seat.resources.interests,
      profile: seat.profile, civHooks: civ?.hooks,
      uniqueUnit: civ?.uniqueUnitId, uniqueUnits: nation.uniqueUnits, uniqueBuilding: civ?.uniqueBuildingId,
      uniqueBuildings: nation.uniqueBuildings, techs: catalog.techs, researchTree: nation.researchTree, uniqueTechs: nation.uniqueTechs, researched,
      modifierTargets: catalog.modifierTargets,
      prosperityTiers: this.registry.prosperityTiers,
      knownStronghold: memory.campaignContacts.find(e => !e.vacated && this.registry.entities.get(e.defId)?.tags.includes('town_center')),
      safeLeg: (from, to, breachTargetId) => memory.safeLeg(from, to, breachTargetId),
      harvestJob: id => seat.economy.harvestJob(id),
      harvestNode: id => seat.economy.harvestNode(id),
      placeLandmark: def => seat.base.placeLandmark(frame, def),
      own, workers, army, home: capital ?? drop ?? gatherer,
      budget: new OrderBudget(view, rules, seat.history, seat.tacticalHistory),
    };
    frame.spatial = new AISpatialIndex(frame);
    const treaty = treatyActive(view);
    const delegated = (input as SimPlayerView).militaryDelegated !== false;
    const lordCampaign = (input as DiplomacyObservation)[diplomacyObservations]?.overlordCampaign;
    // The lord's roster is unrelated to this contingent. Enlist the vassal's living army at handoff.
    const directive = !delegated || treaty ? undefined : lordCampaign ? { ...lordCampaign, initialArmyCount: 0 } : view.campaignDirective;
    if (directive) {
      frame.budget.useTacticalLane(0);
      frame.budget.spendEmergencyReserve(true);
      seat.commander.run(frame, memory, directive);
      frame.budget.spendEmergencyReserve(false);
      frame.budget.useEconomicLane();
    }
    const sees = (point: { x: number; y: number }) => seat.sight.sees(point);
    const operation = seat.intent.decide(frame, sees, () => delegated && !treaty ? seat.campaign.winterOpportunity(frame, sees) : undefined, directive);
    publishStrategicIntent(input, operation.intent);
    const countdownPlan = treaty ? undefined : seat.countdown.plan(frame, memory);
    const crisis = operation.recall && countdownPlan?.mode !== 'hold' ? undefined : countdownPlan;
    frame.crisis = crisis;
    if (this.difficulty === 'casual' && seat.lastPlan && seat.allies.wake(view.tick) &&
        view.tick % rules.cadence !== this.phase(view.playerId) && seat.countdownWake !== view.tick &&
        seat.treatyWake !== view.tick && !seat.tactics.urgentDecision(view.tick)) {
      seat.allies.respond(frame, { ...seat.lastPlan, threat: homeIncursion(frame) });
      return frame.budget.commands;
    }
    // A shared treaty/clock has the same deadline for every seat. Spread its planning
    // over at most seven ticks. Worker recalls and ally alerts still wake immediately.
    const stagger = view.playerId % 8;
    const countdown = nextCountdownDecision(view), treatyDeadline = nextTreatyDecision(view);
    seat.countdownWake = countdown === undefined ? undefined : countdown + stagger;
    seat.treatyWake = treatyDeadline === undefined ? undefined : treatyDeadline + stagger;
    const nextAge = AGE_ORDER[AGE_ORDER.indexOf(view.age) + 1];
    const age = nextAge ? this.registry.ages.get(nextAge) : undefined;
    const economicStall = this.difficulty === 'grandmaster' && seat.economy.observeRecovery(frame);
    if (rules.microDepth >= 2 && !crisis && !treaty) {
      frame.campaign = seat.campaign.plan(frame, memory, age, economicStall);
    }
    const plan = seat.director.plan(frame, rules.microDepth >= 2 && civ ? civ.aiPreferredStrategy : 'balanced', seat.memory,
      age, operation);
    seat.lastPlan = plan;
    seat.allies.respond(frame, plan);
    seat.diplomacy.run(frame, seat.profile?.diplomacyPersonality ?? civ?.aiProfile?.diplomacyPersonality,
      plan.advancing ? undefined : plan.advance?.advanceCost);
    seat.director.startPaidSignature(frame, plan);
    const openingCrew = firstDecision || (frame.workers.length <= 4 && frame.workers.every(w => w.action === 'idle'));
    if (!crisis && view.age === 'dark' && openingCrew && frame.workers.length < plan.ageWorkers &&
        !plan.threat && view.population < view.populationCap) seat.economy.startCrew(frame);
    if (crisis) {
      const phase = [view.victoryCountdown!.ownerPlayerId, crisis.kind, crisis.mode,
        crisis.anchor?.id ?? crisis.visibleTarget?.id].join('/');
      frame.budget.spendEmergencyReserve(phase !== seat.countdownPhase);
      seat.countdownPhase = phase;
      seat.countdownBattle.run(frame, crisis, this.registry.abilities.values());
      seat.director.enactEdict(frame, plan, this.registry.edicts.values());
      if (crisis.mode === 'hold') seat.economy.repair(frame);
      frame.budget.spendEmergencyReserve(false);
    } else {
      if (seat.countdownPhase) seat.countdownBattle.reset(frame);
      seat.countdownPhase = undefined;
    }
    const screen = frame.campaign?.screen;
    const vulnerableScreen = screen && plan.counterUnits.size > 0 &&
      frame.army.filter(u => screen.ids.includes(u.id) && plan.vulnerableUnits.has(u.defId)).length;
    // Recruit counters under the war policy while the covered town keeps its age plan.
    const policyPosture = screen && vulnerableScreen && vulnerableScreen * 2 >= screen.ids.length ? 'defend' : plan.posture;
    if (!crisis && !seat.governance.govern(frame, policyPosture, this.registry) && !treaty) {
      seat.director.enactEdict(frame, plan, this.registry.edicts.values());
    }
    seat.civic.exchange(frame, plan.demand, plan.advancing ? undefined : plan.advance,
      plan.ageReady && frame.workers.length >= plan.ageWorkers);
    seat.wildlife.run(frame);
    if (!treaty) seat.tactics.protectWorkers(frame);
    seat.navy.run({ ...frame, buildings: catalog.buildings }, memory, seat.base, plan.screenYard,
      (dock, mayStart) => seat.director.portResearch(frame, plan, dock, mayStart));
    seat.coast.run(frame, seat.tactics.scoutMarch, catalog.port, seat.base);
    const reserve = frame.workers.length && rules.microDepth ? 2 : 0;
    frame.budget.useTacticalLane(reserve);
    if (!directive && !crisis && !treaty) seat.tactics.defend(frame, seat.memory, this.registry.abilities.values());
    if (!crisis && (view.treatyRemainingTicks ?? 0) <= 30 * SIM_TPS) {
      seat.tactics.fieldworks(frame, seat.memory, plan.posture, seat.base, () =>
        (marketInvestment(frame, plan)?.cost?.wood ?? 0) + (seat.economy.housing(frame)?.cost?.wood ?? 0) +
        (plan.ageReady ? plan.advance?.advanceCost.wood ?? 0 : 0));
    }
    seat.civic.manage(frame, plan.demand);
    seat.governance.trade.manage(frame, plan.demand);
    if (crisis?.mode !== 'hold') seat.economy.repair(frame);
    frame.budget.useEconomicLane();
    const restoringEconomy = economicStall && !crisis && seat.economy.recover(frame);
    if (!restoringEconomy) seat.base.resume(frame);
    const market = marketInvestment(frame, plan);
    if (market?.cost && frame.budget.funds.wood < market.cost.wood) {
      plan.demand.wood += Math.min(60, Math.ceil((market.cost.wood - frame.budget.funds.wood) / 2));
    }
    if (!restoringEconomy) developSettlement(frame, plan, seat.economy, seat.base, market);
    seat.director.produce(frame, plan);
    seat.defenses.run(frame, this.registry.turretUpgrades.values(), seat.base,
      plan.advancing ? undefined : plan.advance?.advanceCost);
    seat.economy.gather(frame, plan.demand, handoff);
    frame.budget.useTacticalLane(0);
    const canIssueFieldOrder = !directive && delegated && !crisis && !treaty &&
      (!frame.campaign?.holdOffensive || operation.recall || seat.campaign.returning);
    const limited = canIssueFieldOrder ? seat.campaign.limitedWar(frame, sees, operation) : undefined;
    if (limited) {
      seat.commander.run(frame, memory, limited, false);
    } else if (!directive && (canIssueFieldOrder || !delegated || treaty)) {
      seat.commander.reset();
    }
    if (!crisis && !directive && !limited) {
      if (!treaty && !plan.threat) seat.allies.prepareAssault(frame, memory, plan.posture);
      const firstOrder = frame.budget.commands.length;
      seat.tactics.maneuver(frame, seat.memory, plan.posture);
      if (!treaty && !plan.threat) seat.allies.observeAssault(frame, seat.memory, firstOrder);
    }
    if (frame.campaign) seat.campaign.record(frame);
    return frame.budget.commands;
  }
}

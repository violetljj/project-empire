import {
  AGE_ORDER, SIM_TPS, type AIDifficulty, type AgeId, type CivAIProfile, type EntityDef, type IAIController,
  type PlayerView, type SimCommand, type TechDef, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, entitiesById, isNavalBuilding, OrderBudget, uniqueBuildingIds, type AIFrame } from './ai-context.js';
import { BasePlanner } from './base-planner.js';
import { AllyCoordination } from './ally-coordination.js';
import { CivicMicro } from './civic-micro.js';
import { CoastSurvey } from './coast-survey.js';
import { CountdownBattle } from './countdown-battle.js';
import { CountdownStrategy, nextCountdownDecision } from './countdown-crisis.js';
import { resolveCivDoctrine } from './civ-doctrine.js';
import { developSettlement, marketInvestment } from './construction-priorities.js';
import { EconomyManager } from './economy-manager.js';
import { ImperialGovernance } from './imperial-governance.js';
import { NavalAI } from './naval-ai.js';
import { ScoutMemory } from './scout-memory.js';
import { ResourceMemory } from './resource-memory.js';
import { pricedResearch } from './research-planner.js';
import { StrategicDirector, type StrategyPlan } from './strategic-director.js';
import { homeIncursion } from './strategic-posture.js';
import { TacticalMicro } from './tactical-micro.js';
import { nextTreatyDecision, treatyActive } from './treaty-muster.js';
import { FieldDefenses } from './field-defenses.js';
import { WildlifeAI } from './wildlife-ai.js';

let defaultRuleset: ContentRegistry | undefined;

class Seat {
  readonly allies = new AllyCoordination();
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
  readonly defs = new Map<string, EntityDef>();
  buildings: EntityDef[] = [];
  landBuildings: EntityDef[] = [];
  port?: EntityDef;
  disabled = new Set<string>();
  uniqueUnits = new Set<string>();
  uniqueBuildings = new Set<string>();
  uniqueTechs = new Set<string>();
  techs: TechDef[] = [];
  appliedTechs?: ReadonlySet<string>;
  branches = new Set<string>();
  policy?: string;
  doctrine?: string;
  profile?: CivAIProfile;
  age?: AgeId;
  civ?: string;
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
    if (tick === 0) return true;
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
    if (!seat || input.tick < seat.lastTick || seat.civ !== input.civId) {
      seat = new Seat();
      if (rules.microDepth >= 1 && civ) seat.profile = resolveCivDoctrine(civ, this.registry);
      this.seats.set(input.playerId, seat);
    }
    if (seat.lastTick === input.tick) return [];
    const firstDecision = seat.lastTick < 0;
    seat.lastTick = input.tick;
    seat.director.observe(input);
    const researched = seat.director.researched;
    const branches = Object.values(input.chosenAgeBranches ?? {});
    if (seat.age !== input.age || seat.appliedTechs !== researched ||
        seat.policy !== input.economicPolicyId || seat.doctrine !== input.doctrineId ||
        branches.length !== seat.branches.size || branches.some(id => !seat.branches.has(id))) {
      seat.age = input.age;
      seat.civ = input.civId;
      seat.branches = new Set(branches);
      seat.policy = input.economicPolicyId;
      seat.doctrine = input.doctrineId;
      seat.defs.clear();
      seat.disabled = new Set(civ?.disabledEntityIds);
      seat.uniqueUnits = new Set(civ ? [civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? [])] : []);
      seat.uniqueBuildings = new Set(civ ? uniqueBuildingIds(civ) : []);
      seat.uniqueTechs = new Set(civ?.uniqueTechIds);
      const disabledTechs = new Set(civ?.disabledTechIds);
      for (const other of this.registry.civilizations.values()) {
        for (const id of [other.uniqueUnitId, ...(other.extraUniqueUnitIds ?? [])]) {
          if (!seat.uniqueUnits.has(id)) seat.disabled.add(id);
        }
        for (const id of uniqueBuildingIds(other)) if (!seat.uniqueBuildings.has(id)) seat.disabled.add(id);
        for (const id of other.uniqueTechIds) if (!seat.uniqueTechs.has(id)) disabledTechs.add(id);
      }
      const availableTechs = [...this.registry.techs.values()].filter(tech => !disabledTechs.has(tech.id) &&
        AGE_ORDER.indexOf(tech.age) <= AGE_ORDER.indexOf(input.age));
      seat.techs = pricedResearch(availableTechs, civ, input.age);
      seat.appliedTechs = researched;
      seat.buildings = [];
      for (const id of [...this.registry.entities.keys()].sort()) {
        const def = this.registry.resolveEntityDef(id, input.civId, input.age, researched,
          seat.branches, seat.policy, seat.doctrine);
        seat.defs.set(id, def);
        if (def.kind === 'building' && def.cost && !def.isTradeWaystation && !seat.disabled.has(id) &&
          !def.tags.some(tag => tag === 'age_landmark' || tag === 'neutral_objective') &&
          AGE_ORDER.indexOf(def.age) <= AGE_ORDER.indexOf(input.age)) seat.buildings.push(def);
      }
      seat.landBuildings = seat.buildings.filter(def => !isNavalBuilding(def));
      seat.port = seat.buildings.find(d => d.footprint.placementRule === 'coastal' &&
        d.production?.trainableIds.some(id => seat!.defs.get(id)?.tags.includes('ship')));
    }
    const defs = seat.defs;
    const own = entitiesById(input.ownEntities);
    const view = { ...input, ownEntities: own, visibleEnemies: entitiesById(input.visibleEnemies),
      visibleResources: seat.resources.observe(input, defs) };
    const memory = seat.memory;
    memory.observe(view, defs, this.registry.entities);
    const frame: AIFrame = {
      view, rules, defs, enemyDefs: this.registry.entities, buildings: seat.landBuildings, disabled: seat.disabled,
      resourceInterests: seat.resources.interests,
      profile: seat.profile, civHooks: civ?.hooks,
      uniqueUnit: civ?.uniqueUnitId, uniqueUnits: seat.uniqueUnits, uniqueBuilding: civ?.uniqueBuildingId,
      uniqueBuildings: seat.uniqueBuildings, techs: seat.techs, uniqueTechs: seat.uniqueTechs, researched,
      prosperityTiers: this.registry.prosperityTiers,
      safeLeg: (from, to) => memory.safeLeg(from, to),
      harvestJob: id => seat.economy.harvestJob(id),
      placeLandmark: def => seat.base.placeLandmark(frame, def),
      own, workers: own.filter(e => {
        const d = defs.get(e.defId);
        return d?.gatherer && !d.tags.includes('ship');
      }),
      army: own.filter(e => {
        const d = defs.get(e.defId);
        return d?.kind === 'unit' && d.combat && !d.gatherer &&
          !d.tags.some(tag => tag === 'monk' || tag === 'healer' || tag === 'trade' || tag === 'ship');
      }),
      home: own.find(e => defs.get(e.defId)?.production?.canAdvanceAge) ??
        own.find(e => defs.get(e.defId)?.dropOffResources?.length) ?? own.find(e => defs.get(e.defId)?.gatherer),
      budget: new OrderBudget(view, rules, seat.history, seat.tacticalHistory),
    };
    const treaty = treatyActive(view);
    const crisis = treaty ? undefined : seat.countdown.plan(frame, memory);
    frame.crisis = crisis;
    if (this.difficulty === 'casual' && seat.lastPlan && seat.allies.wake(view.tick) &&
        view.tick % rules.cadence !== this.phase(view.playerId) && seat.countdownWake !== view.tick &&
        seat.treatyWake !== view.tick && !seat.tactics.urgentDecision(view.tick)) {
      seat.allies.respond(frame, { ...seat.lastPlan, threat: homeIncursion(frame) });
      return frame.budget.commands;
    }
    seat.countdownWake = nextCountdownDecision(view);
    seat.treatyWake = nextTreatyDecision(view);
    const nextAge = AGE_ORDER[AGE_ORDER.indexOf(view.age) + 1];
    const plan = seat.director.plan(frame, rules.microDepth >= 2 && civ ? civ.aiPreferredStrategy : 'balanced', seat.memory,
      nextAge ? this.registry.ages.get(nextAge) : undefined);
    seat.lastPlan = plan;
    seat.allies.respond(frame, plan);
    seat.director.startPaidSignature(frame, plan);
    const openingCrew = firstDecision || (frame.workers.length <= 4 && frame.workers.every(w => w.action === 'idle'));
    if (!crisis && view.age === 'dark' && openingCrew && frame.workers.length < plan.ageWorkers &&
        !plan.threat && view.population < view.populationCap) seat.economy.startCrew(frame);
    if (crisis) {
      const phase = [view.victoryCountdown!.ownerPlayerId, crisis.kind, crisis.mode,
        crisis.anchor?.id ?? crisis.visibleTarget?.id].join('/');
      frame.budget.spendCountdownReserve(phase !== seat.countdownPhase);
      seat.countdownPhase = phase;
      seat.countdownBattle.run(frame, crisis, this.registry.abilities.values());
      seat.director.enactEdict(frame, plan, this.registry.edicts.values());
      if (crisis.mode === 'hold') seat.economy.repair(frame);
      frame.budget.spendCountdownReserve(false);
    } else {
      if (seat.countdownPhase) seat.countdownBattle.reset(frame);
      seat.countdownPhase = undefined;
    }
    if (!crisis && !seat.governance.govern(frame, plan.posture, this.registry) && !treaty) {
      seat.director.enactEdict(frame, plan, this.registry.edicts.values());
    }
    seat.civic.exchange(frame, plan.demand, plan.advancing ? undefined : plan.advance,
      plan.ageReady && frame.workers.length >= plan.ageWorkers);
    seat.wildlife.run(frame);
    if (!treaty) seat.tactics.protectWorkers(frame);
    seat.navy.run({ ...frame, buildings: seat.buildings }, memory, seat.base, plan.screenYard);
    seat.coast.run(frame, seat.tactics.scoutMarch, seat.port, seat.base);
    const reserve = frame.workers.length && rules.microDepth ? 2 : 0;
    frame.budget.useTacticalLane(reserve);
    if (!crisis && !treaty) seat.tactics.defend(frame, seat.memory, this.registry.abilities.values());
    if (!crisis && (view.treatyRemainingTicks ?? 0) <= 30 * SIM_TPS) {
      seat.tactics.fieldworks(frame, seat.memory, plan.posture, seat.base, () =>
        (marketInvestment(frame, plan)?.cost?.wood ?? 0) + (seat.economy.housing(frame)?.cost?.wood ?? 0) +
        (plan.ageReady ? plan.advance?.advanceCost.wood ?? 0 : 0));
    }
    seat.civic.manage(frame, plan.demand);
    seat.governance.trade.manage(frame, plan.demand);
    if (crisis?.mode !== 'hold') seat.economy.repair(frame);
    frame.budget.useEconomicLane();
    seat.base.resume(frame);
    const market = marketInvestment(frame, plan);
    if (market?.cost && frame.budget.funds.wood < market.cost.wood) {
      plan.demand.wood += Math.min(60, Math.ceil((market.cost.wood - frame.budget.funds.wood) / 2));
    }
    developSettlement(frame, plan, seat.economy, seat.base, market);
    seat.director.produce(frame, plan);
    seat.defenses.run(frame, this.registry.turretUpgrades.values(), seat.base,
      plan.advancing ? undefined : plan.advance?.advanceCost);
    seat.economy.gather(frame, plan.demand, firstDecision && view.tick > 0);
    frame.budget.useTacticalLane(0);
    if (!crisis) {
      if (!treaty && !plan.threat) seat.allies.prepareAssault(frame, memory, plan.posture);
      const firstOrder = frame.budget.commands.length;
      seat.tactics.maneuver(frame, seat.memory, plan.posture);
      if (!treaty && !plan.threat) seat.allies.observeAssault(frame, seat.memory, firstOrder);
    }
    return frame.budget.commands;
  }
}

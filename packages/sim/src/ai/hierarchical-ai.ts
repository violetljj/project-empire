import {
  AGE_ORDER, type AIDifficulty, type AgeId, type CivAIProfile, type EntityDef, type IAIController,
  type PlayerView, type SimCommand, type TechDef, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, OrderBudget, type AIFrame } from './ai-context.js';
import { BasePlanner } from './base-planner.js';
import { CivicMicro } from './civic-micro.js';
import { resolveCivDoctrine } from './civ-doctrine.js';
import { developSettlement, marketInvestment } from './construction-priorities.js';
import { EconomyManager } from './economy-manager.js';
import { ImperialGovernance } from './imperial-governance.js';
import { ScoutMemory } from './scout-memory.js';
import { ResourceMemory } from './resource-memory.js';
import { pricedResearch } from './research-planner.js';
import { StrategicDirector } from './strategic-director.js';
import { TacticalMicro } from './tactical-micro.js';

let defaultRuleset: ContentRegistry | undefined;
const byId = (a: VisibleEntityView, b: VisibleEntityView) => a.id - b.id;

class Seat {
  readonly memory = new ScoutMemory();
  readonly resources = new ResourceMemory();
  readonly governance = new ImperialGovernance();
  readonly director = new StrategicDirector(this.governance);
  readonly economy = new EconomyManager();
  readonly civic = new CivicMicro();
  readonly base = new BasePlanner();
  readonly tactics = new TacticalMicro();
  readonly history: number[] = [];
  readonly defs = new Map<string, EntityDef>();
  buildings: EntityDef[] = [];
  disabled = new Set<string>();
  uniqueUnits = new Set<string>();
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

  // Only static game rules enter here. Hosts using expansion packs can supply the same
  // public ruleset that was loaded at match creation, via the existing setAIController API.
  constructor(readonly difficulty: AIDifficulty = 'standard',
    private readonly registry = defaultRuleset ??= new ContentRegistry([BASE_CONTENT_PACK])) {}

  shouldDecide(tick: number): boolean {
    return tick % DIFFICULTIES[this.difficulty].cadence === 0;
  }

  decide(input: PlayerView): SimCommand[] {
    if (!this.shouldDecide(input.tick)) return [];
    const rules = DIFFICULTIES[this.difficulty];
    const civ = this.registry.civilizations.get(input.civId);
    let seat = this.seats.get(input.playerId);
    if (!seat || input.tick < seat.lastTick || seat.civ !== input.civId) {
      seat = new Seat();
      if (rules.microDepth >= 2 && civ) seat.profile = resolveCivDoctrine(civ, this.registry);
      this.seats.set(input.playerId, seat);
    }
    if (seat.lastTick === input.tick) return [];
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
      seat.uniqueTechs = new Set(civ?.uniqueTechIds);
      const disabledTechs = new Set(civ?.disabledTechIds);
      for (const other of this.registry.civilizations.values()) {
        for (const id of [other.uniqueUnitId, ...(other.extraUniqueUnitIds ?? [])]) {
          if (!seat.uniqueUnits.has(id)) seat.disabled.add(id);
        }
        if (other.uniqueBuildingId && other.uniqueBuildingId !== civ?.uniqueBuildingId) seat.disabled.add(other.uniqueBuildingId);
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
    }
    const defs = seat.defs;
    const own = [...input.ownEntities].sort(byId);
    const view = { ...input, ownEntities: own, visibleEnemies: [...input.visibleEnemies].sort(byId),
      visibleResources: seat.resources.observe(input, defs) };
    const memory = seat.memory;
    memory.observe(view, defs, this.registry.entities);
    const frame: AIFrame = {
      view, rules, defs, enemyDefs: this.registry.entities, buildings: seat.buildings, disabled: seat.disabled,
      profile: seat.profile, civHooks: civ?.hooks,
      uniqueUnit: civ?.uniqueUnitId, uniqueUnits: seat.uniqueUnits, uniqueBuilding: civ?.uniqueBuildingId,
      techs: seat.techs, uniqueTechs: seat.uniqueTechs, researched,
      prosperityTiers: this.registry.prosperityTiers,
      safeLeg: (from, to) => memory.safeLeg(from, to),
      harvestJob: id => seat.economy.harvestJob(id),
      placeLandmark: def => seat.base.placeLandmark(frame, def),
      own, workers: own.filter(e => !!defs.get(e.defId)?.gatherer),
      army: own.filter(e => {
        const d = defs.get(e.defId);
        return d?.kind === 'unit' && d.combat && !d.gatherer &&
          !d.tags.some(tag => tag === 'monk' || tag === 'healer' || tag === 'trade');
      }),
      home: own.find(e => defs.get(e.defId)?.production?.canAdvanceAge) ??
        own.find(e => defs.get(e.defId)?.dropOffResources?.length) ?? own.find(e => defs.get(e.defId)?.gatherer),
      budget: new OrderBudget(view, rules, seat.history),
    };
    const nextAge = AGE_ORDER[AGE_ORDER.indexOf(view.age) + 1];
    const plan = seat.director.plan(frame, seat.profile && civ ? civ.aiPreferredStrategy : 'balanced', seat.memory,
      nextAge ? this.registry.ages.get(nextAge) : undefined);
    if (view.tick === 0 && view.age === 'dark' && frame.workers.length < plan.ageWorkers &&
        !plan.threat && view.population < view.populationCap) seat.economy.startCrew(frame);
    if (!seat.governance.govern(frame, plan.posture, this.registry)) {
      seat.director.enactEdict(frame, plan, this.registry.edicts.values());
    }
    seat.tactics.defend(frame, seat.memory, this.registry.abilities.values());
    seat.tactics.fieldworks(frame, seat.memory, plan.posture, seat.base);
    seat.civic.manage(frame, plan.demand);
    seat.governance.trade.manage(frame, plan.demand);
    seat.economy.repair(frame);
    seat.base.resume(frame);
    const market = marketInvestment(frame, plan);
    if (market?.cost && frame.budget.funds.wood < market.cost.wood) {
      plan.demand.wood += Math.min(60, Math.ceil((market.cost.wood - frame.budget.funds.wood) / 2));
    }
    developSettlement(frame, plan, seat.economy, seat.base, market);
    seat.director.produce(frame, plan);
    seat.economy.gather(frame, plan.demand);
    seat.tactics.maneuver(frame, seat.memory, plan.posture);
    return frame.budget.commands;
  }
}

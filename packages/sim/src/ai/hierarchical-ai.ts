import {
  AGE_ORDER, type AIDifficulty, type AgeId, type EntityDef, type IAIController,
  type PlayerView, type SimCommand, type TechDef, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, OrderBudget, resourceKeys, type AIFrame } from './ai-context.js';
import { BasePlanner } from './base-planner.js';
import { EconomyManager } from './economy-manager.js';
import { ScoutMemory } from './scout-memory.js';
import { StrategicDirector } from './strategic-director.js';
import { TacticalMicro } from './tactical-micro.js';

let defaultRuleset: ContentRegistry | undefined;
const byId = (a: VisibleEntityView, b: VisibleEntityView) => a.id - b.id;

class Seat {
  readonly memory = new ScoutMemory();
  readonly director = new StrategicDirector();
  readonly economy = new EconomyManager();
  readonly base = new BasePlanner();
  readonly tactics = new TacticalMicro();
  readonly history: number[] = [];
  readonly defs = new Map<string, EntityDef>();
  buildings: EntityDef[] = [];
  disabled = new Set<string>();
  uniqueUnits = new Set<string>();
  uniqueTechs = new Set<string>();
  techs: TechDef[] = [];
  appliedTechCount = -1;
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

  decide(input: PlayerView): SimCommand[] {
    const rules = DIFFICULTIES[this.difficulty];
    if (input.tick % rules.cadence !== 0) return [];
    let seat = this.seats.get(input.playerId);
    if (!seat || input.tick < seat.lastTick || seat.civ !== input.civId) {
      seat = new Seat();
      this.seats.set(input.playerId, seat);
    }
    if (seat.lastTick === input.tick) return [];
    seat.lastTick = input.tick;
    const civ = this.registry.civilizations.get(input.civId);
    seat.director.observe(input);
    const researched = seat.director.researched;
    if (seat.age !== input.age || seat.appliedTechCount !== researched.size) {
      seat.age = input.age;
      seat.civ = input.civId;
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
      seat.techs = [...this.registry.techs.values()].filter(tech => !disabledTechs.has(tech.id) &&
        AGE_ORDER.indexOf(tech.age) <= AGE_ORDER.indexOf(input.age));
      seat.appliedTechCount = researched.size;
      seat.buildings = [];
      for (const id of [...this.registry.entities.keys()].sort()) {
        const def = this.registry.resolveEntityDef(id, input.civId, input.age, researched);
        seat.defs.set(id, def);
        if (def.kind === 'building' && def.cost && !seat.disabled.has(id) &&
          AGE_ORDER.indexOf(def.age) <= AGE_ORDER.indexOf(input.age)) seat.buildings.push(def);
      }
    }
    const defs = seat.defs;
    const own = [...input.ownEntities].sort(byId);
    const view = { ...input, ownEntities: own, visibleEnemies: [...input.visibleEnemies].sort(byId),
      visibleResources: [...input.visibleResources].sort(byId) };
    const memory = seat.memory;
    memory.observe(view, defs, this.registry.entities);
    const frame: AIFrame = {
      view, rules, defs, enemyDefs: this.registry.entities, buildings: seat.buildings, disabled: seat.disabled,
      uniqueUnit: civ?.uniqueUnitId, uniqueUnits: seat.uniqueUnits, uniqueBuilding: civ?.uniqueBuildingId,
      techs: seat.techs, uniqueTechs: seat.uniqueTechs, researched,
      safeLeg: (from, to) => memory.safeLeg(from, to),
      own, workers: own.filter(e => !!defs.get(e.defId)?.gatherer),
      army: own.filter(e => { const d = defs.get(e.defId); return d?.kind === 'unit' && d.combat && !d.gatherer; }),
      home: own.find(e => defs.get(e.defId)?.production?.canAdvanceAge) ??
        own.find(e => defs.get(e.defId)?.dropOffResources?.length) ?? own.find(e => defs.get(e.defId)?.gatherer),
      budget: new OrderBudget(view, rules, seat.history),
    };
    const nextAge = AGE_ORDER[AGE_ORDER.indexOf(view.age) + 1];
    const plan = seat.director.plan(frame, civ?.aiPreferredStrategy ?? 'boom_eco', seat.memory,
      nextAge ? this.registry.ages.get(nextAge) : undefined);
    seat.director.enactEdict(frame, plan, this.registry.edicts.values());
    seat.tactics.defend(frame, seat.memory, this.registry.abilities.values());
    seat.economy.repair(frame);
    seat.base.resume(frame);
    const house = seat.economy.housing(frame);
    let built = !!house && seat.base.build(frame, house);
    const expansion = seat.economy.expansion(frame);
    if (!built && expansion) built = seat.base.build(frame, expansion);
    const castle = plan.frontierDefense?.tags.includes('castle') ? plan.frontierDefense : undefined;
    if (!built && castle) built = seat.base.build(frame, castle, plan.threat ?? plan.fort);
    const civic = plan.civicProject;
    if (!built && civic && civic.def.id === frame.uniqueBuilding) {
      built = seat.base.build(frame, civic.def, civic.anchor);
    }
    if (!built && plan.militaryBuilding) built = seat.base.build(frame, plan.militaryBuilding);
    if (!built && plan.frontierDefense && !castle) built = seat.base.build(frame, plan.frontierDefense, plan.threat ?? plan.fort);
    if (!built && civic && civic.def.id !== frame.uniqueBuilding) {
      built = seat.base.build(frame, civic.def, civic.anchor);
    }
    if (!built) {
      const infrastructure = seat.economy.infrastructure(frame);
      if (infrastructure?.def.cost) {
        // A cheaper camp or a new field must not consume the timber saved for a range,
        // stable or siege workshop on every trip. An immediate food shortage takes priority.
        const industry = (plan.militaryBuilding ?? plan.firstProducer)?.cost;
        const cost = infrastructure.def.cost;
        const emergencyFood = infrastructure.def.resourceNode?.isFarm && frame.budget.funds.food <
          (frame.workers[0] ? defs.get(frame.workers[0].defId)?.cost?.food ?? 0 : 0) * 2;
        if (!industry || emergencyFood ||
            resourceKeys.every(k => frame.budget.funds[k] >= cost[k] + industry[k])) {
          seat.base.build(frame, infrastructure.def, infrastructure.anchor);
        }
      }
    }
    seat.director.produce(frame, plan);
    seat.economy.gather(frame, plan.demand);
    seat.tactics.maneuver(frame, seat.memory);
    return frame.budget.commands;
  }
}

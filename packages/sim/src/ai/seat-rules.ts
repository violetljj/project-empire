import {
  AGE_ORDER, type AgeId, type CivilizationDef, type EffectHook, type EntityDef,
  type PlayerView, type StatModifier, type TechDef,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { isNavalBuilding, uniqueBuildingIds } from './ai-context.js';
import { matchesModifier, pricedResearch } from './research-planner.js';

const catalogs = new WeakMap<ContentRegistry, RulesCatalog>();

/** Public content is shared. Observations, researched techs and effective stats belong to a seat. */
class RulesCatalog {
  readonly entities: Map<string, EntityDef>;
  readonly nations = new Map<string, NationRules>();
  private readonly targets = new WeakMap<StatModifier, string[]>();

  constructor(readonly registry: ContentRegistry) {
    this.entities = new Map([...registry.entities.keys()].sort().map(id => [id, registry.getEntity(id)]));
  }

  affected(mod: StatModifier): readonly string[] {
    let ids = this.targets.get(mod);
    if (!ids) {
      ids = [];
      for (const def of this.entities.values()) if (matchesModifier(def, mod)) ids.push(def.id);
      this.targets.set(mod, ids);
    }
    return ids;
  }
}

class NationRules {
  readonly disabled: Set<string>;
  readonly uniqueUnits: Set<string>;
  readonly uniqueBuildings: Set<string>;
  readonly uniqueTechs: Set<string>;
  readonly researchTree: TechDef[];
  readonly techs = new Map<AgeId, TechDef[]>();

  constructor(registry: ContentRegistry, civ?: CivilizationDef) {
    this.disabled = new Set(civ?.disabledEntityIds);
    const blockedTechs = new Set(civ?.disabledTechIds);
    this.uniqueUnits = new Set(civ ? [civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? [])] : []);
    this.uniqueBuildings = new Set(civ ? uniqueBuildingIds(civ) : []);
    this.uniqueTechs = new Set(civ?.uniqueTechIds);
    for (const other of registry.civilizations.values()) {
      for (const id of [other.uniqueUnitId, ...(other.extraUniqueUnitIds ?? [])]) if (!this.uniqueUnits.has(id)) this.disabled.add(id);
      for (const id of uniqueBuildingIds(other)) if (!this.uniqueBuildings.has(id)) this.disabled.add(id);
      for (const id of other.uniqueTechIds) if (!this.uniqueTechs.has(id)) blockedTechs.add(id);
    }
    this.researchTree = [...registry.techs.values()].filter(t => !blockedTechs.has(t.id));
    for (const age of AGE_ORDER) this.techs.set(age, this.researchTree.filter(t => AGE_ORDER.indexOf(t.age) <= AGE_ORDER.indexOf(age)));
  }
}

export class SeatRules {
  private readonly catalog: RulesCatalog;
  readonly modifierTargets: (modifier: StatModifier) => readonly string[];
  readonly nation: NationRules;
  readonly civ: CivilizationDef | undefined;
  defs: ReadonlyMap<string, EntityDef>;
  buildings: EntityDef[] = [];
  landBuildings: EntityDef[] = [];
  port?: EntityDef;
  techs: TechDef[] = [];
  private modifiers = new Set<StatModifier>();
  private appliedTechs?: ReadonlySet<string>;
  private age?: AgeId;
  private policy?: string;
  private doctrine?: string;
  private branches = new Set<string>();
  private discounts: EffectHook[] = [];

  constructor(registry: ContentRegistry, readonly civId: string) {
    this.catalog = catalogs.get(registry) ?? new RulesCatalog(registry);
    this.modifierTargets = modifier => this.catalog.affected(modifier);
    catalogs.set(registry, this.catalog);
    this.civ = registry.civilizations.get(civId);
    this.nation = this.catalog.nations.get(civId) ?? new NationRules(registry, this.civ);
    this.catalog.nations.set(civId, this.nation);
    this.defs = this.catalog.entities;
  }

  update(view: PlayerView, researched: ReadonlySet<string>): void {
    const branches = Object.values(view.chosenAgeBranches ?? {});
    const ageChanged = this.age !== view.age;
    if (!ageChanged && this.appliedTechs === researched && this.policy === view.economicPolicyId &&
        this.doctrine === view.doctrineId && branches.length === this.branches.size && branches.every(id => this.branches.has(id))) return;
    const { registry } = this.catalog;
    const rank = AGE_ORDER.indexOf(view.age);
    this.age = view.age;
    this.policy = view.economicPolicyId;
    this.doctrine = view.doctrineId;
    this.branches = new Set(branches);
    const active = new Set<StatModifier>();
    const collect = (mods?: readonly StatModifier[]) => {
      for (const mod of mods ?? []) {
        const c = mod.condition;
        if (c?.minAge && rank < AGE_ORDER.indexOf(c.minAge) || c?.maxAge && rank > AGE_ORDER.indexOf(c.maxAge) ||
            c?.requiresTech && !researched.has(c.requiresTech)) continue;
        active.add(mod);
      }
    };
    collect(this.civ?.modifiers);
    for (const id of branches) collect(registry.ageBranches.get(id)?.modifiers);
    if (this.policy) collect(registry.economicPolicies.get(this.policy)?.modifiers);
    if (this.doctrine) collect(registry.doctrines.get(this.doctrine)?.modifiers);
    const dirty = new Set<string>(), discounts: EffectHook[] = [];
    for (const tech of registry.techs.values()) {
      const has = researched.has(tech.id);
      if (has) {
        collect(tech.modifiers);
        for (const hook of tech.hooks) if (hook.event === 'onAgeUp' && typeof hook.params[view.age] === 'number') discounts.push(hook);
      }
      if (has !== (this.appliedTechs?.has(tech.id) ?? false) && tech.displayNameOverrides) {
        for (const id of Object.keys(tech.displayNameOverrides)) if (this.defs.has(id)) dirty.add(id);
      }
    }
    for (const mod of active) if (!this.modifiers.has(mod)) for (const id of this.catalog.affected(mod)) dirty.add(id);
    for (const mod of this.modifiers) if (!active.has(mod)) for (const id of this.catalog.affected(mod)) dirty.add(id);
    this.modifiers = active;
    this.appliedTechs = researched;
    if (ageChanged || discounts.length !== this.discounts.length || discounts.some((h, i) => h !== this.discounts[i])) {
      this.discounts = discounts;
      this.techs = pricedResearch(this.nation.techs.get(view.age)!, this.civ, view.age, discounts);
    }
    if (dirty.size) {
      const next = new Map(this.defs);
      for (const id of dirty) next.set(id, registry.resolveEntityDef(id, this.civId, view.age, researched, this.branches, this.policy, this.doctrine));
      this.defs = next;
    }
    if (ageChanged || dirty.size) {
      this.buildings = [];
      for (const def of this.defs.values()) {
        if (def.kind === 'building' && def.cost && !def.isTradeWaystation && !this.nation.disabled.has(def.id) &&
            !def.tags.some(t => t === 'age_landmark' || t === 'neutral_objective') && AGE_ORDER.indexOf(def.age) <= rank) this.buildings.push(def);
      }
      this.landBuildings = this.buildings.filter(d => !isNavalBuilding(d));
      this.port = this.buildings.find(d => d.footprint.placementRule === 'coastal' &&
        d.production?.trainableIds.some(id => this.defs.get(id)?.tags.includes('ship')));
    }
  }
}

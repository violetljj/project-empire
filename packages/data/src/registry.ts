import {
  AGE_ORDER,
  ContentPackSchema,
  type AbilityDef,
  type AgeBranchDef,
  type AgeDef,
  type AgeId,
  type CivilizationDef,
  type ContentPack,
  type EconomicPolicyDef,
  type EntityDef,
  type ImperialDoctrineDef,
  type MapTemplateDef,
  type ProsperityTierDef,
  type RoyalEdictDef,
  type StatModifier,
  type TechDef,
  type TriggerDef,
  type TurretUpgradeDef,
  type TurretUpgradeId,
} from '@empire/contracts';

function ageRank(age: AgeId): number {
  return AGE_ORDER.indexOf(age);
}

function matchesSelector(def: EntityDef, mod: StatModifier): boolean {
  const { defIds, tags, notTags } = mod.target;
  if (defIds && defIds.length > 0 && !defIds.includes(def.id)) {
    return false;
  }
  if (tags && tags.length > 0) {
    for (const tag of tags) {
      if (!def.tags.includes(tag)) return false;
    }
  }
  if (notTags && notTags.length > 0) {
    for (const tag of notTags) {
      if (def.tags.includes(tag)) return false;
    }
  }
  return true;
}

function applyNumericOp(current: number, op: 'add' | 'mul' | 'set', value: number, precision = 1): number {
  const next = op === 'add' ? current + value : op === 'mul' ? current * value : value;
  return Math.round(next * precision) / precision;
}

function applyStatModifierToClone(def: EntityDef, mod: StatModifier): void {
  const parts = mod.stat.split('.');
  if (parts[0] === 'populationProvided') {
    def.populationProvided = applyNumericOp(def.populationProvided, mod.op, mod.value);
    return;
  }
  if (parts[0] === 'trainTicks') {
    def.trainTicks = Math.max(1, applyNumericOp(def.trainTicks, mod.op, mod.value));
    return;
  }
  if (parts[0] === 'visionRadiusTiles') {
    def.visionRadiusTiles = Math.max(1, applyNumericOp(def.visionRadiusTiles, mod.op, mod.value));
    return;
  }
  if (parts[0] === 'cost' && def.cost && parts[1]) {
    const key = parts[1] as keyof typeof def.cost;
    if (key in def.cost) {
      def.cost[key] = Math.max(0, applyNumericOp(def.cost[key], mod.op, mod.value));
    }
    return;
  }
  if (parts[0] === 'health' && def.health) {
    if (parts[1] === 'maxHp') {
      def.health.maxHp = Math.max(1, applyNumericOp(def.health.maxHp, mod.op, mod.value));
    } else if (parts[1] === 'armorByClass' && parts[2]) {
      const cls = parts[2] as keyof typeof def.health.armorByClass;
      const cur = def.health.armorByClass[cls] ?? 0;
      def.health.armorByClass[cls] = applyNumericOp(cur, mod.op, mod.value);
    }
    return;
  }
  if (parts[0] === 'locomotion' && def.locomotion && parts[1] === 'speedMilliPerTick') {
    def.locomotion.speedMilliPerTick = Math.max(
      1,
      applyNumericOp(def.locomotion.speedMilliPerTick, mod.op, mod.value),
    );
    return;
  }
  if (parts[0] === 'resourceNode' && def.resourceNode && parts[1] === 'initialAmount') {
    def.resourceNode.initialAmount = Math.max(
      1,
      applyNumericOp(def.resourceNode.initialAmount, mod.op, mod.value),
    );
    return;
  }
  if (parts[0] === 'gatherer' && def.gatherer) {
    const key = parts[1];
    if (key === 'carryCapacity' || key === 'buildPowerPerTick') {
      // Stock is counted in whole units. Construction accumulates thousandths of a work unit.
      const precision = key === 'buildPowerPerTick' ? 1000 : 1;
      def.gatherer[key] = Math.max(1, applyNumericOp(def.gatherer[key], mod.op, mod.value, precision));
    } else if (key === 'gatherPerTickMilli' && parts[2]) {
      const rates = def.gatherer.gatherPerTickMilli;
      const res = parts[2] as keyof typeof rates;
      if (rates[res] !== undefined) rates[res] = Math.max(1, applyNumericOp(rates[res], mod.op, mod.value));
    }
    return;
  }
  if (parts[0] === 'combat' && def.combat && def.combat.weapons[0]) {
    const w = def.combat.weapons[0];
    if (parts[1] === 'primaryMaxRangeMilli') {
      w.maxRangeMilli = Math.max(0, applyNumericOp(w.maxRangeMilli, mod.op, mod.value));
      def.combat.aggroRangeMilli = Math.max(def.combat.aggroRangeMilli, w.maxRangeMilli);
    } else if (parts[1] === 'primaryAttack' && parts[2]) {
      const cls = parts[2] as keyof typeof w.damageByClass;
      const cur = w.damageByClass[cls] ?? 0;
      w.damageByClass[cls] = Math.max(0, applyNumericOp(cur, mod.op, mod.value));
    }
  }
}

/**
 * Composable, mod-ready content registry.
 * Loads base + expansion/mod ContentPacks in deterministic dependency order.
 */
export class ContentRegistry {
  readonly packIds: string[] = [];
  readonly ages = new Map<AgeId, AgeDef>();
  readonly ageBranches = new Map<string, AgeBranchDef>();
  readonly entities = new Map<string, EntityDef>();
  readonly techs = new Map<string, TechDef>();
  readonly civilizations = new Map<string, CivilizationDef>();
  readonly mapTemplates = new Map<string, MapTemplateDef>();
  readonly triggers = new Map<string, TriggerDef>();
  readonly abilities = new Map<string, AbilityDef>();
  readonly edicts = new Map<string, RoyalEdictDef>();
  readonly economicPolicies = new Map<string, EconomicPolicyDef>();
  readonly doctrines = new Map<string, ImperialDoctrineDef>();
  readonly prosperityTiers: ProsperityTierDef[] = [];
  readonly turretUpgrades = new Map<TurretUpgradeId, TurretUpgradeDef>();

  constructor(packs: readonly ContentPack[]) {
    const sorted = this.sortByDependencies(packs);
    for (const rawPack of sorted) {
      const pack = ContentPackSchema.parse(rawPack);
      this.packIds.push(pack.id);
      for (const age of pack.ages) {
        this.ages.set(age.id, age);
        for (const branch of age.branches) this.ageBranches.set(branch.id, branch);
      }
      for (const entity of pack.entities) this.entities.set(entity.id, entity);
      for (const tech of pack.techs) this.techs.set(tech.id, tech);
      for (const civ of pack.civilizations) this.civilizations.set(civ.id, civ);
      for (const tpl of pack.mapTemplates) this.mapTemplates.set(tpl.id, tpl);
      for (const trg of pack.triggers) this.triggers.set(trg.id, trg);
      for (const ab of pack.abilities) this.abilities.set(ab.id, ab);
      for (const ed of pack.edicts) this.edicts.set(ed.id, ed);
      for (const pol of pack.economicPolicies) this.economicPolicies.set(pol.id, pol);
      for (const doc of pack.doctrines) this.doctrines.set(doc.id, doc);
      for (const turret of pack.turretUpgrades) this.turretUpgrades.set(turret.id, turret);
      if (pack.prosperityTiers.length > 0) {
        this.prosperityTiers.length = 0;
        this.prosperityTiers.push(...[...pack.prosperityTiers].sort((a, b) => a.tier - b.tier));
      }
    }
  }

  private sortByDependencies(packs: readonly ContentPack[]): ContentPack[] {
    const byId = new Map<string, ContentPack>();
    for (const p of packs) byId.set(p.id, p);

    const visited = new Set<string>();
    const visiting = new Set<string>();
    const result: ContentPack[] = [];

    const visit = (id: string) => {
      if (visited.has(id)) return;
      if (visiting.has(id)) {
        throw new Error(`Circular ContentPack dependency detected at "${id}"`);
      }
      const pack = byId.get(id);
      if (!pack) {
        throw new Error(`Missing required ContentPack dependency "${id}"`);
      }
      visiting.add(id);
      for (const dep of pack.dependencies) {
        visit(dep);
      }
      visiting.delete(id);
      visited.add(id);
      result.push(pack);
    };

    for (const p of packs) visit(p.id);
    return result;
  }

  getEntity(id: string): EntityDef {
    const def = this.entities.get(id);
    if (!def) throw new Error(`Unknown entity definition: ${id}`);
    return def;
  }

  getCivilization(id: string): CivilizationDef {
    const civ = this.civilizations.get(id);
    if (!civ) throw new Error(`Unknown civilization: ${id}`);
    return civ;
  }

  getTech(id: string): TechDef {
    const tech = this.techs.get(id);
    if (!tech) throw new Error(`Unknown tech: ${id}`);
    return tech;
  }

  getAge(id: AgeId): AgeDef {
    const age = this.ages.get(id);
    if (!age) throw new Error(`Unknown age: ${id}`);
    return age;
  }

  /**
   * Resolves an entity's effective stats for a given civilization, age, and researched techs
   * using declarative StatModifiers (zero hardcoded civ/tech branching).
   */
  resolveEntityDef(
    defId: string,
    civId: string,
    currentAge: AgeId,
    researchedTechIds: ReadonlySet<string>,
    chosenBranchIds?: ReadonlySet<string>,
    activePolicyId?: string,
    doctrineId?: string,
  ): EntityDef {
    const base = this.getEntity(defId);
    const civ = this.civilizations.get(civId);
    const resolved: EntityDef = structuredClone(base);

    const allMods: StatModifier[] = [];
    if (civ) {
      allMods.push(...civ.modifiers);
    }
    if (chosenBranchIds && chosenBranchIds.size > 0) {
      const orderedBranches = [...chosenBranchIds]
        .map((id) => this.ageBranches.get(id))
        .filter((b): b is AgeBranchDef => Boolean(b))
        .sort((a, b) => a.id.localeCompare(b.id));
      for (const branch of orderedBranches) {
        allMods.push(...branch.modifiers);
      }
    }
    if (activePolicyId) {
      const pol = this.economicPolicies.get(activePolicyId);
      if (pol) allMods.push(...pol.modifiers);
    }
    if (doctrineId) {
      const doc = this.doctrines.get(doctrineId);
      if (doc) allMods.push(...doc.modifiers);
    }
    const orderedTechs = [...researchedTechIds]
      .map((id) => this.techs.get(id))
      .filter((t): t is TechDef => Boolean(t))
      .sort((a, b) => ageRank(a.age) - ageRank(b.age) || a.id.localeCompare(b.id));

    for (const tech of orderedTechs) {
      allMods.push(...tech.modifiers);
      const renamed = tech.displayNameOverrides?.[defId];
      if (renamed) resolved.displayName = renamed;
    }

    const curRank = ageRank(currentAge);
    for (const mod of allMods) {
      if (!matchesSelector(resolved, mod)) continue;
      if (mod.condition?.minAge && curRank < ageRank(mod.condition.minAge)) continue;
      if (mod.condition?.maxAge && curRank > ageRank(mod.condition.maxAge)) continue;
      if (mod.condition?.requiresTech && !researchedTechIds.has(mod.condition.requiresTech)) {
        continue;
      }
      applyStatModifierToClone(resolved, mod);
    }

    return resolved;
  }
}

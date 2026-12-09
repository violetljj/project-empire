import type {
  AgeDef, CivMechanics, CivilizationDef, ContentPack, EffectHook, EntityDef, TechDef,
} from '../../../packages/contracts/src/index.js';

export interface DesktopSeatRules {
  disabledEntities?: readonly string[];
  exclusiveEntities?: readonly string[];
  mechanics?: CivMechanics;
}

interface Roster {
  civ: CivilizationDef;
  buildingIds: ReadonlySet<string>;
}
type RulesPack = Pick<ContentPack, 'entities' | 'techs' | 'civilizations' | 'ages'>;
type Choice = { buildings: string[]; techs: string[] };

function choiceStages(ages: AgeDef[], rules: DesktopSeatRules | undefined): Choice[][] {
  const mechanics = rules?.mechanics;
  if (mechanics?.ageBranch) {
    return mechanics.ageBranch.transitions.map(stage => stage.choices.map(choice => ({
      buildings: choice.unlockEntityDefIds, techs: choice.unlockTechIds,
    })));
  }
  // Progress-based and consecration-based advances do not found a classic branch landmark.
  if (mechanics?.ageProgress || mechanics?.stagedBuilding) return [];
  return ages.filter(age => age.branches.length > 0).map(age => age.branches.map(choice => ({
    buildings: choice.landmarkBuildingId ? [choice.landmarkBuildingId] : [], techs: [],
  })));
}

function paths(stages: Choice[][]): Choice[][] {
  let options: Choice[][] = [[]];
  for (const stage of stages) {
    options = options.flatMap(previous => stage.map(choice => [...previous, choice]));
  }
  return options;
}

function prerequisiteSets(techs: TechDef[]): Map<string, Set<string>> {
  const byId = new Map(techs.map(tech => [tech.id, tech]));
  const closures = new Map<string, Set<string>>();
  for (const tech of techs) {
    const closure = new Set<string>(tech.requiresTechIds);
    for (const parent of closure) {
      for (const id of byId.get(parent)?.requiresTechIds ?? []) closure.add(id);
    }
    closures.set(tech.id, closure);
  }
  return closures;
}

function sourceBuildings(pack: RulesPack, errors: Set<string>): Map<string, Set<string>> {
  const defs = new Map(pack.entities.map(entity => [entity.id, entity]));
  const techIds = new Set(pack.techs.map(tech => tech.id));
  const byTech = new Map<string, Set<string>>();
  for (const tech of pack.techs) {
    const hosts = new Set<string>();
    byTech.set(tech.id, hosts);
    for (const id of tech.researchedAtIds) {
      if (defs.get(id)?.kind === 'building') hosts.add(id);
      else errors.add(`${tech.id}.researchedAtIds → ${id} 不是当前桌面建筑`);
    }
    for (const id of tech.requiresTechIds) {
      if (!techIds.has(id)) errors.add(`${tech.id}.requiresTechIds → ${id} 不是当前桌面科技`);
    }
  }
  for (const entity of pack.entities) {
    for (const id of entity.production?.researchableIds ?? []) {
      const hosts = byTech.get(id);
      if (!hosts) errors.add(`${entity.id}.production.researchableIds → ${id} 不是当前桌面科技`);
      else if (entity.kind !== 'building') errors.add(`${entity.id} 不是建筑，不能提供研究 ${id}`);
      else hosts.add(entity.id);
    }
  }
  return byTech;
}

function auraSources(owner: string, hooks: EffectHook[], entities: ReadonlyMap<string, EntityDef>, errors: Set<string>): string[] {
  const sources: string[] = [];
  for (const hook of hooks) {
    if (!Object.hasOwn(hook.params, 'withinAuraOf')) continue;
    const ref = hook.params.withinAuraOf;
    const key = `${owner}.${hook.id}.withinAuraOf`;
    // rules/civ.rs reads this exact id only for onUnitSpawn and requires building_aura on that building.
    if (hook.event !== 'onUnitSpawn') errors.add(`${key} — ${hook.event} 不读取这个条件`);
    if (typeof ref !== 'string' || !ref) {
      errors.add(`${key} — 需要非空建筑 ID`);
      continue;
    }
    const def = entities.get(ref);
    if (def?.kind !== 'building') errors.add(`${key} → ${ref} 不是当前桌面建筑`);
    else if (!def.buildingAura || !(def.buildingAura.radiusTiles > 0)) errors.add(`${key} → ${ref} 未配置有效 buildingAura.radiusTiles`);
    else sources.push(ref);
  }
  return sources;
}

export function lintDesktopRules(pack: RulesPack, rules: ReadonlyMap<string, DesktopSeatRules>, rosters: readonly Roster[]) {
  const techIssues = new Set<string>(), auraIssues = new Set<string>();
  const entities = new Map(pack.entities.map(e => [e.id, e]));
  const byTech = new Map(pack.techs.map(t => [t.id, t]));
  const hosts = sourceBuildings(pack, techIssues);
  const parents = prerequisiteSets(pack.techs);
  const uniqueTechs = new Set(pack.civilizations.flatMap(c => c.uniqueTechIds));
  const restrictedHosts = new Set(pack.civilizations.flatMap(c => [
    c.uniqueBuildingId, ...(c.extraUniqueBuildingIds ?? []), ...(rules.get(c.id)?.exclusiveEntities ?? []),
  ]));
  const auras = new Map(pack.techs.map(t => [t.id, auraSources(t.id, t.hooks, entities, auraIssues)]));
  const incompatible = new Set<string>();
  for (const tech of pack.techs) {
    const groups = new Map<string, string>();
    for (const id of new Set([tech.id, ...parents.get(tech.id)!])) {
      const group = byTech.get(id)?.exclusiveGroup;
      if (!group) continue;
      const other = groups.get(group);
      if (other) {
        incompatible.add(tech.id);
        techIssues.add(`${tech.id} 的前置组合同时要求互斥科技 ${other} / ${id}（${group}）`);
      }
      groups.set(group, id);
    }
  }
  for (const { civ, buildingIds } of rosters) {
    const seatRules = rules.get(civ.id);
    const stages = choiceStages(pack.ages, seatRules);
    const gatedSites = new Set(stages.flat().flatMap(choice => choice.buildings));
    const gatedTechs = new Set(stages.flat().flatMap(choice => choice.techs));
    const granted = new Set([...gatedTechs, ...(seatRules?.mechanics?.stagedBuilding?.stages.flatMap(s => s.unlockTechIds) ?? [])]);
    const ownUnique = new Set(civ.uniqueTechIds);
    const permitted = pack.techs.filter(t => !civ.disabledTechIds.includes(t.id) && (!uniqueTechs.has(t.id) || ownUnique.has(t.id)));
    const expected = new Set<string>([...ownUnique, ...granted]);
    for (const id of expected) {
      if (!byTech.has(id)) techIssues.add(`${civ.id} 解锁或专属科技 ${id} 不在桌面科技表中`);
      else if (civ.disabledTechIds.includes(id) || (uniqueTechs.has(id) && !ownUnique.has(id))) {
        techIssues.add(`${civ.id} 明示解锁了 ${id}，但禁用表或他国专属规则不允许研究`);
      }
    }
    const localHosts = new Map<string, string[]>();
    const ownSites = new Set([civ.uniqueBuildingId, ...(civ.extraUniqueBuildingIds ?? []), ...(seatRules?.exclusiveEntities ?? [])]);
    const castleIds = [...buildingIds].filter(id => entities.get(id)?.tags.includes('castle'));
    for (const tech of permitted) {
      const listed = [...hosts.get(tech.id)!];
      // The sim accepts either side of the building/tech relation, or the owner's unique at a castle.
      // It does not look up a researchedAtIds alias for an actual building of a different id.
      const local = listed.filter(id => buildingIds.has(id));
      if (ownUnique.has(tech.id)) local.push(...castleIds);
      localHosts.set(tech.id, local);
      // A technology offered solely by another civ's institution or a legacy landmark is not a
      // promise to this seat. Explicit local unlocks and dependencies remain promises even without a host.
      if (local.length || !listed.length || listed.some(id => ownSites.has(id) ||
        (!restrictedHosts.has(id) && !entities.get(id)?.tags.includes('age_landmark')))) expected.add(tech.id);
    }
    for (const id of expected) for (const parent of parents.get(id) ?? []) expected.add(parent);
    const withSite = new Set<string>(), reached = new Set<string>(), auraPossible = new Set<string>();
    const civAuras = auraSources(civ.id, civ.hooks, entities, auraIssues);
    for (const ref of civAuras) if (!buildingIds.has(ref)) auraIssues.add(`${civ.id} 的光环建筑 ${ref} 不能由本文明获得`);
    for (const route of paths(stages)) {
      const sites = new Set([...buildingIds].filter(id => !gatedSites.has(id) || route.some(c => c.buildings.includes(id))));
      const available = new Set(permitted.filter(tech =>
        (!gatedTechs.has(tech.id) || route.some(c => c.techs.includes(tech.id))) &&
        localHosts.get(tech.id)!.some(id => sites.has(id))).map(tech => tech.id));
      for (const id of available) {
        withSite.add(id);
        const dependencies = parents.get(id)!;
        if (incompatible.has(id) || [...dependencies].some(parent => !available.has(parent) || parents.get(parent)?.has(parent))) continue;
        reached.add(id);
        for (const ref of auras.get(id)!) if (sites.has(ref)) auraPossible.add(id + ':' + ref);
      }
    }
    for (const tech of permitted) {
      if (!expected.has(tech.id)) continue;
      if (!reached.has(tech.id)) {
        const where = [...hosts.get(tech.id)!].join('、') || '无登记建筑';
        const reason = withSite.has(tech.id) ? '同一升代路线无法同时满足前置' : '无可造且能提供该科技的研究建筑';
        const required = tech.requiresTechIds.length ? `；前置 ${tech.requiresTechIds.join('、')}` : '';
        techIssues.add(`${civ.id} / ${tech.id} — ${reason}（研究点 ${where}${required}）`);
        continue;
      }
      for (const ref of auras.get(tech.id)!) {
        if (!auraPossible.has(tech.id + ':' + ref)) auraIssues.add(`${civ.id} / ${tech.id} — 可研路线无光环建筑 ${ref}`);
      }
    }
  }
  return { technologyErrors: [...techIssues].sort(), auraErrors: [...auraIssues].sort() };
}

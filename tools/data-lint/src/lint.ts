import type { ArchStyleId, AssetManifest, ContentPack, EntityDef, TechDef } from '../../../packages/contracts/src/index.js';
import { AGE_ORDER } from '../../../packages/contracts/src/primitives.js';
import { ContentRegistry } from '../../../packages/data/src/registry.js';

export interface LintReport {
  counts: { entities: number; techs: number; civilizations: number };
  coverage?: { total: number; models: number; icons: number };
  errors: string[];
  warnings: string[];
}

/** Zod also validates the base pack during module loading, before a registry exists. */
export function errorMessages(error: unknown): string[] {
  if (error instanceof Error && 'issues' in error && Array.isArray(error.issues)) {
    return error.issues.map((issue: { path: (number | string)[]; message: string }) =>
      `${issue.path.join('.')} — ${issue.message}`);
  }
  return [error instanceof Error ? error.message : String(error)];
}

function checkTechnologyGraph(techs: ReadonlyMap<string, TechDef>, errors: string[]): void {
  const finished = new Set<string>();
  const active = new Set<string>();
  const path: string[] = [];
  function visit(id: string): void {
    if (active.has(id)) {
      errors.push(`科技前置成环 ${[...path.slice(path.indexOf(id)), id].join(' -> ')}`);
      return;
    }
    const tech = techs.get(id);
    if (!tech || finished.has(id)) return;
    path.push(id);
    active.add(id);
    for (const parent of tech.requiresTechIds) visit(parent);
    path.pop();
    active.delete(id);
    finished.add(id);
  }
  for (const id of techs.keys()) visit(id);
}

/** Breadth-first search returns a short witness, including for transitive lockouts. */
function blockedChain(start: TechDef, techs: ReadonlyMap<string, TechDef>, disabled: ReadonlySet<string>): string[] | undefined {
  const previous = new Map<string, string | undefined>([[start.id, undefined]]);
  const queue = [start];
  for (let i = 0; i < queue.length; i++) {
    const tech = queue[i]!;
    for (const id of tech.requiresTechIds) {
      const next = techs.get(id);
      if (!next || previous.has(id)) continue;
      previous.set(id, tech.id);
      if (disabled.has(id)) {
        const chain: string[] = [];
        for (let node: string | undefined = id; node !== undefined; node = previous.get(node)) chain.push(node);
        return chain.reverse();
      }
      queue.push(next);
    }
  }
}

function checkAssets(registry: ContentRegistry, manifest: AssetManifest, report: LintReport): void {
  const coverage = { total: 0, models: 0, icons: 0 };
  type Model = AssetManifest['models'][number];
  const families = new Map<string, { first: Model; styles: Map<ArchStyleId, Model[]> }>();
  for (const model of manifest.models) {
    let family = families.get(model.logicalKey);
    if (!family) {
      family = { first: model, styles: new Map() };
      families.set(model.logicalKey, family);
    }
    const variants = family.styles.get(model.archStyle);
    if (variants) variants.push(model);
    else family.styles.set(model.archStyle, [model]);
  }
  // The renderer resolves by defId. A visualAssetKey alias alone cannot load a model.
  const civilizations = [...registry.civilizations.values()];
  const uniqueUnits = new Set(civilizations.flatMap(c => [c.uniqueUnitId, ...(c.extraUniqueUnitIds ?? [])]));
  const uniqueBuildings = new Set(civilizations.flatMap(c => [
    ...(c.uniqueBuildingId ? [c.uniqueBuildingId] : []),
    ...(c.extraUniqueBuildingIds ?? []),
  ]));
  for (const e of registry.entities.values()) {
    if (e.kind === 'resource') continue;
    coverage.total++;
    const family = families.get(e.id);
    const western = family?.styles.get('west_europe');
    const ages = AGE_ORDER.slice(AGE_ORDER.indexOf(e.age));
    const missingModels = new Set<string>();
    const missingIcons = new Set<string>();
    const entityStyles = new Set<ArchStyleId>();
    if (e.kind !== 'gaia') {
      for (const civ of civilizations) {
        const ownsUnit = civ.uniqueUnitId === e.id || (civ.extraUniqueUnitIds?.includes(e.id) ?? false);
        const ownsBuilding = civ.uniqueBuildingId === e.id || (civ.extraUniqueBuildingIds?.includes(e.id) ?? false);
        if (civ.disabledEntityIds.includes(e.id) || (uniqueUnits.has(e.id) && !ownsUnit) || (uniqueBuildings.has(e.id) && !ownsBuilding)) continue;
        entityStyles.add(civ.archStyle);
      }
    }
    if (!entityStyles.size) entityStyles.add('generic');
    for (const style of entityStyles) {
      const preferred = family?.styles.get(style);
      for (const age of ages) {
        const model = preferred?.find(m => m.age === age) ?? preferred?.[0]
          ?? western?.find(m => m.age === age) ?? family?.first;
        if (!model?.url.trim()) missingModels.add(model?.id ?? e.id);
        if (!(model && manifest.icons[model.id]?.trim()) && !manifest.icons[e.id]?.trim()) {
          missingIcons.add(model?.id ?? e.id);
        }
      }
    }
    const missingKeys = (keys: Set<string>) => [...keys].some(key => key !== e.id) ? ` — ${[...keys].join(', ')}` : '';
    if (missingModels.size) report.warnings.push(`模型缺口 ${e.id}${missingKeys(missingModels)}`);
    else coverage.models++;
    if (missingIcons.size) report.warnings.push(`图标缺口 ${e.id}${missingKeys(missingIcons)}`);
    else coverage.icons++;
  }
  report.coverage = coverage;
}

export function lintContent(pack: ContentPack, manifest?: AssetManifest): LintReport {
  const report: LintReport = {
    counts: { entities: pack.entities.length, techs: pack.techs.length, civilizations: pack.civilizations.length },
    errors: [], warnings: [],
  };
  const { errors } = report;
  let registry: ContentRegistry;
  try {
    registry = new ContentRegistry([pack]);
  } catch (error) {
    errors.push(...errorMessages(error));
    return report;
  }
  for (const group of ['entities', 'techs', 'civilizations'] as const) {
    const seen = new Set<string>();
    for (const { id } of pack[group]) {
      if (seen.has(id)) errors.push(`${group} 含重复 ID ${id}`);
      seen.add(id);
    }
  }

  function entityRef(id: string, field: string, kind?: EntityDef['kind']): void {
    const entity = registry.entities.get(id);
    if (!entity) errors.push(`${field} 引用未知实体 ${id}`);
    else if (kind && entity.kind !== kind) errors.push(`${field} 引用 ${id}，实际为 ${entity.kind}，要求 ${kind}`);
  }
  function techRef(id: string, field: string): void {
    if (!registry.techs.has(id)) errors.push(`${field} 引用未知科技 ${id}`);
  }

  for (const e of registry.entities.values()) {
    if ((e.kind === 'unit' || e.kind === 'building') && !e.tags.includes('gaia')) {
      // Negative or fractional values are already rejected by ContentPackSchema.
      if (!e.health) errors.push(`${e.id}.health.maxHp 缺失，单位和建筑需要正数生命值`);
      if (!e.cost) errors.push(`${e.id}.cost 缺失，单位和建筑必须声明资源成本`);
    }
    for (const w of e.combat?.weapons ?? []) {
      if (w.minRangeMilli > w.maxRangeMilli) {
        errors.push(`${e.id}.${w.id} 最小射程 ${w.minRangeMilli} 超过最大射程 ${w.maxRangeMilli}`);
      }
    }
    for (const id of e.production?.trainableIds ?? []) entityRef(id, `${e.id}.production.trainableIds`, 'unit');
    for (const id of e.production?.researchableIds ?? []) techRef(id, `${e.id}.production.researchableIds`);
  }
  for (const tech of registry.techs.values()) {
    for (const id of tech.requiresTechIds) techRef(id, `${tech.id}.requiresTechIds`);
    for (const id of tech.researchedAtIds) entityRef(id, `${tech.id}.researchedAtIds`, 'building');
  }
  checkTechnologyGraph(registry.techs, errors);
  const uniqueTechs = new Set(pack.civilizations.flatMap(c => c.uniqueTechIds));
  for (const civ of registry.civilizations.values()) {
    entityRef(civ.uniqueUnitId, `${civ.id}.uniqueUnitId`, 'unit');
    for (const id of civ.extraUniqueUnitIds ?? []) entityRef(id, `${civ.id}.extraUniqueUnitIds`, 'unit');
    if (civ.uniqueBuildingId) entityRef(civ.uniqueBuildingId, `${civ.id}.uniqueBuildingId`, 'building');
    for (const id of civ.extraUniqueBuildingIds ?? []) entityRef(id, `${civ.id}.extraUniqueBuildingIds`, 'building');
    for (const [fromId, toId] of Object.entries(civ.replacesEntities ?? {})) {
      entityRef(fromId, `${civ.id}.replacesEntities.${fromId}`);
      entityRef(toId, `${civ.id}.replacesEntities.${fromId}->${toId}`);
    }
    for (const { defId } of civ.startingUnits) entityRef(defId, `${civ.id}.startingUnits`, 'unit');
    for (const id of civ.uniqueTechIds) techRef(id, `${civ.id}.uniqueTechIds`);
    for (const id of civ.disabledTechIds) techRef(id, `${civ.id}.disabledTechIds`);
    for (const id of civ.disabledEntityIds) entityRef(id, `${civ.id}.disabledEntityIds`);
    const unavailable = new Set(civ.disabledTechIds);
    for (const id of uniqueTechs) if (!civ.uniqueTechIds.includes(id)) unavailable.add(id);
    for (const tech of registry.techs.values()) {
      if (unavailable.has(tech.id) || !tech.requiresTechIds.length) continue;
      const chain = blockedChain(tech, registry.techs, unavailable);
      if (chain) errors.push(`${civ.id} 的科技前置不可用 — ${chain.join(' -> ')}`);
    }
  }
  if (manifest) checkAssets(registry, manifest, report);
  return report;
}

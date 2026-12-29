import { readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { checkoutImages } from '../../desktop-assets/src/checkout-png.js';
import type { AgeBranchDef, CivilizationDef, CivMechanics, EntityDef } from '../../../packages/contracts/src/index.js';
import type { DesktopSeatRules } from './desktop-rules.js';

export interface DesktopBaseInput {
  entities: EntityDef[];
  civilizations: CivilizationDef[];
  ageBranches: AgeBranchDef[];
  ages?: { id: string; branches?: { id: string }[] }[];
  edicts?: { spawnUnitsAtTc?: { defId: string }[] }[];
}
export interface DesktopPackInput {
  entities: EntityDef[];
  civilizations: CivilizationDef[];
  triggers: { actions: { type: string; params: unknown }[] }[];
}

interface MechanicsAction {
  civilizations: Record<string, DesktopSeatRules>;
  definitionAliases?: { entities?: Record<string, string>; techs?: Record<string, string> };
}
interface Roster {
  civ: CivilizationDef;
  entityIds: Set<string>;
  buildingIds: Set<string>;
}
function byId<T extends { id: string }>(base: T[], overlay: T[]): Map<string, T> {
  return new Map([...base, ...overlay].map(row => [row.id, row]));
}

function nationOnly(civ: CivilizationDef): string[] {
  return [civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? []), ...(civ.extraUniqueBuildingIds ?? []),
    ...(civ.uniqueBuildingId ? [civ.uniqueBuildingId] : [])];
}

// Conditional castle/train products must be simultaneously available along one age branch.
function compatible(rules: CivMechanics, site: string, product: string): boolean {
  return (rules.ageBranch?.transitions ?? []).every(({ choices }) => {
    const locked = [site, product].filter(id => choices.some(c => c.unlockEntityDefIds.includes(id)));
    return choices.some(c => locked.every(id => c.unlockEntityDefIds.includes(id)));
  });
}

export function desktopRosters(base: DesktopBaseInput, desktop: DesktopPackInput) {
  const actions = desktop.triggers.flatMap(trigger => trigger.actions);
  const action = (type: string): unknown => {
    const entry = actions.find(a => a.type === type);
    if (!entry) throw new Error(`desktop/content.json: missing ${type} trigger action`);
    return entry.params;
  };
  const mechanics = action('civilization_mechanics') as MechanicsAction;
  const residents = action('resident_economy') as { residentDefId: string; militiaDefId: string };
  const entities = byId(base.entities, desktop.entities);
  for (const oldId of Object.keys(mechanics.definitionAliases?.entities ?? {})) entities.delete(oldId);
  const civilizations = byId(base.civilizations, desktop.civilizations);
  const seatRules = new Map(Object.entries(mechanics.civilizations));
  const retiredTechIds = new Set(Object.keys(mechanics.definitionAliases?.techs ?? {}));
  const special = new Set([...civilizations.values()].flatMap(nationOnly));
  const branchAges = new Map(base.ages?.flatMap(age => (age.branches ?? []).map(b => [b.id, age.id] as const)));
  // placeholder.rs intentionally reads the frozen pre-overlay registry.
  const placeholderBuildings = new Set(base.entities.filter(e => e.kind === 'building').map(e => e.id));
  const rosters: Roster[] = [];
  const referenceErrors = new Set<string>();
  for (const civ of civilizations.values()) {
    const config = seatRules.get(civ.id);
    const rules = config?.mechanics ?? {};
    const owned = new Set(nationOnly(civ));
    const blocked = new Set([...civ.disabledEntityIds, ...(config?.disabledEntities ?? [])]);
    for (const [foreign, other] of seatRules) {
      if (foreign !== civ.id) for (const id of other.exclusiveEntities ?? []) blocked.add(id);
    }
    const allowed = (id: string) => !blocked.has(id) && (!special.has(id) || owned.has(id));
    const roster: Roster = { civ, entityIds: new Set(), buildingIds: new Set() };
    function add(id: string, source: string): void {
      const entity = entities.get(id);
      if (!entity) { referenceErrors.add(`${civ.id}: ${source} → 未知实体 ${id}`); return; }
      roster.entityIds.add(id);
      if (entity.kind === 'building') roster.buildingIds.add(id);
    }
    for (const initial of civ.startingUnits) add(initial.defId, 'opening');
    add('town_center', 'opening');
    add('king', 'regicide');
    for (const entity of entities.values()) {
      if (entity.kind === 'building' && entity.cost && !entity.isTradeWaystation && !entity.tags.includes('gaia')
          && !entity.tags.includes('age_landmark') && allowed(entity.id)) add(entity.id, 'build');
    }
    for (const branch of base.ageBranches) {
      const age = branchAges.get(branch.id);
      const alternate = [...(rules.ageProgress?.transitions ?? []), ...(rules.stagedBuilding?.stages ?? [])];
      if (age ? alternate.some(stage => stage.targetAge === age) : alternate.length > 0) continue;
      if (branch.landmarkBuildingId && allowed(branch.landmarkBuildingId)) add(branch.landmarkBuildingId, branch.id);
      for (const grant of branch.grantUnits ?? []) {
        const id = civ.disabledEntityIds.includes(grant.defId) ? branch.fallbackUnitDefId : grant.defId;
        if (id && !civ.disabledEntityIds.includes(id)) add(id, branch.id);
      }
    }
    for (const id of roster.buildingIds) {
      const site = entities.get(id)!;
      const offers = [...(site.production?.trainableIds ?? [])];
      if (site.tags.includes('castle')) offers.push(civ.uniqueUnitId);
      for (const raw of offers) {
        const product = civ.replacesEntities[raw] ?? raw;
        if (allowed(product) && compatible(rules, id, product)) add(product, `train:${id}`);
      }
      if (site.buildingAura?.spawnEntityDefId && site.buildingAura.spawnIntervalTicks) {
        add(site.buildingAura.spawnEntityDefId, `buildingAura:${id}`);
      }
    }
    for (const edict of base.edicts ?? []) for (const grant of edict.spawnUnitsAtTc ?? []) {
      if (!civ.disabledEntityIds.includes(grant.defId)) add(grant.defId, 'edict');
    }
    add(residents.residentDefId, 'resident birth');
    add(residents.militiaDefId, 'resident levy');
    if (rules.mercenary && roster.buildingIds.has(rules.mercenary.marketDefId)) {
      for (const offer of rules.mercenary.pool) for (const u of offer.units) add(u.unitDefId, `hire:${offer.id}`);
    }
    for (const p of rules.herd?.pastures ?? []) if (roster.buildingIds.has(p.pastureDefId)) add(p.livestockDefId, p.pastureDefId);
    for (const p of rules.packable?.recipes ?? []) if (roster.buildingIds.has(p.buildingDefId)) add(p.wagonDefId, p.buildingDefId);
    if (rules.capture && rules.capture.altarDefIds.some(id => roster.buildingIds.has(id))) add(rules.capture.laborerDefId, 'captive');
    if (rules.district && rules.district.buildingDefIds.some(id => roster.buildingIds.has(id))) add(rules.district.unitDefId, 'district');
    if (rules.rail && roster.buildingIds.has(rules.rail.trackDefId)) add(rules.rail.cartDefId, 'rail');
    if (rules.refit && roster.buildingIds.has(rules.refit.armoryDefId)) {
      for (const p of rules.refit.recipes) if (roster.entityIds.has(p.fromDefId)) add(p.toDefId, 'refit');
    }
    rosters.push(roster);
  }
  return { entities, rosters, placeholderBuildings, seatRules, retiredTechIds, referenceErrors };
}

type RosterData = ReturnType<typeof desktopRosters>;

function inventory(root: string) {
  // Scan the two flat model directories once. Only read a VAT directory when a
  // candidate actually selects it. A deployed bake may have lost either texture.
  function entries(dir: string, kind: 'isDirectory' | 'isFile' = 'isFile'): string[] {
    const absolute = join(root, dir);
    try {
      return readdirSync(absolute, { withFileTypes: true }).filter(entry => entry.isSymbolicLink()
        ? statSync(join(absolute, entry.name), { throwIfNoEntry: false })?.[kind]()
        : entry[kind]()).map(entry => entry.name);
    }
    catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
      throw error;
    }
  }
  if (!statSync(root).isDirectory()) throw new Error(`桌面运行资产根不是目录: ${root}`);
  const models = new Set([...entries('models/v2').map(file => 'models/v2/' + file),
    ...entries('models/nature').map(file => 'models/nature/' + file)]);
  const vatIds = new Set(entries('vat', 'isDirectory'));
  const checkout = checkoutImages(root);
  const contents = new Map<string, Set<string>>();
  return {
    model: (path: string) => models.has(path),
    vat(id: string, file = 'vat.json') {
      if (!vatIds.has(id)) return false;
      let files = contents.get(id);
      if (!files) { files = new Set(entries('vat/' + id)); contents.set(id, files); }
      return files.has(file) || checkout.has('vat/' + id + '/' + file);
    },
  };
}

type Files = ReturnType<typeof inventory>;
const glb = (name: string) => 'models/v2/' + name + '.glb';
const regionalTrees = ['palm_tree', 'sakura_tree', 'bamboo_grove'];
const treeMix = ['oak_tree', ...regionalTrees];

function sceneName(key: string, style: string | undefined, actorId: number, files: Files): string {
  const variant = (base: string) => 'v2_' + base + (actorId % 3 ? '_v' + (actorId % 3 + 1) : '');
  if (key === 'pine_tree' || (regionalTrees.includes(key) && files.model(glb(variant(key))))) return variant(key);
  if (treeMix.includes(key)) return variant(actorId % 4 === 0 ? 'birch_tree' : 'oak_tree');
  if (['gold_mine', 'stone_mine', 'berry_bush', 'rich_gold_mine', 'rich_stone_mine'].includes(key)) {
    return 'v2_' + key.replace(/^rich_/, '');
  }
  if (key === 'trade_cart' || key === 'steppe_camp_wagon') {
    const cart = 'v2_ox_cart_' + style;
    return style && files.model(glb(cart)) ? cart : 'v2_cart';
  }
  return 'v2_' + key + (style ? '_' + style + (key === 'town_center' ? '_dark' : '') : '');
}

function unitRole(key: string, cavalry: string): string {
  const has = (words: string[]) => words.some(part => key.includes(part));
  if (key.includes('villager')) return 'villager';
  if (has(['cavalry', 'knight', 'horse', 'paladin', 'mangudai', 'hussar', 'camel', 'cataphract', 'dragoon'])) return cavalry;
  if (has(['archer', 'bow', 'crossbow', 'skirmisher', 'javelin'])) return 'archer';
  if (has(['spear', 'pike', 'halberd'])) return 'spearman';
  return 'shield_swordsman';
}

interface Look { error?: string; warning?: string }
function baked(files: Files, name: string, fallback?: string): Look {
  const model = glb(name), path = `vat/${name}/vat.json`;
  const missing = ['positions.png', 'normals.png'].filter(file => !files.vat(name, file)).map(file => `vat/${name}/${file}`);
  if (!files.model(model)) missing.unshift(model);
  if (missing.length) return { error: `已选择 ${path}，缺 ${missing.join('、')}（不会继续回退）` };
  return fallback ? { warning: `${fallback} → ${path}` } : {};
}

// actors.rs: static scenery (including nature) precedes the role-VAT search.
// A west_europe VAT is searched by *role*, not by arbitrary unit definition.
function resolveActor(def: EntityDef, style: string | undefined, actorId: number, files: Files, boxes: Set<string>): Look {
  const own = `v2_${def.id}_${style}`;
  const key = style && (files.model(glb(own)) || files.vat(own)) ? def.id : def.visualAssetKey || def.id;
  const regional = `v2_${key}_${style}`, neutral = 'v2_' + key;
  if (style && files.vat(regional)) return baked(files, regional);
  if (files.vat(neutral)) return baked(files, neutral);
  const scene = sceneName(key, style, actorId, files);
  if (files.model(glb(scene))) {
    if (regionalTrees.includes(key) && !scene.startsWith('v2_' + key)) {
      return { warning: '地区树种缺件，阔叶树兜底 → ' + glb(scene) };
    }
    return scene === 'v2_cart' ? { warning: '通用推车 → ' + glb(scene) } : {};
  }
  const nature = `models/nature/${key}.glb`;
  if (files.model(nature)) return { warning: 'nature 兜底 → ' + nature };
  if (boxes.has(def.id)) return { error: `无模型文件 → 程序建筑占位（查找 ${glb(scene)}、${nature}）` };
  if (style) {
    const cavalry = style === 'steppe_nomad' ? 'steppe_mangudai' : 'knight';
    const role = unitRole(key, cavalry);
    const last = cavalry === 'knight' ? 'v2_knight_west_europe' : 'v2_steppe_mangudai_steppe_nomad';
    for (const name of [`v2_${role}_${style}`, `v2_${role}_west_europe`, last]) {
      if (files.vat(name)) return baked(files, name, '通用兵种兜底');
    }
  }
  return { error: `无可用外观（${glb(scene)}、${nature} 与可用 VAT 均未命中）` };
}

export function lintDesktopModels(runtimeRoot: string, data: RosterData) {
  const files = inventory(runtimeRoot);
  const errors = new Map<string, Set<string>>(), warnings = new Map<string, Set<string>>();
  const reached = new Set<string>();
  let checked = 0;
  function record(group: Map<string, Set<string>>, message: string, owner: string) {
    let owners = group.get(message);
    if (!owners) { owners = new Set(); group.set(message, owners); }
    owners.add(owner);
  }
  function check(def: EntityDef, owner: string, style?: string) {
    reached.add(def.id);
    checked++;
    const key = def.visualAssetKey || def.id;
    const variants = treeMix.includes(key) ? 12 : key === 'pine_tree' ? 3 : 1;
    for (let i = 0; i < variants; i++) {
      const look = resolveActor(def, style, i, files, data.placeholderBuildings);
      if (look.error) record(errors, def.id + '：' + look.error, owner);
      if (look.warning) record(warnings, def.id + '：' + look.warning, owner);
    }
  }
  for (const { civ, entityIds } of data.rosters) {
    for (const id of entityIds) check(data.entities.get(id)!, civ.id, civ.archStyle);
  }
  for (const def of data.entities.values()) {
    if (def.kind === 'resource' || def.kind === 'gaia' || def.isTradeWaystation || def.tags.includes('gaia')) {
      check(def, '中立地图');
    } else if (!reached.has(def.id)) {
      record(warnings, def.id + '：无桌面生成或供应者；不虚构文明或中立模型路径', '未上场定义');
    }
  }
  const lines = (rows: Map<string, Set<string>>) => [...rows.keys()].sort().map(key => key + ' [' + [...rows.get(key)!].sort().join(', ') + ']');
  return { checked, errors: [...data.referenceErrors, ...lines(errors)], warnings: lines(warnings) };
}

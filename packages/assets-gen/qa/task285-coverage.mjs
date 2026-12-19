import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { register } from 'tsx/esm/api';

/**
 * From the repository root: node packages/assets-gen/qa/task285-coverage.mjs [options].
 * Baseline: --repo <checkout at 36608b4c> --runtime E:/rtx/crates/empire-client/assets
 *   --save-runtime-index <baseline.paths.json> --out <baseline.json>.
 * After authoring: --overlay <worktree>/crates/empire-client/assets --out <after.json> --require-ticket layers
 *   this batch's published files over the baseline install; it does NOT copy assets into the game.
 * For a repeatable historical run, use --repo <baseline checkout> --runtime-index <baseline.paths.json>.
 * A git SHA reproduces content and registered sources, not locally generated, ignored deployment files.
 * --approved-root <checkout> optionally distinguishes approved sources awaiting integration from new art.
 */
const { values } = parseArgs({
  options: {
    ...Object.fromEntries([
      'repo', 'runtime', 'runtime-index', 'save-runtime-index', 'overlay', 'out', 'approved-root',
    ].map(name => [name, { type: 'string' }])), 'require-ticket': { type: 'boolean' }
  }
});
const root = resolve(values.repo ?? fileURLToPath(new URL('../../../', import.meta.url)));
const checkout = join(root, 'crates/empire-client/assets');
const installed = resolve(values.runtime ?? process.env.EMPIRE_DESKTOP_ASSET_ROOT ?? (existsSync('E:/rtx/crates/empire-client/assets') ? 'E:/rtx/crates/empire-client/assets' : checkout));
const output = resolve(values.out ?? join(root, 'tmp/task-285/coverage.json'));
const read = p => readFileSync(join(root, p), 'utf8');
const json = p => JSON.parse(read(p));
const unique = list => [...new Set(list)];
const sorted = list => unique(list).sort();
const list = p => existsSync(p) ? readdirSync(p, { withFileTypes: true }) : [];
const overlay = (base, added) => new Map([...base, ...added].map(row => [row.id, row]));
const stem = (key, style) => 'v2_' + key + (style ? '_' + style : '');
const glb = id => 'models/v2/' + id + '.glb';
const vat = id => 'vat/' + id + '/vat.json';
const parts = id => [glb(id), vat(id), 'vat/' + id + '/positions.png', 'vat/' + id + '/normals.png'];
const revision = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
const frozen = json('crates/empire-client/src/host/registry.generated.json');
const desktop = json('packages/data/src/packs/desktop/content.json');
const actions = desktop.triggers.flatMap(t => t.actions);
const mechanics = actions.find(a => a.type === 'civilization_mechanics').params;
const residents = actions.find(a => a.type === 'resident_economy').params;
const entities = overlay(frozen.entities, desktop.entities);
const nations = overlay(frozen.civilizations, desktop.civilizations);
const legacy = mechanics.definitionAliases?.entities ?? {};
for (const id of Object.keys(legacy)) entities.delete(id);
const placeholder = new Set(frozen.entities.filter(e => e.kind === 'building').map(e => e.id));
// The map loader is the host build.rs input; it also builds the contracts module on a fresh checkout.
const workspaceImport = p => import(pathToFileURL(join(root, p)).href);
const { BASE_MAP_SKELETONS } = await workspaceImport('tools/map-preview/skeletons.mjs');
register();
const { desktopAdditionalModels, desktopHumanIds, desktopAnimalIds } = await workspaceImport('packages/assets-gen/src/desktop-models.ts');
const browserDir = 'packages/client/public/assets';
const browserModels = json(browserDir + '/manifest.json').models;
const verticalModels = json(browserDir + '/models/v2/manifest.json').models;
const registered = new Set([...desktopAdditionalModels.map(x => x.id), ...desktopHumanIds, ...desktopAnimalIds,
  ...[...browserModels, ...verticalModels].filter(x => x.url.startsWith('/assets/models/v2/')).map(x => x.id),
  ...list(join(root, browserDir, 'models/v2')).filter(f => f.isFile() && f.name.endsWith('.glb')).map(f => basename(f.name, '.glb'))]);
const author = 'packages/assets-gen/blender/v2/authoring';
function sourceInventory(tree) {
  const modelFiles = new Map();
  for (const dir of [author + '/building-atlases', author + '/desktop', author + '/terrain-props', author + '/groves', 'packages/client/public/assets/models/v2']) {
    for (const entry of list(join(tree, dir))) if (entry.name.endsWith('.glb') && entry.isFile()) {
      const id = basename(entry.name, '.glb');
      if (!modelFiles.has(id)) modelFiles.set(id, dir + '/' + entry.name);
    }
  }
  return function(id, animated) {
    const model = modelFiles.get(id);
    const directory = author + '/desktop/vat/' + id + '/';
    const missing = animated ? ['vat.json', 'positions.png', 'normals.png'].filter(p => !existsSync(join(tree, directory + p))) : [];
    return { model: model ?? null, vat: animated && !missing.length ? directory : null, missing, complete: Boolean(model) && !missing.length };
  };
}
const sources = sourceInventory(root);
const approved = values['approved-root'] ? sourceInventory(resolve(values['approved-root'])) : null;
function runtimeInventory(dir) {
  if (!existsSync(join(dir, 'models')) && !existsSync(join(dir, 'vat'))) throw new Error('Not a desktop model/VAT root: ' + dir);
  const files = new Set();
  for (const sub of ['models/v2', 'models/nature']) for (const e of list(join(dir, sub))) {
    if (e.isFile() && e.name.endsWith('.glb')) files.add(sub + '/' + e.name);
  }
  for (const e of list(join(dir, 'vat'))) if (e.isDirectory()) {
    for (const name of ['vat.json', 'positions.png', 'normals.png']) if (existsSync(join(dir, 'vat', e.name, name))) files.add('vat/' + e.name + '/' + name);
  }
  return files;
}
const local = runtimeInventory(checkout);
const baselineIndex = values['runtime-index'] ? JSON.parse(readFileSync(values['runtime-index'], 'utf8')) : null;
if (baselineIndex && (!Array.isArray(baselineIndex.files) || !baselineIndex.files.every(p => typeof p === 'string'))) {
  throw new Error('Deployment inventory must contain a files array of relative paths.');
}
const deployment = baselineIndex ? new Set(baselineIndex.files) : runtimeInventory(installed);
if (values['save-runtime-index']) {
  const destination = resolve(values['save-runtime-index']);
  mkdirSync(dirname(destination), { recursive: true });
  writeFileSync(destination, JSON.stringify({ root: baselineIndex?.root ?? installed, files: sorted(deployment) }, null, 2) + '\n');
}
const live = values.overlay ? new Set([...deployment, ...runtimeInventory(resolve(values.overlay))]) : deployment;
function asset(id, animated = false) {
  const files = animated ? parts(id) : [glb(id)], source = sources(id, animated), approvedSource = approved?.(id, animated);
  const missing = files.filter(p => !live.has(p)), checkoutMissing = files.filter(p => !local.has(p));
  const reg = registered.has(id);
  let status = 'ready';
  if (!missing.length && checkoutMissing.length) status = 'checkout-cache-only';
  else if (missing.length) {
    if (source.complete) status = reg ? 'authored-not-published' : 'source-not-registered';
    else if (approvedSource?.complete) status = 'approved-other-worktree';
    else status = source.model ? 'partial-source' : 'no-source';
  }
  return { id, animated, registered: reg, source, ...(approvedSource?.complete && !source.complete ? { approvedSource } : {}), missing, checkoutMissing, status };
}
function roleKey(key, style) {
  if (key.includes('villager')) return 'villager';
  if (['cavalry', 'knight', 'horse', 'paladin', 'mangudai', 'hussar', 'camel', 'cataphract', 'dragoon'].some(w => key.includes(w))) return style === 'steppe_nomad' ? 'steppe_mangudai' : 'knight';
  if (['archer', 'bow', 'crossbow', 'skirmisher', 'javelin'].some(w => key.includes(w))) return 'archer';
  if (['spear', 'pike', 'halberd'].some(w => key.includes(w))) return 'spearman';
  return 'shield_swordsman';
}
// actors.rs model_key → decide_look → scene_model / unit_model. A VAT selection still needs the
// GLB and both textures; a dangling vat.json is a failed load, not a reason to try another visual.
function look(def, style, files, entityId = 0) {
  const own = stem(def.id, style);
  const key = style && (files.has(glb(own)) || files.has(vat(own))) ? def.id : def.visualAssetKey || def.id;
  const picked = (kind, path) => ({ kind, key, path });
  const baked = (kind, id) => ({ ...picked(kind, vat(id)), missingParts: parts(id).filter(p => !files.has(p)) });
  if (style && files.has(vat(stem(key, style)))) return baked(key === def.id ? 'own-vat' : 'content-vat', stem(key, style));
  if (files.has(vat(stem(key)))) return baked('neutral-vat', stem(key));
  let id = stem(key, style), category = key === def.id ? 'own-static' : 'content-static';
  const variant = base => stem(base) + (entityId % 3 ? '_v' + (entityId % 3 + 1) : '');
  if (key === 'pine_tree' || (['palm_tree', 'sakura_tree', 'bamboo_grove'].includes(key) && files.has(glb(variant(key))))) id = variant(key);
  else if (['oak_tree', 'palm_tree', 'sakura_tree', 'bamboo_grove'].includes(key)) id = variant(entityId % 4 === 0 ? 'birch_tree' : 'oak_tree');
  else if (['gold_mine', 'stone_mine', 'berry_bush', 'rich_gold_mine', 'rich_stone_mine'].includes(key)) id = stem(key.replace(/^rich_/, ''));
  else if (['trade_cart', 'steppe_camp_wagon'].includes(key)) {
    const cart = stem('ox_cart', style);
    id = style && files.has(glb(cart)) ? cart : 'v2_cart'; category = 'rolling-cart';
  } else if (key === 'town_center' && style) id += '_dark';
  if (files.has(glb(id))) return picked(category, glb(id));
  const nature = 'models/nature/' + key + '.glb';
  if (files.has(nature)) return picked('legacy-nature', nature);
  if (placeholder.has(def.id)) return picked('building-placeholder', null);
  if (style) {
    const role = roleKey(key, style), final = style === 'steppe_nomad' ? 'v2_steppe_mangudai_steppe_nomad' : 'v2_knight_west_europe';
    for (const fallback of [stem(role, style), stem(role, 'west_europe'), final]) if (files.has(vat(fallback))) return baked('borrowed-role', fallback);
  }
  return picked('missing', null);
}
const uniqueIds = c => [c.uniqueUnitId, c.uniqueBuildingId, ...(c.extraUniqueUnitIds ?? []), ...(c.extraUniqueBuildingIds ?? [])];
function roster(civ, desktopRules) {
  const defs = desktopRules ? entities : overlay(frozen.entities, []);
  const plan = desktopRules ? mechanics.civilizations[civ.id] : null;
  const rules = plan?.mechanics ?? {};
  const owned = new Set((desktopRules ? [...nations.values()] : frozen.civilizations).flatMap(uniqueIds));
  const foreign = Object.entries(desktopRules ? mechanics.civilizations : {}).filter(([k]) => k !== civ.id).flatMap(([, p]) => p.exclusiveEntities ?? []);
  const blocked = new Set([...foreign, ...civ.disabledEntityIds, ...(plan?.disabledEntities ?? [])]);
  const allowed = e => !blocked.has(e.id) && (!owned.has(e.id) || uniqueIds(civ).includes(e.id));
  // A conditional training building and its product must coexist in at least one legal branch.
  const stages = (rules.ageBranch?.transitions ?? []).map(stage => stage.choices.map(c => c.unlockEntityDefIds));
  const compatible = (site, unit) => stages.every(choices => {
    const conditional = [site, unit].filter(id => choices.some(unlocks => unlocks.includes(id)));
    return choices.some(unlocks => conditional.every(id => unlocks.includes(id)));
  });
  const sites = [...defs.values()].filter(e => e.kind === 'building' && e.cost && !e.isTradeWaystation && !e.tags.includes('age_landmark') && allowed(e));
  const routes = new Map(), add = (id, path) => {
    if (!defs.has(id)) throw new Error('Unknown candidate ' + id + ' via ' + path);
    if (!routes.has(id)) routes.set(id, new Set());
    routes.get(id).add(path);
  };
  for (const row of civ.startingUnits) add(row.defId, 'opening');
  add('town_center', 'opening'); add('king', 'regicide');
  for (const site of sites) {
    add(site.id, 'build');
    const units = site.production?.trainableIds ?? [];
    for (const raw of [...units, ...(site.tags.includes('castle') ? [civ.uniqueUnitId] : [])]) {
      const id = civ.replacesEntities[raw] ?? raw, unit = defs.get(id);
      if (unit && allowed(unit) && compatible(site.id,id) && !(desktopRules && id === residents.residentDefId && site.tags.includes('town_center'))) {
        add(id, 'train:' + site.id);
      }
    }
  }
  if (desktopRules) {
    add(residents.residentDefId, 'resident-birth'); add(residents.militiaDefId, 'resident-levy');
    for (const offer of rules.mercenary?.pool ?? []) for (const u of offer.units) add(u.unitDefId, 'hire:' + offer.id);
    for (const p of rules.herd?.pastures ?? []) add(p.livestockDefId, 'pasture:' + p.pastureDefId);
    for (const p of rules.packable?.recipes ?? []) add(p.wagonDefId, 'pack:' + p.buildingDefId);
    if (rules.capture) add(rules.capture.laborerDefId, 'capture-conversion');
    if (rules.district) add(rules.district.unitDefId, 'district-levy');
    for (const recipe of rules.refit?.recipes ?? []) add(recipe.toDefId, 'refit:' + recipe.fromDefId);
  }
  if (!rules.ageProgress && !rules.stagedBuilding) for (const b of frozen.ageBranches) {
    if (b.landmarkBuildingId && !civ.disabledEntityIds.includes(b.landmarkBuildingId)) add(b.landmarkBuildingId, 'advance:' + b.id);
    for (const grant of b.grantUnits ?? []) add(grant.defId, 'advance-grant:' + b.id);
  }
  return routes;
}

const report = {
  revision, packIds: [...frozen.packIds, desktop.id], runtime: baselineIndex?.root ?? installed,
  runtimeIndex: values['runtime-index'] ?? null, overlay: values.overlay ?? null, checkout, approvedRoot: values['approved-root'] ?? null,
  definitions: entities.size, registered: registered.size, retiredSaveAliases: legacy, nations: {}, maps: {}, classicLandmarks: {}, classicOasis: [], ticket: [], findings: []
};
const actorsSource = read('crates/empire-render/src/actors.rs').replaceAll('\r\n','\n');
const lookupSource = actorsSource.slice(actorsSource.indexOf('fn unit_model('), actorsSource.indexOf('/// A VAT unit look'));
report.rendererLookupSha256 = createHash('sha256').update(lookupSource).digest('hex');
if (report.rendererLookupSha256 !== 'c9b7b9d07c73a991a9514d82f5495ec04377bf7dda10a78d06f12310d34dc73d') {
  console.warn('actors.rs lookup differs from the TASK-285 baseline; check resolver precedence before interpreting fallback diagnoses.');
}
function row(def, style, routes) {
  const liveLook = look(def, style, live), checkoutLook = look(def, style, local);
  const key = def.id, isUnit = def.kind === 'unit', active = liveLook.kind;
  // Use the semantic key actually requested by the renderer. Timber trees/mines, rolling
  // camps, and purposefully shared civilian shapes aren't eight separate missing models.
  let id = stem(key, style), animated = isUnit;
  if (def.id === 'town_center') id += '_dark';
  const trueModelForMapping = ({ steppe_herd_horse: 'v2_wild_horse' })[key];
  const exact = asset(id, animated);
  const accepted = ['content-static', 'content-vat', 'neutral-vat', 'rolling-cart'].includes(active) && !liveLook.missingParts?.length;
  let diagnosis;
  if (liveLook.missingParts?.length) diagnosis = 'broken-vat-install';
  else if (exact.missing.length === 0) diagnosis = 'dedicated';
  else if (trueModelForMapping && asset(trueModelForMapping, true).source.complete) diagnosis = 'mapping-only';
  else if (accepted) diagnosis = 'intentional-shared-visual';
  else if (exact.source.complete || exact.approvedSource?.complete) diagnosis = exact.status;
  else if (active === 'own-static' && isUnit) diagnosis = 'static-only';
  else diagnosis = exact.status;
  return {
    id: key, kind: def.kind, visualAssetKey: def.visualAssetKey, routes: sorted(routes), live: liveLook, checkout: checkoutLook,
    target: exact, diagnosis, ...(trueModelForMapping ? { existingSemanticModel: trueModelForMapping } : {})
  };
}
for (const civ of nations.values()) {
  const routes = roster(civ, true);
  const rows = [...routes].sort(([a], [b]) => a.localeCompare(b)).map(([id, via]) => row(entities.get(id), civ.archStyle, via));
  report.nations[civ.id] = { style: civ.archStyle, rows };
  for (const r of rows) if (!['dedicated', 'intentional-shared-visual'].includes(r.diagnosis)) {
    report.findings.push({ scope: civ.id, id: r.id, diagnosis: r.diagnosis, actual: r.live.path ?? r.live.kind, requested: r.target.id });
  }
  report.classicLandmarks[civ.id] = frozen.ageBranches.filter(b => b.landmarkBuildingId && !civ.disabledEntityIds.includes(b.landmarkBuildingId))
    .map(b => ({ id: b.landmarkBuildingId, desktopAvailable: routes.has(b.landmarkBuildingId), target: asset(stem(b.landmarkBuildingId, civ.archStyle)) }));
  if (civ.archStyle === 'desert_oasis') {
    const classic = roster(frozen.civilizations.find(c => c.id === civ.id), false);
    for (const [id, via] of classic) if ([...via].some(r => r.startsWith('train:'))) {
      const wanted = asset(stem(id, civ.archStyle), true);
      if (wanted.missing.length) report.classicOasis.push({
        id, classicRoutes: sorted(via), desktopRoutes: sorted(routes.get(id) ?? []),
        disabledInDesktop: mechanics.civilizations[civ.id].disabledEntities.includes(id), current: look(entities.get(id), civ.archStyle, live), target: wanted
      });
    }
  }
}
const standard = read('crates/empire-sim/src/mapgen/resources.rs').match(/const STANDARD:[^=]*= \[([\s\S]*?)\];/)[1];
const startResources = sorted([...standard.matchAll(/patch\("([^"]+)"/g)].flatMap(m => m[1] === 'wood' ? ['oak_tree', 'pine_tree'] : [m[1]]));
const propSource = read('crates/empire-render/src/battlefield/terrain_props.rs');
const propKeys = new Map([...propSource.matchAll(/Prop::(\w+) => "([^"]+)"/g)].map(m => m.slice(1, 3)));
function propsForMap({ id, regions, lines }) {
  const legacy = propSource.split('match field.document.template_id.as_str()')[1];
  if (!legacy) {
    // The current renderer also dispatches on landforms, not just the
    // biome's name. These are candidates, not proof of a spawn at any seed.
    const shapes = new Set([...regions, ...lines].map(part => part.kind));
    const props = new Set();
    const authored = propSource.match(/let authored = matches!\(biome,([^;]+)\);/)?.[1];
    if (!authored) throw new Error('Unrecognized terrain_props::spawn dispatch');
    if (authored.includes('"' + id + '"')) {
      props.add('EdgeShrub').add('TallGrass');
      if (shapes.has('plateau') || shapes.has('ridge')) props.add('Rock').add('Cliff');
    }
    if (shapes.has('lake') || shapes.has('river')) {
      props.add('Reed').add('Pebbles').add('Rock').add('Cliff').add('EdgeShrub').add('TallGrass');
    }
    if (id === 'golden_basin_highlands') props.add('GoldVein');
    return sorted([...props].map(key => propKeys.get(key)));
  }
  const match = legacy.split('_ => return')[0];
  const arms = [...match.matchAll(/"(\w+)" => (?:\{([^}]+)\}|([^,]+)),?/g)];
  const arm = arms.find(m => m[1] === id);
  const groups = [...(arm?.[2] ?? arm?.[3] ?? '').matchAll(/ground\.(\w+)\(\)/g)].map(m => m[1]);
  return sorted(groups.flatMap(method => {
    const body = propSource.split('fn ' + method + '(&mut self)')[1].split('\n    fn ')[0].split('\npub(super) fn spawn')[0];
    return [...body.matchAll(/(?:self\.put\(Prop::|prop: Prop::)(\w+)/g)].map(m => propKeys.get(m[1]));
  }));
}
for (const map of BASE_MAP_SKELETONS) {
  const routes = new Map(startResources.map(key => [key, ['opening-resources']]));
  for (const site of map.sites) for (const item of site.contents) {
    if (!routes.has(item.defId)) routes.set(item.defId, []);
    routes.get(item.defId).push('site:' + site.id);
  }
  const props = propsForMap(map).flatMap(key => ['', '_v2', '_v3'].map(suffix => {
    const id = stem(key) + suffix;
    const target = asset(id);
    return { id, target, live: live.has(glb(id)) ? glb(id) : glb(stem(key)), fallbackAvailable: live.has(glb(stem(key))) };
  }));
  const rows = [...routes].sort(([a], [b]) => a.localeCompare(b)).map(([id, via]) => {
    const def = entities.get(id);
    // All 12 residues are needed to exercise the intersecting mod-3 tree variant and mod-4 species rules.
    const visuals = sorted(Array.from({ length: 12 }, (_, n) => look(def, null, live, n)).map(l => l.path ?? l.kind));
    return { id, routes: via, visuals };
  });
  report.maps[map.id] = { rows, props };
}
// Skeletons bypass mapgen/ecology.rs. A desert predator, deep-sea shoal or roadside
// waystation in the generic map catalogue is not evidence of a launch-map spawn.
report.resourceCatalogue = [...entities.values()].filter(def =>
  ['gaia', 'resource'].includes(def.kind) || def.isTradeWaystation || def.tags.includes('neutral_market')
).map(def => {
  const launchMaps = Object.entries(report.maps).filter(([, map]) => map.rows.some(r => r.id === def.id)).map(([id]) => id);
  const possibleVisuals = sorted(Array.from({ length: 12 }, (_, id) => look(def, null, live, id)).map(l => l.path ?? l.kind));
  const alternatives = def.isTradeWaystation ? [...nations.values()].map(c => stem(def.id, c.archStyle))
    .filter(id => sources(id, false).complete && live.has(glb(id))) : [];
  return { id: def.id, launchMaps, live: look(def, null, live), possibleVisuals, authoredAlternatives: alternatives };
});
// Mechanism states are specific art contracts, not additional unit or building definitions.
report.mechanismStates = [];
for (const [civ, plan] of Object.entries(mechanics.civilizations)) {
  const style = nations.get(civ).archStyle;
  const rule = plan.mechanics.stagedBuilding;
  if (rule) for (let i = 0; i <= rule.stages.length; i++) {
    report.mechanismStates.push({ scope: civ, kind: 'stage', target: asset(stem(rule.buildingDefId, style) + '_stage' + (i + 1)) });
  }
  if (plan.mechanics.capture) report.mechanismStates.push({ scope: civ, kind: 'captive-state', target: asset('v2_captive', true) });
  if (plan.mechanics.chain) report.mechanismStates.push({ scope: civ, kind: 'cold', target: asset(stem(plan.mechanics.chain.foundryDefId, style) + '_cold') });
}
const required = [
  ...['sacred_site', 'relic', 'neutral_market'].map(id => ({ id, animated: false })),
  ...['shore_fish', 'deep_fish', 'desert_lion'].map(id => ({ id, animated: true })),
  ...['layered_cliff_straight_v2', 'layered_cliff_straight_v3'].map(id => ({ id, prop: 'layered_cliff_straight' })),
  ...['stable', 'market'].map(id => ({ id, style: 'nordic_viking' })),
  ...['mangonel', 'trebuchet', 'springald', 'bombard_cannon'].map(id => ({ id, style: 'desert_oasis', animated: true })),
];
for (const item of required) {
  const def = entities.get(item.id), wanted = asset(stem(item.id, item.style), item.animated);
  const via = Object.entries(report.maps).filter(([, m]) => m.rows.some(r => r.id === item.id) || m.props.some(p => p.id === wanted.id)).map(([id]) => id);
  const current = item.prop ? { kind: live.has(glb(wanted.id)) ? 'own-static' : 'base-variant', path: live.has(glb(wanted.id)) ? glb(wanted.id) : glb(stem(item.prop)) } : look(def, item.style, live);
  report.ticket.push({
    entity: item.id, maps: via, style: item.style ?? null, live: current, target: wanted,
    ...(item.style ? { desktopRoutes: Object.values(report.nations).find(c => c.style === item.style).rows.find(r => r.id === item.id)?.routes ?? [] } : {}),
    ...(['deep_fish', 'desert_lion'].includes(item.id) ? { route: 'template ecology: ' + (item.id === 'deep_fish' ? 'deep-water habitat' : 'desert biome predator') } : {})
  });
}
mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
console.log('Desktop ' + report.definitions + ' definitions; ' + Object.keys(report.nations).length + ' civilisations; ' + Object.keys(report.maps).length + ' launch skeletons.');
for (const [civ, data] of Object.entries(report.nations)) console.log(civ + ' ' + data.rows.length + ': ' + report.findings.filter(r => r.scope === civ).map(r => r.id + ' [' + r.diagnosis + ']').join(', '));
console.log('Classic train candidates missing dedicated Oasis VAT from selected deployment: ' + report.classicOasis.map(r => r.id).sort().join(', '));
console.log('TASK-285:\n' + report.ticket.map(r => r.target.id + ' ' + r.target.status + ' -> ' + (r.live.path ?? r.live.kind)).join('\n'));
console.log(output);
if (values['require-ticket']) {
  const failures = report.ticket.filter(({ target, live: look }) => !target.registered || !target.source.complete ||
    target.missing.length || look.missingParts?.length || look.path !== (target.animated ? vat(target.id) : glb(target.id)));
  if (failures.length) {
    console.error('Required source / registration / selected deployment path incomplete: ' + failures.map(r => r.target.id).join(', '));
    process.exitCode = 1;
  }
}

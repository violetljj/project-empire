import type { ModelAssetEntry } from '@empire/contracts';

const unitClips = ['idle', 'walk', 'attack', 'death'];
const archStyles = [
  'west_europe', 'steppe_nomad', 'east_asia', 'desert_oasis',
  'nordic_viking', 'byzantine_med', 'meso_sun',
] as const;

function building(
  id: string, logicalKey: string, tiles: number, age?: ModelAssetEntry['age'],
  expectsTeamColor = true, folder = 'buildings',
): ModelAssetEntry {
  return {
    id, logicalKey, url: `/assets/models/${folder}/${id}.glb`,
    archStyle: archStyles.find(style => id.includes('_' + style + '_')) ?? 'generic',
    age, category: [
      'town_center', 'castle', 'wonder', 'neutral_market',
      'chapter_house', 'ovoo_pasture', 'imperial_academy', 'caravanserai_palace',
      'mead_hall', 'aqueduct_cistern', 'sun_pyramid', 'steam_foundry',
    ].includes(logicalKey) ? 'building_landmark' : 'building_standard',
    footprintTiles: [tiles, tiles], expectsTeamColor, scale: 1,
    expectedAnimations: logicalKey === 'mill' ? ['idle'] : [],
  };
}

function unit(
  id: string, mounted = false, archStyle: ModelAssetEntry['archStyle'] = 'generic',
  age?: ModelAssetEntry['age'], extraClips: string[] = [],
): ModelAssetEntry {
  const size = mounted ? 1.4 : 0.9;
  return {
    id, logicalKey: id, url: `/assets/models/units/${id}.glb`, archStyle, age,
    category: mounted ? 'cavalry_siege' : 'infantry', footprintTiles: [size, size],
    expectsTeamColor: true, scale: 1,
    expectedAnimations: [...unitClips, ...extraClips],
  };
}

function resource(id: string, size: number, expectedAnimations: string[] = [], folder = 'nature'): ModelAssetEntry {
  return {
    id, logicalKey: id, url: `/assets/models/${folder}/${id}.glb`, archStyle: 'generic',
    category: 'resource', footprintTiles: [size, size], expectsTeamColor: false,
    expectedAnimations, scale: 1,
  };
}

export const terrainIds = ['grass', 'dirt_path', 'cliff_rock', 'shallow_sand', 'meadow_flowers', 'snow'];

// Keep model metadata, recipe ownership and full-build ordering in one catalogue.
function from(generator: string, ...models: ModelAssetEntry[]) {
  return models.map(model => ({ generator, model }));
}

export const catalogue = [
  ...from('gen_royal.py', building('town_center_west_europe_dark', 'town_center', 4, 'dark')),
  ...from('gen_wave3_houses.py',
    building('house_west_europe_dark', 'house', 2, 'dark'),
    building('house_west_europe_feudal', 'house', 2, 'feudal')),
  ...from('gen_wave3_camps.py',
    building('lumber_camp_dark', 'lumber_camp', 2, 'dark'),
    building('mining_camp_dark', 'mining_camp', 2, 'dark')),
  ...from('gen_wave3_mill.py', building('mill_dark', 'mill', 2, 'dark')),
  ...from('gen_wave3_yards.py',
    building('barracks_west_europe_dark', 'barracks', 3, 'dark'),
    building('archery_range_west_europe_feudal', 'archery_range', 3, 'feudal')),
  ...from('gen_wave3_stable.py', building('stable_west_europe_feudal', 'stable', 3, 'feudal')),
  ...from('gen_wave6_barracks_palisade.py',
    building('barracks_west_europe_feudal', 'barracks', 3, 'feudal'),
    building('palisade_wall', 'palisade_wall', 1)),
  ...from('gen_wave2_forts.py',
    building('stone_gate', 'stone_gate', 1, 'feudal'), building('stone_wall', 'stone_wall', 1),
    building('watch_tower_feudal', 'watch_tower', 1, 'feudal')),
  ...from('gen_wave2_timber.py',
    building('palisade_gate', 'palisade_gate', 1, 'dark'), building('outpost', 'outpost', 1, 'dark')),
  ...from('gen_caravanserai.py', building('neutral_market', 'neutral_market', 2, 'dark', false)),
  ...from('gen_wave6_royal_ages.py', ...(['feudal', 'castle', 'imperial'] as const).map(age =>
    building('town_center_west_europe_' + age, 'town_center', 4, age))),
  ...from('gen_wave4_workshops.py',
    building('blacksmith_west_europe_feudal', 'blacksmith', 3, 'feudal'),
    building('siege_workshop_west_europe_castle', 'siege_workshop', 3, 'castle')),
  ...from('gen_wave4_civic.py',
    building('market_west_europe_feudal', 'market', 3, 'feudal'),
    building('monastery_west_europe_castle', 'monastery', 3, 'castle')),
  ...from('gen_royal.py', building('castle_west_europe_castle', 'castle', 4, 'castle')),
  ...from('gen_wave5_college.py', building('university_west_europe_castle', 'university', 3, 'castle')),
  ...from('gen_wave6_royal_ages.py',
    building('wonder_west_europe_imperial', 'wonder', 4, 'imperial')),
  ...archStyles.filter(style => style !== 'west_europe').flatMap(style => {
    const town = ({
      steppe_nomad: 'gen_wave5_eastern.py',
      east_asia: 'gen_wave5_eastern.py',
      desert_oasis: 'gen_wave5_southern.py',
      nordic_viking: 'gen_wave5_highlands.py',
      byzantine_med: 'gen_wave5_southern.py',
      meso_sun: 'gen_wave5_highlands.py',
    } as const)[style];
    return [...from(town, building(`town_center_${style}_dark`, 'town_center', 4, 'dark')),
      ...from('gen_wave6_civ_houses.py', building(`house_${style}_dark`, 'house', 2, 'dark'))];
  }),
  ...from('gen_wave4_farm.py', building('farm', 'farm', 3, 'dark', false)),
  ...from('gen_wave6_world_props.py', building('prop_bridge_wood', 'prop_bridge_wood', 2, undefined, false, 'props')),
  ...from('gen_wave7_core_remaster.py', unit('villager', false, 'generic', undefined, ['gather', 'build']),
    unit('archer'), unit('knight', true)),
  ...from('gen_wave3_starters.py', unit('militia'), unit('scout_cavalry', true)),
  ...from('gen_wave2_figures.py', unit('spearman'),
    {...unit('king', false, 'generic', 'dark'), footprintTiles: [0.6, 0.6]}),
  ...from('gen_trade_cart.py', {...unit('trade_cart', true, 'generic', 'feudal'), footprintTiles: [0.72, 0.72], scale: 1.85}),
  ...from('gen_wave5_engines.py', unit('battering_ram', true),
    unit('mangonel', true, 'generic', undefined, ['pack', 'unpack', 'fire'])),
  ...from('gen_wave6_trebuchet.py',
    {...unit('trebuchet', true, 'generic', 'imperial', ['pack', 'unpack', 'fire']), footprintTiles: [1.5, 1.5]}),
  ...from('gen_wave5_carriages.py',
    {...unit('springald', true, 'generic', 'castle'), footprintTiles: [0.84, 0.84]},
    {...unit('bombard_cannon', true, 'generic', 'imperial'), footprintTiles: [0.96, 0.96]}),
  ...from('gen_wave5_monk.py', unit('monk')),
  ...from('gen_wave6_foot_elites.py', unit('skirmisher')),
  ...from('gen_wave6_mounted_elites.py', unit('cavalry_archer', true), unit('templar_paladin', true, 'west_europe', 'castle'),
    unit('steppe_mangudai', true, 'steppe_nomad', 'castle')),
  ...from('gen_wave6_foot_elites.py', unit('repeater_crossbowman', false, 'east_asia', 'castle')),
  ...from('gen_wave6_mounted_elites.py', unit('imperial_camel', true, 'desert_oasis', 'castle')),
  ...from('gen_wave6_foot_elites.py', unit('frost_berserker', false, 'nordic_viking', 'castle')),
  ...from('gen_wave6_mounted_elites.py', unit('cataphract', true, 'byzantine_med', 'castle')),
  ...from('gen_wave6_foot_elites.py', unit('jaguar_warrior', false, 'meso_sun', 'castle'),
    unit('hand_cannoneer_guard', false, 'west_europe', 'castle')),
  ...from('gen_wave7_core_remaster.py', resource('pine_tree', 1.4), resource('gold_mine', 1.2), resource('stone_mine', 1.2),
    resource('oak_tree', 1.4), resource('sheep', 1, ['idle', 'walk']), resource('deer', 1, ['idle', 'walk']),
    resource('berry_bush', 1.2)),
  ...from('gen_wave6_world_props.py', resource('relic', .9)),
  ...from('gen_wave4_plants.py', resource('palm_tree', 1.4)),
  ...from('gen_sacred_site.py', resource('sacred_site', 1.6)),
  ...from('gen_wave6_world_props.py', resource('prop_rock_cluster', 1.4, [], 'props'), resource('prop_flowers_grass', 1, [], 'props')),
  ...from('gen_living_props.py', resource('prop_tree_stump', 1, [], 'props'),
    resource('prop_scaffold_frame', 2, [], 'props'),
    ...['wood', 'gold', 'stone', 'food'].map(kind => resource('prop_carry_' + kind, .6, [], 'props'))),
  ...from('gen_m8b_generic_pack.py',
    building('granary', 'granary', 2, 'feudal'),
    building('guild_hall', 'guild_hall', 3, 'feudal'),
    building('arsenal', 'arsenal', 3, 'castle'),
    building('keep_tower', 'keep_tower', 2, 'castle'),
    unit('heavy_crossbowman', false, 'generic', 'castle'),
    unit('camel_rider', true, 'generic', 'castle'),
    unit('hand_cannoneer', false, 'generic', 'imperial'),
    unit('petard', false, 'generic', 'castle'),
    unit('eagle_scout', false, 'meso_sun', 'dark'),
    unit('nomad_horse_archer', true, 'steppe_nomad', 'feudal')),
  ...from('gen_m8b_civ_landmarks.py',
    building('chapter_house', 'chapter_house', 3, 'feudal'),
    building('ovoo_pasture', 'ovoo_pasture', 2, 'dark'),
    building('imperial_academy', 'imperial_academy', 3, 'feudal'),
    building('caravanserai_palace', 'caravanserai_palace', 3, 'feudal'),
    building('mead_hall', 'mead_hall', 3, 'feudal'),
    building('aqueduct_cistern', 'aqueduct_cistern', 2, 'dark'),
    building('sun_pyramid', 'sun_pyramid', 3, 'feudal'),
    building('steam_foundry', 'steam_foundry', 3, 'feudal')),
];

const groupIds = (match: (m: ModelAssetEntry) => boolean) => catalogue.filter(r => match(r.model)).map(r => r.model.id);
export const groups = new Map<string, string[]>([
  ...['nature', 'buildings', 'units', 'props'].map((folder): [string, string[]] =>
    ['group:'+folder, groupIds(m => m.url.startsWith('/assets/models/'+folder+'/'))]),
  ['group:siege', groupIds(m => ['battering_ram', 'mangonel', 'trebuchet', 'springald', 'bombard_cannon'].includes(m.id))],
  ['group:civs', groupIds(m => ['town_center', 'house'].includes(m.logicalKey))],
  ['group:textures', terrainIds],
]);

export function selectAssets(terms: string[]) {
  const ids = new Set<string>();
  for (const term of terms) {
    const found = groups.get(term) ?? [
      ...catalogue.filter(r => r.model.id === term || r.model.logicalKey === term).map(r => r.model.id),
      ...terrainIds.filter(id => id === term),
    ];
    if (!found.length) throw new Error('Unknown asset or group: ' + term + '. Use --list to see available IDs.');
    for (const id of found) ids.add(id);
  }
  return {
    recipes: catalogue.filter(r => !terms.length || ids.has(r.model.id)),
    textures: terrainIds.filter(id => !terms.length || ids.has(id)),
  };
}

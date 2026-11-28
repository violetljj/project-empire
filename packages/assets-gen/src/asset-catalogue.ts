import type { ModelAssetEntry } from '@empire/contracts';
import { mapPropGenerator, mapPropSpecs } from './map-landmark-props.js';

const unitClips = ['idle', 'walk', 'attack', 'death'];
const archStyles = [
  'west_europe', 'steppe_nomad', 'east_asia', 'desert_oasis',
  'nordic_viking', 'byzantine_med', 'meso_sun', 'ironforge_guild',
] as const;

const legacyExoticStyles = [
  'steppe_nomad', 'east_asia', 'desert_oasis',
  'nordic_viking', 'byzantine_med', 'meso_sun',
] as const;

const MONUMENT_IDS = new Set([
  'wonder_west_europe_imperial',
  'wonder_steppe_nomad_imperial',
  'wonder_east_asia_imperial',
  'wonder_desert_oasis_imperial',
  'wonder_nordic_viking_imperial',
  'wonder_byzantine_med_imperial',
  'wonder_meso_sun_imperial',
  'wonder_ironforge_guild_imperial',
  'town_center_west_europe_imperial',
  'landmark_imperial_eco',
  'landmark_imperial_mil',
]);

const LANDMARK_KEYS = new Set([
  'town_center', 'castle', 'wonder', 'neutral_market', 'trade_waystation', 'dock',
  'chapter_house', 'ovoo_pasture', 'imperial_academy', 'caravanserai_palace',
  'mead_hall', 'aqueduct_cistern', 'sun_pyramid', 'steam_foundry',
  'landmark_feudal_eco', 'landmark_feudal_mil',
  'landmark_castle_eco', 'landmark_castle_mil',
  'landmark_imperial_eco', 'landmark_imperial_mil',
]);

const HERO_ELITE_IDS = new Set([
  'king', 'trebuchet', 'bombard_cannon', 'cannon_galleon', 'treasure_junk', 'dromon_fire_ship',
  'templar_paladin', 'steppe_mangudai', 'repeater_crossbowman', 'imperial_camel',
  'frost_berserker', 'cataphract', 'jaguar_warrior', 'hand_cannoneer_guard', 'royal_longbowman',
]);

function building(
  id: string, logicalKey: string, tiles: number | [number, number], age?: ModelAssetEntry['age'],
  expectsTeamColor = true, folder = 'buildings',
): ModelAssetEntry {
  const footprintTiles: [number, number] = Array.isArray(tiles) ? tiles : [tiles, tiles];
  const category: ModelAssetEntry['category'] = MONUMENT_IDS.has(id)
    ? 'building_monument'
    : LANDMARK_KEYS.has(logicalKey)
      ? 'building_landmark'
      : 'building_standard';
  return {
    id, logicalKey, url: `/assets/models/${folder}/${id}.glb`,
    archStyle: archStyles.find(style => id.includes('_' + style + '_')) ?? 'generic',
    age, category, footprintTiles, expectsTeamColor, scale: 1,
    expectedAnimations: logicalKey === 'mill' ? ['idle'] : [],
  };
}

function unit(
  id: string, mounted = false, archStyle: ModelAssetEntry['archStyle'] = 'generic',
  age?: ModelAssetEntry['age'], extraClips: string[] = [],
): ModelAssetEntry {
  const size = mounted ? 1.4 : 0.9;
  const category: ModelAssetEntry['category'] = HERO_ELITE_IDS.has(id)
    ? 'hero_elite'
    : mounted
      ? 'cavalry_siege'
      : 'infantry';
  return {
    id, logicalKey: id, url: `/assets/models/units/${id}.glb`, archStyle, age,
    category, footprintTiles: [size, size],
    expectsTeamColor: true, scale: 1,
    expectedAnimations: [...unitClips, ...extraClips],
  };
}

function resource(
  id: string, size: number | [number, number], expectedAnimations: string[] = [], folder = 'nature', logicalKey = id,
): ModelAssetEntry {
  return {
    id, logicalKey, url: `/assets/models/${folder}/${id}.glb`, archStyle: 'generic',
    category: 'resource', footprintTiles: typeof size === 'number' ? [size, size] : size, expectsTeamColor: false,
    expectedAnimations, scale: 1,
  };
}

function beast(id: string, width: number, length: number): ModelAssetEntry {
  return { ...resource(id, width, unitClips), category: 'infantry', footprintTiles: [width, length] };
}

function ship(id: string, width: number, length: number, archStyle?: ModelAssetEntry['archStyle'],
  age?: ModelAssetEntry['age']): ModelAssetEntry {
  return { ...unit(id, true, archStyle, age), footprintTiles: [width, length] };
}

function civCastleBuilding(id: string, tiles: number, archStyle: ModelAssetEntry['archStyle']): ModelAssetEntry {
  return { ...building(id, id, tiles, 'castle'), archStyle };
}

export const terrainIds = ['grass', 'dirt_path', 'cliff_rock', 'shallow_sand', 'meadow_flowers', 'snow'];
export const culturalGenerator = 'gen_m11_cultural.py';
export const rosterGenerator = 'gen_m11w3_roster.py';
export const culturalArchitectureGenerator = 'gen_m24_cultural_arch.py';

// Keep model metadata, recipe ownership and full-build ordering in one catalogue.
function from(generator: string, ...models: ModelAssetEntry[]) {
  return models.map(model => ({ generator, model }));
}

export const catalogue = [
  ...from('gen_m15_town_centers.py',
    building('town_center_west_europe_dark', 'town_center', 4, 'dark'),
    ...(['feudal', 'castle', 'imperial'] as const).map(age =>
      building('town_center_west_europe_' + age, 'town_center', 4, age))),
  ...from('gen_wave3_houses.py',
    building('house_west_europe_dark', 'house', 2, 'dark')),
  ...from('gen_m15_core_buildings.py',
    building('house_west_europe_feudal', 'house', 2, 'feudal'),
    building('house_west_europe_castle', 'house', 2, 'castle'),
    building('barracks_west_europe_feudal', 'barracks', 3, 'feudal'),
    building('barracks_west_europe_castle', 'barracks', 3, 'castle'),
    building('stone_gate', 'stone_gate', 1, 'feudal'),
    building('stone_wall', 'stone_wall', 1),
    building('watch_tower_feudal', 'watch_tower', 1, 'feudal')),
  ...from('gen_wave3_camps.py',
    building('lumber_camp_dark', 'lumber_camp', 2, 'dark'),
    building('mining_camp_dark', 'mining_camp', 2, 'dark')),
  ...from('gen_wave3_mill.py', building('mill_dark', 'mill', 2, 'dark')),
  ...from('gen_wave3_yards.py',
    building('barracks_west_europe_dark', 'barracks', 3, 'dark'),
    building('archery_range_west_europe_feudal', 'archery_range', 3, 'feudal')),
  ...from('gen_wave3_stable.py', building('stable_west_europe_feudal', 'stable', 3, 'feudal')),
  ...from('gen_wave6_barracks_palisade.py',
    building('palisade_wall', 'palisade_wall', 1)),
  ...from('gen_wave2_timber.py',
    building('palisade_gate', 'palisade_gate', 1, 'dark'), building('outpost', 'outpost', 1, 'dark')),
  ...from('gen_caravanserai.py', building('neutral_market', 'neutral_market', 2, 'dark', false)),
  ...from('gen_wave4_workshops.py',
    building('blacksmith_west_europe_feudal', 'blacksmith', 3, 'feudal'),
    building('siege_workshop_west_europe_castle', 'siege_workshop', 3, 'castle')),
  ...from('gen_wave4_civic.py',
    building('market_west_europe_feudal', 'market', 3, 'feudal'),
    building('monastery_west_europe_castle', 'monastery', 3, 'castle')),
  ...from('gen_m15_civ_castles.py',
    ...archStyles.map(style => building(`castle_${style}_castle`, 'castle', 5, 'castle'))),
  ...from('gen_wave5_college.py', building('university_west_europe_castle', 'university', 3, 'castle')),
  ...from('gen_m15_wonders_west.py',
    building('wonder_west_europe_imperial', 'wonder', 7, 'imperial'),
    building('wonder_nordic_viking_imperial', 'wonder', 7, 'imperial'),
    building('wonder_byzantine_med_imperial', 'wonder', 7, 'imperial'),
    building('wonder_ironforge_guild_imperial', 'wonder', 7, 'imperial')),
  ...from('gen_m15_wonders_east.py',
    building('wonder_east_asia_imperial', 'wonder', 7, 'imperial'),
    building('wonder_steppe_nomad_imperial', 'wonder', 7, 'imperial'),
    building('wonder_desert_oasis_imperial', 'wonder', 7, 'imperial'),
    building('wonder_meso_sun_imperial', 'wonder', 7, 'imperial')),
  ...legacyExoticStyles.flatMap(style => {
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
  ...from('gen_m10_eastern_courts.py',
    building('town_center_steppe_nomad_castle', 'town_center', 4, 'castle'),
    building('town_center_east_asia_castle', 'town_center', 4, 'castle')),
  ...from('gen_m10_domed_courts.py',
    building('town_center_desert_oasis_castle', 'town_center', 4, 'castle'),
    building('town_center_byzantine_med_castle', 'town_center', 4, 'castle')),
  ...from('gen_m10_nordic_hall.py', building('town_center_nordic_viking_castle', 'town_center', 4, 'castle')),
  ...from('gen_m10_sun_court.py', building('town_center_meso_sun_castle', 'town_center', 4, 'castle')),
  ...from('gen_wave4_farm.py', building('farm', 'farm', 3, 'dark', false)),
  ...from('gen_wave6_world_props.py', building('prop_bridge_wood', 'prop_bridge_wood', 2, undefined, false, 'props')),
  ...from('gen_m15_highcraft_infantry.py',
    unit('villager', false, 'generic', undefined, ['gather', 'build']),
    {
      ...unit('villager_female', false, 'generic', undefined, ['gather', 'build']),
      url: '/assets/models/villager_female.glb',
    },
    unit('militia'),
    unit('spearman'),
    unit('archer'),
    unit('frost_berserker', false, 'nordic_viking', 'castle'),
    unit('repeater_crossbowman', false, 'east_asia', 'castle')),
  ...from('gen_m15_highcraft_infantry_w2.py',
    unit('shield_swordsman', false, 'generic', 'castle'),
    unit('halberdier', false, 'generic', 'imperial'),
    unit('skirmisher'),
    unit('heavy_crossbowman', false, 'generic', 'castle'),
    unit('hand_cannoneer', false, 'generic', 'imperial'),
    unit('hand_cannoneer_guard', false, 'ironforge_guild', 'castle'),
    unit('royal_longbowman', false, 'west_europe', 'castle')),
  ...from('gen_m15_highcraft_cavalry.py',
    unit('scout_cavalry', true),
    unit('knight', true),
    unit('templar_paladin', true, 'west_europe', 'castle'),
    unit('cataphract', true, 'byzantine_med', 'castle'),
    unit('steppe_mangudai', true, 'steppe_nomad', 'castle')),
  ...from('gen_m15_highcraft_cavalry_w2.py',
    unit('cavalry_archer', true),
    unit('nomad_horse_archer', true, 'steppe_nomad', 'feudal'),
    unit('hussar_raider', true, 'generic', 'imperial'),
    unit('camel_rider', true, 'generic', 'castle'),
    unit('imperial_camel', true, 'desert_oasis', 'castle')),
  ...from('gen_m21_units.py',
    unit('pavise_warden', false, 'generic', 'castle'),
    unit('field_pioneer', false, 'generic', 'castle'),
    unit('hospitaller_standard', false, 'generic', 'castle'),
    unit('carbine_dragoon', true, 'generic', 'imperial')),
  ...from('gen_wave2_figures.py',
    {...unit('king', false, 'generic', 'dark'), footprintTiles: [0.6, 0.6]}),
  ...from('gen_trade_cart.py', {...unit('trade_cart', true, 'generic', 'feudal'), footprintTiles: [0.72, 0.72], scale: 1.85}),
  ...from('gen_m15_siege_engines.py',
    unit('battering_ram', true),
    unit('mangonel', true, 'generic', undefined, ['pack', 'unpack', 'fire']),
    {...unit('trebuchet', true, 'generic', 'imperial', ['pack', 'unpack', 'fire']), footprintTiles: [1.5, 1.5]},
    {...unit('springald', true, 'generic', 'castle'), footprintTiles: [0.84, 0.84]},
    {...unit('bombard_cannon', true, 'generic', 'imperial'), footprintTiles: [0.96, 0.96]},
    {...unit('organ_gun', true, 'ironforge_guild', 'castle'), footprintTiles: [1.38, 1.62]}),
  ...from('gen_wave5_monk.py', unit('monk')),
  ...from('gen_wave6_foot_elites.py',
    unit('jaguar_warrior', false, 'meso_sun', 'castle')),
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
  ...from(mapPropGenerator, ...Array.from(mapPropSpecs, ([id, { footprint }]) => ({
    ...resource(id, footprint[0], [], 'props'), footprintTiles: footprint,
  }))),
  ...from('gen_m8b_generic_pack.py',
    building('granary', 'granary', 2, 'feudal'),
    building('guild_hall', 'guild_hall', 3, 'feudal'),
    building('arsenal', 'arsenal', 3, 'castle'),
    building('keep_tower', 'keep_tower', 2, 'castle'),
    unit('petard', false, 'generic', 'castle'),
    unit('eagle_scout', false, 'meso_sun', 'dark')),
  ...from('gen_m8b_civ_landmarks.py',
    building('chapter_house', 'chapter_house', 3, 'feudal'),
    building('ovoo_pasture', 'ovoo_pasture', 2, 'dark'),
    building('imperial_academy', 'imperial_academy', 3, 'feudal'),
    building('caravanserai_palace', 'caravanserai_palace', 3, 'feudal'),
    building('mead_hall', 'mead_hall', 3, 'feudal'),
    building('aqueduct_cistern', 'aqueduct_cistern', 2, 'dark'),
    building('sun_pyramid', 'sun_pyramid', 3, 'feudal'),
    { ...building('steam_foundry', 'steam_foundry', 3, 'feudal'), archStyle: 'ironforge_guild' }),
  // M9 TASK-071: Anti-copy-paste lightweight silhouette variants (share parent logicalKey)
  ...from('gen_m9_env_variants.py',
    resource('oak_tree_v2', 1.4, [], 'nature', 'oak_tree'),
    resource('oak_tree_v3', 1.4, [], 'nature', 'oak_tree'),
    resource('pine_tree_v2', 1.4, [], 'nature', 'pine_tree'),
    resource('pine_tree_v3', 1.4, [], 'nature', 'pine_tree'),
    resource('palm_tree_v2', 1.4, [], 'nature', 'palm_tree'),
    resource('gold_mine_v2', 1.2, [], 'nature', 'gold_mine'),
    resource('gold_mine_v3', 1.2, [], 'nature', 'gold_mine'),
    resource('stone_mine_v2', 1.2, [], 'nature', 'stone_mine'),
    resource('stone_mine_v3', 1.2, [], 'nature', 'stone_mine'),
    building('farm_v2', 'farm', 3, 'dark', false),
    building('house_west_europe_dark_v2', 'house', 2, 'dark')),
  // M10A TASK-076: 6 Physical Age-Up Landmarks
  ...from('gen_m10a_age_landmarks.py',
    building('landmark_feudal_eco', 'landmark_feudal_eco', 3, 'feudal'),
    building('landmark_feudal_mil', 'landmark_feudal_mil', 3, 'feudal'),
    building('landmark_castle_eco', 'landmark_castle_eco', 3, 'castle'),
    building('landmark_castle_mil', 'landmark_castle_mil', 3, 'castle'),
    building('landmark_imperial_eco', 'landmark_imperial_eco', 4, 'imperial'),
    building('landmark_imperial_mil', 'landmark_imperial_mil', 4, 'imperial')),
  // M10 TASK-077: Strategic Map Nodes & Fortification Modules
  ...from('gen_m10_strategic_and_forts.py',
    resource('rich_gold_mine', 1.4),
    resource('rich_stone_mine', 1.4),
    building('trade_waystation', 'trade_waystation', 2, 'dark', false),
    building('field_stakes', 'field_stakes', 1, 'feudal', false),
    resource('turret_boiling_oil', 1, [], 'props'),
    resource('turret_springald', 1, [], 'props'),
    resource('turret_cannon', 1, [], 'props')),
  ...from('gen_m11_wildlife_fish.py',
    beast('wild_boar', 0.95, 1.15), beast('gray_wolf', 0.85, 1.25),
    beast('brown_bear', 1.25, 1.55), beast('desert_lion', 1.05, 1.45),
    resource('shore_fish', 1.3), resource('deep_fish', 1.5)),
  ...from('gen_m11_naval.py',
    building('dock', 'dock', 3), building('harbor_fort', 'harbor_fort', 2),
    ship('fishing_boat', 1.1, 1.5), ship('transport_ship', 1.4, 2),
    ship('war_galley', 1.2, 2.2), ship('fire_ship', 1.2, 2.1),
    ship('demolition_raft', 1.15, 1.75), ship('cannon_galleon', 1.65, 2.65)),
  ...from(culturalGenerator,
    resource('bamboo_grove', 1.8), resource('sakura_tree', 2.1),
    resource('prop_chinese_archway', [2.4, .85], [], 'props'),
    resource('prop_torii_gate', [2.1, .65], [], 'props'),
    resource('prop_stone_lantern', .65, [], 'props'),
    resource('prop_desert_obelisk', .95, [], 'props'),
    resource('prop_nordic_runestone', [.95, .55], [], 'props'),
    resource('prop_bamboo_bridge', [2.8, 1.35], [], 'props')),
  ...from(rosterGenerator,
    building('war_camp', 'war_camp', 2, 'feudal'),
    building('treasury_vault', 'treasury_vault', 3, 'castle'),
    building('stone_bastion', 'stone_bastion', 3, 'imperial'),
    ship('viking_longboat', 1.25, 3.10, 'nordic_viking', 'feudal'),
    ship('treasure_junk', 1.85, 3.85, 'east_asia', 'imperial'),
    ship('mamluk_dhow', 1.20, 2.95, 'desert_oasis', 'castle'),
    ship('dromon_fire_ship', 1.35, 3.25, 'byzantine_med', 'castle'),
    civCastleBuilding('jousting_arena', 3, 'west_europe'),
    civCastleBuilding('khan_ger_fort', 3, 'steppe_nomad'),
    civCastleBuilding('pagoda_beacon', 2, 'east_asia'),
    civCastleBuilding('madrasa_dome', 3, 'desert_oasis'),
    civCastleBuilding('runestone_circle', 2, 'nordic_viking'),
    civCastleBuilding('theodosian_bastion', 3, 'byzantine_med'),
    civCastleBuilding('obsidian_forge', 2, 'meso_sun'),
    civCastleBuilding('iron_rail_depot', 3, 'ironforge_guild')),
  ...from('gen_m18_age_evolution.py',
    building('house_west_europe_imperial', 'house', 2, 'imperial'),
    building('barracks_west_europe_imperial', 'barracks', 3, 'imperial'),
    ...(['castle', 'imperial'] as const).flatMap(age => [
      building('archery_range_west_europe_' + age, 'archery_range', 3, age),
      building('stable_west_europe_' + age, 'stable', 3, age),
    ]),
    building('blacksmith_west_europe_imperial', 'blacksmith', 3, 'imperial'),
    building('market_west_europe_imperial', 'market', 3, 'imperial'),
    building('mill_castle', 'mill', 2, 'castle'),
    building('watch_tower_imperial', 'watch_tower', 1, 'imperial')),
  ...from('gen_m20_cultural_military.py',
    building('barracks_east_asia_feudal', 'barracks', 3, 'feudal'),
    building('archery_range_east_asia_feudal', 'archery_range', 3, 'feudal'),
    building('stable_east_asia_feudal', 'stable', 3, 'feudal'),
    building('barracks_desert_oasis_feudal', 'barracks', 3, 'feudal'),
    building('archery_range_desert_oasis_feudal', 'archery_range', 3, 'feudal'),
    building('stable_desert_oasis_feudal', 'stable', 3, 'feudal'),
    building('barracks_nordic_viking_feudal', 'barracks', 3, 'feudal'),
    building('archery_range_steppe_nomad_feudal', 'archery_range', 3, 'feudal'),
    building('stable_steppe_nomad_feudal', 'stable', 3, 'feudal')),
  ...from(culturalArchitectureGenerator,
    building('town_center_ironforge_guild_dark', 'town_center', 4, 'dark'),
    building('town_center_ironforge_guild_castle', 'town_center', 4, 'castle'),
    building('house_ironforge_guild_dark', 'house', 2, 'dark'),
    ...(['ironforge_guild', 'byzantine_med', 'meso_sun'] as const).flatMap(style =>
      (style === 'meso_sun' ? ['barracks', 'archery_range'] : ['barracks', 'archery_range', 'stable'])
        .map(key => building(`${key}_${style}_feudal`, key, 3, 'feudal')))),
];

const groupIds = (match: (m: ModelAssetEntry) => boolean) => catalogue.filter(r => match(r.model)).map(r => r.model.id);
export const groups = new Map<string, string[]>([
  ...['nature', 'buildings', 'units', 'props'].map((folder): [string, string[]] =>
    ['group:'+folder, groupIds(m => m.url.startsWith('/assets/models/'+folder+'/') ||
      (folder === 'units' && m.category === 'infantry'))]),
  ['group:siege', groupIds(m => ['battering_ram', 'mangonel', 'trebuchet', 'springald', 'bombard_cannon', 'organ_gun'].includes(m.id))],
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

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { AssetManifestSchema } from '@empire/contracts';
import { desktopShipFiles } from './v2/ships.js';
import vanguardIds from './v2/vanguard.json' with { type: 'json' };

export const desktopVillagerIds = ['v2_villager_west_europe', 'v2_villager_steppe_nomad'] as const;
export const desktopHumanIds = [
  ...desktopVillagerIds,
  'v2_spearman_west_europe', 'v2_shield_swordsman_west_europe', 'v2_archer_west_europe', 'v2_knight_west_europe',
  'v2_spearman_steppe_nomad', 'v2_shield_swordsman_steppe_nomad', 'v2_archer_steppe_nomad', 'v2_steppe_mangudai_steppe_nomad',
] as const;
// Validate a candidate and its own VAT together, without replacing the shipped originals.
const authoringRoot = process.env.EMPIRE_AUTHORING_ROOT || fileURLToPath(new URL('../blender/v2/authoring/', import.meta.url));
export const desktopAuthoring = resolve(authoringRoot, 'desktop');
export const desktopAnimalModels = AssetManifestSchema.shape.models.parse(
  JSON.parse(readFileSync(resolve(desktopAuthoring, 'animals.json'), 'utf8')),
);
export const desktopAnimalIds = desktopAnimalModels.map(entry => entry.id);
export const desktopBuildingAtlases = resolve(authoringRoot, 'building-atlases');
export const desktopBuildingModels = AssetManifestSchema.shape.models.parse(
  JSON.parse(readFileSync(resolve(desktopBuildingAtlases, 'manifest.json'), 'utf8')),
);
export const desktopBuildingFiles = desktopBuildingModels.map(entry => ({
  id: entry.id,
  file: entry.url.slice('/assets/'.length),
}));
const regimentRoles = ['spearman', 'knight', 'standard_bearer_spearman', 'standard_bearer_heavy_cavalry'];
export const desktopRegimentIds = ['west_europe', 'steppe_nomad'].flatMap(style =>
  regimentRoles.map(role => `v2_${role}_${style}`),
);
const humanModelIds = new Set<string>(desktopHumanIds);
export const desktopRegimentModels = desktopRegimentIds.filter(id => !humanModelIds.has(id))
  .map(id => ({ id, file: `models/v2/${id}.glb` }));
// Paired field workers are desktop-only authored VAT bundles. Keep the
// original GLB available for older installs, fixed review scenes and fallback.
const fieldWorkers = ['v2_villager_west_europe_man', 'v2_villager_west_europe_woman']
  .map(id => ({ id, file: `models/v2/${id}.glb` }));
const desktopArmyModels = [
  ...vanguardIds,
  'v2_captive',
  // Already atlas-packed alongside the other VAT units. Both the GLB and
  // the matching bake must come from authoring, never a leftover local pair.
  ...['west_europe', 'steppe_nomad'].flatMap(style =>
    ['battering_ram', 'bombard_cannon', 'mangonel', 'springald', 'trebuchet'].map(role => `v2_${role}_${style}`)),
  'v2_militia_west_europe', 'v2_scout_cavalry_steppe_nomad', 'v2_skirmisher_steppe_nomad',
  'v2_militia_steppe_nomad', 'v2_scout_cavalry_west_europe', 'v2_skirmisher_west_europe',
  'v2_halberdier_west_europe', 'v2_halberdier_steppe_nomad',
  'v2_field_pioneer_west_europe', 'v2_hospitaller_standard_west_europe',
  'v2_field_pioneer_steppe_nomad', 'v2_hospitaller_standard_steppe_nomad',
  'v2_pavise_warden_west_europe', 'v2_petard_west_europe',
  'v2_petard_steppe_nomad',
  'v2_heavy_crossbowman_west_europe', 'v2_heavy_crossbowman_steppe_nomad',
  'v2_hand_cannoneer_west_europe', 'v2_royal_longbowman_west_europe',
  'v2_monk_west_europe', 'v2_monk_steppe_nomad',
  'v2_king_west_europe', 'v2_king_steppe_nomad',
  'v2_hussar_raider_west_europe', 'v2_hussar_raider_steppe_nomad',
  'v2_templar_paladin_west_europe', 'v2_carbine_dragoon_steppe_nomad',
  'v2_cavalry_archer_steppe_nomad', 'v2_nomad_horse_archer_steppe_nomad',
  'v2_camel_rider_steppe_nomad',
  'v2_standard_bearer_archer_west_europe', 'v2_standard_bearer_light_cavalry_steppe_nomad',
].map(id => ({ id, file: `models/v2/${id}.glb` }));
export const desertSiegeRoles = ['mangonel', 'springald', 'bombard_cannon', 'trebuchet'] as const;
const secondPairUnitModels = [
  ...desertSiegeRoles.map(role => `v2_${role}_desert_oasis`),
  'v2_ward_official_east_asia', 'v2_trade_cart_desert_oasis',
  'v2_fishing_boat_east_asia', 'v2_transport_ship_east_asia',
  'v2_war_galley_east_asia', 'v2_fire_ship_east_asia',
  'v2_demolition_raft_east_asia', 'v2_cannon_galleon_east_asia',
  'v2_treasure_junk_east_asia',
  'v2_fishing_boat_desert_oasis', 'v2_transport_ship_desert_oasis',
  'v2_war_galley_desert_oasis', 'v2_fire_ship_desert_oasis',
  'v2_demolition_raft_desert_oasis', 'v2_cannon_galleon_desert_oasis',
  'v2_mamluk_dhow_desert_oasis',
  'v2_battering_ram_east_asia', 'v2_bombard_cannon_east_asia',
  'v2_mangonel_east_asia', 'v2_springald_east_asia',
  'v2_trebuchet_east_asia', 'v2_trade_cart_east_asia',
  'v2_battering_ram_desert_oasis',
  'v2_scout_cavalry_east_asia', 'v2_hussar_raider_east_asia',
  'v2_knight_east_asia', 'v2_cavalry_archer_east_asia',
  'v2_carbine_dragoon_east_asia', 'v2_scout_cavalry_desert_oasis',
  'v2_camel_rider_desert_oasis', 'v2_imperial_camel_desert_oasis',
  'v2_archer_east_asia', 'v2_field_pioneer_east_asia',
  'v2_halberdier_east_asia', 'v2_hand_cannoneer_east_asia',
  'v2_heavy_crossbowman_east_asia', 'v2_hospitaller_standard_east_asia',
  'v2_king_east_asia', 'v2_militia_east_asia',
  'v2_archer_desert_oasis', 'v2_heavy_crossbowman_desert_oasis',
  'v2_hospitaller_standard_desert_oasis', 'v2_king_desert_oasis',
  'v2_militia_desert_oasis', 'v2_monk_desert_oasis',
  'v2_shield_swordsman_desert_oasis', 'v2_skirmisher_desert_oasis',
  'v2_spearman_desert_oasis', 'v2_villager_desert_oasis',
  'v2_monk_east_asia', 'v2_pavise_warden_east_asia',
  'v2_petard_east_asia', 'v2_repeater_crossbowman_east_asia',
  'v2_shield_swordsman_east_asia', 'v2_skirmisher_east_asia',
  'v2_spearman_east_asia', 'v2_villager_east_asia',
]
  .map(id => ({ id, file: `models/v2/${id}.glb` }));
const fourthPairUnitModels = [
  'v2_mangonel_ironforge_guild',
  'v2_organ_gun_ironforge_guild',
  'v2_springald_ironforge_guild',
  'v2_trade_cart_ironforge_guild',
  'v2_transport_ship_ironforge_guild',
  'v2_trebuchet_ironforge_guild',
  'v2_war_galley_ironforge_guild',
  'v2_battering_ram_ironforge_guild',
  'v2_bombard_cannon_ironforge_guild',
  'v2_cannon_galleon_ironforge_guild',
  'v2_demolition_raft_ironforge_guild',
  'v2_fire_ship_ironforge_guild',
  'v2_fishing_boat_ironforge_guild',
  'v2_pavise_warden_ironforge_guild',
  'v2_petard_ironforge_guild',
  'v2_scout_cavalry_ironforge_guild',
  'v2_shield_swordsman_ironforge_guild',
  'v2_skirmisher_ironforge_guild',
  'v2_spearman_ironforge_guild',
  'v2_villager_ironforge_guild',
  'v2_hospitaller_standard_ironforge_guild',
  'v2_hussar_raider_ironforge_guild',
  'v2_king_ironforge_guild',
  'v2_knight_ironforge_guild',
  'v2_militia_ironforge_guild',
  'v2_monk_ironforge_guild',
  'v2_archer_ironforge_guild',
  'v2_carbine_dragoon_ironforge_guild',
  'v2_field_pioneer_ironforge_guild',
  'v2_halberdier_ironforge_guild',
  'v2_hand_cannoneer_ironforge_guild',
  'v2_heavy_crossbowman_ironforge_guild',
  'v2_fishing_boat_byzantine_med',
  'v2_mangonel_byzantine_med',
  'v2_springald_byzantine_med',
  'v2_trade_cart_byzantine_med',
  'v2_transport_ship_byzantine_med',
  'v2_trebuchet_byzantine_med',
  'v2_war_galley_byzantine_med',
  'v2_battering_ram_byzantine_med',
  'v2_bombard_cannon_byzantine_med',
  'v2_cannon_galleon_byzantine_med',
  'v2_demolition_raft_byzantine_med',
  'v2_dromon_fire_ship_byzantine_med',
  'v2_fire_ship_byzantine_med',
  'v2_pavise_warden_byzantine_med',
  'v2_petard_byzantine_med',
  'v2_scout_cavalry_byzantine_med',
  'v2_shield_swordsman_byzantine_med',
  'v2_skirmisher_byzantine_med',
  'v2_spearman_byzantine_med',
  'v2_villager_byzantine_med',
  'v2_heavy_crossbowman_byzantine_med',
  'v2_hospitaller_standard_byzantine_med',
  'v2_hussar_raider_byzantine_med',
  'v2_king_byzantine_med',
  'v2_knight_byzantine_med',
  'v2_militia_byzantine_med',
  'v2_monk_byzantine_med',
  'v2_archer_byzantine_med',
  'v2_camel_rider_byzantine_med',
  'v2_carbine_dragoon_byzantine_med',
  'v2_cavalry_archer_byzantine_med',
  'v2_field_pioneer_byzantine_med',
  'v2_halberdier_byzantine_med',
  'v2_hand_cannoneer_byzantine_med',
].map(id => ({ id, file: `models/v2/${id}.glb` }));
const thirdPairPilotUnits = [
  'v2_horse_ore_cart_ironforge_guild',
  'v2_hand_cannoneer_guard_ironforge_guild',
  'v2_cataphract_byzantine_med',
  'v2_spearman_meso_sun',
  'v2_springald_meso_sun',
  'v2_trade_cart_meso_sun',
  'v2_transport_ship_meso_sun',
  'v2_trebuchet_meso_sun',
  'v2_villager_meso_sun',
  'v2_war_galley_meso_sun',
  'v2_mangonel_meso_sun',
  'v2_militia_meso_sun',
  'v2_monk_meso_sun',
  'v2_petard_meso_sun',
  'v2_shield_swordsman_meso_sun',
  'v2_skirmisher_meso_sun',
  'v2_solar_captive_laborer_meso_sun',
  'v2_field_pioneer_meso_sun',
  'v2_fire_ship_meso_sun',
  'v2_fishing_boat_meso_sun',
  'v2_halberdier_meso_sun',
  'v2_heavy_crossbowman_meso_sun',
  'v2_hospitaller_standard_meso_sun',
  'v2_king_meso_sun',
  'v2_archer_meso_sun',
  'v2_battering_ram_meso_sun',
  'v2_bombard_cannon_meso_sun',
  'v2_cannon_galleon_meso_sun',
  'v2_demolition_raft_meso_sun',
  'v2_eagle_scout_meso_sun',
  'v2_skirmisher_nordic_viking',
  'v2_spearman_nordic_viking',
  'v2_springald_nordic_viking',
  'v2_transport_ship_nordic_viking',
  'v2_trebuchet_nordic_viking',
  'v2_villager_nordic_viking',
  'v2_war_galley_nordic_viking',
  'v2_king_nordic_viking',
  'v2_mangonel_nordic_viking',
  'v2_militia_nordic_viking',
  'v2_monk_nordic_viking',
  'v2_petard_nordic_viking',
  'v2_saga_champion_nordic_viking',
  'v2_fire_ship_nordic_viking',
  'v2_fishing_boat_nordic_viking',
  'v2_frost_berserker_nordic_viking',
  'v2_halberdier_nordic_viking',
  'v2_heavy_crossbowman_nordic_viking',
  'v2_hospitaller_standard_nordic_viking',
  'v2_archer_nordic_viking',
  'v2_battering_ram_nordic_viking',
  'v2_bombard_cannon_nordic_viking',
  'v2_cannon_galleon_nordic_viking',
  'v2_demolition_raft_nordic_viking',
  'v2_field_pioneer_nordic_viking',
  'v2_viking_longboat_nordic_viking', 'v2_shield_swordsman_nordic_viking', 'v2_jaguar_warrior_meso_sun',
].map(id => ({ id, file: `models/v2/${id}.glb` }));
const authoredIds = [...fieldWorkers.map(entry => entry.id), ...desktopHumanIds, ...desktopAnimalIds, ...desktopRegimentModels.map(entry => entry.id),
  ...desktopShipFiles.map(entry => entry.id), ...desktopArmyModels.map(entry => entry.id),
  ...secondPairUnitModels.map(entry => entry.id), ...thirdPairPilotUnits.map(entry => entry.id), ...fourthPairUnitModels.map(entry => entry.id)];

interface TerrainFamily {
  family: string;
  variants: string[];
  triangleLimit: number;
  wind: boolean;
}

export const desktopTerrainAuthoring = fileURLToPath(new URL('../blender/v2/authoring/terrain-props/', import.meta.url));
export const desktopTerrainFamilies = JSON.parse(
  readFileSync(resolve(desktopTerrainAuthoring, 'manifest.json'), 'utf8'),
) as TerrainFamily[];
export const desktopTerrainModels = desktopTerrainFamilies.flatMap(family => family.variants.map(variant => {
  const id = `v2_${variant}`;
  return { id, file: `models/v2/${id}.glb`, source: resolve(desktopTerrainAuthoring, `${id}.glb`) };
}));
const staticSource = (id: string) => ({
  id, file: `models/v2/${id}.glb`, source: resolve(desktopAuthoring, `${id}.glb`),
});
export const desktopObjectiveModels = ['v2_sacred_site', 'v2_relic'].map(staticSource);
export const desktopRichDeposits = ['v2_rich_gold_mine', 'v2_rich_stone_mine'].map(staticSource);
// These are scenery, not units with VAT or inputs to the objective generator.
export const desktopCargoModels = ['v2_cargo_logs', 'v2_cargo_stone', 'v2_cargo_wheat'].map(staticSource);
// Harvestable trees, not decorative ground props. The native canopy switches
// a particular pose between two meshes when a woodcutter opens the stand.
function treePairs(speciesNames: readonly string[], folder: string) {
  return speciesNames.flatMap(species =>
    ['', '_v2', '_v3'].flatMap(pose => ['', '_lod1'].map(level => {
      const id = `v2_${species}${pose}${level}`;
      return { id, species, file: `models/v2/${id}.glb`, source: resolve(folder, `${id}.glb`) };
    })));
}
// Both levels of the original three species remain pinned inputs. Don't add
// them to desktopAdditionalModels: ordinary deployments should read the OIDs.
const sharedAssets = process.env.EMPIRE_ASSET_ROOT || fileURLToPath(new URL('../../client/public/assets/', import.meta.url));
export const blackwoodTrees = treePairs(['oak_tree', 'birch_tree', 'pine_tree'], resolve(sharedAssets, 'models/v2'));
export const blackwoodInteriors = blackwoodTrees.filter(model => model.id.endsWith('_lod1'));
export const desktopGroves = treePairs(['palm_tree', 'bamboo_grove', 'sakura_tree'], resolve(authoringRoot, 'groves'));
export const desktopAdditionalModels = [
  ...fieldWorkers,
  ...desktopRegimentModels, ...desktopArmyModels, ...secondPairUnitModels, ...thirdPairPilotUnits, ...fourthPairUnitModels,
  ...desktopBuildingFiles, ...desktopTerrainModels, ...desktopObjectiveModels, ...desktopRichDeposits,
  ...desktopCargoModels, ...desktopGroves, ...desktopShipFiles,
];

export function authoredDesktopModel(file: string) {
  const id = authoredIds.find(candidate => file === `models/v2/${candidate}.glb`);
  return id === undefined ? undefined : { id, source: resolve(desktopAuthoring, `${id}.glb`) };
}

export function authoredDesktopSource(file: string) {
  return authoredDesktopModel(file) ?? desktopTerrainModels.find(entry => entry.file === file)
    ?? desktopObjectiveModels.find(entry => entry.file === file)
    ?? desktopRichDeposits.find(entry => entry.file === file)
    ?? desktopGroves.find(entry => entry.file === file)
    ?? desktopCargoModels.find(entry => entry.file === file);
}

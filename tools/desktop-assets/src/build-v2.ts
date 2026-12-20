import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { assetsDir, detectBlenderBinary, runBlenderScript } from '../../../packages/assets-gen/src/blender-runtime.js';
import {
  authoredDesktopSource, desertSiegeRoles, desktopAnimalIds, desktopAuthoring, desktopBuildingFiles, desktopHumanIds, desktopRegimentIds,
  desktopObjectiveModels, desktopRichDeposits, desktopTerrainAuthoring, desktopTerrainModels,
} from '../../../packages/assets-gen/src/desktop-models.js';
import { desktopLandUnitModels, desktopShipModels } from '../../../packages/assets-gen/src/v2/slice-units.js';
import { fetchBlackwoodScans } from './blackwood-scans.js';
import { buildingAtlasModel } from './building-atlas.js';

const buildingTypes = [
  'town_center', 'house', 'barracks', 'farm', 'lumber_camp', 'mill', 'mining_camp',
  'palisade_wall', 'stone_wall', 'palisade_gate', 'stone_gate', 'watch_tower', 'market', 'stable',
] as const;
const styles = ['west_europe', 'steppe_nomad'] as const;

export function v2BuildingSpecs() {
  return buildingTypes.flatMap(logicalKey => {
    const building = BASE_CONTENT_PACK.entities.find(def => def.id === logicalKey);
    const footprint = building?.footprint;
    if (building?.kind !== 'building' || footprint?.shape !== 'grid') {
      throw new Error(`Missing grid footprint for ${logicalKey} in the content pack`);
    }
    const ages = logicalKey === 'town_center' ? ['dark', 'feudal', 'castle'] : [building.age];
    return styles.flatMap(archStyle => {
      const variants = logicalKey === 'house' && archStyle === 'west_europe' ? ['', 'v2', 'v3'] : [''];
      return ages.flatMap(age => variants.map(variant => {
        const base = `v2_${logicalKey}_${archStyle}${logicalKey === 'town_center' ? `_${age}` : ''}`;
        return {
          id: variant ? `${base}_${variant}` : base,
          logicalKey, archStyle, age, variant,
          footprintTiles: [footprint.tilesX, footprint.tilesY],
          category: logicalKey === 'town_center' ? 'building_landmark' : 'building_standard',
          triangleLimit: logicalKey === 'town_center' ? 25_000 : logicalKey === 'house' ? 8_000 : 14_000,
        };
      }));
    });
  });
}

export async function buildVerticalSlice(ids: readonly string[]) {
  const output = resolve(assetsDir, 'models/v2');
  const scans = fileURLToPath(new URL('../../../tmp/task239-scans', import.meta.url));
  const blender = detectBlenderBinary();
  // Atlas-only plans (including the raised street variants) have no
  // legacy Blender generator. Don't dispatch them to the scan pipeline.
  const bundles = new Set<string>(desktopBuildingFiles.map(({ id }) => id));
  const remaining = ids.filter(id => {
    if (bundles.has(id)) return false;
    const file = `models/v2/${id}.glb`;
    return !authoredDesktopSource(file) && !buildingAtlasModel(file);
  });
  if (!ids.length || remaining.length) {
    await fetchBlackwoodScans(scans, remaining);
    runBlenderScript(blender, 'v2/build.py', [
      '--output', output, '--scan-root', scans, '--building-specs', JSON.stringify(v2BuildingSpecs()),
      ...(!ids.length ? desktopHumanIds.flatMap(id => ['--exclude', id]) : remaining),
    ]);
  }
  // Like regiments, the tailored villagers and archers are now authored bundles.
  // Running the legacy generator over them loses the clothing and invalidates their VAT.
  const humans = desktopHumanIds.filter(id => !desktopRegimentIds.includes(id)
    && !id.startsWith('v2_villager_') && !id.startsWith('v2_archer_') && (!ids.length || ids.includes(id)));
  if (humans.length) {
    runBlenderScript(blender, 'v2/villagers/build.py', [
      '--output', desktopAuthoring, '--motion-sources', output, ...humans,
    ]);
  }
  const animals = ids.length ? desktopAnimalIds.filter(id => ids.includes(id)) : desktopAnimalIds;
  if (animals.length) {
    runBlenderScript(blender, 'v2/author_land_animals.py', ['--output', desktopAuthoring, ...animals]);
  }
  const objectives = desktopObjectiveModels.filter(model => !ids.length || ids.includes(model.id));
  if (objectives.length) {
    runBlenderScript(blender, 'v2/task285_map.py', ['--output', desktopAuthoring, ...objectives.map(model => model.id)]);
  }
  const deposits = desktopRichDeposits.filter(model => !ids.length || ids.includes(model.id));
  if (deposits.length) {
    runBlenderScript(blender, 'v2/artisan_nature.py', ['--out', desktopAuthoring, ...deposits.map(model => model.id.slice(3))]);
  }
  const siege = desertSiegeRoles.filter(role => !ids.length || ids.includes(`v2_${role}_desert_oasis`));
  if (siege.length) {
    runBlenderScript(blender, 'v2/task285_desert_siege.py', [...siege, '--output', desktopAuthoring]);
  }
  const ships = desktopShipModels.filter(model => !ids.length || ids.includes(model.id));
  if (ships.length) {
    runBlenderScript(blender, 'v2/build_slice_vessels.py', ships.map(model => model.id));
  }
  const landUnits = desktopLandUnitModels.filter(model => !ids.length || ids.includes(model.id));
  if (landUnits.length) {
    runBlenderScript(blender, 'v2/build_slice_land_units.py', ['--threads', '2', ...landUnits.map(model => model.id)]);
  }
  const terrain = desktopTerrainModels.filter(entry => !ids.length || ids.includes(entry.id));
  if (terrain.length) {
    runBlenderScript(blender, 'v2/build_terrain_props.py', ['--output', desktopTerrainAuthoring, ...terrain.map(entry => entry.id)]);
  }
}

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { AssetManifestSchema, type ModelAssetEntry } from '@empire/contracts';

const packageDir = fileURLToPath(new URL('../', import.meta.url));
const assetsDir = path.resolve(packageDir, '../client/public/assets');
const previewsDir = path.join(packageDir, 'previews');
const terrainIds = ['grass', 'dirt_path', 'cliff_rock', 'shallow_sand', 'meadow_flowers', 'snow'];
const unitClips = ['idle', 'walk', 'attack', 'death'];
const archStyles = [
  'west_europe', 'steppe_nomad', 'east_asia', 'desert_oasis',
  'nordic_viking', 'byzantine_med', 'meso_sun',
] as const;

function detectBlenderBinary(): { bin: string; version: string } {
  const candidates = [
    process.env.BLENDER_BIN,
    'F:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe',
    'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe',
    'blender',
  ];
  for (const bin of candidates) {
    if (!bin) continue;
    const probe = spawnSync(bin, ['--version'], { encoding: 'utf8' });
    const version = probe.stdout?.split(/\r?\n/)[0]?.trim();
    if (probe.status === 0 && version === 'Blender 5.3.0') return { bin, version };
  }
  throw new Error('Blender 5.3.0 was not found. Set BLENDER_BIN to its executable.');
}

function runBlenderScript(bin: string, script: string, args: string[]) {
  console.log(`[assets:build] Running ${script}...`);
  const result = spawnSync(bin, [
    '--background', '--factory-startup', '--python-exit-code', '1',
    '--python-expr', 'import sys; sys.dont_write_bytecode = True',
    '--python', path.join(packageDir, 'blender', script), '--', ...args,
  ], { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
  if (result.error) throw result.error;
  if (result.status !== 0) {
    process.stderr.write(result.stdout + result.stderr);
    throw new Error(`${script} exited with ${result.status ?? result.signal}`);
  }
  for (const line of result.stdout.split(/\r?\n/)) {
    if (line.includes('[blender-gen]')) console.log('  ' + line);
  }
}

function building(
  id: string, logicalKey: string, tiles: number, age?: ModelAssetEntry['age'],
  expectsTeamColor = true, folder = 'buildings',
): ModelAssetEntry {
  return {
    id, logicalKey, url: `/assets/models/${folder}/${id}.glb`,
    archStyle: archStyles.find(style => id.includes('_' + style + '_')) ?? 'generic',
    age, category: ['town_center', 'castle', 'wonder'].includes(logicalKey) ? 'building_landmark' : 'building_standard',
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

const buildings = [
  building('town_center_west_europe_dark', 'town_center', 4, 'dark'),
  building('house_west_europe_dark', 'house', 2, 'dark'),
  building('house_west_europe_feudal', 'house', 2, 'feudal'),
  building('lumber_camp_dark', 'lumber_camp', 2, 'dark'),
  building('mining_camp_dark', 'mining_camp', 2, 'dark'),
  building('mill_dark', 'mill', 2, 'dark'),
  building('barracks_west_europe_dark', 'barracks', 3, 'dark'),
  building('barracks_west_europe_feudal', 'barracks', 3, 'feudal'),
  building('archery_range_west_europe_feudal', 'archery_range', 3, 'feudal'),
  building('stable_west_europe_feudal', 'stable', 3, 'feudal'),
  building('palisade_wall', 'palisade_wall', 1),
  building('stone_wall', 'stone_wall', 1),
  building('watch_tower_feudal', 'watch_tower', 1, 'feudal'),
  ...(['feudal', 'castle', 'imperial'] as const).map(age =>
    building('town_center_west_europe_' + age, 'town_center', 4, age)),
  building('blacksmith_west_europe_feudal', 'blacksmith', 3, 'feudal'),
  building('market_west_europe_feudal', 'market', 3, 'feudal'),
  building('monastery_west_europe_castle', 'monastery', 3, 'castle'),
  building('siege_workshop_west_europe_castle', 'siege_workshop', 3, 'castle'),
  building('castle_west_europe_castle', 'castle', 4, 'castle'),
  building('university_west_europe_castle', 'university', 3, 'castle'),
  building('wonder_west_europe_imperial', 'wonder', 4, 'imperial'),
  ...archStyles.filter(style => style !== 'west_europe').flatMap(style => [
    building(`town_center_${style}_dark`, 'town_center', 4, 'dark'),
    building(`house_${style}_dark`, 'house', 2, 'dark'),
  ]),
  building('farm', 'farm', 3, 'dark', false),
  building('prop_bridge_wood', 'prop_bridge_wood', 2, undefined, false, 'props'),
];
const units = [
  unit('villager', false, 'generic', undefined, ['gather', 'build']),
  unit('militia'), unit('spearman'), unit('archer'),
  unit('scout_cavalry', true), unit('knight', true),
  unit('battering_ram', true), unit('mangonel', true, 'generic', undefined, ['pack', 'unpack', 'fire']),
  unit('monk'), unit('skirmisher'), unit('cavalry_archer', true),
  unit('templar_paladin', true, 'west_europe', 'castle'),
  unit('steppe_mangudai', true, 'steppe_nomad', 'castle'),
  unit('repeater_crossbowman', false, 'east_asia', 'castle'),
  unit('imperial_camel', true, 'desert_oasis', 'castle'),
  unit('frost_berserker', false, 'nordic_viking', 'castle'),
  unit('cataphract', true, 'byzantine_med', 'castle'),
  unit('jaguar_warrior', false, 'meso_sun', 'castle'),
  unit('hand_cannoneer_guard', false, 'west_europe', 'castle'),
];
const resources = [
  resource('pine_tree', 1.4), resource('gold_mine', 1.2), resource('stone_mine', 1.2),
  resource('berry_bush', 1.2), resource('sheep', 1, ['idle', 'walk']),
  resource('oak_tree', 1.4), resource('palm_tree', 1.4),
  resource('deer', 1, ['idle', 'walk']), resource('relic', .9),
  resource('prop_rock_cluster', 1.4, [], 'props'), resource('prop_flowers_grass', 1, [], 'props'),
];

// The repository validator reads GLBs. Check the dimensions of each actual PNG before publishing its URL.
function pngEntries(folder: string, ids: string[], size: number): Record<string, string> {
  const entries: Record<string, string> = {};
  for (const id of ids) {
    const png = fs.readFileSync(path.join(assetsDir, folder, id + '.png'));
    if (png.length < 33 || png.toString('hex', 0, 8) !== '89504e470d0a1a0a' ||
        png.toString('ascii', 12, 16) !== 'IHDR' ||
        png.readUInt32BE(16) !== size || png.readUInt32BE(20) !== size) {
      throw new Error(`Expected a ${size} × ${size} PNG at ${folder}/${id}.png`);
    }
    entries[id] = `/assets/${folder}/${id}.png`;
  }
  return entries;
}

function main() {
  const { bin, version } = detectBlenderBinary();
  console.log(`[assets:build] Using ${version} (${bin})`);
  const modelsDir = path.join(assetsDir, 'models');
  const buildingsDir = path.join(modelsDir, 'buildings');
  for (const script of ['gen_royal.py', 'gen_buildings.py', 'gen_guilds.py', 'gen_steppe.py', 'gen_courts.py']) {
    runBlenderScript(bin, script, [buildingsDir]);
  }
  for (const script of ['gen_new_civs.py', 'gen_age_landmarks.py']) {
    runBlenderScript(bin, script, ['--outdir', buildingsDir]);
  }
  runBlenderScript(bin, 'gen_nature_pack.py', [path.join(modelsDir, 'nature')]);
  runBlenderScript(bin, 'gen_wilds.py', [path.join(modelsDir, 'nature')]);
  runBlenderScript(bin, 'gen_landscape.py', [modelsDir]);
  runBlenderScript(bin, 'gen_starter_units.py', [path.join(modelsDir, 'units')]);
  for (const script of ['gen_siege_art.py', 'gen_elite_infantry.py', 'gen_mounted_elites.py']) {
    runBlenderScript(bin, script, ['--outdir', path.join(modelsDir, 'units')]);
  }
  const models = [...buildings, ...units, ...resources];
  for (const model of models) {
    const file = path.join(assetsDir, '..', model.url.slice(1));
    if (!fs.existsSync(file)) throw new Error(`Missing generated model: ${model.url}`);
  }
  runBlenderScript(bin, 'gen_terrain.py', [path.join(assetsDir, 'textures')]);
  runBlenderScript(bin, 'gen_portraits.py', [assetsDir, previewsDir]);

  const icons = pngEntries('icons', models.map(m => m.id), 128);
  const textures = pngEntries('textures', terrainIds, 512);
  const manifest = AssetManifestSchema.parse({
    formatVersion: 1, generatedAt: new Date().toISOString(), blenderVersion: version,
    models, textures, icons,
  });
  fs.writeFileSync(path.join(assetsDir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n', 'utf8');
  console.log(`[assets:build] Wrote ${models.length} models, ${Object.keys(icons).length} icons and ${terrainIds.length} textures to manifest.json`);
}

main();

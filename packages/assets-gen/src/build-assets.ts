import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { AssetManifestSchema, type AssetManifest, type ModelAssetEntry } from '@empire/contracts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../../..');
const BLENDER_SCRIPTS_DIR = path.resolve(__dirname, '../blender');
const CLIENT_ASSETS_DIR = path.resolve(REPO_ROOT, 'packages/client/public/assets');
const MODELS_DIR = path.join(CLIENT_ASSETS_DIR, 'models');

function detectBlenderBinary(): { bin: string; version: string } {
  const candidates = [
    process.env.BLENDER_BIN,
    'F:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe',
    'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe',
    'blender',
  ].filter((v): v is string => Boolean(v));

  for (const bin of candidates) {
    if (bin !== 'blender' && !fs.existsSync(bin)) continue;
    const probe = spawnSync(bin, ['--version'], { encoding: 'utf8' });
    if (probe.status === 0 && probe.stdout) {
      const firstLine = probe.stdout.split(/\r?\n/)[0]?.trim() ?? 'Blender';
      return { bin, version: firstLine };
    }
  }
  throw new Error(
    'Blender executable not found. Set BLENDER_BIN or install Blender at F:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe',
  );
}

function runBlenderScript(blenderBin: string, scriptFile: string, extraArgs: string[]): void {
  const scriptPath = path.join(BLENDER_SCRIPTS_DIR, scriptFile);
  console.log(`[assets:build] Running ${scriptFile}...`);
  const res = spawnSync(
    blenderBin,
    ['--background', '--factory-startup', '--python-exit-code', '1', '--python', scriptPath, '--', ...extraArgs],
    { encoding: 'utf8' },
  );
  if (res.status !== 0) {
    console.error(res.stdout);
    console.error(res.stderr);
    throw new Error(`Blender script failed (${scriptFile}) with exit code ${res.status}`);
  }
  const lines = (res.stdout ?? '')
    .split(/\r?\n/)
    .filter((l) => l.includes('[blender-gen]'));
  for (const l of lines) console.log('  ' + l);
}

function main() {
  const { bin, version } = detectBlenderBinary();
  console.log(`[assets:build] Using ${version} (${bin})`);

  const buildingsDir = path.join(MODELS_DIR, 'buildings');
  const natureDir = path.join(MODELS_DIR, 'nature');
  const unitsDir = path.join(MODELS_DIR, 'units');
  fs.mkdirSync(buildingsDir, { recursive: true });
  fs.mkdirSync(natureDir, { recursive: true });
  fs.mkdirSync(unitsDir, { recursive: true });

  runBlenderScript(blenderBinOrThrow(bin), 'gen_town_center.py', [
    path.join(buildingsDir, 'town_center_west_europe_dark.glb'),
  ]);
  runBlenderScript(bin, 'gen_nature_pack.py', [natureDir]);
  runBlenderScript(bin, 'gen_starter_units.py', [unitsDir]);

  const models: ModelAssetEntry[] = [
    {
      id: 'town_center_west_europe_dark',
      url: '/assets/models/buildings/town_center_west_europe_dark.glb',
      logicalKey: 'town_center',
      archStyle: 'west_europe',
      age: 'dark',
      category: 'building_landmark',
      footprintTiles: [4, 4],
      expectsTeamColor: true,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'pine_tree',
      url: '/assets/models/nature/pine_tree.glb',
      logicalKey: 'pine_tree',
      archStyle: 'generic',
      category: 'resource',
      footprintTiles: [1.4, 1.4],
      expectsTeamColor: false,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'gold_mine',
      url: '/assets/models/nature/gold_mine.glb',
      logicalKey: 'gold_mine',
      archStyle: 'generic',
      category: 'resource',
      footprintTiles: [1.2, 1.2],
      expectsTeamColor: false,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'stone_mine',
      url: '/assets/models/nature/stone_mine.glb',
      logicalKey: 'stone_mine',
      archStyle: 'generic',
      category: 'resource',
      footprintTiles: [1.2, 1.2],
      expectsTeamColor: false,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'berry_bush',
      url: '/assets/models/nature/berry_bush.glb',
      logicalKey: 'berry_bush',
      archStyle: 'generic',
      category: 'resource',
      footprintTiles: [1.2, 1.2],
      expectsTeamColor: false,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'villager',
      url: '/assets/models/units/villager.glb',
      logicalKey: 'villager',
      archStyle: 'generic',
      category: 'infantry',
      footprintTiles: [0.9, 0.9],
      expectsTeamColor: true,
      expectedAnimations: [],
      scale: 1,
    },
    {
      id: 'scout_cavalry',
      url: '/assets/models/units/scout_cavalry.glb',
      logicalKey: 'scout_cavalry',
      archStyle: 'generic',
      category: 'cavalry_siege',
      footprintTiles: [1.4, 1.4],
      expectsTeamColor: true,
      expectedAnimations: [],
      scale: 1,
    },
  ];

  const manifest: AssetManifest = AssetManifestSchema.parse({
    formatVersion: 1,
    generatedAt: new Date().toISOString(),
    blenderVersion: version,
    models,
    textures: {},
    icons: {},
  });

  const manifestPath = path.join(CLIENT_ASSETS_DIR, 'manifest.json');
  fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n', 'utf8');
  console.log(`[assets:build] Wrote manifest with ${manifest.models.length} models -> ${manifestPath}`);
}

function blenderBinOrThrow(bin: string): string {
  return bin;
}

main();

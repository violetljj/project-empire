import fs from 'node:fs';
import path from 'node:path';
import { availableParallelism } from 'node:os';
import { parseArgs } from 'node:util';
import { AssetManifestSchema } from '@empire/contracts';
import { assetsDir, detectBlenderBinary, runBlenderScriptAsync } from './blender-runtime.js';
import { checkModelOutput } from './check-output.js';
import { publish, RollbackError, withAssetLock } from './publish-assets.js';

// Snapshot of the 205 shipped model paths at 6f9f0cc. Never discover unregistered work by walking the output tree.
const inventory = {
  buildings: `
aqueduct_cistern archery_range_west_europe_castle archery_range_west_europe_feudal
archery_range_west_europe_imperial arsenal barracks_west_europe_castle barracks_west_europe_dark
barracks_west_europe_feudal barracks_west_europe_imperial blacksmith_west_europe_feudal
blacksmith_west_europe_imperial caravanserai_palace castle_byzantine_med_castle castle_desert_oasis_castle
castle_east_asia_castle castle_ironforge_guild_castle castle_meso_sun_castle castle_nordic_viking_castle
castle_steppe_nomad_castle castle_west_europe_castle chapter_house dock farm farm_v2 field_stakes granary
guild_hall harbor_fort house_byzantine_med_dark house_desert_oasis_dark house_east_asia_dark
house_meso_sun_dark house_nordic_viking_dark house_steppe_nomad_dark house_west_europe_castle
house_west_europe_dark house_west_europe_dark_v2 house_west_europe_feudal house_west_europe_imperial
imperial_academy iron_rail_depot jousting_arena keep_tower khan_ger_fort landmark_castle_eco
landmark_castle_mil landmark_feudal_eco landmark_feudal_mil landmark_imperial_eco landmark_imperial_mil
lumber_camp_dark madrasa_dome market_west_europe_feudal market_west_europe_imperial mead_hall mill_castle
mill_dark mining_camp_dark monastery_west_europe_castle neutral_market obsidian_forge outpost ovoo_pasture
pagoda_beacon palisade_gate palisade_wall runestone_circle siege_workshop_west_europe_castle
stable_west_europe_castle stable_west_europe_feudal stable_west_europe_imperial steam_foundry stone_bastion
stone_gate stone_wall sun_pyramid theodosian_bastion town_center_byzantine_med_castle
town_center_byzantine_med_dark town_center_desert_oasis_castle town_center_desert_oasis_dark
town_center_east_asia_castle town_center_east_asia_dark town_center_meso_sun_castle town_center_meso_sun_dark
town_center_nordic_viking_castle town_center_nordic_viking_dark town_center_steppe_nomad_castle
town_center_steppe_nomad_dark town_center_west_europe_castle town_center_west_europe_dark
town_center_west_europe_feudal town_center_west_europe_imperial trade_waystation treasury_vault
university_west_europe_castle war_camp watch_tower_feudal watch_tower_imperial wonder_byzantine_med_imperial
wonder_desert_oasis_imperial wonder_east_asia_imperial wonder_ironforge_guild_imperial wonder_meso_sun_imperial
wonder_nordic_viking_imperial wonder_steppe_nomad_imperial wonder_west_europe_imperial`,
  nature: `
bamboo_grove berry_bush brown_bear deep_fish deer desert_lion gold_mine gold_mine_v2 gold_mine_v3 gray_wolf
oak_tree oak_tree_v2 oak_tree_v3 palm_tree palm_tree_v2 pine_tree pine_tree_v2 pine_tree_v3 relic
rich_gold_mine rich_stone_mine sacred_site sakura_tree sheep shore_fish stone_mine stone_mine_v2 stone_mine_v3
wild_boar`,
  props: `
prop_ancient_ruins prop_bamboo_bridge prop_bridge_wood prop_carry_food prop_carry_gold prop_carry_stone
prop_carry_wood prop_chinese_archway prop_cliff_outcrop prop_desert_obelisk prop_flowers_grass
prop_hedgerow_bush prop_nordic_runestone prop_rock_cluster prop_scaffold_frame prop_stone_arch_bridge
prop_stone_lantern prop_torii_gate prop_tree_stump prop_waystone_milestone turret_boiling_oil turret_cannon
turret_springald`,
  units: `
archer battering_ram bombard_cannon camel_rider cannon_galleon cataphract cavalry_archer demolition_raft
dromon_fire_ship eagle_scout fire_ship fishing_boat frost_berserker halberdier hand_cannoneer
hand_cannoneer_guard heavy_crossbowman hussar_raider imperial_camel jaguar_warrior king knight mamluk_dhow
mangonel militia monk nomad_horse_archer organ_gun petard repeater_crossbowman royal_longbowman scout_cavalry
shield_swordsman skirmisher spearman springald steppe_mangudai templar_paladin trade_cart transport_ship
treasure_junk trebuchet viking_longboat villager war_galley`,
  '.': `
villager_female`,
};
const codec = 'KHR_draco_mesh_compression';

function compressed(file: string): boolean {
  const descriptor = fs.openSync(file, 'r');
  try {
    const header = Buffer.alloc(20);
    if (fs.readSync(descriptor, header, 0, 20, 0) !== 20 || header.toString('ascii', 0, 4) !== 'glTF' ||
        header.readUInt32LE(4) !== 2 || header.readUInt32LE(8) !== fs.fstatSync(descriptor).size ||
        header.toString('ascii', 16, 20) !== 'JSON') throw new Error('Invalid GLB header: ' + file);
    const length = header.readUInt32LE(12);
    if (!length || length > Math.min(64 * 1024 * 1024, header.readUInt32LE(8) - 28)) throw new Error('Invalid JSON length: ' + file);
    const data = Buffer.allocUnsafe(length);
    if (fs.readSync(descriptor, data, 0, length, 20) !== length) throw new Error('Truncated GLB: ' + file);
    const doc: { extensionsUsed?: string[];
      meshes: { primitives: { extensions?: Record<string, { bufferView: number; attributes: Record<string, number> }> }[] }[];
      bufferViews: { byteLength: number }[] } = JSON.parse(data.toString('utf8'));
    if (!doc.extensionsUsed?.includes(codec)) return false;
    if (!doc.meshes.length || !doc.meshes.every(mesh => mesh.primitives.length &&
      mesh.primitives.every(p => { const ext = p.extensions?.[codec];
        return ext && ext.attributes.POSITION !== undefined && doc.bufferViews[ext.bufferView]?.byteLength; }))) {
      throw new Error('Incomplete Draco compression: ' + file);
    }
    return true;
  } finally { fs.closeSync(descriptor); }
}

async function main() {
  const args = process.argv.slice(2);
  const { values } = parseArgs({ args: args[0] === '--' ? args.slice(1) : args, options: {
    only: { type: 'string', multiple: true }, jobs: { type: 'string' }, 'dry-run': { type: 'boolean' },
  } });
  const jobs = Number(values.jobs ?? Math.min(4, availableParallelism()));
  if (!Number.isSafeInteger(jobs) || jobs < 1 || jobs > 32) throw new Error('--jobs expects an integer from 1 to 32.');
  const manifest = AssetManifestSchema.parse(JSON.parse(fs.readFileSync(path.join(assetsDir, 'manifest.json'), 'utf8')));
  const entries = new Map(manifest.models.map(m => [m.id, m]));
  const selected = values.only && new Set(values.only.flatMap(list => list.split(',').map(s => s.trim())));
  const targets = [];
  let skipped = 0;
  for (const [folder, names] of Object.entries(inventory)) {
    for (const id of names.trim().split(/\s+/)) {
      if (selected && !selected.delete(id)) continue;
      const entry = entries.get(id);
      const url = path.posix.join('/assets/models', folder, id + '.glb');
      if (!entry || entry.url !== url) throw new Error('Baseline model is missing or moved: ' + id);
      const target = path.join(assetsDir, url.slice('/assets/'.length));
      if (compressed(target)) { skipped++; continue; }
      targets.push({ entry, target, stat: fs.statSync(target, { bigint: true }) });
    }
  }
  if (selected?.size) throw new Error('Outside the 205-model baseline: ' + [...selected].join(', '));
  console.log(`[draco] ${targets.length} to compress, ${skipped} already compressed.`);
  if (values['dry-run']) { for (const t of targets) console.log(t.entry.id); return; }
  if (!targets.length) return;
  const bin = detectBlenderBinary();
  const stage = fs.mkdtempSync(path.join(assetsDir, '.build-draco-'));
  let keepBackup = false;
  try {
    const files = targets.map(t => ({ ...t, staged: path.join(stage, t.entry.id + '.glb') }));
    const workers = Array.from({ length: Math.min(jobs, files.length) }, () => [] as string[]);
    // Distribute the most expensive meshes first. Each worker reuses its Blender process.
    const sizes = workers.map(() => 0);
    for (const file of files.toSorted((a, b) => Number(b.stat.size - a.stat.size))) {
      const index = sizes.indexOf(Math.min(...sizes));
      workers[index]!.push(file.target, file.staged);
      sizes[index]! += Number(file.stat.size);
    }
    const results = await Promise.allSettled(workers.map(async paths => {
      // A single --jobs 1 invocation can have more than 32K characters on Windows.
      let batch: string[] = [], chars = 0;
      for (let i = 0; i < paths.length; i += 2) {
        const source = paths[i]!, output = paths[i + 1]!;
        const cost = source.length + output.length + 6;
        if (chars + cost > 24000 && batch.length) {
          await runBlenderScriptAsync(bin, 'compress_glb_draco.py', batch);
          batch = []; chars = 0;
        }
        batch.push(source, output); chars += cost;
      }
      await runBlenderScriptAsync(bin, 'compress_glb_draco.py', batch);
    }));
    for (const r of results) if (r.status === 'rejected') throw r.reason;
    let before = 0, after = 0;
    for (const file of files) {
      if (!compressed(file.staged)) throw new Error('Encoder produced an uncompressed model: ' + file.entry.id);
      checkModelOutput(file.staged, file.entry);
      before += Number(file.stat.size);
      after += fs.statSync(file.staged).size;
    }
    await withAssetLock(assetsDir, () => {
      for (const file of files) {
        const current = fs.statSync(file.target, { bigint: true });
        if (current.ino !== file.stat.ino || current.size !== file.stat.size || current.mtimeNs !== file.stat.mtimeNs) {
          throw new Error('Source changed during compression: ' + file.target);
        }
      }
      publish(files);
    });
    console.log(`[draco] Published ${files.length} GLBs: ${before} -> ${after} bytes.`);
  } catch (e) {
    keepBackup = e instanceof RollbackError;
    if (keepBackup) console.error('Retained recovery files in ' + stage);
    throw e;
  } finally {
    if (!keepBackup) fs.rmSync(stage, { recursive: true, force: true });
  }
}

main().catch(error => { console.error('[draco]', error); process.exitCode = 1; });

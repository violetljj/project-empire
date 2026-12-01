import { deepStrictEqual, equal, ok } from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

export const fixtureDirectory = fileURLToPath(new URL('./fixtures/fixed-rules/', import.meta.url));
export const formatVersion = 1;
export const registrySource = 'match-matrix/registry.json';

const maps = [
  'archipelago_seas', 'black_forest_maze', 'blackwood_pass', 'frostspine_highlands',
  'golden_basin', 'golden_oasis', 'highland_fjords', 'imperial_crown', 'jiangnan_mist',
  'mineral_eldorado', 'open_plains', 'rhine_castles', 'sakura_shrine', 'silk_road_oasis',
  'twin_rivers', 'valhalla_fjord',
];
const sandboxes = [
  'age_evolution', 'ai_watch', 'civ_parade', 'eco_stress', 'epic_late_war', 'golden_town',
  'm10a_duel', 'material_calib', 'naval_clash', 'siege_battle', 'slope_march',
];

function shortCase(suite, name) {
  const id = `${suite}-${name}`;
  return { id, suite, source: `match-matrix/${id}.json`, ticks: 600, seed: 42, gameOver: null };
}

function endgame(seed, ticks, winnerTeam, source = `match-matrix/endgame-${seed}.json`) {
  return { id: `endgame-${seed}`, suite: 'endgame', source, ticks, seed,
    gameOver: { type: 'game_over', tick: ticks - 1, winnerTeam, reason: 'sacred_sites' } };
}

export const fixedCases = [
  ...maps.map(name => shortCase('maps', name)),
  ...sandboxes.map(name => shortCase('sandbox', name)),
  endgame(216001, 27_706, 2, 'endgame/216001.json'),
  endgame(216002, 41_442, 3),
  endgame(216003, 48_990, 2),
  { id: 'blackwood-blackwood-3v3', suite: 'blackwood', source: 'match-matrix/blackwood-blackwood-3v3.json',
    ticks: 54_000, seed: 1000, gameOver: null },
];

export function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

export function traceSummary(spec, trace) {
  const { id, ticks, seed, gameOver } = spec;
  equal(trace.config.seed, seed, `${id} seed`);
  if (spec.suite === 'maps') equal(trace.config.map.templateId, id.slice('maps-'.length), `${id} map template`);
  if (spec.suite === 'endgame') equal(trace.config.map.templateId, 'open_plains', `${id} map template`);
  if (spec.suite === 'blackwood') equal(trace.config.map.templateId, 'blackwood_pass', `${id} map template`);
  equal(trace.auditEndgame, true, `${id} result audit`);
  deepStrictEqual(trace.gameOver, gameOver, `${id} official result`);
  equal(trace.hashes.length, ticks + 1, `${id} needs every boundary from 0 to ${ticks}`);
  ok(trace.hashes.every(hash => (hash >>> 0) === hash), `${id} boundary hashes must be unsigned 32-bit integers`);
  let previousTick = -1;
  for (const batch of trace.commandLog) {
    ok(Number.isInteger(batch.tick) && batch.tick > previousTick && batch.tick < ticks && batch.commands.length > 0,
      `${id} invalid command batch at tick ${batch.tick}`);
    previousTick = batch.tick;
  }
  return { initialHash: trace.hashes[0], finalHash: trace.hashes.at(-1), commandBatches: trace.commandLog.length };
}

export function readManifest(directory = fixtureDirectory) {
  const manifest = JSON.parse(readFileSync(join(directory, 'manifest.json'), 'utf8'));
  equal(manifest.version, formatVersion, 'fixed rules manifest version');
  equal(manifest.registry.file, 'registry.json.gz', 'frozen registry file');
  equal(manifest.registry.source, registrySource, 'frozen registry source');
  equal(manifest.cases.length, fixedCases.length, 'fixed rules manifest case count');
  for (const [index, spec] of fixedCases.entries()) {
    const entry = manifest.cases[index];
    for (const key of Object.keys(spec)) deepStrictEqual(entry[key], spec[key], `fixed rules ${spec.id} ${key}`);
    equal(entry.file, `${spec.id}.json.gz`, `${spec.id} fixture filename`);
  }
  return manifest;
}

export function readPayload(directory, entry) {
  const packed = readFileSync(join(directory, entry.file));
  equal(packed.length, entry.gzipBytes, `${entry.file} compressed length`);
  equal(sha256(packed), entry.gzipSha256, `${entry.file} compressed checksum`);
  const bytes = gunzipSync(packed);
  equal(bytes.length, entry.bytes, `${entry.file} JSON length`);
  equal(sha256(bytes), entry.sha256, `${entry.file} JSON checksum`);
  return bytes;
}

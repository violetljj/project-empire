import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';

import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/src/index.ts';
import { SANDBOX_SCENARIOS, SimEngine, createSandboxScenario, generateStarterMap } from '../../packages/sim/src/index.ts';
import { replayRules } from '../../packages/client/src/worker/replay-setup.ts';
import { assignPlayerStarts } from '../../packages/client/src/worker/roster-builder.ts';
import { ENDGAME_SEEDS, ENDGAME_TICKS, sixKingdoms } from '../balance-lab/src/endgame-audit.ts';
import { commandTape } from './command-tape.mjs';

const { values } = parseArgs({ options: { suite: { type: 'string', default: 'all' },
  case: { type: 'string' }, ticks: { type: 'string' }, engine: { type: 'string' },
  'recorded-only': { type: 'boolean', default: false }, diagnose: { type: 'boolean', default: false } } });
const suites = ['maps', 'sandbox', 'endgame', 'blackwood'];
if (values.suite !== 'all' && !suites.includes(values.suite)) throw new Error(`Unknown suite: ${values.suite}`);
if ((values['recorded-only'] || values.diagnose) && !values.engine) {
  throw new Error('--recorded-only and --diagnose need --engine');
}
const tickOverride = values.ticks === undefined ? undefined : Number(values.ticks);
if (tickOverride !== undefined && (!Number.isSafeInteger(tickOverride) || tickOverride < 8)) {
  throw new Error('Provide an integer --ticks of at least 8 to cover sandbox setup');
}
const seed = 42;
const output = resolve('tools/sim-parity/out/match-matrix');
mkdirSync(output, { recursive: true });
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const registryPath = join(output, 'registry.json');
const reference = Object.fromEntries(Object.entries(registry).map(([name, table]) =>
  [name, table instanceof Map ? [...table.values()] : table]));
writeFileSync(registryPath, JSON.stringify(reference) + '\n');

const civs = [...registry.civilizations.values()];
const cases = [
  ...[...registry.mapTemplates.keys()].map((id, i) => ({ suite: 'maps', id, prepare: () => {
    const players = [civs[i % civs.length], civs[(i + 1) % civs.length]].map((civ, playerId) => ({
      playerId, civId: civ.id, name: civ.displayName, team: playerId, colorIndex: playerId,
      isAI: true, aiDifficulty: 'standard',
    }));
    const map = generateStarterMap({ templateId: id, seed, playerCount: players.length });
    const config = { seed, map, players };
    return { config, sim: new SimEngine(registry, config), limit: 600 };
  } })),
  ...SANDBOX_SCENARIOS.map(({ id }) => ({ suite: 'sandbox', id, prepare: () => {
    const scenario = createSandboxScenario(id, registry, seed);
    const config = { seed, map: scenario.map, players: scenario.players };
    return { config, sim: new SimEngine(registry, config), setup: scenario.setup, limit: 600 };
  } })),
  ...ENDGAME_SEEDS.map(seed => ({ suite: 'endgame', id: String(seed), prepare: () => {
    const { sim, opening } = sixKingdoms(registry, seed);
    const replay = sim.exportReplay();
    const config = { ...replayRules(replay), seed, map: sim.map, players: replay.players };
    return { config, sim, input: new Map([[0, [opening]]]), limit: ENDGAME_TICKS, stopAtResult: true };
  } })),
  { suite: 'blackwood', id: 'blackwood-3v3', prepare: prepareBlackwood },
].filter(entry => (values.suite === 'all' || entry.suite === values.suite) && (!values.case || entry.id === values.case));
if (!cases.length) throw new Error('No cases match the requested suite and case');

const verdicts = [];
const suffix = tickOverride === undefined ? '' : `-${tickOverride}`;
for (const entry of cases) {
  const path = join(output, `${entry.suite}-${entry.id}${suffix}.json`);
  const ts = values['recorded-only'] ? JSON.parse(readFileSync(path, 'utf8')).ts : record(entry, path);
  const verdict = values.engine ? compare(values.engine, path, values.diagnose) : undefined;
  verdicts.push({ suite: entry.suite, id: entry.id, trace: path, ts, rust: verdict });
}
const basename = values.case ? `${cases[0].suite}-${cases[0].id}` : values.suite;
const index = join(output, `last-${basename}${suffix}.json`);
writeFileSync(index, JSON.stringify(verdicts, null, 2) + '\n');
console.log(`Wrote ${verdicts.length} case results to ${index}`);
if (verdicts.some(entry => entry.rust && !entry.rust.matches)) process.exitCode = 1;

function prepareBlackwood() {
  const replay = JSON.parse(readFileSync('empire-native/bench/fixtures/forest-t7180.replay.json', 'utf8'));
  const { seed, mapTemplateId, mapSizeTiles, players, spawnLayout } = replay;
  const generated = generateStarterMap({ templateId: mapTemplateId, seed, width: mapSizeTiles,
    height: mapSizeTiles, playerCount: players.length });
  const map = spawnLayout ? assignPlayerStarts(generated, players, spawnLayout) : generated;
  const config = { ...replayRules(replay), seed, map, players };
  const input = new Map();
  const manual = new Set(players.filter(player => !player.isAI).map(player => player.playerId));
  for (const { tick, commands } of replay.commandLog) {
    const userCommands = commands.filter(command => manual.has(command.playerId));
    if (userCommands.length) input.set(tick, [...(input.get(tick) ?? []), ...userCommands]);
  }
  return { config, sim: new SimEngine(registry, config), input, limit: ENDGAME_TICKS,
    stopAtResult: true, archive: replay.checksums };
}

function record(entry, path) {
  const { config, sim, input, setup, limit, archive, stopAtResult } = entry.prepare();
  const decisions = [];
  const tape = commandTape(sim, (id, { tick, playerId, age }, commands) => {
    if (id === 'starter_ai' || id === 'hierarchical_ai') decisions.push({ tick, playerId, age, commands: structuredClone(commands) });
  });
  const end = tickOverride ?? limit;
  const hashes = [sim.computeStateHash()];
  let gameOver = null;
  let stepNs = 0n;
  const step = commands => {
    const startedAt = process.hrtime.bigint();
    tape.step(commands);
    stepNs += process.hrtime.bigint() - startedAt;
    for (const event of sim.drainRenderEvents(-1)) if (event.type === 'game_over') gameOver ??= event;
    hashes.push(sim.computeStateHash());
    if (sim.tick % 6000 === 0) console.log(`${entry.id}: ${sim.tick}/${end}`);
  };
  if (setup) {
    // The production sandbox setup drives its own opening ticks and scripted controllers.
    const original = sim.step;
    sim.step = step;
    try { setup(sim); }
    finally { sim.step = original; }
  }
  while (sim.tick < end && !(stopAtResult && (sim.officialResult || sim.state.allPlayersDefeated))) {
    step(input?.get(sim.tick));
  }
  const observed = new Map(sim.state.checksums.map(({ tick, stateHash }) => [tick, stateHash]));
  const archiveDifference = archive?.filter(check => observed.has(check.tick)).find(check =>
    observed.get(check.tick) !== check.stateHash);
  const ts = { ticks: sim.tick, commandBatches: tape.commandLog.length,
    meanStepMs: Number(stepNs) / (1e6 * sim.tick), finalHash: hashes.at(-1),
    archiveMismatch: archiveDifference ? { tick: archiveDifference.tick, expected: archiveDifference.stateHash,
      actual: observed.get(archiveDifference.tick) } : null };
  writeFileSync(path, JSON.stringify({ config, hashes, commandLog: tape.commandLog, decisions, auditEndgame: true, gameOver, ts }) + '\n');
  console.log(`${entry.id}: ${ts.ticks} ticks, ${ts.commandBatches} batches, TS step mean ${ts.meanStepMs.toFixed(3)} ms`);
  if (ts.archiveMismatch) console.log(`${entry.id}: archived TS checksum already disagrees at tick ${ts.archiveMismatch.tick}`);
  return ts;
}

function compare(executable, path, diagnose) {
  const result = spawnSync(resolve(executable), ['--fail-fast', registryPath, path], { encoding: 'utf8' });
  if (result.error) throw result.error;
  const detail = [result.stdout.trim(), result.stderr.trim()].filter(Boolean).join('\n');
  if (detail) console.log(detail);
  const first = /first mismatch at boundary (\d+), TS=(\d+), Rust=(\d+)/.exec(detail);
  const mismatch = first ? { boundary: Number(first[1]), expected: Number(first[2]), actual: Number(first[3]) } : null;
  const diagnostics = diagnose && mismatch?.boundary ? probe(executable, path, mismatch.boundary) : undefined;
  return { matches: result.status === 0, mismatch, detail, diagnostics };
}

function probe(executable, path, boundary) {
  // A scan compares every boundary even if the hashes rejoin later. Replay
  // only the first divergent prefix with the entity/movement/resource probes.
  const extracted = spawnSync(process.execPath, ['tools/sim-parity/economy-trace.mjs', path, String(boundary)], { encoding: 'utf8' });
  if (extracted.error) throw extracted.error;
  if (extracted.status !== 0) {
    console.error(extracted.stderr);
    return { extractionFailed: extracted.stderr.trim() };
  }
  const prefix = path.replace(/\.json$/, `-boundary-${boundary}.json`);
  const compared = spawnSync(resolve(executable), [registryPath, prefix], { encoding: 'utf8' });
  if (compared.error) throw compared.error;
  const result = [compared.stdout.trim(), compared.stderr.trim()].filter(Boolean).join('\n');
  console.log(result);
  return { trace: prefix, result };
}

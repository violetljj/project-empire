import { isDeepStrictEqual, parseArgs } from 'node:util';
import { AIDifficultySchema, type ReplayDocument, type ResourceBundle } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, generateStarterMap, type MatchPlayerConfig } from '@empire/sim';
import { duels, roundRobin } from './schedule.js';
import { adjudicate, DepositCounter, summarizePlayer, TournamentStandings } from './statistics.js';

const { values } = parseArgs({ options: {
  matches: { type: 'string' },
  ticks: { type: 'string', default: '600' },
  seed: { type: 'string', default: '1000' },
  'difficulty-a': { type: 'string' },
  'difficulty-b': { type: 'string' },
  'mirror-civ': { type: 'string' },
  civA: { type: 'string' },
  civB: { type: 'string' },
  'round-robin': { type: 'boolean' },
  help: { type: 'boolean', short: 'h' },
} });
if (values.help) {
  console.log('pnpm sim:arena [--matches N] [--ticks N] [--seed N] [--difficulty-a LEVEL] [--difficulty-b LEVEL]');
  console.log('  Default: 2 matches x 600 ticks, grandmaster vs casual; --mirror-civ CIV pins both seats.');
  console.log('  --civA CIV --civB CIV: compare chosen civs, switching starting positions on the return leg. One pinned civ is also supported.');
  console.log('  --round-robin: every civ plays every opponent in both seats. --matches N repeats the entire circuit N times (default 1).');
  console.log('  Civ comparisons default to standard vs standard. A single explicit level sets both; distinct levels are supported.');
  console.log('  Levels: ' + AIDifficultySchema.options.join(', '));
  process.exit(0);
}
function integerArg(value: string | undefined, name: string, min: number): number {
  const n = Number(value);
  if (!Number.isSafeInteger(n) || n < min) throw new Error(`Invalid --${name}: ${value}`);
  return n;
}
const tournament = values['round-robin'] ?? false;
const civComparison = tournament || values.civA !== undefined || values.civB !== undefined;
const matches = integerArg(values.matches ?? (tournament ? '1' : '2'), 'matches', 1);
const ticks = integerArg(values.ticks, 'ticks', 1);
const firstSeed = integerArg(values.seed, 'seed', 0);
const difficultyA = AIDifficultySchema.parse(values['difficulty-a'] ?? (civComparison ? values['difficulty-b'] ?? 'standard' : 'grandmaster'));
const difficultyB = AIDifficultySchema.parse(values['difficulty-b'] ?? (civComparison ? difficultyA : 'casual'));
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civIds = [...registry.civilizations.keys()];
const mirrorCiv = values['mirror-civ'];
for (const civ of [values.civA, values.civB, mirrorCiv]) {
  if (civ !== undefined) registry.getCivilization(civ);
}
if (tournament && (values.civA !== undefined || values.civB !== undefined || mirrorCiv !== undefined)) {
  throw new Error('--round-robin uses all registry civilizations; use --civA, --civB or --mirror-civ in duel mode.');
}
if (mirrorCiv !== undefined && (values.civA !== undefined || values.civB !== undefined)) {
  throw new Error('Choose --mirror-civ or --civA/--civB to assign the duel civilizations.');
}

function createEngine(seed: number, players: MatchPlayerConfig[], templateId = 'open_plains', size = 64) {
  const map = generateStarterMap({ templateId, seed, width: size, height: size, playerCount: players.length });
  return new SimEngine(registry, { seed, map, players });
}

function verifyRun(engine: SimEngine, expected: ReplayDocument, finalHash: number, label: string): void {
  const actual = engine.exportReplay();
  for (const key of ['checksums', 'commandLog'] as const) {
    const wanted = expected[key];
    const observed = actual[key];
    const limit = Math.max(wanted.length, observed.length);
    for (let i = 0; i < limit; i++) {
      if (!isDeepStrictEqual(wanted[i], observed[i])) {
        throw new Error(`${label} desync in ${key} at tick ${wanted[i]?.tick ?? observed[i]?.tick}`);
      }
    }
  }
  const actualHash = engine.computeStateHash();
  if (actualHash !== finalHash) {
    throw new Error(`${label} final hash mismatch: expected ${finalHash}, got ${actualHash}`);
  }
}

function verifyReplay(document: ReplayDocument, finalHash: number): void {
  const humanSeats = document.players.map(p => ({ ...p, isAI: false }));
  const engine = createEngine(document.seed, humanSeats, document.mapTemplateId, document.mapSizeTiles);
  let cursor = 0;
  for (let tick = 0; tick < ticks; tick++) {
    const bundle = document.commandLog[cursor];
    if (bundle?.tick === tick) {
      engine.step(bundle.commands);
      cursor++;
    } else {
      engine.step();
    }
  }
  verifyRun(engine, document, finalHash, `AI-off command replay, seed=${document.seed} [${document.players.map(p => p.civId)}]`);
}

function resources(bundle: ResourceBundle): string {
  return `F=${bundle.food} W=${bundle.wood} G=${bundle.gold} S=${bundle.stone}`;
}

const tally = {
  decisive: { a: 0, b: 0, draws: 0 },
  timed: { a: 0, b: 0, draws: 0 },
};
const standings = new TournamentStandings();
const totalMatches = tournament ? matches * civIds.length * (civIds.length - 1) : matches;
const fixtures = tournament ? roundRobin(civIds, matches, firstSeed) :
  duels(civIds, matches, firstSeed, difficultyA === difficultyB, values.civA, values.civB, mirrorCiv);
let played = 0;
let checkpoints = 0;
console.log(`[sim-arena] ${tournament ? 'Double round-robin: ' : ''}${totalMatches} matches x ${ticks} ticks: A=${difficultyA} B=${difficultyB}; independent AI rerun + AI-off command replay.`);
for (const { seed, civs, seatA } of fixtures) {
  const players = civs.map((civId, playerId) => {
    const aiDifficulty = playerId === seatA ? difficultyA : difficultyB;
    return { playerId, team: playerId, colorIndex: playerId, name: `AI_${civId}`, civId, aiDifficulty, isAI: true };
  });

  const live = createEngine(seed, players);
  const income = new DepositCounter(live);
  const started = performance.now();
  for (let tick = 0; tick < ticks; tick++) {
    live.step();
    income.sample(live);
  }
  const elapsedMs = performance.now() - started;
  const document = live.exportReplay();
  const finalHash = live.computeStateHash();
  const repeat = createEngine(seed, players);
  for (let tick = 0; tick < ticks; tick++) repeat.step();
  verifyRun(repeat, document, finalHash, `Independent AI rerun, seed=${seed} [${civs}]`);
  verifyReplay(document, finalHash);

  const events = live.getRenderSnapshot(0).events;
  const sides = players.map(p => summarizePlayer(live, p.playerId, events));
  const result = adjudicate(sides, events);
  const record = result.mode === 'time-score' ? tally.timed : tally.decisive;
  const winner = result.winner === undefined ? 'draw' : result.winner === seatA ? 'A' : 'B';
  if (winner === 'draw') record.draws++;
  else if (winner === 'A') record.a++;
  else record.b++;

  played++;
  checkpoints += document.checksums.length;
  if (tournament) {
    for (const side of sides) standings.add(side, result, ticks, income);
    continue;
  }
  console.log(`  Match #${played} seed=${seed} hash=0x${finalHash.toString(16).padStart(8, '0')} OK [100% DETERMINISTIC] | ` +
    `${document.checksums.length} checkpoints, ${elapsedMs.toFixed(1)}ms (${Math.round(ticks * 1000 / elapsedMs)} live ticks/s) | ${result.mode}=${winner}`);
  for (const s of sides) {
    const p = s.player;
    console.log(`    P${p.playerId} ${p.playerId === seatA ? 'A' : 'B'} ${p.aiDifficulty} ${p.civId}: score=${p.score} age=${p.age}` +
      (s.ageUps.length ? ` (${s.ageUps.map(e => `${e.newAge}@${e.tick}`).join(', ')})` : '') +
      ` pop=${p.population}/${p.populationCap} gatherers=${s.gathering}/${s.workers} workers` +
      ` army=${s.army} (peak=${s.armyPeak} lost=${s.armyLost}) | delivered ${resources(income.totals.get(p.playerId)!)} | stock ${resources(p.resources)}`);
  }
}
if (tournament) {
  console.log('[sim-arena] Conquest and time-score columns are W-L-D. Win % counts all fixtures. res/min = delivered resources per simulated minute; worker-min includes idle and building time.');
  console.log('[sim-arena] Age columns show the mean arrival m:ss among games reaching the age (reached/played).');
  console.table(standings.table(civIds));
  console.log(`[sim-arena] AI reruns ${played}/${totalMatches}; AI-off replays ${played}/${totalMatches}; verified checkpoints per pass ${checkpoints}.`);
}
for (const [mode, record] of Object.entries(tally)) {
  const label = mode === 'decisive' ? 'Conquest/game-over' : 'Time limit (engine score)';
  console.log(`[sim-arena] ${label}: A wins=${record.a}, B wins=${record.b}, draws=${record.draws}.`);
}
console.log('[sim-arena] ALL DETERMINISM CHECKS PASSED.');

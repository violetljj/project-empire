import { isDeepStrictEqual, parseArgs } from 'node:util';
import { AIDifficultySchema, type ReplayDocument, type ResourceBundle } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, generateStarterMap, type MatchPlayerConfig } from '@empire/sim';
import { adjudicate, DepositCounter, summarizePlayer } from './statistics.js';

const { values } = parseArgs({ options: {
  matches: { type: 'string', default: '2' },
  ticks: { type: 'string', default: '600' },
  seed: { type: 'string', default: '1000' },
  'difficulty-a': { type: 'string', default: 'grandmaster' },
  'difficulty-b': { type: 'string', default: 'casual' },
  'mirror-civ': { type: 'string' },
  help: { type: 'boolean', short: 'h' },
} });
if (values.help) {
  console.log('pnpm sim:arena [--matches N] [--ticks N] [--seed N] [--difficulty-a LEVEL] [--difficulty-b LEVEL] [--mirror-civ CIV_ID]');
  console.log('Defaults: 2 matches x 600 ticks, grandmaster vs casual. Each pair swaps difficulties on an identical map with fixed civs per seat.');
  console.log('Levels: ' + AIDifficultySchema.options.join(', ') + '. Use --mirror-civ to give both seats the same civilization.');
  process.exit(0);
}
function integerArg(value: string | undefined, name: string, min: number): number {
  const n = Number(value);
  if (!Number.isSafeInteger(n) || n < min) throw new Error(`Invalid --${name}: ${value}`);
  return n;
}
const matches = integerArg(values.matches, 'matches', 1);
const ticks = integerArg(values.ticks, 'ticks', 1);
const firstSeed = integerArg(values.seed, 'seed', 0);
const difficultyA = AIDifficultySchema.parse(values['difficulty-a']);
const difficultyB = AIDifficultySchema.parse(values['difficulty-b']);
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civIds = [...registry.civilizations.keys()];
const mirrorCiv = values['mirror-civ'];
if (mirrorCiv !== undefined) registry.getCivilization(mirrorCiv);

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
  verifyRun(engine, document, finalHash, 'AI-off command replay');
}

function resources(bundle: ResourceBundle): string {
  return `F=${bundle.food} W=${bundle.wood} G=${bundle.gold} S=${bundle.stone}`;
}

const tally = {
  decisive: { a: 0, b: 0, draws: 0 },
  timed: { a: 0, b: 0, draws: 0 },
};
console.log(`[sim-arena] ${matches} matches x ${ticks} ticks: A=${difficultyA} B=${difficultyB}; independent AI rerun + AI-off command replay.`);
for (let m = 0; m < matches; m++) {
  // Fix everything except the policy assigned to each seat within a pair.
  const pair = difficultyA === difficultyB ? m : Math.floor(m / 2);
  const seatA = difficultyA === difficultyB ? 0 : m % 2;
  const seed = firstSeed + pair * 97;
  const players = [0, 1].map(playerId => {
    const civId = mirrorCiv ?? civIds[(pair * 2 + playerId) % civIds.length]!;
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
  verifyRun(repeat, document, finalHash, 'Independent AI rerun');
  verifyReplay(document, finalHash);

  const events = live.getRenderSnapshot(0).events;
  const sides = players.map(p => summarizePlayer(live, p.playerId, events));
  const result = adjudicate(sides, events);
  const record = result.mode === 'time-score' ? tally.timed : tally.decisive;
  const winner = result.winner === undefined ? 'draw' : result.winner === seatA ? 'A' : 'B';
  if (winner === 'draw') record.draws++;
  else if (winner === 'A') record.a++;
  else record.b++;

  console.log(`  Match #${m + 1} seed=${seed} hash=0x${finalHash.toString(16).padStart(8, '0')} OK [100% DETERMINISTIC] | ` +
    `${document.checksums.length} checkpoints, ${elapsedMs.toFixed(1)}ms (${Math.round(ticks * 1000 / elapsedMs)} live ticks/s) | ${result.mode}=${winner}`);
  for (const s of sides) {
    const p = s.player;
    console.log(`    P${p.playerId} ${p.playerId === seatA ? 'A' : 'B'} ${p.aiDifficulty} ${p.civId}: score=${p.score} age=${p.age}` +
      (s.ageUps.length ? ` (${s.ageUps.join(', ')})` : '') +
      ` pop=${p.population}/${p.populationCap} gatherers=${s.gathering}/${s.workers} workers` +
      ` army=${s.army} (peak=${s.armyPeak} lost=${s.armyLost}) | delivered ${resources(income.totals.get(p.playerId)!)} | stock ${resources(p.resources)}`);
  }
}
for (const [mode, record] of Object.entries(tally)) {
  const label = mode === 'decisive' ? 'Conquest/game-over' : 'Time limit (engine score)';
  console.log(`[sim-arena] ${label}: A wins=${record.a}, B wins=${record.b}, draws=${record.draws}.`);
}
console.log('[sim-arena] ALL DETERMINISM CHECKS PASSED.');

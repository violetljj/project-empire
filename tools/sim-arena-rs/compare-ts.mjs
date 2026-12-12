import { createReadStream, readFileSync } from 'node:fs';
import { createGunzip, gunzipSync } from 'node:zlib';
import { dirname, join } from 'node:path';
import { createInterface } from 'node:readline';

const usage = 'node tools/sim-arena-rs/compare-ts.mjs <rust-output>/games.json <ts-arena-report.json>';

async function readSettings(gamesPath) {
  const compact = gamesPath.endsWith('.gz');
  const input = createReadStream(join(dirname(gamesPath), compact ? 'checkpoint.jsonl.gz' : 'checkpoint.jsonl'));
  const stream = compact ? input.pipe(createGunzip()) : input;
  if (compact) input.on('error', error => stream.destroy(error));
  const lines = createInterface({ input: stream, crlfDelay: Infinity });
  try {
    for await (const line of lines) return JSON.parse(line).settings;
    throw new Error('Empty Rust checkpoint');
  } finally {
    lines.close();
    stream.destroy();
    input.destroy();
  }
}

function equal(label, rust, ts) {
  if (rust !== ts) throw new Error(`${label} mismatch: Rust ${JSON.stringify(rust)}, TS ${JSON.stringify(ts)}`);
}

function tsOutcome({ result }) {
  if (result.mode === 'time-score') return { kind: 'timeout' };
  if (!['game-over', 'conquest'].includes(result.mode)) throw new Error(`Unknown TS outcome: ${result.mode}`);
  return result.winner === undefined ? { kind: 'draw' } : { kind: 'win', seat: result.winner };
}

function validateEndpoint(label, outcome, ticks, limit) {
  if (!['win', 'draw', 'timeout'].includes(outcome.kind)
      || (outcome.kind === 'win' && ![0, 1].includes(outcome.seat))) {
    throw new Error(`${label}: invalid outcome ${JSON.stringify(outcome)}`);
  }
  if (!Number.isInteger(ticks) || ticks < 1 || ticks > limit || (outcome.kind === 'timeout' && ticks !== limit)) {
    throw new Error(`${label}: ${outcome.kind} at tick ${ticks} with budget ${limit}`);
  }
}

const percent = (wins, total) => total ? 100 * wins / total : null;
const difference = (rust, ts) => rust === null || ts === null ? null : rust - ts;

function summarize(games) {
  const byCivilization = new Map();
  const seatWins = [0, 0];
  let draws = 0, timeouts = 0;
  for (const { civs, outcome } of games) {
    if (outcome.kind === 'draw') draws++;
    if (outcome.kind === 'timeout') timeouts++;
    if (outcome.kind === 'win') seatWins[outcome.seat]++;
    for (const [seat, civ] of civs.entries()) {
      const tally = byCivilization.get(civ) ?? { appearances: 0, decisiveAppearances: 0, wins: 0 };
      tally.appearances++;
      if (outcome.kind === 'win') {
        tally.decisiveAppearances++;
        if (outcome.seat === seat) tally.wins++;
      }
      byCivilization.set(civ, tally);
    }
  }
  return {
    games: games.length, seatWins, formalDraws: draws, timeouts,
    seat0WinPctAllGames: percent(seatWins[0], games.length),
    seat0WinPctDecisive: percent(seatWins[0], seatWins[0] + seatWins[1]),
    byCivilization: Object.fromEntries([...byCivilization].map(([civ, t]) => [civ, {
      ...t, winPctAll: percent(t.wins, t.appearances), winPctDecisive: percent(t.wins, t.decisiveAppearances),
    }])),
  };
}

function timeoutScores() {
  return { observed: 0, missing: 0, leadsBySeat: [0, 0], leadsByCivilization: {}, ties: 0 };
}

function countScore(tally, civs, seat) {
  tally.observed++;
  if (seat === undefined) tally.ties++;
  else {
    if (![0, 1].includes(seat)) throw new Error(`Invalid score leader seat ${seat}`);
    tally.leadsBySeat[seat]++;
    tally.leadsByCivilization[civs[seat]] = (tally.leadsByCivilization[civs[seat]] ?? 0) + 1;
  }
}

async function compare(rustPath, tsPath) {
  const bytes = readFileSync(rustPath);
  const raw = JSON.parse((rustPath.endsWith('.gz') ? gunzipSync(bytes) : bytes).toString('utf8'));
  const ts = JSON.parse(readFileSync(tsPath, 'utf8'));
  const settings = await readSettings(rustPath);
  equal('Tick budget', settings.maxTicks, ts.metadata.ticks);
  equal('A difficulty', settings.difficulty, ts.metadata.difficultyA);
  equal('B difficulty', settings.difficulty, ts.metadata.difficultyB);
  equal('Stop on game-over', true, ts.metadata.stopOnGameover);
  equal('Played games', raw.length, ts.matches.length);
  if (!raw.length) throw new Error('Reports contain no games');

  const rustGames = [], tsGames = [], disagreementIndices = [];
  const rustTimeoutScores = timeoutScores(), tsTimeoutScores = timeoutScores(), tsModes = {};
  let equalFinalHashes = 0;
  for (const [index, r] of raw.entries()) {
    const t = ts.matches[index];
    const label = `Fixture ${index}`;
    equal(`${label} Rust index`, r.index, index);
    equal(`${label} TS index`, t.index, index);
    equal(`${label} seed`, r.seed, t.seed);
    equal(`${label} Rust map vs checkpoint`, settings.map, r.map);
    equal(`${label} map`, r.map, t.templateId);
    equal(`${label} size`, settings.size, t.size);
    const civs = r.seats.map(s => s.civ);
    equal(`${label} seat 0`, civs[0], t.civs[0]);
    equal(`${label} seat 1`, civs[1], t.civs[1]);
    if (![0, 1].includes(t.seatA)) throw new Error(`${label}: invalid TS A seat ${t.seatA}`);
    if (settings.civA) equal(`${label} pinned A`, settings.civA, t.civs[t.seatA]);
    if (settings.civB) equal(`${label} pinned B`, settings.civB, t.civs[1 - t.seatA]);
    const outcome = tsOutcome(t);
    validateEndpoint(`${label} Rust`, r.outcome, r.ticks, settings.maxTicks);
    validateEndpoint(`${label} TS`, outcome, t.ticksPlayed, settings.maxTicks);
    tsModes[t.result.mode] = (tsModes[t.result.mode] ?? 0) + 1;
    if (outcome.kind === 'timeout') countScore(tsTimeoutScores, civs, t.result.winner);
    if (r.outcome.kind === 'timeout') {
      if (r.finalScores == null) rustTimeoutScores.missing++;
      else {
        if (!Array.isArray(r.finalScores) || r.finalScores.length !== 2 || !r.finalScores.every(Number.isInteger)) {
          throw new Error(`${label}: invalid Rust finalScores`);
        }
        const [first, second] = r.finalScores;
        countScore(rustTimeoutScores, civs, first === second ? undefined : Number(second > first));
      }
    }
    if (r.outcome.kind !== outcome.kind || r.outcome.seat !== outcome.seat) disagreementIndices.push(index);
    if (r.ticks === t.ticksPlayed && r.stateHash === t.finalHash) equalFinalHashes++;
    rustGames.push({ civs, outcome: r.outcome });
    tsGames.push({ civs, outcome });
  }
  const rust = summarize(rustGames), typescript = summarize(tsGames);
  return {
    matchedFixtures: raw.length, maxTicks: settings.maxTicks, size: settings.size, difficulty: settings.difficulty,
    rust, typescript, rustMinusTsPercentagePoints: {
      seat0AllGames: difference(rust.seat0WinPctAllGames, typescript.seat0WinPctAllGames),
      seat0Decisive: difference(rust.seat0WinPctDecisive, typescript.seat0WinPctDecisive),
      byCivilization: Object.fromEntries(Object.entries(rust.byCivilization).map(([civ, row]) => [civ, {
        allAppearances: difference(row.winPctAll, typescript.byCivilization[civ].winPctAll),
        decisiveAppearances: difference(row.winPctDecisive, typescript.byCivilization[civ].winPctDecisive),
      }])),
    },
    tsAdjudicationModes: tsModes, rustTimeoutScores, tsTimeoutScores,
    pairedOutcomeDisagreements: disagreementIndices, equalFinalTickAndHash: equalFinalHashes,
  };
}

const args = process.argv.slice(2);
if (args.length === 1 && args[0] === '--help') console.log(usage);
else {
  try {
    if (args.length !== 2) throw new Error(usage);
    console.log(JSON.stringify(await compare(...args), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

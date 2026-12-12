import { createHash, randomUUID } from 'node:crypto';
import { mkdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { AGE_ORDER, SIM_TPS, type AgeId, type ResourceBundle } from '@empire/contracts';
import type { MatchOutput } from './match.js';
import { timingPath, writeTrace } from './trace.js';
export { timingPath };

export interface ReportOptions {
  ticks: number;
  sampleEvery: number;
  difficultyA: string;
  difficultyB: string;
  stopOnGameover: boolean;
}

function newArrivals() {
  return Object.fromEntries(AGE_ORDER.map(age => [age, { reached: 0, sumTicks: 0 }])) as
    Record<AgeId, { reached: number; sumTicks: number }>;
}

function newRecord(civId: string) {
  return {
    civId, games: 0, ticks: 0, workerTicks: 0, idleWorkerTicks: 0, verified: 0,
    decisive: { wins: 0, losses: 0, draws: 0 }, timed: { wins: 0, losses: 0, draws: 0 },
    income: 0, delivered: 0, finalGold: 0, kills: 0, unitLosses: 0, armyPeak: 0,
    arrivals: newArrivals(),
  };
}

function total(bundle: ResourceBundle): number {
  return bundle.food + bundle.wood + bundle.gold + bundle.stone;
}

interface AgeArrival {
  reached: number;
  meanSeconds: number | null;
  reachPct: number;
}

function ageSummary(arrivals: ReturnType<typeof newArrivals>, games: number): Record<AgeId, AgeArrival> {
  const ages = AGE_ORDER.map(age => {
    const { reached, sumTicks } = arrivals[age];
    return [age, { reached, meanSeconds: reached ? sumTicks / (reached * SIM_TPS) : null,
      reachPct: games ? reached * 100 / games : 0 }] as const;
  });
  return Object.fromEntries(ages) as Record<AgeId, AgeArrival>;
}

function summarize(row: ReturnType<typeof newRecord>) {
  const { arrivals, finalGold, ...stats } = row;
  return {
    ...stats,
    meanFinalGold: finalGold / row.games,
    decisiveWinPct: row.decisive.wins * 100 / row.games,
    timedLeadPct: row.timed.wins * 100 / row.games,
    winPct: (row.decisive.wins + row.timed.wins) * 100 / row.games,
    resPerMinute: row.income * 60 * SIM_TPS / row.ticks,
    deliveredPerMinute: row.delivered * 60 * SIM_TPS / row.ticks,
    deliveredPerWorkerMinute: row.workerTicks ? row.delivered * 60 * SIM_TPS / row.workerTicks : null,
    idleWorkerPct: row.workerTicks ? row.idleWorkerTicks * 100 / row.workerTicks : null,
    ageArrivals: ageSummary(arrivals, row.games),
  };
}

function fixtureKey(match: MatchOutput): string {
  return JSON.stringify([match.seed, match.civs, match.seatA, match.templateId, match.size]);
}

export function buildReport(matches: readonly MatchOutput[], options: ReportOptions) {
  const rows = new Map<string, ReturnType<typeof newRecord>>();
  const sorted = [...matches].sort((a, b) => a.index - b.index);
  const decisive = { a: 0, b: 0, draws: 0 };
  const timed = { a: 0, b: 0, draws: 0 };
  const winsByReason = new Map<string, number>();
  const arrivals = { a: newArrivals(), b: newArrivals() };
  let ticksPlayed = 0;
  let verified = 0;
  let verifiedCheckpoints = 0;
  const details = sorted.map(match => {
    const { result, seatA, ticksPlayed: ticks } = match;
    const counts = result.mode === 'time-score' ? timed : decisive;
    const winner = result.winner === undefined ? 'draws' : result.winner === seatA ? 'a' : 'b';
    counts[winner]++;
    if (result.mode !== 'time-score' && result.winner !== undefined) {
      const reason = match.victoryReason ?? result.mode;
      winsByReason.set(reason, (winsByReason.get(reason) ?? 0) + 1);
    }
    ticksPlayed += ticks;
    verified += Number(match.verified);
    if (match.verified) verifiedCheckpoints += match.checkpoints;
    for (const p of match.telemetry.players) {
      const row = rows.get(p.civId) ?? newRecord(p.civId);
      rows.set(p.civId, row);
      row.games++;
      row.ticks += ticks;
      row.verified += Number(match.verified);
      row.workerTicks += p.workerTicks;
      row.idleWorkerTicks += p.idleWorkerTicks;
      row.income += total(p.income);
      row.delivered += total(p.delivered);
      row.finalGold += p.resources.gold;
      row.kills += p.kills;
      row.unitLosses += p.unitLosses;
      row.armyPeak = Math.max(row.armyPeak, p.armyPeak);
      const results = result.mode === 'time-score' ? row.timed : row.decisive;
      const outcome = result.winner === undefined ? 'draws' : result.winner === p.playerId ? 'wins' : 'losses';
      results[outcome]++;
      const sideArrivals = p.playerId === seatA ? arrivals.a : arrivals.b;
      for (const age of AGE_ORDER) {
        const arrival = p.ageArrivalTicks[age];
        if (arrival == null) continue;
        for (const tally of [row.arrivals[age], sideArrivals[age]]) {
          tally.reached++;
          tally.sumTicks += arrival;
        }
      }
    }
    return {
      fixtureKey: fixtureKey(match), index: match.index, seed: match.seed,
      civs: match.civs, seatA, templateId: match.templateId, size: match.size,
      ticksPlayed: ticks, finishTick: match.finishTick, result, victoryReason: match.victoryReason ?? null,
      finalHash: match.finalHash, verified: match.verified, checkpoints: match.checkpoints,
      telemetry: match.telemetry,
    };
  });
  return {
    formatVersion: 1,
    metadata: {
      ticks: options.ticks, sampleEvery: options.sampleEvery, simTicksPerSecond: SIM_TPS,
      difficultyA: options.difficultyA, difficultyB: options.difficultyB, stopOnGameover: options.stopOnGameover,
      timingFile: '<report-stem>.timing.json',
      metrics: {
        resPerMinute: 'Positive stockpile credits since tick 0 / simulated minutes, including trade, tribute and refunds.',
        deliveredPerMinute: 'Resources delivered by gatherers / simulated minutes.',
        idleWorkerPct: '100 * idle worker-ticks / total worker-ticks, observed at the start of each step.',
        decisiveWinPct: 'Formal wins / all games × 100.',
        timedLeadPct: 'Score leads in unfinished games at the time limit / all games × 100.',
        meanFinalGold: 'Gold in the final stockpile per player-game for this civilization.',
        winPct: 'Combined formal wins and time-limit leads / all games × 100.',
        ageArrivals: 'Mean simulated seconds among those reaching the age. Reach percentage uses all games.',
        killDeathRatio: 'Enemy unit kills credited by the engine / own unit deaths, including workers. Null for zero deaths.',
      },
    },
    global: { matches: sorted.length, ticksPlayed, verified, verifiedCheckpoints, decisive, timed,
      decisiveWinsByReason: Object.fromEntries(winsByReason),
      ageArrivals: { a: ageSummary(arrivals.a, sorted.length), b: ageSummary(arrivals.b, sorted.length) } },
    civilizations: [...rows.keys()].sort().map(id => summarize(rows.get(id)!)),
    matches: details,
  };
}

export type ArenaReport = ReturnType<typeof buildReport>;

export function formatAgeArrival(age: AgeArrival, games: number): string {
  const seconds = Math.round(age.meanSeconds ?? 0);
  const time = age.meanSeconds === null ? '—' : `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  return `${time} (${age.reached}/${games}, ${Number(age.reachPct.toFixed(1))}%)`;
}

export function standingsTable(report: ArenaReport, civIds: readonly string[]) {
  return civIds.flatMap(civId => {
    const row = report.civilizations.find(civ => civ.civId === civId);
    if (!row) return [];
    const wld = (v: typeof row.decisive) => `${v.wins}-${v.losses}-${v.draws}`;
    return [{
      civilization: civId, games: row.games, decisive: wld(row.decisive), timed: wld(row.timed),
      'decisive %': row.decisiveWinPct.toFixed(1), 'timed %': row.timedLeadPct.toFixed(1),
      feudal: formatAgeArrival(row.ageArrivals.feudal, row.games), castle: formatAgeArrival(row.ageArrivals.castle, row.games),
      imperial: formatAgeArrival(row.ageArrivals.imperial, row.games),
      'mean final gold': row.meanFinalGold.toFixed(1),
      'res/min': row.deliveredPerMinute.toFixed(1), 'res/worker-min': row.deliveredPerWorkerMinute?.toFixed(2) ?? '--',
      verified: `${row.verified}/${row.games}`,
    }];
  });
}

/** Merge overlapping worker live intervals. Startup, verification and idle gaps are measured separately. */
export function buildTimings(matches: readonly MatchOutput[], workers: number, wallMs: number) {
  const spans = matches.map(({ timing }) => [timing.liveStartedMs, timing.liveMs] as const)
    .sort(([a], [b]) => a - b);
  let coveredUntil = -Infinity;
  let liveWallMs = 0;
  for (const [start, duration] of spans) {
    const end = start + duration;
    liveWallMs += Math.max(0, end - Math.max(start, coveredUntil));
    coveredUntil = Math.max(coveredUntil, end);
  }
  const ticks = matches.reduce((sum, match) => sum + match.ticksPlayed, 0);
  const workerLiveMs = matches.reduce((sum, match) => sum + match.timing.liveMs, 0);
  const rate = (ms: number) => ms > 0 ? 1000 * ticks / ms : 0;
  return {
    formatVersion: 1, workers, wallMs, liveWallMs, workerLiveMs,
    liveTicksPerSecond: rate(liveWallMs), wallTicksPerSecond: rate(wallMs),
    matchesPerSecond: wallMs > 0 ? matches.length * 1000 / wallMs : 0,
    perWorkerLiveTicksPerSecond: rate(workerLiveMs), msPerTick: ticks ? workerLiveMs / ticks : 0,
    matches: [...matches].sort((a, b) => a.index - b.index).map(match => ({
      index: match.index, fixtureKey: fixtureKey(match), ticksPlayed: match.ticksPlayed, ...match.timing,
    })),
  };
}

export type ArenaTimings = ReturnType<typeof buildTimings>;

export function reportDigest(data: string | Uint8Array): string {
  return createHash('sha256').update(data).digest('hex');
}

export function writeReport(filename: string, report: ArenaReport, timings: ArenaTimings): void {
  const main = resolve(filename);
  const companion = timingPath(main);
  const suffix = `.${randomUUID()}.tmp`;
  mkdirSync(dirname(main), { recursive: true });
  try {
    let evidence;
    if (main.endsWith('.gz')) evidence = writeTrace(main + suffix, report);
    else {
      if (report.matches.some(match => match.telemetry.packed)) throw new Error('Packed samples require a .gz report');
      const data = JSON.stringify(report, null, 2) + '\n';
      writeFileSync(main + suffix, data);
      evidence = { reportSha256: reportDigest(data) };
    }
    writeFileSync(companion + suffix, JSON.stringify({ ...timings, ...evidence }, null, 2) + '\n');
    renameSync(companion + suffix, companion);
    renameSync(main + suffix, main);
  } finally {
    rmSync(main + suffix, { force: true });
    rmSync(companion + suffix, { force: true });
  }
}

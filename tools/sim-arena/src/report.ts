import { createHash, randomUUID } from 'node:crypto';
import { mkdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, parse, resolve } from 'node:path';
import { AGE_ORDER, SIM_TPS, type AgeId, type ResourceBundle } from '@empire/contracts';
import type { MatchOutput } from './match.js';

export interface ReportOptions {
  ticks: number;
  sampleEvery: number;
  difficultyA: string;
  difficultyB: string;
  stopOnGameover: boolean;
}

function newRecord(civId: string) {
  return {
    civId, games: 0, ticks: 0, workerTicks: 0, idleWorkerTicks: 0, verified: 0,
    decisive: { wins: 0, losses: 0, draws: 0 }, timed: { wins: 0, losses: 0, draws: 0 },
    income: 0, delivered: 0, kills: 0, unitLosses: 0, armyPeak: 0,
    arrivals: Object.fromEntries(AGE_ORDER.map(age => [age, { reached: 0, sumTicks: 0 }])) as
      Record<AgeId, { reached: number; sumTicks: number }>,
  };
}

function total(bundle: ResourceBundle): number {
  return bundle.food + bundle.wood + bundle.gold + bundle.stone;
}

function summarize(row: ReturnType<typeof newRecord>) {
  const ages = AGE_ORDER.map(age => {
    const { reached, sumTicks } = row.arrivals[age];
    return [age, { reached, meanSeconds: reached ? sumTicks / (reached * SIM_TPS) : null }] as const;
  });
  const { arrivals: _arrivals, ...stats } = row;
  return {
    ...stats,
    winPct: (row.decisive.wins + row.timed.wins) * 100 / row.games,
    resPerMinute: row.income * 60 * SIM_TPS / row.ticks,
    deliveredPerMinute: row.delivered * 60 * SIM_TPS / row.ticks,
    deliveredPerWorkerMinute: row.workerTicks ? row.delivered * 60 * SIM_TPS / row.workerTicks : null,
    idleWorkerPct: row.workerTicks ? row.idleWorkerTicks * 100 / row.workerTicks : null,
    ageArrivals: Object.fromEntries(ages) as Record<AgeId, typeof ages[number][1]>,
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
  let ticksPlayed = 0;
  let verified = 0;
  let verifiedCheckpoints = 0;
  const details = sorted.map(match => {
    const { result, seatA, ticksPlayed: ticks } = match;
    const counts = result.mode === 'time-score' ? timed : decisive;
    const winner = result.winner === undefined ? 'draws' : result.winner === seatA ? 'a' : 'b';
    counts[winner]++;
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
      row.kills += p.kills;
      row.unitLosses += p.unitLosses;
      row.armyPeak = Math.max(row.armyPeak, p.armyPeak);
      const results = result.mode === 'time-score' ? row.timed : row.decisive;
      const outcome = result.winner === undefined ? 'draws' : result.winner === p.playerId ? 'wins' : 'losses';
      results[outcome]++;
      for (const age of AGE_ORDER) {
        const arrival = p.ageArrivalTicks[age];
        if (arrival == null) continue;
        row.arrivals[age].reached++;
        row.arrivals[age].sumTicks += arrival;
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
        ageArrivals: 'Mean simulated seconds among players reaching the age, with the number who reached it.',
        killDeathRatio: 'Enemy unit kills credited by the engine / own unit deaths, including workers. Null for zero deaths.',
      },
    },
    global: { matches: sorted.length, ticksPlayed, verified, verifiedCheckpoints, decisive, timed },
    civilizations: [...rows.keys()].sort().map(id => summarize(rows.get(id)!)),
    matches: details,
  };
}

export type ArenaReport = ReturnType<typeof buildReport>;

export function standingsTable(report: ArenaReport, civIds: readonly string[]) {
  return civIds.flatMap(civId => {
    const row = report.civilizations.find(civ => civ.civId === civId);
    if (!row) return [];
    const times: Record<string, string> = {};
    for (const age of AGE_ORDER.slice(1)) {
      const { meanSeconds, reached } = row.ageArrivals[age];
      const seconds = Math.round(meanSeconds ?? 0);
      const display = meanSeconds === null ? '--' : `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
      times[age] = `${display} (${reached}/${row.games})`;
    }
    const wld = (v: typeof row.decisive) => `${v.wins}-${v.losses}-${v.draws}`;
    return [{
      civilization: civId, games: row.games, 'win %': row.winPct.toFixed(1),
      conquest: wld(row.decisive), score: wld(row.timed),
      'res/min': row.deliveredPerMinute.toFixed(1), 'res/worker-min': row.deliveredPerWorkerMinute?.toFixed(2) ?? '--',
      ...times, verified: `${row.verified}/${row.games}`,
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
    perWorkerLiveTicksPerSecond: rate(workerLiveMs), msPerTick: ticks ? workerLiveMs / ticks : 0,
    matches: [...matches].sort((a, b) => a.index - b.index).map(match => ({
      index: match.index, fixtureKey: fixtureKey(match), ticksPlayed: match.ticksPlayed, ...match.timing,
    })),
  };
}

export type ArenaTimings = ReturnType<typeof buildTimings>;

export function timingPath(filename: string): string {
  const { dir, name } = parse(resolve(filename));
  return resolve(dir, `${name}.timing.json`);
}

export function reportDigest(data: string): string {
  return createHash('sha256').update(data).digest('hex');
}

export function writeReport(filename: string, report: ArenaReport, timings: ArenaTimings): void {
  const main = resolve(filename);
  const companion = timingPath(main);
  const suffix = `.${randomUUID()}.tmp`;
  mkdirSync(dirname(main), { recursive: true });
  const data = JSON.stringify(report, null, 2) + '\n';
  try {
    writeFileSync(main + suffix, data);
    writeFileSync(companion + suffix, JSON.stringify({ ...timings, reportSha256: reportDigest(data) }, null, 2) + '\n');
    renameSync(companion + suffix, companion);
    renameSync(main + suffix, main);
  } finally {
    rmSync(main + suffix, { force: true });
    rmSync(companion + suffix, { force: true });
  }
}

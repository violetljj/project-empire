import { randomUUID } from 'node:crypto';
import { unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { SIM_TPS } from '@empire/contracts';
import { expect, it } from 'vitest';
import { compareBaseline } from '../src/compare.js';
import { runMatch, type MatchJob, type MatchOutput } from '../src/match.js';
import { buildReport, buildTimings, standingsTable } from '../src/report.js';

const job: MatchJob = {
  index: 0, seed: 17, civs: ['aegis_kingdom', 'steppe_khanate'], seatA: 0,
  templateId: 'open_plains', size: 64, ticks: 1, sampleEvery: 1,
  difficultyA: 'standard', difficultyB: 'standard', verify: false,
  stopOnGameover: true, profile: false, dumpReplayOnLoss: false,
};
const sample = runMatch(job);
const options = { ...job, ticks: 120 * SIM_TPS };

// The difficulty profiles trade seats on the same map. A wins both legs.
function leg(seatA: 0 | 1, formal: boolean): MatchOutput {
  const players = sample.telemetry.players.map(player => {
    const feudal = player.playerId === seatA ? (seatA === 0 ? 60 : null) : 30;
    return { ...player, resources: { ...player.resources, gold: 100 * player.playerId + 30 * seatA },
      ageArrivalTicks: { dark: 0, feudal: feudal === null ? null : feudal * SIM_TPS,
      castle: null, imperial: null } };
  });
  return {
    ...sample, index: seatA, seatA, ticksPlayed: options.ticks,
    finishTick: formal ? options.ticks : null, victoryReason: formal ? 'wonder' : undefined,
    result: { mode: formal ? 'game-over' : 'time-score', winner: seatA },
    telemetry: { ...sample.telemetry, players },
  };
}

it('attributes outcomes and arrival times to the profile across swapped seats', () => {
  const report = buildReport([leg(0, true), leg(1, false)], options);
  expect(report.global).toMatchObject({
    decisive: { a: 1, b: 0, draws: 0 }, timed: { a: 1, b: 0, draws: 0 },
    decisiveWinsByReason: { wonder: 1 },
    ageArrivals: {
      a: { feudal: { reached: 1, meanSeconds: 60, reachPct: 50 },
        castle: { reached: 0, meanSeconds: null, reachPct: 0 } },
      b: { feudal: { reached: 2, meanSeconds: 30, reachPct: 100 } },
    },
  });
  expect(standingsTable(report, job.civs)).toMatchObject([
    { civilization: job.civs[0], decisive: '1-0-0', timed: '0-1-0', 'decisive %': '50.0', 'timed %': '0.0',
      feudal: '0:45 (2/2, 100%)', castle: '— (0/2, 0%)', 'mean final gold': '15.0' },
    { civilization: job.civs[1], decisive: '0-1-0', timed: '1-0-0', 'decisive %': '0.0', 'timed %': '50.0',
      feudal: '0:30 (1/2, 50%)', castle: '— (0/2, 0%)', 'mean final gold': '115.0' },
  ]);
});

it('compares a v1 baseline when a timed lead becomes a formal win at the same combined rate', () => {
  const baseline = buildReport([leg(0, false), leg(1, false)], options);
  const matches = [leg(0, true), leg(1, false)];
  const report = buildReport(matches, options);
  const file = join(tmpdir(), `empire-arena-${randomUUID()}.json`);
  // Serialize just the fields available in v1 before the outcome and age metrics were added.
  const legacy = JSON.stringify(baseline, function (key, value) {
    if (['decisiveWinPct', 'timedLeadPct', 'reachPct', 'decisiveWinsByReason', 'meanFinalGold'].includes(key)) return undefined;
    if (key === 'ageArrivals' && this === baseline.global) return undefined;
    return value;
  });
  writeFileSync(file, legacy, { flag: 'wx' });
  try {
    const output = compareBaseline(file, report, buildTimings(matches, 1, 1));
    expect(output).toContain('A decisive win % 0.00%→50.00% (+50.00 pp)');
    expect(output).toContain('A timed lead % 100.00%→50.00% (-50.00 pp)');
    expect(output).toContain('A combined % 100.00%→100.00% (0.00 pp)');
    expect(output).toContain('| aegis_kingdom | +50.00 | -50.00 | 0.00 |');
    expect(output).toContain('—→— (Δ —), 0/2 (0.0%)→0/2 (0.0%)');
  } finally {
    unlinkSync(file);
  }
});

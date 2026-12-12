import type { AgeId, ResourceBundle } from '@empire/contracts';
import { parseArgs } from 'node:util';
import { extractFixture, extractSample, timingPath } from './trace.js';
import type { MatchOutput } from './match.js';
import type { options } from './options.js';
import { runFixtures } from './pool.js';
import type { ArenaReport, formatAgeArrival } from './report.js';

type Config = NonNullable<ReturnType<typeof options>>;

function resources(bundle: ResourceBundle): string {
  return `F=${bundle.food} W=${bundle.wood} G=${bundle.gold} S=${bundle.stone}`;
}

function showDuel(match: MatchOutput, config: Config, ages: readonly AgeId[]): void {
  const { result, seatA, timing } = match;
  const winner = result.winner === undefined ? 'draw' : result.winner === seatA ? 'A' : 'B';
  const status = match.verified ? 'OK [100% DETERMINISTIC]' : '[unverified]';
  console.log(`  Match #${match.index + 1} seed=${match.seed} hash=0x${match.finalHash.toString(16).padStart(8, '0')} ${status} | ` +
    `${match.checkpoints} checkpoints, ${timing.liveMs.toFixed(1)}ms (${Math.round(match.ticksPlayed * 1000 / timing.liveMs)} live ticks/s) | ` +
    `${result.mode}=${winner}` + (match.finishTick === null ? '' : ` finishTick=${match.finishTick}`));
  for (const p of match.telemetry.players) {
    const isA = p.playerId === seatA;
    const arrivals = ages.slice(1).flatMap(age => {
      const tick = p.ageArrivalTicks[age];
      return tick === null ? [] : [`${age}@${tick - 1}`]; // Legacy console uses the event's zero-based tick.
    });
    console.log(`    P${p.playerId} ${isA ? 'A' : 'B'} ${isA ? config.difficultyA : config.difficultyB} ${p.civId}: score=${p.score} age=${p.age}` +
      (arrivals.length ? ` (${arrivals.join(', ')})` : '') +
      ` pop=${p.population}/${p.populationCap} gatherers=${p.gathering}/${p.workers} workers` +
      ` army=${p.army} (peak=${p.armyPeak} lost=${p.armyLost}) | delivered ${resources(p.delivered)} | stock ${resources(p.resources)}`);
  }
}

function showProfile(match: MatchOutput): void {
  const { profile, mapgenMs } = match.timing;
  if (!profile) return;
  const windows = profile.curve.map(w => `${w.fromTick}..${w.toTick}=${w.ticksPerSecond.toFixed(0)}`).join(', ');
  console.log(`[profile] #${match.index + 1} ${match.templateId} ${match.size}x${match.size}, mapgen=${mapgenMs.toFixed(2)}ms, ` +
    `step total=${profile.stepTotalMs.toFixed(2)}ms, p95=${profile.p95TickMs.toFixed(3)}ms, max=${profile.maxTickMs.toFixed(3)}ms | step ticks/s [${windows}]`);
}

function showSummary(report: ArenaReport, formatArrival: typeof formatAgeArrival): void {
  const { matches, decisive, timed, decisiveWinsByReason, ageArrivals } = report.global;
  const finished = decisive.a + decisive.b + decisive.draws;
  const reasons = { conquest: 0, sacred_sites: 0, wonder: 0, relics: 0, ...decisiveWinsByReason };
  const breakdown = Object.entries(reasons).map(([reason, wins]) => `${reason}=${wins}`).join(', ');
  console.log(`[sim-arena] Decisive outcomes ${finished}/${matches} (${(100 * finished / matches).toFixed(1)}%): ` +
    `A wins=${decisive.a}, B wins=${decisive.b}, draws=${decisive.draws}. Wins by reason: ${breakdown}.`);
  console.log(`[sim-arena] Unfinished at time limit ${timed.a + timed.b + timed.draws}/${matches}: ` +
    `A led=${timed.a}, B led=${timed.b}, tied=${timed.draws} (engine score).`);
  for (const [side, ages] of Object.entries(ageArrivals)) {
    console.log(`[sim-arena] ${side.toUpperCase()} mean age arrival: feudal ${formatArrival(ages.feudal, matches)}, ` +
      `castle ${formatArrival(ages.castle, matches)}, imperial ${formatArrival(ages.imperial, matches)}.`);
  }
}

async function main(): Promise<void> {
  if (process.argv.slice(2).some(arg => arg === '--extract' || arg.startsWith('--extract='))) {
    const { values } = parseArgs({ options: {
      extract: { type: 'string' }, fixture: { type: 'string' }, tick: { type: 'string' },
    } });
    const index = Number(values.fixture);
    if (!values.extract || !values.fixture?.trim() || !Number.isSafeInteger(index) || index < 0) {
      throw new Error('Use --extract FILE.json.gz --fixture INDEX [--tick N]');
    }
    const file = values.extract, companion = timingPath(file);
    if (values.tick === undefined) console.log(JSON.stringify(extractFixture(file, companion, index)));
    else {
      const tick = Number(values.tick);
      if (!values.tick.trim() || !Number.isSafeInteger(tick) || tick < 0) throw new Error('Invalid --tick');
      console.log(JSON.stringify(extractSample(file, companion, index, tick)));
    }
    return;
  }
  // Indexed reads above need neither the content pack nor the simulation.
  const { options, help } = await import('./options.js');
  const config = options(process.argv.slice(2));
  if (!config) { console.log(help); return; }
  const { AGE_ORDER } = await import('@empire/contracts');
  const { buildReport, buildTimings, formatAgeArrival, standingsTable, writeReport } = await import('./report.js');
  const { jobs, workers, tournament, difficultyA, difficultyB } = config;
  for (const job of jobs) {
    // Standings and console summaries consume only the final census. Counters
    // and replay validation still run on every step in all output modes.
    job.samplePolicy = !config.json ? 'final' : config.compact ? 'compact' : 'all';
    job.compressReplay = config.compact;
  }
  const count = jobs.length;
  const verification = config.verification === 'all' ? 'independent AI rerun + AI-off command replay' :
    config.verification === 'first' ? 'independent AI rerun + AI-off command replay on first fixture' : 'live only';
  console.log(`[sim-arena] ${tournament ? 'Double round-robin: ' : ''}${count} matches x ${config.ticks} ticks: A=${difficultyA} B=${difficultyB}; ${verification}.`);
  const started = performance.now();
  let completedTicks = 0;
  let lastProgress = started;
  const interval = Math.ceil(count / 8);
  const matches = await runFixtures(jobs, workers, (completed, match) => {
    if (count < 8) return;
    completedTicks += match.ticksPlayed;
    const now = performance.now();
    if (completed !== 1 && completed !== count && completed % interval !== 0 && now - lastProgress < 5000) return;
    lastProgress = now;
    const seconds = (now - started) / 1000;
    const rate = completed / seconds;
    console.error(`[sim-arena] ${completed}/${count} fixtures (${(100 * completed / count).toFixed(1)}%) | ` +
      `elapsed ${seconds.toFixed(1)}s, ETA ${((count - completed) / rate).toFixed(1)}s | ` +
      `${rate.toFixed(2)} matches/s, ${(completedTicks / seconds).toFixed(1)} ticks/s`);
  });
  const timings = buildTimings(matches, workers, performance.now() - started);
  const report = buildReport(matches, config);
  const { verified, verifiedCheckpoints } = report.global;
  showSummary(report, formatAgeArrival);
  const withoutHistory = jobs.filter(job => !job.verify && !job.dumpReplay).length;
  if (withoutHistory) console.log(`[sim-arena] Replay history disabled for ${withoutHistory}/${count} fixtures: 0 checkpoints, final state hash retained.`);
  if (config.compare) console.log((await import('./compare.js')).compareBaseline(config.compare, report, timings));
  console.log('[sim-arena] Decisive = wins-losses-draws; timed = leads-trails-ties. Both rates use all games. ' +
    'Ages = mean m:ss among arrivals (reached/played, %).');
  console.table(standingsTable(report, config.civIds));
  if (tournament) {
    console.log(`[sim-arena] AI reruns ${verified}/${count}; AI-off replays ${verified}/${count}; verified checkpoints per pass ${verifiedCheckpoints}.`);
  } else {
    for (const match of matches) showDuel(match, config, AGE_ORDER);
  }
  if (config.profile) for (const match of matches) showProfile(match);
  for (const match of matches) if (match.replayPath) console.log(`[sim-arena] Replay #${match.index + 1}: ${match.replayPath}`);
  console.log(`[sim-arena] ${workers} worker(s), ${report.global.ticksPlayed} live ticks in ${(timings.wallMs / 1000).toFixed(3)}s wall | ` +
    `${timings.liveTicksPerSecond.toFixed(1)} aggregate live ticks/s, ${timings.wallTicksPerSecond.toFixed(1)} wall ticks/s, ` +
    `${timings.matchesPerSecond.toFixed(2)} matches/s, ${timings.msPerTick.toFixed(3)} worker ms/live tick.`);
  if (config.json) {
    writeReport(config.json, report, timings);
    console.log(`[sim-arena] Results: ${config.json} | Timings: ${timingPath(config.json)}`);
  }
  console.log(verified === count ? '[sim-arena] ALL DETERMINISM CHECKS PASSED.' :
    `[sim-arena] Replay verification: ${verified}/${count} fixtures checked, ${count - verified} skipped.`);
}

main().catch((error: unknown) => {
  console.error('[sim-arena]', error instanceof Error ? error.message : error);
  process.exitCode = 1;
});

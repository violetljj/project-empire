import { existsSync, readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { reportDigest, timingPath, type ArenaReport, type ArenaTimings } from './report.js';
import { traceBaseline } from './trace.js';

function readBaseline(filename: string, timing: unknown) {
  if (filename.endsWith('.gz') && timing) return traceBaseline(filename, timing);
  const data = readFileSync(filename);
  const json = filename.endsWith('.gz') ? gunzipSync(data) : data;
  return { baseline: JSON.parse(json.toString('utf8')) as unknown, digest: reportDigest(data) };
}

function object(value: unknown, label: string): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error(`Invalid baseline ${label}`);
  return value as Record<string, unknown>;
}

function array(value: unknown, label: string): unknown[] {
  if (!Array.isArray(value)) throw new Error(`Invalid baseline ${label}`);
  return value;
}

function number(value: unknown, label: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error(`Invalid baseline ${label}`);
  return value;
}

function nullable(value: unknown, label: string): number | null {
  return value === null ? null : number(value, label);
}

function string(value: unknown, label: string): string {
  if (typeof value !== 'string') throw new Error(`Invalid baseline ${label}`);
  return value;
}

function signed(value: number, places = 2): string {
  const rounded = Number(value.toFixed(places));
  return (rounded > 0 ? '+' : '') + rounded.toFixed(places);
}

function difference(before: number | null, now: number | null): string {
  return before === null || now === null ? '—' : signed(now - before);
}

function relative(before: number, now: number): string {
  return before > 0 ? signed(100 * (now / before - 1)) + '%' : '—';
}

function ageMetric(row: Record<string, unknown>, age: string) {
  const item = object(object(row.ageArrivals, 'ageArrivals')[age], age);
  return { meanSeconds: nullable(item.meanSeconds, age), reached: number(item.reached, `${age}.reached`) };
}

function baselineRate(row: Record<string, unknown>, category: 'decisive' | 'timed', field: 'a' | 'wins', games: number) {
  return number(object(row[category], category)[field], `${category}.${field}`) * 100 / games;
}

function rateChange(before: number, now: number): string {
  return `${before.toFixed(2)}%→${now.toFixed(2)}% (${signed(now - before)} pp)`;
}

function ageChange(before: ReturnType<typeof ageMetric>, now: ReturnType<typeof ageMetric>, games: number): string {
  const time = (seconds: number | null) => seconds === null ? '—' : `${seconds.toFixed(1)}s`;
  const reach = (n: number) => `${n}/${games} (${(100 * n / games).toFixed(1)}%)`;
  const delta = difference(before.meanSeconds, now.meanSeconds);
  return `${time(before.meanSeconds)}→${time(now.meanSeconds)} (Δ ${delta}${delta === '—' ? '' : 's'}), ` +
    `${reach(before.reached)}→${reach(now.reached)}`;
}

function baselineFixtureKey(item: unknown): string {
  const match = object(item, 'match');
  const civs = array(match.civs, 'match.civs').map(id => string(id, 'match.civs'));
  const identity = JSON.stringify([number(match.seed, 'seed'), civs, number(match.seatA, 'seatA'),
    string(match.templateId, 'templateId'), number(match.size, 'size')]);
  if (identity !== match.fixtureKey) throw new Error('Baseline fixtureKey disagrees with its match details');
  return identity;
}

/** Refuse a changed fixture multiset, including mirrored seats. Input file order does not matter. */
export function compareBaseline(filename: string, current: ArenaReport, timings: ArenaTimings): string {
  const companion = timingPath(filename);
  const oldTimings = existsSync(companion) ? object(JSON.parse(readFileSync(companion, 'utf8')), companion) : undefined;
  const { baseline: raw, digest } = readBaseline(filename, oldTimings);
  const baseline = object(raw, filename);
  if (baseline.formatVersion !== current.formatVersion) throw new Error('Unsupported baseline report version');
  const meta = object(baseline.metadata, 'metadata');
  for (const setting of ['ticks', 'simTicksPerSecond'] as const) {
    if (meta[setting] !== current.metadata[setting]) {
      throw new Error(`Cannot compare different ${setting}: baseline=${meta[setting]}, current=${current.metadata[setting]}`);
    }
  }
  const keys = array(baseline.matches, 'matches').map(baselineFixtureKey).sort();
  const expected = current.matches.map(m => m.fixtureKey).sort();
  if (keys.length !== expected.length || keys.some((k, i) => k !== expected[i])) {
    throw new Error('Cannot compare different fixtures. Match seeds, civilizations, seats, templates and map sizes must agree.');
  }
  const previous = new Map<string, Record<string, unknown>>();
  for (const item of array(baseline.civilizations, 'civilizations')) {
    const row = object(item, 'civilization');
    const id = string(row.civId, 'civId');
    if (previous.has(id)) throw new Error(`Duplicate baseline civilization ${id}`);
    previous.set(id, row);
  }
  if (previous.size !== current.civilizations.length) throw new Error('Baseline civilizations differ from the current cohort');
  // Civ-only win rates hide profile changes in mirror matches, where each civ occupies both seats.
  const global = object(baseline.global, 'global');
  const beforeDecisive = baselineRate(global, 'decisive', 'a', keys.length);
  const beforeTimed = baselineRate(global, 'timed', 'a', keys.length);
  const nowDecisive = current.global.decisive.a * 100 / keys.length;
  const nowTimed = current.global.timed.a * 100 / keys.length;
  const lines = [
    `[sim-arena] A/B comparison, current minus baseline (${keys.length} matched fixtures).`,
    `Difficulty A ${string(meta.difficultyA, 'difficultyA')}→${current.metadata.difficultyA}, ` +
      `B ${string(meta.difficultyB, 'difficultyB')}→${current.metadata.difficultyB}. ` +
      `Stop on game over ${meta.stopOnGameover}→${current.metadata.stopOnGameover}.`,
    `A decisive win % ${rateChange(beforeDecisive, nowDecisive)}.`,
    `A timed lead % ${rateChange(beforeTimed, nowTimed)}.`,
    `A combined % ${rateChange(beforeDecisive + beforeTimed, nowDecisive + nowTimed)}. Rates use all matched fixtures.`,
    '',
    '| Civilization | Decisive Δ pp | Timed Δ pp | Combined Δ pp | res/min Δ | Idle workers Δ pp | Feudal (mean time, reach) | Castle (mean time, reach) |',
    '|---|---:|---:|---:|---:|---:|---:|---:|',
  ];
  for (const row of current.civilizations) {
    const old = previous.get(row.civId);
    if (!old) throw new Error(`Missing baseline civilization ${row.civId}`);
    if (number(old.games, 'games') !== row.games) throw new Error(`Baseline game count differs for ${row.civId}`);
    const ages = (['feudal', 'castle'] as const).map(age => ageChange(ageMetric(old, age), row.ageArrivals[age], row.games));
    const oldDecisive = baselineRate(old, 'decisive', 'wins', row.games);
    const oldTimed = baselineRate(old, 'timed', 'wins', row.games);
    const id = row.civId.replaceAll('|', '\\|');
    lines.push(`| ${id} | ${signed(row.decisiveWinPct - oldDecisive)} | ${signed(row.timedLeadPct - oldTimed)} | ` +
      `${signed(row.winPct - (oldDecisive + oldTimed))} | ` +
      `${difference(number(old.resPerMinute, 'resPerMinute'), row.resPerMinute)} | ` +
      `${difference(nullable(old.idleWorkerPct, 'idleWorkerPct'), row.idleWorkerPct)} | ${ages.join(' | ')} |`);
  }

  if (!oldTimings) {
    lines.push('', `Throughput unavailable: missing baseline timing companion ${companion}.`);
    return lines.join('\n');
  }
  if (oldTimings.formatVersion !== timings.formatVersion || oldTimings.reportSha256 !== digest) {
    throw new Error(`Baseline timing companion does not match its report: ${companion}`);
  }
  const oldProfiles = array(oldTimings.matches, 'timing matches').filter(m => object(m, 'timing match').profile).length;
  const profiles = timings.matches.filter(m => m.profile).length;
  lines.push('',
    `Workers ${number(oldTimings.workers, 'workers')}→${timings.workers}, ` +
    `replay-verified fixtures ${number(global.verified, 'verified')}→${current.global.verified}, profiled fixtures ${oldProfiles}→${profiles}, ` +
    `sample interval ${number(meta.sampleEvery, 'sampleEvery')}→${current.metadata.sampleEvery} ticks.`,
    '| Throughput | Baseline ticks/s | Current ticks/s | Δ % |',
    '|---|---:|---:|---:|');
  for (const [field, label] of [['liveTicksPerSecond', 'Aggregate live'], ['wallTicksPerSecond', 'End to end']] as const) {
    const before = number(oldTimings[field], field);
    lines.push(`| ${label} | ${before.toFixed(1)} | ${timings[field].toFixed(1)} | ${relative(before, timings[field])} |`);
  }
  return lines.join('\n');
}

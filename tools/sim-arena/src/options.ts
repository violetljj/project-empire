import { availableParallelism } from 'node:os';
import { parseArgs } from 'node:util';
import { AIDifficultySchema, MapGeneratorConfigSchema } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import type { MatchJob } from './match.js';
import { duels, roundRobin } from './schedule.js';

export const help = `pnpm sim:arena [--matches N] [--ticks N] [--seed N] [--workers N]
  Default: 2 matches x 600 ticks, grandmaster vs casual, open_plains 64x64.
  --difficulty-a LEVEL --difficulty-b LEVEL: ${AIDifficultySchema.options.join(', ')}.
  --civA CIV --civB CIV or --mirror-civ CIV. One pinned civilization is supported.
  --round-robin: all civilizations in both seats; --matches repeats the entire circuit.
  Civ comparisons default to standard vs standard. One explicit level sets both.
  --workers N: default min(availableParallelism() - 2, matches, 8), minimum 1. Use 1 for serial.
  --fast: one live pass. --verify-replay all|first|none overrides this (default all).
  --template ID|all: cycle templates by map seed, keeping return legs on the same map.
  --size N: square map, 48..256 tiles. --sample-every N: game ticks, default 600.
  Samples include tick 0 and the last step. K/D uses credited unit kills and all friendly unit deaths.
  --stop-on-gameover / --no-stop-on-gameover: end on victory; enabled by default with --fast.
  --profile: map generation, engine.step total, p95/max tick and 600-tick throughput windows.
  --json FILE: deterministic results and samples; adjacent .timing.json holds measured timings.
  --compact: gzip report and replay dumps (adds .gz); --json FILE.json.gz also enables this.
  --extract FILE.json.gz --fixture INDEX [--tick N]: read one zero-based fixture or an exact sample.
  --compare FILE: matched A/B results and throughput against a previous --json report.
  --dump-replay DIR: export replay:doctor documents. --dump-replay-on-loss filters to A losses and timeouts.`;

function integer(value: string, name: string, min: number): number {
  const n = Number(value);
  if (!value.trim() || !Number.isSafeInteger(n) || n < min) throw new Error(`Invalid --${name}: ${value}`);
  return n;
}

export function options(args: string[]) {
  const string = { type: 'string' } as const;
  const boolean = { type: 'boolean' } as const;
  const { values: v } = parseArgs({ args, options: {
    matches: string, ticks: string, seed: string, workers: string,
    'difficulty-a': string, 'difficulty-b': string, 'mirror-civ': string,
    civA: string, civB: string, 'round-robin': boolean, fast: boolean,
    'verify-replay': string, template: string, size: string, 'sample-every': string,
    'stop-on-gameover': boolean, 'no-stop-on-gameover': boolean, profile: boolean,
    json: string, compare: string, 'dump-replay': string, 'dump-replay-on-loss': boolean, compact: boolean,
    help: { type: 'boolean', short: 'h' },
  } });
  if (v.help) return;
  const tournament = v['round-robin'] ?? false;
  const matches = integer(v.matches ?? (tournament ? '1' : '2'), 'matches', 1);
  const ticks = integer(v.ticks ?? '600', 'ticks', 1);
  const seed = integer(v.seed ?? '1000', 'seed', 0);
  const size = MapGeneratorConfigSchema.shape.width.parse(integer(v.size ?? '64', 'size', 1));
  const sampleEvery = integer(v['sample-every'] ?? '600', 'sample-every', 1);
  const verification = v['verify-replay'] ?? (v.fast ? 'none' : 'all');
  if (!['all','first','none'].includes(verification)) throw new Error('--verify-replay expects all, first or none');
  if (v['stop-on-gameover'] && v['no-stop-on-gameover']) throw new Error('Conflicting stop-on-gameover flags');
  const stopOnGameover = v['no-stop-on-gameover'] ? false : v['stop-on-gameover'] ?? v.fast ?? false;
  for (const key of ['json', 'compare', 'dump-replay'] as const) {
    if (v[key] !== undefined && !v[key].trim()) throw new Error(`--${key} requires a path`);
  }
  if (v['dump-replay-on-loss'] && !v['dump-replay']) throw new Error('--dump-replay-on-loss requires --dump-replay DIR');
  if (v.compact && !v.json && !v['dump-replay']) throw new Error('--compact needs --json or --dump-replay');
  const compact = v.compact || v.json?.endsWith('.gz');
  const json = compact && v.json && !v.json.endsWith('.gz') ? v.json + '.gz' : v.json;
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const civIds = [...registry.civilizations.keys()];
  const template = v.template ?? 'open_plains';
  const templates = template === 'all' ? [...registry.mapTemplates.keys()] : [template];
  if (template !== 'all' && !registry.mapTemplates.has(template)) {
    throw new Error(`Unknown template '${template}'; choose ${[...registry.mapTemplates.keys(), 'all'].join(', ')}`);
  }
  const mirrorCiv = v['mirror-civ'];
  const pinned = v.civA !== undefined || v.civB !== undefined;
  for (const civ of [v.civA, v.civB, mirrorCiv]) if (civ !== undefined) registry.getCivilization(civ);
  if (tournament && (pinned || mirrorCiv !== undefined)) throw new Error('--round-robin uses all registry civilizations');
  if (pinned && mirrorCiv !== undefined) throw new Error('Choose --mirror-civ or --civA/--civB');
  const comparison = tournament || pinned;
  const difficultyA = AIDifficultySchema.parse(v['difficulty-a'] ?? (comparison ? v['difficulty-b'] ?? 'standard' : 'grandmaster'));
  const difficultyB = AIDifficultySchema.parse(v['difficulty-b'] ?? (comparison ? difficultyA : 'casual'));
  const fixtures = tournament ? roundRobin(civIds, matches, seed) :
    duels(civIds, matches, seed, difficultyA === difficultyB, v.civA, v.civB, mirrorCiv);
  const profile = v.profile ?? false;
  const jobs: MatchJob[] = [];
  let mapIndex = -1;
  let previousSeed: number | undefined;
  for (const fixture of fixtures) {
    if (!Number.isSafeInteger(fixture.seed)) throw new Error('Fixture seed exceeds the safe integer range');
    if (fixture.seed !== previousSeed) { mapIndex++; previousSeed = fixture.seed; }
    const index = jobs.length;
    jobs.push({ ...fixture, index, ticks, templateId: templates[mapIndex % templates.length]!, size,
      difficultyA, difficultyB, sampleEvery, verify: verification === 'all' || (verification === 'first' && index === 0),
      stopOnGameover, profile, dumpReplay: v['dump-replay'], dumpReplayOnLoss: v['dump-replay-on-loss'] ?? false });
  }
  const requested = v.workers === undefined ? Math.max(1, availableParallelism() - 2) : integer(v.workers, 'workers', 1);
  return { jobs, workers: Math.min(requested, jobs.length, 8), tournament, ticks, difficultyA, difficultyB, sampleEvery,
    stopOnGameover, verification, profile, civIds, json, compare: v.compare, compact };
}

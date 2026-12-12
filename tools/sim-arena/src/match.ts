import { createHash, randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { performance } from 'node:perf_hooks';
import { isDeepStrictEqual } from 'node:util';
import { gzipSync, gunzipSync } from 'node:zlib';
import type { SamplePolicy } from './trace.js';
import type { AIDifficulty, ReplayDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap, SimEngine, type MatchPlayerConfig } from '@empire/sim';
import type { Fixture } from './schedule.js';
import { adjudicate, type MatchResult } from './statistics.js';
import { Telemetry } from './telemetry.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

export interface MatchJob extends Fixture {
  index: number;
  ticks: number;
  templateId: string;
  size: number;
  difficultyA: AIDifficulty;
  difficultyB: AIDifficulty;
  verify: boolean;
  stopOnGameover: boolean;
  sampleEvery: number;
  profile: boolean;
  dumpReplay?: string;
  dumpReplayOnLoss: boolean;
  samplePolicy?: SamplePolicy;
  compressReplay?: boolean;
}

export interface MatchTiming {
  wallMs: number;
  mapgenMs: number;
  liveStartedMs: number;
  liveMs: number;
  profile?: {
    stepTotalMs: number;
    p95TickMs: number;
    maxTickMs: number;
    curve: { fromTick: number; toTick: number; ticksPerSecond: number }[];
  };
}

export interface MatchOutput extends Fixture {
  index: number;
  templateId: string;
  size: number;
  ticksPlayed: number;
  /** Elapsed ticks at the end of the winning step. Null means the clock ran out. */
  finishTick: number | null;
  victoryReason?: string;
  finalHash: number;
  checkpoints: number;
  verified: boolean;
  result: MatchResult;
  telemetry: ReturnType<Telemetry['finish']>;
  timing: MatchTiming;
  replayPath?: string;
}

function makeMap(job: MatchJob) {
  return generateStarterMap({
    templateId: job.templateId, seed: job.seed, width: job.size, height: job.size, playerCount: job.civs.length,
  });
}

function verifyPass(
  job: MatchJob, recording: ReplayDocument, ticksPlayed: number, finalHash: number, playback: boolean,
) {
  const engine = new SimEngine(registry, { seed: job.seed, map: makeMap(job), players: recording.players });
  if (playback) engine.aiControllers.clear();
  let cursor = 0;
  while (engine.tick < ticksPlayed) {
    const bundle = playback ? recording.commandLog[cursor] : undefined;
    if (bundle && bundle.tick === engine.tick) {
      engine.step(bundle.commands);
      cursor++;
    } else {
      engine.step();
    }
  }
  const observed = engine.exportReplay();
  const label = `${playback ? 'AI-off command replay' : 'Independent AI rerun'}, seed=${job.seed} [${job.civs}]`;
  for (const key of ['checksums', 'commandLog'] as const) {
    const expected = recording[key];
    const actual = observed[key];
    for (let i = 0; i < Math.max(expected.length, actual.length); i++) {
      if (!isDeepStrictEqual(actual[i], expected[i])) {
        throw new Error(`${label} desync in ${key} at tick ${expected[i]?.tick ?? actual[i]?.tick}`);
      }
    }
  }
  const actualHash = engine.computeStateHash();
  if (actualHash !== finalHash) {
    throw new Error(`${label} final hash mismatch: expected ${finalHash}, got ${actualHash}`);
  }
}

function stepProfile(durations: number[]): NonNullable<MatchTiming['profile']> {
  let stepTotalMs = 0;
  const curve = [];
  for (let fromTick = 0; fromTick < durations.length; fromTick += 600) {
    const toTick = Math.min(fromTick + 600, durations.length);
    let stepMs = 0;
    for (let tick = fromTick; tick < toTick; tick++) stepMs += durations[tick]!;
    stepTotalMs += stepMs;
    curve.push({ fromTick, toTick, ticksPerSecond: (toTick - fromTick) * 1000 / stepMs });
  }
  durations.sort((a, b) => a - b);
  return {
    stepTotalMs, p95TickMs: durations[Math.ceil(durations.length * 0.95) - 1]!,
    maxTickMs: durations[durations.length - 1]!, curve,
  };
}

function dumpRecording(dir: string, index: number, engine: SimEngine, recording: ReplayDocument, compact = false): string {
  // replay:doctor ends at the last command/checkpoint. Include quiet ticks after
  // the last periodic checksum, using the replay format's pre-increment tick label.
  const nextTick = engine.tick;
  if (recording.checksums.at(-1)?.tick !== nextTick - 1) {
    try {
      engine.tick = nextTick - 1;
      recording.checksums.push({ tick: engine.tick, stateHash: engine.computeStateHash() });
    } finally {
      engine.tick = nextTick;
    }
  }
  const json = JSON.stringify(recording) + '\n';
  const digest = createHash('sha256').update(json).digest('hex').slice(0, 16);
  const path = resolve(dir, `match-${String(index + 1).padStart(4, '0')}-seed-${recording.seed}-${digest}.json${compact ? '.gz' : ''}`);
  mkdirSync(dir, { recursive: true });
  if (existsSync(path)) {
    const existing = compact ? gunzipSync(readFileSync(path)).toString('utf8') : readFileSync(path, 'utf8');
    if (existing !== json) throw new Error(`Conflicting replay at ${path}`);
    return path;
  }
  const temp = path + '.' + randomUUID() + '.tmp';
  try {
    writeFileSync(temp, compact ? gzipSync(json) : json);
    renameSync(temp, path);
  } finally {
    if (existsSync(temp)) unlinkSync(temp);
  }
  return path;
}

export function runMatch(job: MatchJob): MatchOutput {
  const { index, seed, civs, seatA, templateId, size } = job;
  const started = performance.now();
  const players: MatchPlayerConfig[] = civs.map((civId, playerId) => ({
    playerId, team: playerId, colorIndex: playerId, name: `AI_${civId}`, civId,
    aiDifficulty: playerId === seatA ? job.difficultyA : job.difficultyB, isAI: true,
  }));
  const mapStart = performance.now();
  const map = makeMap(job);
  const mapgenMs = performance.now() - mapStart;
  const recordReplay = job.verify || Boolean(job.dumpReplay);
  const live = new SimEngine(registry, { seed, map, players, retainHistory: recordReplay });
  const observer = new Telemetry(live, job.sampleEvery, job.samplePolicy);
  const a = live.players.get(0)!;
  const b = live.players.get(1)!;
  const durations = job.profile ? [] as number[] : undefined;
  let mutualEliminationTick: number | null = null;
  const liveStart = performance.now();
  while (live.tick < job.ticks) {
    const start = durations ? performance.now() : 0;
    live.step();
    if (durations) durations.push(performance.now() - start);
    observer.observe(live);
    if (a.defeated && b.defeated) mutualEliminationTick ??= live.tick;
    // In a two-seat arena the victory system either marks a defeated seat
    // or declares the two surviving seats mutual allies. No render polling.
    if (job.stopOnGameover && (a.defeated || b.defeated ||
        (a.diplomacy?.get(b.playerId) === 'ally' && b.diplomacy?.get(a.playerId) === 'ally'))) break;
  }
  const liveMs = performance.now() - liveStart;
  const ticksPlayed = live.tick;
  const telemetry = observer.finish(live);
  const finalHash = live.computeStateHash();
  const gameOver = live.officialResult;
  const result = adjudicate(telemetry.players, gameOver);
  const finishTick = gameOver ? gameOver.tick + 1 : mutualEliminationTick;
  const recording = recordReplay ? live.exportReplay() : undefined;
  const checkpoints = recording?.checksums.length ?? 0;
  if (job.verify && recording) {
    verifyPass(job, recording, ticksPlayed, finalHash, false);
    verifyPass(job, recording, ticksPlayed, finalHash, true);
  }
  const shouldDump = !job.dumpReplayOnLoss || result.mode === 'time-score' ||
    (result.winner !== undefined && result.winner !== seatA);
  const replayPath = job.dumpReplay && shouldDump && recording
    ? dumpRecording(job.dumpReplay, index, live, recording, job.compressReplay) : undefined;
  const profile = durations && stepProfile(durations);
  return {
    index, seed, civs, seatA, templateId, size, ticksPlayed, finishTick, victoryReason: gameOver?.reason,
    finalHash, checkpoints, verified: job.verify, result, telemetry, replayPath,
    timing: { wallMs: performance.now() - started, liveStartedMs: performance.timeOrigin + liveStart, liveMs, mapgenMs, profile },
  };
}

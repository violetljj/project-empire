import { ReplayDocumentSchema } from '@empire/contracts';
import { beginTick, finishTick, stages } from './clock.js';
import { createWorkload, type ScenarioId } from './scenarios.js';
import { summarizeStages, summarizeTicks } from './report.js';

export const SNAPSHOT_CADENCE = 8;
export const SAMPLE_BLOCK_TICKS = 16;

function* measureScenario(id: ScenarioId, tape: ReturnType<typeof ReplayDocumentSchema.parse>, quick: boolean, instrument: boolean) {
  const { engine, viewer, commands, reference, start, end } = createWorkload(id, tape);
  const firstTick = quick ? 0 : start;
  const lastTick = quick ? Math.min(end, 64) : end;
  // Fast-forward as the worker does; unpresented events do not accumulate.
  while (engine.tick < firstTick) {
    engine.step(commands.get(engine.tick));
    if (engine.tick % 160 === 0) engine.drainRenderEvents(-1);
    if (engine.tick % SAMPLE_BLOCK_TICKS === 0) yield;
  }
  engine.getIncrementalRenderSnapshot(viewer, false, true, true);
  const count = lastTick - firstTick;
  const timings = new Float64Array(count);
  const samples = new Float64Array(count * stages.length);
  const units = new Uint32Array(count);
  let snapshots = 0;
  while (engine.tick < lastTick) {
    const index = engine.tick - firstTick;
    units[index] = engine.entities.roster.units.length;
    const input = commands.get(engine.tick);
    const publish = (engine.tick + 1) % SNAPSHOT_CADENCE === 0;
    const started = instrument ? 0 : performance.now();
    if (instrument) beginTick(samples, index);
    try {
      engine.step(input);
      if (publish) {
        engine.getIncrementalRenderSnapshot(viewer, false, false, true);
        snapshots++;
      }
    } finally {
      timings[index] = instrument ? finishTick() : performance.now() - started;
    }
    if ((index + 1) % SAMPLE_BLOCK_TICKS === 0) yield;
  }

  const replay = engine.exportReplay();
  const anchors = new Map(replay.checksums.map(check => [check.tick, check.stateHash]));
  const expected = reference?.filter(check => check.tick < lastTick);
  const firstMismatch = expected?.find(check => anchors.get(check.tick) !== check.stateHash);
  const archiveCheck = expected && { count: expected.length,
    matched: expected.filter(check => anchors.get(check.tick) === check.stateHash).length,
    firstMismatch: firstMismatch && { ...firstMismatch, actualHash: anchors.get(firstMismatch.tick) },
  };
  const stageStats = instrument ? summarizeStages(samples, count) : undefined;
  return {
    id, seed: engine.map.seed, template: engine.map.templateId, mapSize: [engine.map.width, engine.map.height],
    seats: engine.players.size, firstTick, lastTickExclusive: lastTick,
    lastHash: engine.computeStateHash(), snapshots, archiveCheck,
    ticks: count, ...summarizeTicks(timings, units), stages: stageStats,
    officialEndTick: engine.officialResult?.tick,
  };
}

type Result = ReturnType<typeof measureScenario> extends Generator<void, infer T> ? T : never;

export function profileScenarios(id: ScenarioId, fixture: unknown, quick: boolean, repeat: number, instrument = true): Result[] {
  const tape = ReplayDocumentSchema.parse(fixture);
  const runs = Array.from({ length: repeat }, () => ({
    sampler: measureScenario(id, tape, quick, instrument), result: undefined as Result | undefined,
  }));
  let remaining = repeat;
  for (let block = 0; remaining > 0; block++) {
    for (let i = 0; i < runs.length; i++) {
      const run = runs[(block + i) % runs.length]!;
      if (run.result) continue;
      const step = run.sampler.next();
      if (step.done) {
        run.result = step.value;
        remaining--;
      }
    }
  }
  return runs.map(run => run.result!);
}

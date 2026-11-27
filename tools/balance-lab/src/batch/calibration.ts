import { makeEngineRunner } from './engine.js';
import { planFixture } from './fixture.js';
import { makeSkirmish } from './skirmish.js';
import type { BatchConfig, BatchResult } from './types.js';

type SampleResult = Pick<BatchResult, 'outcome' | 'aRemaining' | 'bRemaining'>;

interface CalibrationExample {
  index: number;
  seed: number;
  aWest: boolean;
  skirmish: SampleResult;
  engine: SampleResult;
}

function* sampleIndices(matches: number, count: number): Generator<number> {
  if (count === 1) {
    yield Math.floor((matches - 1) / 2);
    return;
  }
  // Reserve the final leg for an odd sample. An even sample always uses full
  // mirror pairs, including when the batch ends with an unpaired fixture.
  const odd = count % 2 === 1;
  const groups = Math.ceil(count / 2);
  const available = odd ? Math.ceil(matches / 2) : Math.floor(matches / 2);
  for (let i = 0; i < groups; i++) {
    if (odd && i === groups - 1) {
      yield matches - 1;
    } else {
      const pair = groups === 1 ? Math.floor((available - 1) / 2)
        : Math.round(i * (available - 1) / (groups - 1));
      yield 2 * pair;
      yield 2 * pair + 1;
    }
  }
}

function sampleResult({ outcome, aRemaining, bRemaining }: BatchResult): SampleResult {
  return { outcome, aRemaining, bRemaining };
}

export function calibrate(config: BatchConfig, sampleCount: number, range = { start: 0, end: config.matches }) {
  if (!Number.isSafeInteger(sampleCount) || sampleCount < 1 || !Number.isSafeInteger(config.matches) || config.matches < 1) {
    throw new Error('Calibration requires positive integer sample and match counts');
  }
  const localMatches = range.end - range.start;
  const sampled = Math.min(sampleCount, localMatches);
  const fastFight = makeSkirmish(config);
  const engineFight = makeEngineRunner({ ...config, mode: 'engine' });
  const examples: CalibrationExample[] = [];
  const outcomeExamples: CalibrationExample[] = [];
  let matchingOutcomes = 0, oppositeWinners = 0, errorA = 0, errorB = 0;
  for (const localIndex of sampleIndices(localMatches, sampled)) {
    const index = range.start + localIndex;
    const skirmish = fastFight(index);
    const engine = engineFight(index);
    const match = skirmish.outcome === engine.outcome;
    const deltaA = Math.abs(skirmish.aRemaining - engine.aRemaining);
    const deltaB = Math.abs(skirmish.bRemaining - engine.bRemaining);
    if (match) matchingOutcomes++;
    if ((skirmish.outcome === 'a' && engine.outcome === 'b') ||
        (skirmish.outcome === 'b' && engine.outcome === 'a')) oppositeWinners++;
    errorA += deltaA;
    errorB += deltaB;
    const bucket = match ? examples : outcomeExamples;
    if (bucket.length < 3 && (!match || deltaA || deltaB)) {
      const { seed, aWest } = planFixture(config.seed, index);
      bucket.push({ index, seed, aWest, skirmish: sampleResult(skirmish), engine: sampleResult(engine) });
    }
  }
  const firstDifferences = [...outcomeExamples, ...examples].slice(0, 3).sort((a, b) => a.index - b.index);
  return { sampled, matchingOutcomes, oppositeWinners,
    meanAbsoluteRemainingError: { a: errorA / sampled, b: errorB / sampled }, examples: firstDifferences };
}

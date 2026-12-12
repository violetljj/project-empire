import { isDeepStrictEqual } from 'node:util';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { chooseForce, lastBudget } from '../force.js';
import { checkSummary } from './report.js';
import { limitOutcome, prepareSkirmish } from './skirmish.js';
import { addResult, emptySummary, mergeSummary } from './summary.js';
import type { BatchSummary, SquadConfig } from './types.js';

type Axis = ({ kind: 'hp'; unit: string } | { kind: 'budget' }) & { from: number; to: number };
export type Sweep = SquadConfig & {
  mode: 'skirmish' | 'engine';
  matches: number;
  ticks: number;
  axis: Axis;
};

interface Band {
  from: number;
  to: number;
  aCount: number;
  bCount: number;
  summary: BatchSummary;
}

// In a homogeneous skirmish, all hits against a side do the same integer
// damage. A fighter is targetable iff hits < ceil(hp / damage); neither
// movement nor initiative reads the residual HP. No win-rate monotonicity
// is assumed. Only the time-limit tiebreak needs the actual HP within a band.
function hpBands(config: Sweep, registry: ContentRegistry, progress?: (to: number) => void) {
  const { axis, units, matches } = config;
  if (axis.kind !== 'hp' || config.mode !== 'skirmish') throw new Error('HP 分段只适用于 skirmish');
  const varyA = axis.unit === units[0], varyB = axis.unit === units[1];
  const bands: Band[] = [];
  let evaluated = 0;
  for (let from = axis.from; from <= axis.to;) {
    const hp = { ...config.hp, [axis.unit]: from };
    const { a, b, run } = prepareSkirmish({ ...config, hp }, registry, true);
    const to = Math.min(axis.to,
      varyA ? Math.ceil(from / b.damage) * b.damage : Infinity,
      varyB ? Math.ceil(from / a.damage) * a.damage : Infinity);
    const complete = emptySummary();
    const limits = Array.from({ length: to - from + 1 }, emptySummary);
    for (let index = 0; index < matches; index++) {
      const result = run(index);
      if (!result.limitHp) {
        addResult(complete, index, result);
        continue;
      }
      // Dead units stay dead. Each survivor retains exactly the change in
      // starting HP. Divide in the same order as the standalone simulation.
      for (let i = 0; i < limits.length; i++) {
        const da = varyA ? i : 0, db = varyB ? i : 0;
        const outcome = limitOutcome(
          result.limitHp.a + result.aRemaining * da, (a.hp + da) * a.count,
          result.limitHp.b + result.bRemaining * db, (b.hp + db) * b.count,
        );
        addResult(limits[i]!, index, { ...result, outcome });
      }
    }
    for (const [offset, summary] of limits.entries()) {
      mergeSummary(summary, complete);
      const last = bands.at(-1);
      if (offset && last && isDeepStrictEqual(summary, last.summary)) last.to++;
      else bands.push({ from: from + offset, to: from + offset, aCount: a.count, bCount: b.count, summary });
    }
    evaluated++;
    progress?.(to);
    from = to + 1;
  }
  return { evaluated, bands };
}

async function budgetBands(config: Sweep, registry: ContentRegistry, progress?: (to: number) => void) {
  const { units, axis } = config;
  const engine = config.mode === 'engine' ? await import('./engine.js') : undefined;
  const bands: Band[] = [];
  // Neither runner consumes unspent resources. Evaluate once per distinct
  // pair of squad sizes, including the one-unit floor and the roster cap.
  for (let from = axis.from; from <= axis.to;) {
    const a = chooseForce(registry, units[0], from), b = chooseForce(registry, units[1], from);
    const to = Math.min(axis.to, lastBudget(a), lastBudget(b));
    const fixture = { ...config, budget: from };
    const run = engine ? engine.makeEngineRunner(fixture) : prepareSkirmish(fixture, registry).run;
    const summary = emptySummary();
    for (let index = 0; index < config.matches; index++) addResult(summary, index, run(index));
    bands.push({ from, to, aCount: a.count, bCount: b.count, summary });
    progress?.(to);
    from = to + 1;
  }
  return { evaluated: bands.length, bands };
}

export async function runSweep(config: Sweep, progress?: (to: number) => void) {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const { evaluated, bands } = config.axis.kind === 'hp'
    ? hpBands(config, registry, progress) : await budgetBands(config, registry, progress);
  for (const { summary } of bands) checkSummary(summary, config.matches);
  return { version: 1, sweep: config, evaluated, bands };
}

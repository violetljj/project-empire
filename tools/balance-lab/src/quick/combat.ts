import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { MATCHUP_TICK_LIMIT, simulateMatchups } from '../matchups.js';
import type { QuickCase } from './types.js';

type Force = ReturnType<typeof simulateMatchups>['forces'][number];
type Round = ReturnType<typeof simulateMatchups>['rounds'][number];

const declaresCounter = (unit: Force, opponent: Force) => unit.def.tags.some(tag =>
  tag.startsWith('anti_') && opponent.def.tags.includes(tag.slice(5)));

function recordLeg(row: QuickCase, round: Round, a: Force, leg: string): void {
  const aIsWest = round.west === a;
  const aHp = aIsWest ? round.westHpPct : round.eastHpPct;
  const bHp = aIsWest ? round.eastHpPct : round.westHpPct;
  const outcome = !round.winner ? 0 : round.winner === a ? 1 : -1;
  Object.assign(row.metrics, {
    [leg + 'Ticks']: round.ticks,
    [leg + 'AHpPct']: Number(aHp.toFixed(2)),
    [leg + 'BHpPct']: Number(bHp.toFixed(2)),
    [leg + 'AResult']: outcome,
    [leg + 'TimedOut']: Number(round.timedOut),
  });
  if (![aHp, bHp].every(hp => Number.isFinite(hp) && hp >= 0 && hp <= 100)) {
    row.failures.push(leg + ' reported an invalid remaining HP percentage');
  }
  if (round.timedOut && round.ticks !== MATCHUP_TICK_LIMIT) {
    row.failures.push(leg + ' stopped with both forces alive before the time limit');
  }
}

export function runCombat(
  units: readonly string[], budget: number, hpOverrides: Readonly<Record<string, number>> = {},
): QuickCase[] {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  for (const [id, maxHp] of Object.entries(hpOverrides)) {
    const def = registry.entities.get(id);
    if (!units.includes(id) || def?.kind !== 'unit' || !def.health) {
      throw new Error('--hp must name a selected unit with health: ' + id);
    }
    if (!Number.isSafeInteger(maxHp) || maxHp <= 0) throw new Error('Invalid max HP for ' + id);
    registry.entities.set(id, { ...def, health: { ...def.health, maxHp } });
  }
  const { rounds } = simulateMatchups(registry, units, budget);
  const results: QuickCase[] = [];
  for (let i = 0; i < rounds.length; i += 2) {
    const outbound = rounds[i]!;
    const returning = rounds[i + 1];
    const { west: a, east: b } = outbound;
    if (!returning || returning.west !== b || returning.east !== a) {
      throw new Error('Missing mirrored combat round for ' + a.def.id + ' vs ' + b.def.id);
    }
    const aSpent = a.count * a.unitCost;
    const bSpent = b.count * b.unitCost;
    const pair = [outbound, returning];
    const aEliminationWins = pair.filter(r => !r.timedOut && r.winner === a).length;
    const bEliminationWins = pair.filter(r => !r.timedOut && r.winner === b).length;
    const row: QuickCase = {
      id: 'combat/' + a.def.id + '-vs-' + b.def.id,
      metrics: {
        aCount: a.count, aSpent, aMaxHp: a.def.health!.maxHp,
        bCount: b.count, bSpent, bMaxHp: b.def.health!.maxHp, aEliminationWins, bEliminationWins,
      },
      failures: [],
    };
    recordLeg(row, outbound, a, 'aWest');
    recordLeg(row, returning, a, 'aEast');
    // Integer squads can underspend or exceed a tiny budget. Only call a counter
    // reversal when both armies are affordable and the counter spent at least as much.
    if (Math.max(aSpent, bSpent) <= budget) {
      const aCounters = declaresCounter(a, b);
      const bCounters = declaresCounter(b, a);
      if (aCounters && !bCounters && bEliminationWins === 2 && aSpent >= bSpent) {
        row.failures.push(a.def.id + ' lost both legs by elimination against its declared counter target ' + b.def.id);
      }
      if (bCounters && !aCounters && aEliminationWins === 2 && bSpent >= aSpent) {
        row.failures.push(b.def.id + ' lost both legs by elimination against its declared counter target ' + a.def.id);
      }
    }
    results.push(row);
  }
  return results;
}

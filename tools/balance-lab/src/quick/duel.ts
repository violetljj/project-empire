import { runMatch } from '../../../sim-arena/src/match.js';
import { duels } from '../../../sim-arena/src/schedule.js';
import type { QuickCase } from './types.js';

const aegis = 'aegis_kingdom';
const steppe = 'steppe_khanate';

/** Both legs use the same map and standard difficulty. A timeout leader has not won the game. */
export function runDuel(seed: number, ticks: number): QuickCase[] {
  const legs = duels([aegis, steppe], 2, seed, true, aegis, steppe);
  const cases: QuickCase[] = [];
  for (const fixture of legs) {
    const match = runMatch({
      ...fixture, index: cases.length, ticks, templateId: 'open_plains', size: 64,
      difficultyA: 'standard', difficultyB: 'standard', stopOnGameover: true,
      // Age and kill counters still update every tick. Only the final census is needed here.
      sampleEvery: ticks, verify: false, profile: false, dumpReplayOnLoss: false,
    });
    const timed = match.result.mode === 'time-score';
    const winner = match.result.winner;
    const aegisFirst = winner === fixture.seatA;
    const steppeFirst = winner !== undefined && !aegisFirst;
    const metrics: Record<string, number> = {
      ticksPlayed: match.ticksPlayed,
      aegisWins: Number(!timed && aegisFirst),
      steppeWins: Number(!timed && steppeFirst),
      officialDraws: Number(!timed && winner === undefined),
      aegisLeadsAtLimit: Number(timed && aegisFirst),
      steppeLeadsAtLimit: Number(timed && steppeFirst),
      tiesAtLimit: Number(timed && winner === undefined),
    };
    for (const player of match.telemetry.players) {
      const side = player.civId === aegis ? 'aegis' : 'steppe';
      metrics[side + 'Score'] = player.score;
      metrics[side + 'Kills'] = player.kills;
      // -1 means the age was not reached within this fixture's time budget.
      metrics[side + 'FeudalTick'] = player.ageArrivalTicks.feudal ?? -1;
      metrics[side + 'CastleTick'] = player.ageArrivalTicks.castle ?? -1;
      metrics[side + 'ImperialTick'] = player.ageArrivalTicks.imperial ?? -1;
    }
    cases.push({
      id: `duel/aegis-seat-${fixture.seatA}`,
      metrics,
      failures: timed && match.ticksPlayed !== ticks ? ['限时对局在设定的截止 tick 前结束'] : [],
    });
  }
  return cases;
}

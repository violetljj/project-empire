import type { AIDifficulty } from '@empire/contracts';

export interface BatchConfig {
  mode: 'skirmish' | 'engine' | 'rts';
  matches: number;
  seed: number;
  workers: number;
  /** Null is an uncapped official-victory run. Finite ticks are a watchdog in that mode. */
  ticks: number | null;
  untilVictory?: boolean;
  units: [string, string];
  budget: number;
  hp: Record<string, number>;
  civs: [string, string];
  difficulty: AIDifficulty;
}

export type SquadConfig = Pick<BatchConfig, 'mode' | 'units' | 'hp' | 'budget' | 'seed' | 'ticks' | 'untilVictory'>;

export interface ActiveMatch { index: number; seed: number; tick: number }

export const outcomes = ['a', 'b', 'draw', 'limitA', 'limitB', 'limitDraw'] as const;
export type Outcome = typeof outcomes[number];

export interface BatchResult {
  outcome: Outcome;
  ticks: number;
  aRemaining: number;
  bRemaining: number;
  /** Final stockpiles for the two scheduled sides, when this mode has an economy. */
  aGold?: number;
  bGold?: number;
}

export interface BatchSummary {
  counts: Record<Outcome, number>;
  firstIndex: Partial<Record<Outcome, number>>;
  ticks: number;
  aRemaining: number;
  bRemaining: number;
  checksum: number;
  /** Additive telemetry. Older reports and squad fixtures have no economy samples. */
  gold?: { samples: number; a: number; b: number };
}

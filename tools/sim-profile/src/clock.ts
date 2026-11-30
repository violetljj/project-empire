export const stages = [
  'commands', 'movement-pathfinding', 'orca-contact', 'spatial-index', 'economy-production',
  'combat', 'fog', 'ai-context', 'ai-micro', 'ai-tactics', 'ai-campaign', 'ai-diplomacy-endgame',
  'victory-diplomacy', 'snapshot', 'history-analytics', 'other',
] as const;

export type Stage = typeof stages[number];

const INACTIVE = -1;
let active = INACTIVE;
let tickStarted = 0;
let lastTransition = 0;
let row = 0;
let samples: Float64Array;

export function beginTick(storage: Float64Array, index: number): void {
  samples = storage;
  row = index * stages.length;
  active = stages.length - 1;
  tickStarted = lastTransition = performance.now();
}

function charge(now: number): void {
  const index = row + active;
  samples[index] = samples[index]! + (now - lastTransition);
  lastTransition = now;
}

// A child span temporarily owns the clock, so spatial lookups inside ORCA
// and decision layers inside command dispatch appear only once in the total.
export function enterPhase(stage: number): number {
  const parent = active;
  if (parent === INACTIVE || parent === stage) return INACTIVE;
  charge(performance.now());
  active = stage;
  return parent;
}

export function leavePhase(parent: number): void {
  if (parent === INACTIVE) return;
  charge(performance.now());
  active = parent;
}

export function finishTick(): number {
  const now = performance.now();
  charge(now);
  active = INACTIVE;
  return now - tickStarted;
}

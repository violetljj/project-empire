import type { SimCommand } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import type { SimPlayerState } from '../types.js';

/**
 * Typed boundary stub for M4 dynamic trade, gates, repair, town bell and auto-reseed.
 * Implemented in TASK-025 (Codex 3) while TASK-023 (Codex 1) wires engine dispatch.
 */
export function executeTradeCivicCommand(
  _engine: SimEngine,
  _state: EngineState,
  _player: SimPlayerState,
  _cmd: SimCommand,
): boolean {
  return false;
}

export function stepTradeAndGatesSystem(_engine: SimEngine, _state: EngineState): void {
  // Implemented by TASK-025
}

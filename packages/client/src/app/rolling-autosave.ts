import { SIM_TPS, type ReplayDocument } from '@empire/contracts';
import { saveAutomaticMatch } from '../storage/match-archive.js';

const INTERVAL = 5 * 60 * SIM_TPS;

export class RollingAutosave {
  private nextTick = INTERVAL;

  constructor(private readonly write = saveAutomaticMatch) {}

  reset(tick: number): void {
    this.nextTick = (Math.floor(tick / INTERVAL) + 1) * INTERVAL;
  }

  update(tick: number, capture: () => ReplayDocument): Promise<boolean> | undefined {
    if (tick < this.nextTick) return;
    // A fast-forward snapshot can cross the boundary without landing exactly on it.
    this.reset(tick);
    return this.write(capture());
  }
}

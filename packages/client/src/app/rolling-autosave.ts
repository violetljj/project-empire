import { SIM_TPS, type ReplayDocument } from '@empire/contracts';
import { saveAutomaticMatch } from '../storage/match-archive.js';
import { getAutosaveMinutes } from './game-preferences.js';

export class RollingAutosave {
  private interval = (getAutosaveMinutes() ?? 0) * 60 * SIM_TPS;
  private nextTick = this.interval || Infinity;
  private lastTick = 0;

  constructor(private readonly write = saveAutomaticMatch) {}

  reset(tick: number): void {
    this.lastTick = tick;
    this.interval = (getAutosaveMinutes() ?? 0) * 60 * SIM_TPS;
    this.nextTick = this.interval ? (Math.floor(tick / this.interval) + 1) * this.interval : Infinity;
  }

  update(tick: number, capture: () => ReplayDocument): Promise<boolean> | undefined {
    if ((getAutosaveMinutes() ?? 0) * 60 * SIM_TPS !== this.interval) this.reset(this.lastTick);
    this.lastTick = tick;
    if (tick < this.nextTick) return;
    // A fast-forward snapshot can cross the boundary without landing exactly on it.
    this.reset(tick);
    return this.write(capture());
  }
}

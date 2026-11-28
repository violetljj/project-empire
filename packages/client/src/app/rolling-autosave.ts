import { SIM_TPS, type ReplayDocument } from '@empire/contracts';
import { saveAutomaticMatch } from '../storage/match-archive.js';
import { getAutosaveMinutes } from './game-preferences.js';

type CaptureReplay = () => ReplayDocument | null | Promise<ReplayDocument | null>;

export class RollingAutosave {
  private interval = (getAutosaveMinutes() ?? 0) * 60 * SIM_TPS;
  private nextTick = this.interval || Infinity;
  private lastTick = 0;
  private busy = false;

  constructor(private readonly write = saveAutomaticMatch) {}

  reset(tick: number): void {
    this.lastTick = tick;
    this.interval = (getAutosaveMinutes() ?? 0) * 60 * SIM_TPS;
    this.nextTick = this.interval ? (Math.floor(tick / this.interval) + 1) * this.interval : Infinity;
  }

  update(tick: number, capture: CaptureReplay): Promise<boolean> | undefined {
    if ((getAutosaveMinutes() ?? 0) * 60 * SIM_TPS !== this.interval) this.reset(this.lastTick);
    this.lastTick = tick;
    if (this.busy || tick < this.nextTick) return;
    // A fast-forward snapshot can cross the boundary without landing exactly on it.
    this.reset(tick);
    this.busy = true;
    return this.save(capture);
  }

  private async save(capture: CaptureReplay): Promise<boolean> {
    try {
      const replay = await capture();
      return replay !== null && await this.write(replay);
    } finally {
      this.busy = false;
    }
  }
}

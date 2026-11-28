import type { RenderSnapshot } from '@empire/contracts';
import { recordSnapshotDuration } from '../render/perf-governor.js';
import { restoreSnapshotDelta } from './snapshot-delta.js';
import type { SnapshotEffects, SnapshotPacket } from './sim.worker.js';

/** Coalesce state at paint time. Keep the wire baseline current even while the world loads. */
export class SnapshotFrames {
  baseline: RenderSnapshot['entities'] = [];
  private previousPlayers: RenderSnapshot['players'] = [];
  private frame = 0;
  private ready = false;
  private rebuild = false;
  private pending?: SnapshotPacket;
  private readonly effects: SnapshotEffects[] = [];
  constructor(private readonly present: (msg: SnapshotPacket, rebuild: boolean) => void, private readonly consumed?: (sequence: number) => void) {}
  start(): void { this.ready = true; this.schedule(); }
  cancel(): void { cancelAnimationFrame(this.frame); }
  receive(msg: SnapshotPacket): void {
    if (msg.discontinuity || msg.resetView) { this.rebuild = true; this.pending = undefined; this.effects.length = 0; }
    if (this.pending) { this.effects.push(this.pending.snapshot); msg.analytics ??= this.pending.analytics; }
    if (msg.priorEffects) for (const f of msg.priorEffects) this.effects.push(f);
    restoreSnapshotDelta(msg, this.baseline, this.previousPlayers);
    this.baseline = msg.snapshot.entities;
    this.previousPlayers = msg.snapshot.players;
    this.pending = msg;
    this.schedule();
  }
  private schedule(): void {
    if (!this.ready || !this.pending || this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      const started = performance.now();
      const msg = this.pending!, snap = msg.snapshot, effects = this.effects;
      this.pending = undefined;
      if (effects.length) {
        effects.push(snap);
        snap.events = effects.flatMap(f => f.events);
        if (effects.some(f => f.muzzleFlashes?.length)) snap.muzzleFlashes = effects.flatMap(f => f.muzzleFlashes ?? []);
        if (effects.some(f => f.artilleryImpacts?.length)) snap.artilleryImpacts = effects.flatMap(f => f.artilleryImpacts ?? []);
        for (const f of effects) if (f.detonatedIds) for (const id of f.detonatedIds) (snap.detonatedIds ??= new Set()).add(id);
        effects.length = 0;
      }
      try { this.present(msg, this.rebuild); } finally {
        this.rebuild = false;
        recordSnapshotDuration(performance.now() - started);
        if (msg.sequence !== undefined) this.consumed?.(msg.sequence);
      }
    });
  }
}

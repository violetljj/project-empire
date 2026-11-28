import type { EntityId, RenderSnapshot } from '@empire/contracts';
import { recordSnapshotDuration } from '../render/perf-governor.js';
import { restoreSnapshotDelta, SnapshotEntitySlots, type SnapshotEntityChanges } from './snapshot-delta.js';
import type { SnapshotEffects, SnapshotPacket } from './sim.worker.js';

type Entities = RenderSnapshot['entities'];

/** Coalesce state at paint time. Keep the wire baseline current even while the world loads. */
export class SnapshotFrames {
  private readonly wire = new SnapshotEntitySlots();
  private paintBuffers?: [Entities, Entities];
  private priorPaintSlots = new Set<number>();
  private pendingPaintSlots = new Set<number>();
  private previousPlayers: RenderSnapshot['players'] = [];
  private frame = 0;
  private ready = false;
  private rebuild = false;
  private paintFailed = false;
  private pending?: SnapshotPacket;
  private hasChanges = false;
  private readonly upserts = new Map<EntityId, Entities[number]>();
  private readonly removed = new Set<EntityId>();
  private readonly effects: SnapshotEffects[] = [];
  constructor(private readonly present: (msg: SnapshotPacket, rebuild: boolean, changes?: SnapshotEntityChanges) => void,
    private readonly consumed?: (sequence: number) => void) {}
  get baseline(): Entities { return this.wire.entities; }
  set baseline(entities: Entities) {
    this.wire.reset(entities);
    this.wire.prepare();
    this.paintBuffers = [entities.slice(), entities.slice()];
    this.priorPaintSlots.clear();
    this.pendingPaintSlots.clear();
  }
  start(): void { this.ready = true; this.schedule(); }
  cancel(): void { cancelAnimationFrame(this.frame); }
  receive(msg: SnapshotPacket): void {
    if (msg.discontinuity || msg.resetView) { this.rebuild = true; this.pending = undefined; this.effects.length = 0; }
    if (this.pending) {
      const { events, muzzleFlashes, artilleryImpacts, detonatedIds } = this.pending.snapshot;
      if (events.length || muzzleFlashes?.length || artilleryImpacts?.length || detonatedIds?.size)
        this.effects.push({ events, muzzleFlashes, artilleryImpacts, detonatedIds });
      msg.analytics ??= this.pending.analytics;
    }
    if (msg.priorEffects) for (const f of msg.priorEffects) this.effects.push(f);
    let delta: SnapshotEntityChanges | undefined;
    if (msg.nativeRemoved !== undefined) {
      delta = { upserts: msg.snapshot.entities, removed: msg.nativeRemoved };
      this.wire.apply(delta, this.pendingPaintSlots);
      msg.snapshot.entities = this.baseline;
    } else {
      delta = restoreSnapshotDelta(msg, this.baseline, this.previousPlayers);
      this.wire.reset(msg.snapshot.entities);
      this.paintBuffers = undefined;
      this.priorPaintSlots.clear();
      this.pendingPaintSlots.clear();
    }
    // The renderer starts at the last paint, while each wire delta starts at the last packet.
    if (this.rebuild || !delta || (this.pending && !this.hasChanges)) this.clearChanges();
    else {
      this.hasChanges = true;
      for (const id of delta.removed) { this.upserts.delete(id); this.removed.add(id); }
      for (const entity of delta.upserts) { this.removed.delete(entity.id); this.upserts.set(entity.id, entity); }
    }
    this.previousPlayers = msg.snapshot.players;
    this.pending = msg;
    this.schedule();
  }

  private clearChanges(): void {
    this.hasChanges = false;
    this.upserts.clear();
    this.removed.clear();
  }

  /** Audio compares with the previous painted frame. Catch up the older buffer
   * from the wire baseline using only slots touched since that buffer was shown. */
  private paintEntities(): Entities {
    const entities = this.baseline;
    this.paintBuffers ??= [entities.slice(), entities.slice()];
    const [buffer, previous] = this.paintBuffers;
    buffer.length = entities.length;
    for (const slot of this.priorPaintSlots) if (slot < entities.length) buffer[slot] = entities[slot]!;
    for (const slot of this.pendingPaintSlots) if (slot < entities.length) buffer[slot] = entities[slot]!;
    this.paintBuffers[0] = previous;
    this.paintBuffers[1] = buffer;
    const reusable = this.priorPaintSlots;
    this.priorPaintSlots = this.pendingPaintSlots;
    this.pendingPaintSlots = reusable;
    reusable.clear();
    return buffer;
  }

  private schedule(): void {
    if (!this.ready || !this.pending || this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      const started = performance.now();
      const msg = this.pending!, snap = msg.snapshot, effects = this.effects;
      this.pending = undefined;
      let presented = false;
      try {
        // After a failed paint, let the renderer reconcile against the full wire baseline.
        const changes = this.hasChanges && !this.paintFailed
          ? { upserts: [...this.upserts.values()], removed: [...this.removed] } : undefined;
        this.clearChanges();
        if (msg.nativeRemoved !== undefined) snap.entities = this.paintEntities();
        if (effects.length) {
          effects.push(snap);
          snap.events = effects.flatMap(f => f.events);
          if (effects.some(f => f.muzzleFlashes?.length)) snap.muzzleFlashes = effects.flatMap(f => f.muzzleFlashes ?? []);
          if (effects.some(f => f.artilleryImpacts?.length)) snap.artilleryImpacts = effects.flatMap(f => f.artilleryImpacts ?? []);
          let detonatedIds: Set<EntityId> | undefined;
          for (const f of effects) if (f.detonatedIds) for (const id of f.detonatedIds) (detonatedIds ??= new Set()).add(id);
          if (detonatedIds) snap.detonatedIds = detonatedIds;
          effects.length = 0;
        }
        this.present(msg, this.rebuild, changes);
        presented = true;
      } finally {
        this.rebuild = false;
        this.paintFailed = !presented;
        if (!presented) {
          effects.length = 0;
          this.clearChanges();
          this.paintBuffers = undefined;
          this.priorPaintSlots.clear();
          this.pendingPaintSlots.clear();
        }
        if (msg.sequence !== undefined) this.consumed?.(msg.sequence);
        recordSnapshotDuration(performance.now() - started);
      }
    });
  }
}

interface OstScene {
  homeMode: boolean;
  civId?: string;
  combat: boolean;
  countdownTension: number;
}

export function resolveOstTrack(scene: OstScene, installed: ReadonlySet<string>): string | undefined {
  if (scene.homeMode) return installed.has('home_overture') ? 'home_overture' : undefined;
  const climax = scene.countdownTension >= .42;
  if (climax && installed.has('battle_climax')) return 'battle_climax';
  if ((climax || scene.combat) && installed.has('battle_skirmish')) return 'battle_skirmish';
  const civ = 'civ_' + scene.civId;
  return scene.civId && installed.has(civ) ? civ : undefined;
}

interface Slot {
  media: HTMLAudioElement;
  gain: GainNode;
  phase: 'idle' | 'loading' | 'playing' | 'retiring';
  id?: string;
  generation: number;
  cleanup?: ReturnType<typeof setTimeout>;
}

export const OST_CROSSFADE_SECONDS = 1.8;
export const OST_COMBAT_ENTER_LEVEL = .68;
export const OST_COMBAT_EXIT_LEVEL = .35;
export const OST_COMBAT_ENTER_MS = 2500;
export const OST_COMBAT_CALM_MS = 5000;

export class StreamedOst {
  private readonly scene: OstScene = { homeMode: false, combat: false, countdownTension: 0 };
  private readonly installed = new Set<string>();
  private readonly failed = new Set<string>();
  private readonly slots: Slot[] = [];
  private enterTimer?: ReturnType<typeof setTimeout>;
  private calmTimer?: ReturnType<typeof setTimeout>;
  private manifestState: 'pending' | 'ready' = 'pending';
  private running = false;
  private playing = false;

  constructor(private readonly ctx: AudioContext, private readonly duck: AudioNode,
    private readonly onPlayingChange: (playing: boolean) => void) {
    void this.readManifest();
  }

  private async readManifest(): Promise<void> {
    try {
      const response = await fetch('/assets/music/manifest.json');
      if (response.ok) {
        const manifest: unknown = await response.json();
        if (manifest && typeof manifest === 'object' && 'tracks' in manifest && Array.isArray(manifest.tracks)) {
          for (const id of manifest.tracks) {
            if (typeof id === 'string' && /^[a-z0-9_]+$/.test(id)) this.installed.add(id);
          }
        }
      }
    } catch {
      // Missing manifest falls back cleanly to the procedural score once marked ready.
    } finally {
      this.manifestState = 'ready';
    }
    this.route();
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    this.failed.clear();
    this.route();
  }

  stop(): void {
    if (!this.running) return;
    this.running = false;
    clearTimeout(this.enterTimer);
    clearTimeout(this.calmTimer);
    this.enterTimer = this.calmTimer = undefined;
    this.notify(false);
    for (const slot of this.slots) {
      if (slot.phase === 'loading') this.park(slot, true);
      else if (slot.phase !== 'idle') this.retire(slot, .08, false);
    }
  }

  dispose(): void {
    this.running = false;
    clearTimeout(this.enterTimer);
    clearTimeout(this.calmTimer);
    this.enterTimer = this.calmTimer = undefined;
    for (const slot of this.slots) this.park(slot, true);
  }

  setHomeMode(home: boolean): void {
    if (this.scene.homeMode === home) return;
    this.scene.homeMode = home;
    clearTimeout(this.enterTimer);
    clearTimeout(this.calmTimer);
    this.enterTimer = this.calmTimer = undefined;
    this.scene.combat = false;
    if (home) this.scene.countdownTension = 0;
    this.route();
  }

  setCiv(civId: string | undefined): void {
    if (this.scene.civId === civId) return;
    this.scene.civId = civId;
    this.route();
  }

  setCountdownTension(level: number): void {
    if (this.scene.countdownTension === level) return;
    this.scene.countdownTension = level;
    this.route();
  }

  setCombatIntensity(level: number): void {
    if (level >= OST_COMBAT_EXIT_LEVEL) {
      clearTimeout(this.calmTimer);
      this.calmTimer = undefined;
    } else if (this.scene.combat && this.calmTimer === undefined) {
      this.calmTimer = setTimeout(() => {
        this.calmTimer = undefined;
        this.scene.combat = false;
        this.route();
      }, OST_COMBAT_CALM_MS);
    }
    if (level >= OST_COMBAT_ENTER_LEVEL) {
      if (!this.scene.combat && this.enterTimer === undefined) {
        this.enterTimer = setTimeout(() => {
          this.enterTimer = undefined;
          this.scene.combat = true;
          this.route();
        }, OST_COMBAT_ENTER_MS);
      }
    } else if (this.enterTimer !== undefined) {
      clearTimeout(this.enterTimer);
      this.enterTimer = undefined;
    }
  }

  private route(): void {
    if (!this.running || this.manifestState === 'pending') return;
    const target = resolveOstTrack(this.scene, this.installed);
    const wanted = target && !this.failed.has(target) ? target : undefined;
    for (const slot of this.slots) {
      if (slot.phase === 'loading' && slot.id !== wanted) this.park(slot, true);
    }
    if (!wanted) {
      this.playing = false;
      this.onPlayingChange(false);
      for (const slot of this.slots) if (slot.phase === 'playing') this.retire(slot, OST_CROSSFADE_SECONDS, true);
      return;
    }
    const existing = this.slots.find(slot => slot.id === wanted);
    if (existing && existing.phase !== 'idle') {
      if (existing.phase === 'retiring') this.activate(existing);
      return;
    }
    // A third selection during a crossfade waits for a free slot. Its completion
    // resolves the current scene again, so superseded selections never play.
    try {
      const free = existing ?? this.slots.find(slot => slot.phase === 'idle') ??
        (this.slots.length < 2 ? this.createSlot() : undefined);
      if (free) this.load(free, wanted);
    } catch {
      this.failed.add(wanted);
      this.route();
    }
  }

  private createSlot(): Slot {
    const media = new Audio();
    media.crossOrigin = 'anonymous';
    media.loop = true;
    const gain = this.ctx.createGain();
    gain.gain.value = 0;
    this.ctx.createMediaElementSource(media).connect(gain).connect(this.duck);
    const slot: Slot = { media, gain, phase: 'idle', generation: 0 };
    this.slots.push(slot);
    return slot;
  }

  private load(slot: Slot, id: string): void {
    const generation = ++slot.generation;
    const changed = slot.id !== id;
    slot.id = id;
    slot.phase = 'loading';
    const fail = () => {
      if (generation !== slot.generation) return;
      this.failed.add(id);
      this.park(slot, true);
      // The outgoing stream can fail while its replacement is still buffering.
      if (!this.slots.some(other => other.phase === 'playing')) this.notify(false);
      this.route();
    };
    slot.media.onerror = fail;
    try {
      if (changed) slot.media.src = '/assets/music/' + id + '.mp3';
      void slot.media.play().then(() => {
        if (generation === slot.generation && this.running) this.activate(slot);
        else slot.media.pause();
      }, fail);
    } catch {
      fail();
    }
  }

  private activate(slot: Slot): void {
    clearTimeout(slot.cleanup);
    slot.phase = 'playing';
    this.ramp(slot, 1, OST_CROSSFADE_SECONDS);
    this.notify(true);
    for (const other of this.slots) {
      if (other === slot) continue;
      if (other.phase === 'loading') this.park(other, true);
      else if (other.phase === 'playing') this.retire(other, OST_CROSSFADE_SECONDS, true);
    }
  }

  // Piecewise sine/cosine ramps allow a reversal mid-fade without overlapping
  // setValueCurveAtTime events or jumping to the previous ramp's endpoint.
  private ramp(slot: Slot, end: 0 | 1, duration: number): void {
    const param = slot.gain.gain;
    const now = this.ctx.currentTime;
    const value = Math.max(0, Math.min(1, param.value));
    param.cancelScheduledValues(now);
    param.setValueAtTime(value, now);
    const from = Math.asin(value);
    const delta = end * Math.PI / 2 - from;
    for (let i = 1; i <= 24; i++) {
      param.linearRampToValueAtTime(Math.sin(from + delta * i / 24), now + duration * i / 24);
    }
  }

  private retire(slot: Slot, seconds: number, rewind: boolean): void {
    clearTimeout(slot.cleanup);
    slot.phase = 'retiring';
    this.ramp(slot, 0, seconds);
    slot.cleanup = setTimeout(() => {
      this.park(slot, rewind);
      this.route();
    }, seconds * 1000);
  }

  private park(slot: Slot, rewind: boolean): void {
    clearTimeout(slot.cleanup);
    slot.generation++;
    slot.phase = 'idle';
    slot.media.onerror = null;
    slot.media.pause();
    if (rewind) {
      slot.media.currentTime = 0;
      // Detach the resource as well: an invalid source must reload on retry.
      slot.media.removeAttribute('src');
      slot.media.load();
      slot.id = undefined;
    }
    const now = this.ctx.currentTime;
    slot.gain.gain.cancelScheduledValues(now);
    slot.gain.gain.setValueAtTime(0, now);
  }

  private notify(playing: boolean): void {
    if (this.playing === playing) return;
    this.playing = playing;
    this.onPlayingChange(playing);
  }
}

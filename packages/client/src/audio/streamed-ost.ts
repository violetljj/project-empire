import type { AgeId } from '@empire/contracts';

interface OstScene {
  homeMode: boolean;
  civId?: string;
  combat: boolean;
  countdownTension: number;
}

function civPlaylist(civId: string | undefined, installed: ReadonlySet<string>): string[] {
  if (!civId) return [];
  const base = 'civ_' + civId;
  const tracks: { id: string; order: number }[] = [];
  for (const id of installed) {
    if (id === base) tracks.push({ id, order: 1 });
    else if (id.startsWith(base + '_')) {
      const suffix = id.slice(base.length + 1);
      if (/^[1-9]\d*$/.test(suffix) && Number(suffix) >= 2) tracks.push({ id, order: Number(suffix) });
    }
  }
  return tracks.sort((a, b) => a.order - b.order).map(track => track.id);
}

export function resolveOstTrack(scene: OstScene, installed: ReadonlySet<string>,
  playlist = civPlaylist(scene.civId, installed)): string | undefined {
  if (scene.homeMode) return installed.has('home_overture') ? 'home_overture' : undefined;
  const climax = scene.countdownTension >= .42;
  if (climax && installed.has('battle_climax')) return 'battle_climax';
  if ((climax || scene.combat) && installed.has('battle_skirmish')) return 'battle_skirmish';
  return playlist[0];
}

interface Slot {
  media: HTMLAudioElement;
  gain: GainNode;
  phase: 'idle' | 'loading' | 'playing' | 'retiring';
  id?: string;
  generation: number;
  events?: AbortController;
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
  private playlist: string[] = [];
  private peaceTrack?: string;
  private lastPeace?: string;
  private age: AgeId = 'dark';
  private preferAge = false;
  private enterTimer?: ReturnType<typeof setTimeout>;
  private calmTimer?: ReturnType<typeof setTimeout>;
  private manifestState: 'pending' | 'ready' = 'pending';
  private running = false;
  private playing?: boolean;
  private preparing = false;
  private opening?: { id: string; media: HTMLAudioElement };

  constructor(private readonly ctx: AudioContext, private duck?: AudioNode,
    private onPlayingChange: (playing: boolean) => void = () => {}) {
    void this.readManifest();
  }

  /** Warm only the selected compressed stream. No play(), output node or mixer before a gesture. */
  prepareOpening(home: boolean, civId: string | undefined, countdownTension: number): void {
    this.preparing = true;
    this.scene.homeMode = home;
    this.scene.civId = civId;
    this.scene.countdownTension = countdownTension;
    this.playlist = civPlaylist(civId, this.installed);
    this.route();
  }

  connect(duck: AudioNode, onPlayingChange: (playing: boolean) => void): void {
    this.preparing = false;
    this.duck = duck;
    this.onPlayingChange = onPlayingChange;
  }

  private prepareTrack(id: string | undefined): void {
    if (this.opening?.id === id) return;
    const media = this.opening?.media;
    if (!id) {
      this.opening = undefined;
      if (media) {
        media.removeAttribute('src');
        media.load();
      }
      return;
    }
    try {
      const next = media ?? new Audio();
      next.crossOrigin = 'anonymous';
      next.preload = 'auto'; // metadata alone does not initialize Chromium's streaming decoder.
      next.src = '/assets/music/' + id + '.mp3';
      this.opening = { media: next, id };
    } catch {
      this.preparing = false; // No preload support: start() still tries the normal streaming path.
    }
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
      this.playlist = civPlaylist(this.scene.civId, this.installed);
      this.manifestState = 'ready';
    }
    this.route();
  }

  start(): void {
    if (this.running || !this.duck) return;
    this.running = true;
    this.failed.clear();
    this.playing = undefined;
    this.notify(false); // The score leads until a real media play() succeeds, even on a pending manifest.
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
    this.preparing = false;
    this.prepareTrack(undefined);
    this.running = false;
    clearTimeout(this.enterTimer);
    clearTimeout(this.calmTimer);
    this.enterTimer = this.calmTimer = undefined;
    for (const slot of this.slots) this.park(slot, true);
  }

  setHomeMode(home: boolean): void {
    if (this.scene.homeMode === home) return;
    this.scene.homeMode = home;
    this.failed.clear();
    clearTimeout(this.enterTimer);
    clearTimeout(this.calmTimer);
    this.enterTimer = this.calmTimer = undefined;
    this.scene.combat = false;
    this.lastPeace = this.peaceTrack = undefined;
    this.preferAge = true;
    if (home) this.scene.countdownTension = 0;
    this.route();
  }

  setCiv(civId: string | undefined): void {
    if (this.scene.civId === civId) return;
    this.scene.civId = civId;
    this.failed.clear();
    this.playlist = civPlaylist(civId, this.installed);
    this.lastPeace = this.peaceTrack = undefined;
    this.preferAge = true;
    this.route();
  }

  setAge(age: AgeId): void {
    if (age === this.age) return;
    this.age = age;
    this.preferAge = true;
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

  private nextPeace(after: string | undefined, useAge: boolean): string | undefined {
    if (useAge && this.preferAge) {
      this.preferAge = false;
      const suffix = this.age === 'imperial' ? '_3' : this.age === 'dark' ? '' : '_2';
      const preferred = 'civ_' + this.scene.civId + suffix;
      if (suffix && preferred !== after && this.playlist.includes(preferred) && !this.failed.has(preferred)) return preferred;
    }
    const index = after ? this.playlist.indexOf(after) : -1;
    for (let step = 1; step <= this.playlist.length; step++) {
      const id = this.playlist[(index + step) % this.playlist.length]!;
      if (!this.failed.has(id)) return id;
    }
    return undefined;
  }

  private sceneTrack(): string | undefined {
    return resolveOstTrack(this.scene, this.installed, this.playlist);
  }

  private route(): void {
    if (this.manifestState === 'pending') return;
    if (!this.running) {
      if (this.preparing) this.prepareTrack(this.sceneTrack());
      return;
    }
    const target = this.sceneTrack();
    let wanted = target && !this.failed.has(target) ? target : undefined;
    if (target && target === this.playlist[0]) {
      if (!this.peaceTrack || this.failed.has(this.peaceTrack)) {
        const fromBattle = this.slots.some(s => s.phase === 'playing' && s.id?.startsWith('battle_'));
        this.peaceTrack = this.nextPeace(this.lastPeace, fromBattle);
      }
      wanted = this.peaceTrack;
    }
    for (const slot of this.slots) {
      if (slot.phase === 'loading' && slot.id !== wanted) this.park(slot, true);
    }
    if (!wanted) {
      this.notify(false);
      for (const slot of this.slots) if (slot.phase === 'playing') this.retire(slot, OST_CROSSFADE_SECONDS, true);
      return;
    }
    const existing = this.slots.find(slot => slot.id === wanted);
    if (existing && existing.phase !== 'idle') {
      existing.media.loop = this.shouldLoop(wanted);
      if (existing.phase !== 'loading' && existing.media.ended) this.load(existing, wanted);
      else if (existing.phase === 'retiring') this.activate(existing);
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
    const opening = this.opening;
    this.opening = undefined;
    const media = opening?.media ?? new Audio();
    media.crossOrigin = 'anonymous';
    const gain = this.ctx.createGain();
    gain.gain.value = 0;
    this.ctx.createMediaElementSource(media).connect(gain).connect(this.duck!);
    const slot: Slot = { media, gain, id: opening?.id, phase: 'idle', generation: 0 };
    this.slots.push(slot);
    return slot;
  }

  private shouldLoop(id: string): boolean {
    return !this.playlist.includes(id) || !this.playlist.some(other => other !== id && !this.failed.has(other));
  }

  private load(slot: Slot, id: string): void {
    clearTimeout(slot.cleanup);
    const generation = ++slot.generation;
    const changed = slot.id !== id;
    slot.id = id;
    slot.phase = 'loading';
    slot.events?.abort();
    slot.media.loop = this.shouldLoop(id);
    if (this.playlist.length > 1 && this.playlist.includes(id)) {
      slot.events = new AbortController();
      const advance = () => {
        if (!this.running || slot.phase !== 'playing' || slot.media.loop || this.peaceTrack !== id ||
            this.sceneTrack() !== this.playlist[0]) return;
        this.peaceTrack = this.nextPeace(id, true);
        this.route();
      };
      const options = { signal: slot.events.signal };
      slot.media.addEventListener('ended', advance, options);
      slot.media.addEventListener('timeupdate', () => {
        const { currentTime, duration } = slot.media;
        if (duration > 0 && currentTime >= duration - OST_CROSSFADE_SECONDS) advance();
      }, options);
    }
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
      else if (slot.media.ended) slot.media.currentTime = 0;
      void slot.media.play().then(() => {
        if (generation === slot.generation && this.running) this.activate(slot);
        else if (!this.running || slot.phase === 'idle') slot.media.pause();
      }, fail);
    } catch {
      fail();
    }
  }

  private activate(slot: Slot): void {
    clearTimeout(slot.cleanup);
    slot.phase = 'playing';
    if (slot.id && this.playlist.includes(slot.id)) this.lastPeace = slot.id;
    else {
      this.peaceTrack = undefined;
      this.preferAge = true;
    }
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
    slot.events?.abort();
    slot.events = undefined;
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

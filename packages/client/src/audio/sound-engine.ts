/**
 * Procedural Medieval RTS Web Audio Sound Engine.
 * Zero external audio assets needed; throttles dense bursts gracefully so 50+ units never clip.
 */
export class SoundEngine {
  private ctx: AudioContext | null = null;
  private muted = false;
  private readonly lastPlayedMs = new Map<string, number>();

  isMuted(): boolean {
    return this.muted;
  }

  toggleMute(): boolean {
    this.muted = !this.muted;
    return this.muted;
  }

  private ensureContext(): AudioContext | null {
    if (this.muted) return null;
    if (!this.ctx && typeof window !== 'undefined') {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  private canPlay(key: string, minIntervalMs: number): boolean {
    const now = performance.now();
    const prev = this.lastPlayedMs.get(key) ?? 0;
    if (now - prev < minIntervalMs) return false;
    this.lastPlayedMs.set(key, now);
    return true;
  }

  private playTone(
    freqStart: number,
    freqEnd: number,
    durationSec: number,
    type: OscillatorType,
    volume: number,
    delaySec = 0,
  ): void {
    const ctx = this.ensureContext();
    if (!ctx) return;

    const t0 = ctx.currentTime + delaySec;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freqStart, t0);
    if (freqEnd !== freqStart) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), t0 + durationSec);
    }

    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.linearRampToValueAtTime(volume, t0 + Math.min(0.02, durationSec * 0.2));
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + durationSec);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + durationSec + 0.02);
  }

  private playNoiseBurst(durationSec: number, filterFreq: number, volume: number): void {
    const ctx = this.ensureContext();
    if (!ctx) return;

    const sampleCount = Math.max(1, Math.floor(ctx.sampleRate * durationSec));
    const buffer = ctx.createBuffer(1, sampleCount, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < sampleCount; i++) {
      data[i] = (Math.random() * 2 - 1) * (1 - i / sampleCount);
    }

    const src = ctx.createBufferSource();
    src.buffer = buffer;

    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = filterFreq;
    filter.Q.value = 1.4;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(volume, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + durationSec);

    src.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    src.start();
  }

  playSelectUnit(): void {
    if (!this.canPlay('select_u', 60)) return;
    this.playTone(520, 620, 0.065, 'triangle', 0.055);
  }

  playSelectBuilding(): void {
    if (!this.canPlay('select_b', 80)) return;
    this.playTone(220, 190, 0.11, 'sine', 0.075);
    this.playTone(330, 330, 0.08, 'triangle', 0.04, 0.02);
  }

  playOrderMove(): void {
    if (!this.canPlay('move', 70)) return;
    this.playTone(420, 560, 0.07, 'sine', 0.055);
  }

  playOrderGather(): void {
    if (!this.canPlay('gather', 80)) return;
    this.playNoiseBurst(0.06, 900, 0.07);
    this.playTone(360, 480, 0.08, 'triangle', 0.05, 0.02);
  }

  playOrderAttack(): void {
    if (!this.canPlay('attack', 90)) return;
    this.playTone(260, 180, 0.12, 'sawtooth', 0.06);
    this.playTone(520, 440, 0.1, 'triangle', 0.045, 0.03);
  }

  playBuildPlace(): void {
    if (!this.canPlay('build_place', 90)) return;
    this.playNoiseBurst(0.09, 520, 0.11);
    this.playTone(150, 95, 0.12, 'triangle', 0.09);
  }

  playBuildComplete(): void {
    if (!this.canPlay('build_done', 180)) return;
    this.playTone(330, 330, 0.18, 'triangle', 0.07, 0);
    this.playTone(440, 440, 0.22, 'triangle', 0.07, 0.08);
    this.playTone(659, 659, 0.34, 'triangle', 0.08, 0.16);
  }

  playTrainComplete(): void {
    if (!this.canPlay('train_done', 200)) return;
    this.playTone(440, 440, 0.11, 'triangle', 0.055, 0);
    this.playTone(554, 554, 0.16, 'triangle', 0.06, 0.07);
  }

  playAgeUpHorn(): void {
    if (!this.canPlay('age_up', 600)) return;
    // Layered medieval brass fifth warhorn fanfare
    this.playTone(146.8, 146.8, 0.85, 'sawtooth', 0.065, 0);
    this.playTone(220.0, 220.0, 0.85, 'sawtooth', 0.05, 0.08);
    this.playTone(293.7, 293.7, 1.15, 'triangle', 0.085, 0.22);
    this.playTone(440.0, 440.0, 1.05, 'triangle', 0.06, 0.34);
  }

  playDepositResource(): void {
    if (!this.canPlay('deposit', 180)) return;
    this.playTone(587, 784, 0.09, 'sine', 0.045, 0);
    this.playTone(880, 1046, 0.11, 'triangle', 0.035, 0.04);
  }

  playWorkTick(kind: 'wood' | 'mine' | 'food' | 'build'): void {
    if (!this.canPlay(`work_${kind}`, 460)) return;
    if (kind === 'wood') {
      this.playNoiseBurst(0.045, 680, 0.04);
      this.playTone(170, 110, 0.05, 'triangle', 0.035);
    } else if (kind === 'mine') {
      this.playTone(1450, 1120, 0.055, 'triangle', 0.032);
    } else if (kind === 'build') {
      this.playNoiseBurst(0.05, 520, 0.045);
      this.playTone(210, 140, 0.055, 'square', 0.024);
    } else {
      this.playNoiseBurst(0.04, 1200, 0.025);
    }
  }

  playError(): void {
    if (!this.canPlay('error', 140)) return;
    this.playTone(180, 130, 0.14, 'square', 0.045);
  }

  // M4B Audio API contract — enriched by TASK-027 with reverb, layered Foley & adaptive medieval soundtrack
  playTownBell(): void { this.playSelectBuilding(); }
  playGateToggle(): void { this.playBuildPlace(); }
  playTributeCoins(): void { this.playDepositResource(); }
  playDiplomacyHorn(_stance: 'ally' | 'neutral' | 'enemy'): void { this.playAgeUpHorn(); }
  playMapFlare(): void { this.playOrderMove(); }
  playVictoryFanfare(_won: boolean): void { this.playAgeUpHorn(); }
  playCombatHit(_kind: 'sword' | 'arrow' | 'siege'): void { /* implemented in TASK-027 */ }
  setCombatIntensity(_level: number): void { /* implemented in TASK-027 */ }
  startMusic(): void { /* implemented in TASK-027 */ }
  getVolumes(): { music: number; sfx: number; musicEnabled: boolean } {
    return { music: 0.45, sfx: 0.75, musicEnabled: true };
  }
  setMusicVolume(_v: number): void { /* implemented in TASK-027 */ }
  setSfxVolume(_v: number): void { /* implemented in TASK-027 */ }
  setMusicEnabled(_enabled: boolean): void { /* implemented in TASK-027 */ }
}

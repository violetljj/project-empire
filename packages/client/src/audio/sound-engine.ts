import { FoleySynth } from './foley-synth.js';
import { MedievalMusic } from './medieval-music.js';
import { ReverbBus, readAudioPreferences, volume, writeAudioPreferences } from './reverb-bus.js';

/** The client owns one mix. No AudioContext or scheduling timer exists before a user gesture. */
export class SoundEngine {
  private readonly preferences = readAudioPreferences();
  private ctx?: AudioContext;
  private bus?: ReverbBus;
  private foley?: FoleySynth;
  private music?: MedievalMusic;
  private resuming = false;
  private combatIntensity = 0;

  constructor() {
    if (typeof window === 'undefined') return;
    const listeners = new AbortController();
    const options = { capture: true, passive: true, signal: listeners.signal };
    const onGesture = (event: Event) => {
      if (event.isTrusted && (navigator.userActivation?.isActive ?? true)) this.unlock();
    };
    // Touch activation can arrive on release, while a mouse or keyboard activates on press.
    for (const event of ['pointerdown', 'pointerup', 'click', 'keydown']) {
      window.addEventListener(event, onGesture, options);
    }
    document.addEventListener('visibilitychange', () => this.syncMusic(), options);
    window.addEventListener('pagehide', (event) => {
      this.music?.stop();
      if (event.persisted) return;
      listeners.abort();
      if (this.ctx) {
        this.ctx.onstatechange = null;
        void this.ctx.close().catch(() => {});
      }
    }, options);
    window.addEventListener('pageshow', () => this.syncMusic(), options);
  }

  private unlock(): void {
    if (this.preferences.muted || document.hidden || this.ctx?.state === 'running') return;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext ??
        (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;
      try {
        this.ctx = new AudioCtx();
        this.bus = new ReverbBus(this.ctx, this.preferences);
        this.foley = new FoleySynth(this.ctx, this.bus.sfxInput);
        this.music = new MedievalMusic(this.ctx, this.bus.musicInput, this.bus.sfxInput);
        this.music.setCombatIntensity(this.combatIntensity);
        this.ctx.onstatechange = () => this.syncMusic();
      } catch {
        // An unavailable audio device leaves gameplay usable; retry on the next gesture.
        if (this.ctx) void this.ctx.close().catch(() => {});
        this.ctx = undefined;
        return;
      }
    }
    if (this.ctx.state !== 'running' && !this.resuming) {
      this.resuming = true;
      void this.ctx.resume().then(() => this.syncMusic(), () => {}).finally(() => { this.resuming = false; });
    }
    this.syncMusic();
  }

  private syncMusic(): void {
    if (this.ctx?.state === 'running' && !document.hidden && !this.preferences.muted &&
        this.preferences.musicEnabled && this.preferences.musicVolume > 0) {
      this.music?.start();
    } else {
      this.music?.stop();
    }
  }

  private saveMix(): void {
    writeAudioPreferences(this.preferences);
    this.bus?.apply(this.preferences);
    this.startMusic();
  }

  isMuted(): boolean { return this.preferences.muted; }

  toggleMute(): boolean {
    this.preferences.muted = !this.preferences.muted;
    this.saveMix();
    return this.preferences.muted;
  }

  startMusic(): void {
    if (typeof window === 'undefined') return;
    if (navigator.userActivation?.isActive) this.unlock();
    this.syncMusic();
  }

  setCombatIntensity(level: number): void {
    this.combatIntensity = volume(level, 0);
    this.music?.setCombatIntensity(this.combatIntensity);
  }

  getVolumes(): { music: number; sfx: number; musicEnabled: boolean } {
    const { musicVolume: music, sfxVolume: sfx, musicEnabled } = this.preferences;
    return { music, sfx, musicEnabled };
  }

  setMusicVolume(v: number): void {
    this.preferences.musicVolume = volume(v, this.preferences.musicVolume);
    this.saveMix();
  }

  setSfxVolume(v: number): void {
    this.preferences.sfxVolume = volume(v, this.preferences.sfxVolume);
    this.saveMix();
  }

  setMusicEnabled(enabled: boolean): void {
    this.preferences.musicEnabled = enabled;
    this.saveMix();
  }

  private get sfx(): FoleySynth | undefined {
    return this.ctx?.state === 'running' && !document.hidden && !this.preferences.muted &&
      this.preferences.sfxVolume > 0 ? this.foley : undefined;
  }

  playSelectUnit(): void { this.sfx?.playSelectUnit(); }
  playSelectBuilding(): void { this.sfx?.playSelectBuilding(); }
  playOrderMove(): void { this.sfx?.playOrderMove(); }
  playOrderGather(): void { this.sfx?.playOrderGather(); }
  playOrderAttack(): void { this.sfx?.playOrderAttack(); }
  playBuildPlace(): void { this.sfx?.playBuildPlace(); }
  playBuildComplete(): void { this.sfx?.playBuildComplete(); }
  playTrainComplete(): void { this.sfx?.playTrainComplete(); }
  playDepositResource(): void { this.sfx?.playDepositResource(); }
  playWorkTick(kind: 'wood' | 'mine' | 'food' | 'build'): void { this.sfx?.playWorkTick(kind); }
  playError(): void { this.sfx?.playError(); }
  playTownBell(): void { this.sfx?.playTownBell(); }
  playGateToggle(): void { this.sfx?.playGateToggle(); }
  playTributeCoins(): void { this.sfx?.playTributeCoins(); }
  playDiplomacyHorn(stance: 'ally' | 'neutral' | 'enemy'): void { this.sfx?.playDiplomacyHorn(stance); }
  playMapFlare(): void { this.sfx?.playMapFlare(); }
  playCombatHit(kind: 'sword' | 'arrow' | 'siege'): void { this.sfx?.playCombatHit(kind); }
  playCannonBlast(): void { this.sfx?.playCannonBlast(); }
  playPetardBlast(): void { this.sfx?.playPetardBlast(); }
  playMatchlock(): void { this.sfx?.playMatchlock(); }
  playRoyalEdictHorn(): void { this.sfx?.playRoyalEdictHorn(); }
  playAgeUpHorn(): void { if (this.sfx) this.music?.playStinger('age'); }
  playVictoryFanfare(won: boolean): void { if (this.sfx) this.music?.playStinger(won ? 'victory' : 'defeat'); }
}

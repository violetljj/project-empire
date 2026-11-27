import type { AgeId, ArchStyleId, SeasonId, TurretUpgradeId } from '@empire/contracts';
import { AmbienceBed } from './ambience-bed.js';
import { FoleySynth, type BeastVoice, type GunpowderSound, type ProjectileRelease } from './foley-synth.js';
export type { GunpowderSound } from './foley-synth.js';
import { MedievalMusic } from './medieval-music.js';
import { ReverbBus, readAudioPreferences, volume, writeAudioPreferences } from './reverb-bus.js';

/** The client owns one mix. No AudioContext or scheduling timer exists before a user gesture. */
export class SoundEngine {
  private readonly preferences = readAudioPreferences();
  private ctx?: AudioContext;
  private bus?: ReverbBus;
  private foley?: FoleySynth;
  private music?: MedievalMusic;
  private ambience?: AmbienceBed;
  private archStyle: ArchStyleId = 'generic';
  private age: AgeId = 'dark';
  private civId?: string;
  private resuming = false;
  private parked = false;
  private combatIntensity = 0;
  private countdownTension = 0;
  private season?: SeasonId;
  private waterFrozen?: boolean;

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
    document.addEventListener('visibilitychange', () => this.syncPlayback(), options);
    window.addEventListener('pagehide', (event) => {
      this.parked = true;
      if (event.persisted) {
        this.syncPlayback();
      } else {
        listeners.abort();
        this.releaseAudio();
      }
    }, options);
    window.addEventListener('pageshow', () => {
      this.parked = false;
      this.syncPlayback();
    }, options);
  }

  private get inForeground(): boolean {
    return !this.parked && !document.hidden;
  }

  private releaseAudio(): void {
    this.music?.stop();
    this.ambience?.stop();
    this.bus?.dispose();
    if (this.ctx) {
      this.ctx.onstatechange = null;
      void this.ctx.close().catch(() => {});
    }
    this.ambience = undefined;
    this.music = undefined;
    this.foley = undefined;
    this.bus = undefined;
    this.ctx = undefined;
  }

  private unlock(): void {
    if (this.preferences.muted || !this.inForeground || this.ctx?.state === 'running') return;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext ??
        (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;
      try {
        this.ctx = new AudioCtx();
        this.bus = new ReverbBus(this.ctx, this.preferences);
        this.foley = new FoleySynth(this.ctx, this.bus.sfxInput);
        this.music = new MedievalMusic(this.ctx, this.bus.musicInput, this.bus.sfxInput);
        this.ambience = new AmbienceBed(this.ctx, this.bus.sfxInput);
        this.music.setMusicalContext(this.archStyle, this.age, this.civId);
        this.music.setCombatIntensity(this.combatIntensity);
        this.music.setCountdownTension(this.countdownTension);
        this.ambience.setCombatIntensity(this.combatIntensity);
        this.ambience.setSeasonAmbience(this.season);
        this.ctx.onstatechange = () => this.syncPlayback();
      } catch {
        // An unavailable audio device leaves gameplay usable; retry on the next gesture.
        this.releaseAudio();
        return;
      }
    }
    if (this.ctx.state !== 'running' && !this.resuming) {
      this.resuming = true;
      void this.ctx.resume().then(() => this.syncPlayback(), () => {}).finally(() => { this.resuming = false; });
    }
    this.syncPlayback();
  }

  private syncPlayback(): void {
    this.bus?.apply(this.preferences, this.inForeground);
    const audible = this.ctx?.state === 'running' && this.inForeground && !this.preferences.muted;
    if (audible && this.preferences.musicEnabled && this.preferences.musicVolume > 0) this.music?.start();
    else this.music?.stop();
    if (audible && this.preferences.sfxVolume > 0) this.ambience?.start();
    else this.ambience?.stop();
  }

  private saveMix(): void {
    writeAudioPreferences(this.preferences);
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
    this.syncPlayback();
  }

  setMusicalContext(archStyle: ArchStyleId, age: AgeId, civId?: string): void {
    if (this.archStyle === archStyle && this.age === age && this.civId === civId) return;
    this.archStyle = archStyle;
    this.age = age;
    this.civId = civId;
    this.music?.setMusicalContext(archStyle, age, civId);
  }

  setCountdownTension(level: number): void {
    if (this.countdownTension === level) return;
    this.countdownTension = level;
    this.music?.setCountdownTension(level);
  }

  setSeasonAmbience(season?: SeasonId, waterFrozen?: boolean): void {
    const frozen = season ? waterFrozen === true : undefined;
    if (this.season === season && this.waterFrozen === frozen) return;
    if (this.waterFrozen !== undefined && frozen !== undefined && this.waterFrozen !== frozen) {
      this.sfx?.playIceTransition(frozen);
    }
    this.waterFrozen = frozen;
    this.season = season;
    this.ambience?.setSeasonAmbience(season);
  }

  setCombatIntensity(level: number): void {
    this.combatIntensity = volume(level, 0);
    this.music?.setCombatIntensity(this.combatIntensity);
    this.ambience?.setCombatIntensity(this.combatIntensity);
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
    return this.ctx?.state === 'running' && this.inForeground && !this.preferences.muted &&
      this.preferences.sfxVolume > 0 ? this.foley : undefined;
  }

  playSelectUnit(tags?: readonly string[]): void { this.sfx?.playSelectUnit(tags); }
  playSelectBuilding(defId?: string, tags?: readonly string[]): void { this.sfx?.playSelectBuilding(defId, tags); }
  playOrderMove(tags?: readonly string[]): void { this.sfx?.playOrderMove(tags); }
  playOrderGather(): void { this.sfx?.playOrderGather(); }
  playOrderAttack(): void { this.sfx?.playOrderAttack(); }
  playBuildPlace(): void { this.sfx?.playBuildPlace(); }
  playBuildComplete(): void { this.sfx?.playBuildComplete(); }
  playTrainComplete(): void { this.sfx?.playTrainComplete(); }
  playDepositResource(): void { this.sfx?.playDepositResource(); }
  playWorkTick(kind: 'wood' | 'mine' | 'food' | 'build'): void { this.sfx?.playWorkTick(kind); }
  playError(): void { this.sfx?.playError(); }
  playTownBell(): void { this.sfx?.playTownBell(); }
  playTreatyTick(): void { this.sfx?.playTreatyTick(); }
  playTreatyHorn(): void { this.sfx?.playTreatyHorn(); }
  playTurretComplete(id: TurretUpgradeId): void { this.sfx?.playTurretComplete(id); }
  playAmbushStrike(): void { this.sfx?.playAmbushStrike(); }
  playGateToggle(): void { this.sfx?.playGateToggle(); }
  playTributeCoins(): void { this.sfx?.playTributeCoins(); }
  playDiplomacyHorn(stance: 'ally' | 'neutral' | 'enemy'): void { this.sfx?.playDiplomacyHorn(stance); }
  playMapFlare(): void { this.sfx?.playMapFlare(); }
  playCombatHit(kind: 'sword' | 'arrow' | 'siege'): void { this.sfx?.playCombatHit(kind); }
  playProjectileRelease(kind: ProjectileRelease): void { this.sfx?.playProjectileRelease(kind); }
  playBeastSnarl(kind: BeastVoice): void { this.sfx?.playBeastSnarl(kind); }
  playUnitFall(heavy = false): void { this.sfx?.playUnitFall(heavy); }
  playChatChime(code?: string): void { this.sfx?.playChatChime(code); }
  playCannonBlast(pan?: number, gain?: number): void { this.sfx?.playCannonBlast(pan, gain); }
  playPetardBlast(): void { this.sfx?.playPetardBlast(); }
  playMatchlock(): void { this.sfx?.playMatchlock(); }
  playGunpowder(kind: GunpowderSound): void { this.sfx?.playGunpowder(kind); }
  playRoyalEdictHorn(): void { this.sfx?.playRoyalEdictHorn(); }
  playPolicySwitch(): void { this.sfx?.playPolicySwitch(); }
  playDoctrineAdopt(): void { this.sfx?.playDoctrineAdopt(); }
  playWaystationCapture(): void { this.sfx?.playWaystationCapture(); }
  playVeteranPromote(rank = 1): void { this.sfx?.playVeteranPromote(rank); }
  playTechComplete(): void { this.sfx?.playTechComplete(); }
  playAgeUpHorn(): void { if (this.sfx) this.music?.playStinger('age'); }
  playVictoryFanfare(won: boolean): void { if (this.sfx) this.music?.playStinger(won ? 'victory' : 'defeat'); }
}

import type { AgeId, ArchStyleId, SeasonId, TurretUpgradeId } from '@empire/contracts';
import { AmbienceBed, type SceneAmbienceMix } from './ambience-bed.js';
import { FoleySynth, type BeastVoice, type GunpowderSound, type ProjectileRelease } from './foley-synth.js';
import { isHealer } from './building-foley.js';
export type { GunpowderSound } from './foley-synth.js';
import { MedievalMusic } from './medieval-music.js';
import { StreamedOst } from './streamed-ost.js';
import { prepareHall, ReverbBus, readAudioPreferences, volume, writeAudioPreferences, type VoiceLanguage } from './reverb-bus.js';
import { VoiceBank, type NarratorId, type VoiceClipId } from './voice-bank.js';
import type { SoundscapeBank } from './soundscape-pcm.js';

export type GatherVoiceTask = 'chop' | 'mine' | 'hunt' | 'farm' | 'forage' | 'fish' | 'relic';

type VillagerReply = Exclude<GatherVoiceTask, 'relic'> | 'work' | 'select' | 'build' | 'repair';

function villagerReply(action: VillagerReply, female: boolean): VoiceClipId {
  return female ? `villager_f_${action}` : `villager_${action}`;
}

export function unitReply(tags: readonly string[], order: 'select' | 'move' | 'attack', female = false): VoiceClipId | undefined {
  if (tags.some(t => t === 'resource' || t === 'building' || t === 'gaia' || t === 'wildlife' || t === 'herdable')) return;
  if (isHealer(tags)) return order === 'select' ? 'monk_select' : 'monk_order';
  if (tags.includes('hero')) return order === 'attack' ? 'hero_attack' : order === 'move' ? 'hero_move' : 'hero_select';
  if (tags.includes('ship')) return order === 'attack' ? 'ship_attack' : 'ship_order';
  if (tags.includes('siege')) return order === 'attack' ? 'siege_attack' : 'siege_order';
  // Villagers have no attack line. Use their own acknowledgement rather than an infantry voice.
  if (tags.includes('villager')) return villagerReply(order === 'select' ? 'select' : 'work', female);
  if (tags.includes('scout') && order !== 'attack') return order === 'select' ? 'scout_select' : 'scout_move';
  if (tags.includes('cavalry') || tags.includes('camel')) {
    return order === 'attack' ? 'cavalry_attack' : order === 'move' ? 'cavalry_move' : 'cavalry_select';
  }
  if (tags.some(t => t === 'archer' || t === 'ranged' || t === 'gunpowder')) {
    return order === 'attack' ? 'ranged_attack' : order === 'move' ? 'ranged_move' : 'ranged_select';
  }
  return order === 'attack' ? 'infantry_attack' : order === 'move' ? 'infantry_move' : 'infantry_select';
}

/** Probe the real output during loading. Only a user gesture may start the mix or its timers. */
export class SoundEngine {
  private readonly preferences = readAudioPreferences();
  private ctx?: AudioContext;
  private listeners?: AbortController;
  private baking?: Worker;
  private samples?: Partial<SoundscapeBank>;
  private hall?: ReturnType<typeof prepareHall>;
  private activated = false;
  private bootSuspended = false;
  private bus?: ReverbBus;
  private foley?: FoleySynth;
  private music?: MedievalMusic;
  private opening?: StreamedOst;
  private ambience?: AmbienceBed;
  private voices?: VoiceBank;
  private selectedTags: readonly string[] = [];
  private selectedFemale = false;
  private archStyle: ArchStyleId = 'generic';
  private age: AgeId = 'dark';
  private civId?: string;
  private resuming = false;
  private parked = false;
  private combatIntensity = 0;
  private countdownTension = 0;
  private homeMode?: boolean;
  private readonly sceneAmbience: SceneAmbienceMix = { water: 0, town: 0, fire: 0, battle: 0 };
  private sceneNature?: number;
  private season?: SeasonId;
  private waterFrozen?: boolean;

  constructor() {
    if (typeof window === 'undefined') return;
    const listeners = new AbortController();
    this.listeners = listeners;
    const options = { capture: true, passive: true, signal: listeners.signal };
    const onGesture = (event: Event) => {
      if (event.isTrusted && (navigator.userActivation?.isActive ?? true)) this.unlock();
    };
    // Touch activation can arrive on release, while a mouse or keyboard activates on press.
    for (const event of ['pointerdown', 'pointerup', 'click', 'keydown']) {
      window.addEventListener(event, onGesture, options);
    }
    const refresh = () => {
      if (!this.ctx && !this.preferences.muted && this.inForeground) this.openDevice(true);
      this.prepareOpening();
      this.syncPlayback();
    };
    document.addEventListener('visibilitychange', refresh, options);
    window.addEventListener('pagehide', (event) => {
      this.parked = true;
      if (event.persisted) {
        this.prepareOpening();
        this.syncPlayback();
      } else {
        this.dispose();
      }
    }, options);
    window.addEventListener('pageshow', () => {
      this.parked = false;
      refresh();
    }, options);
    refresh();
  }

  private get inForeground(): boolean {
    return !this.parked && !document.hidden;
  }

  private releaseAudio(): void {
    this.opening?.dispose();
    this.opening = undefined;
    this.baking?.terminate();
    this.baking = undefined;
    this.samples = undefined;
    this.hall = undefined;
    this.activated = this.bootSuspended = this.resuming = false;
    this.voices?.dispose();
    this.voices = undefined;
    this.music?.dispose();
    this.ambience?.stop(true);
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

  dispose(): void {
    this.listeners?.abort();
    this.releaseAudio();
  }

  private openDevice(park: boolean): void {
    const AudioCtx = window.AudioContext ??
      (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    try {
      const ctx = this.ctx = new AudioCtx();
      if (park) {
        // Native output discovery can wait >150ms on Windows, even with an explicit sample rate.
        // Queue suspend before any later gesture's resume; never suspend from a delayed callback.
        this.bootSuspended = true;
        void ctx.suspend().catch(() => {});
      }
      ctx.onstatechange = () => this.syncPlayback();
      this.bakeSamples(ctx.sampleRate);
    } catch {
      this.releaseAudio(); // An unavailable device can be retried on the next gesture.
    }
  }

  private bakeSamples(rate: number): void {
    try {
      const worker = this.baking = new Worker(new URL('./soundscape.worker.ts', import.meta.url), { type: 'module' });
      const finish = (bank?: SoundscapeBank) => {
        if (this.baking !== worker) return;
        worker.terminate();
        this.baking = undefined;
        this.samples = bank;
        if (bank && !this.activated && this.ctx?.state === 'suspended' && this.inForeground && !this.preferences.muted) {
          try {
            this.hall = prepareHall(this.ctx, bank.hall);
            delete this.samples!.hall;
          } catch { /* Keep the PCM and retry with the live device at activation. */ }
        }
        this.syncPlayback();
      };
      worker.onmessage = (event: MessageEvent<SoundscapeBank>) => finish(event.data);
      worker.onerror = event => { event.preventDefault(); finish(); };
      worker.postMessage(rate);
    } catch {
      this.baking?.terminate();
      this.baking = undefined; // The original on-demand synthesis remains available without workers.
    }
  }

  private unlock(): void {
    if (this.preferences.muted || !this.inForeground) return;
    if (this.activated && this.ctx?.state === 'running' && !this.bootSuspended) return;
    if (this.ctx?.state === 'closed') this.releaseAudio();
    if (!this.ctx) this.openDevice(false);
    const ctx = this.ctx;
    if (!ctx) return;
    this.activated = true;
    if ((ctx.state !== 'running' || this.bootSuspended) && !this.resuming) {
      this.bootSuspended = false;
      this.resuming = true;
      void ctx.resume().then(() => this.syncPlayback(), () => {}).finally(() => {
        if (this.ctx === ctx) this.resuming = false;
      });
    }
    this.syncPlayback();
  }

  private createMix(ctx: AudioContext): void {
    const { hall, ...ambient } = this.samples ?? {};
    this.samples = undefined;
    this.bus = new ReverbBus(ctx, this.preferences, this.hall ?? prepareHall(ctx, hall));
    this.hall = undefined;
    this.voices = new VoiceBank(ctx, this.bus.voiceInput, this.preferences.voiceLanguage);
    this.foley = new FoleySynth(ctx, this.bus.sfxInput);
    this.music = new MedievalMusic(ctx, this.bus.musicInput, this.bus.musicInput, this.opening);
    this.opening = undefined;
    this.ambience = new AmbienceBed(ctx, this.bus.sfxInput, ambient);
    this.music.setHomeMode(this.homeMode ?? true);
    this.music.setMusicalContext(this.archStyle, this.age, this.civId);
    this.music.setCombatIntensity(this.combatIntensity);
    this.music.setCountdownTension(this.countdownTension);
    this.ambience.setCombatIntensity(this.combatIntensity);
    this.ambience.setSeasonAmbience(this.season);
    this.ambience.setSceneAmbience(this.sceneAmbience, this.sceneNature);
  }

  private syncPlayback(): void {
    if (!this.activated) return;
    const audible = this.ctx?.state === 'running' && this.inForeground && !this.preferences.muted;
    if (audible && !this.bus && !this.baking) {
      try { this.createMix(this.ctx!); }
      catch { this.releaseAudio(); return; }
    }
    this.bus?.apply(this.preferences, this.inForeground);
    if (!audible || this.preferences.voiceVolume === 0) this.voices?.stop();
    if (audible && this.preferences.musicEnabled && this.preferences.musicVolume > 0) this.music?.start();
    else this.music?.stop();
    if (audible && this.preferences.sfxVolume > 0) this.ambience?.start();
    else this.ambience?.stop(true);
  }

  private saveMix(): void {
    writeAudioPreferences(this.preferences);
    this.prepareOpening();
    this.startMusic();
  }

  private prepareOpening(): void {
    if (!this.ctx || this.music || this.homeMode === undefined) return;
    const net = (navigator as Navigator & { connection?: { saveData: boolean } }).connection;
    if (!this.inForeground || this.preferences.muted || !this.preferences.musicEnabled ||
        this.preferences.musicVolume === 0 || net?.saveData) {
      this.opening?.dispose();
      this.opening = undefined;
      return;
    }
    (this.opening ??= new StreamedOst(this.ctx)).prepareOpening(this.homeMode, this.civId, this.countdownTension);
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
    this.prepareOpening();
  }

  setCountdownTension(level: number): void {
    if (this.countdownTension === level) return;
    this.countdownTension = level;
    this.music?.setCountdownTension(level);
    this.prepareOpening();
  }

  setHomeMode(home: boolean): void {
    if (this.homeMode === home) return;
    this.homeMode = home;
    this.voices?.stop();
    this.selectedTags = [];
    this.selectedFemale = false;
    this.music?.setHomeMode(home);
    this.prepareOpening();
  }

  setSceneAmbience(mix: SceneAmbienceMix, nature?: number): void {
    const prev = this.sceneAmbience;
    if (prev.water === mix.water && prev.town === mix.town && prev.fire === mix.fire &&
        prev.battle === mix.battle && this.sceneNature === nature) return;
    Object.assign(prev, mix);
    this.sceneNature = nature;
    this.ambience?.setSceneAmbience(prev, nature);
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

  getVoiceLanguage(): VoiceLanguage { return this.preferences.voiceLanguage; }
  getVoiceVolume(): number { return this.preferences.voiceVolume; }

  setVoiceLanguage(language: VoiceLanguage): void {
    this.preferences.voiceLanguage = language;
    this.voices?.setLanguage(language);
    this.saveMix();
  }

  setVoiceVolume(v: number): void {
    this.preferences.voiceVolume = volume(v, this.preferences.voiceVolume);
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

  private speak(clip: VoiceClipId | undefined): void {
    if (clip && this.ctx?.state === 'running' && this.inForeground && !this.preferences.muted &&
        this.preferences.voiceVolume > 0 && this.preferences.voiceLanguage !== 'off') void this.voices?.play(clip);
  }

  playNarrator(clip: NarratorId): void { this.speak(clip); }

  playSelectUnit(tags: readonly string[] = [], speak = true, female = false): void {
    this.selectedTags = tags;
    this.selectedFemale = female;
    this.sfx?.playSelectUnit(tags);
    if (speak) this.speak(unitReply(tags, 'select', female));
  }
  playSelectBuilding(defId?: string, tags?: readonly string[]): void {
    this.selectedTags = tags ?? ['building'];
    this.selectedFemale = false;
    this.sfx?.playSelectBuilding(defId, tags);
  }
  playOrderMove(tags?: readonly string[], female = this.selectedFemale): void {
    this.sfx?.playOrderMove(tags ?? this.selectedTags);
    this.speak(unitReply(tags ?? this.selectedTags, 'move', female));
  }
  playOrderGather(task?: GatherVoiceTask, female = this.selectedFemale): void {
    this.sfx?.playOrderGather();
    this.speak(task === 'relic' ? 'monk_order' : villagerReply(task ?? 'work', female));
  }
  playOrderRepair(female = this.selectedFemale): void {
    this.sfx?.playBuildPlace();
    this.speak(villagerReply('repair', female));
  }
  playOrderAttack(tags?: readonly string[], female = this.selectedFemale): void {
    this.sfx?.playOrderAttack();
    this.speak(unitReply(tags ?? this.selectedTags, 'attack', female));
  }
  playBuildPlace(female = this.selectedFemale): void {
    this.sfx?.playBuildPlace();
    this.speak(villagerReply('build', female));
  }
  playBuildComplete(): void { this.sfx?.playBuildComplete(); }
  playTrainComplete(): void { this.sfx?.playTrainComplete(); }
  playDepositResource(): void { this.sfx?.playDepositResource(); }
  playWorkTick(kind: 'wood' | 'mine' | 'food' | 'build'): void { this.sfx?.playWorkTick(kind); }
  playError(): void { this.sfx?.playError(); }
  playTownBell(): void { this.sfx?.playTownBell(); }
  playTreatyTick(): void { this.sfx?.playTreatyTick(); }
  playTreatyHorn(): void { this.sfx?.playTreatyHorn(); this.playNarrator('narrator_treaty_ended'); }
  playTurretComplete(id: TurretUpgradeId): void { this.sfx?.playTurretComplete(id); }
  playAmbushStrike(): void { this.sfx?.playAmbushStrike(); this.playNarrator('narrator_ambush'); }
  playGateToggle(open?: boolean, pan?: number, gain?: number): void {
    // The command panel requests a lock change. Only its authoritative transition moves the gate.
    if (open !== undefined) this.sfx?.playGateToggle(open, pan, gain);
  }
  playGateLock(locked: boolean, pan?: number, gain?: number): void { this.sfx?.playGateLock(locked, pan, gain); }
  playBridgeStep(stone: boolean, pan: number, gain: number): void { this.sfx?.playBridgeStep(stone, pan, gain); }
  playConstructionCancel(pan: number, gain: number): void { this.sfx?.playConstructionCancel(pan, gain); }
  playTributeCoins(): void { this.sfx?.playTributeCoins(); }
  playDiplomacyHorn(stance: 'ally' | 'neutral' | 'enemy'): void { this.sfx?.playDiplomacyHorn(stance); }
  playMapFlare(): void { this.sfx?.playMapFlare(); }
  playCombatHit(kind: 'sword' | 'arrow' | 'siege', pan?: number, gain?: number): void { this.sfx?.playCombatHit(kind, pan, gain); }
  playProjectileRelease(kind: ProjectileRelease): void { this.sfx?.playProjectileRelease(kind); }
  playBeastSnarl(kind: BeastVoice): void { this.sfx?.playBeastSnarl(kind); }
  playUnitFall(heavy = false, pan?: number, gain?: number): void { this.sfx?.playUnitFall(heavy, pan, gain); }
  playTacticalCallout(kind: 'charge' | 'brace' | 'stakes' | 'wall_breach' | 'ambush', pan?: number, gain?: number): void {
    this.sfx?.playTacticalCallout(kind, pan, gain);
    if (kind === 'ambush') this.playNarrator('narrator_ambush');
  }
  playAbility(abilityId: string): void { this.sfx?.playAbility(abilityId); this.speak('order_ability'); }
  playFormationDeploy(): void { this.sfx?.playFormationDeploy(); this.speak('order_formation'); }
  playWallMount(mounted: boolean, speak = false): void {
    this.sfx?.playWallMount(mounted);
    if (mounted && speak) this.speak('order_wall_mount');
  }
  playTreeFall(pan?: number, gain?: number): void { this.sfx?.playTreeFall(pan, gain); }
  playBuildingCollapse(pan?: number, gain?: number): void { this.sfx?.playBuildingCollapse(pan, gain); }
  playMonkChant(pan?: number, gain?: number): void { this.sfx?.playMonkChant(pan, gain); }
  playRelicChime(): void { this.sfx?.playRelicChime(); this.playNarrator('narrator_relic_secured'); }
  playChatChime(code?: string): void {
    this.sfx?.playChatChime(code);
    const taunt = code?.trim();
    if (taunt === '11' || taunt === '14' || taunt === '21' || taunt === '30') this.speak(`taunt_${taunt}`);
  }
  playCannonBlast(pan?: number, gain?: number): void { this.sfx?.playCannonBlast(pan, gain); }
  playPetardBlast(): void { this.sfx?.playPetardBlast(); }
  playMatchlock(): void { this.sfx?.playMatchlock(); }
  playGunpowder(kind: GunpowderSound): void { this.sfx?.playGunpowder(kind); }
  playRoyalEdictHorn(): void { this.sfx?.playRoyalEdictHorn(); this.playNarrator('narrator_edict_enacted'); }
  playPolicySwitch(): void { this.sfx?.playPolicySwitch(); }
  playDoctrineAdopt(): void { this.sfx?.playDoctrineAdopt(); }
  playWaystationCapture(): void { this.sfx?.playWaystationCapture(); this.playNarrator('narrator_waystation_captured'); }
  playVeteranPromote(rank = 1): void { this.sfx?.playVeteranPromote(rank); }
  playTechComplete(): void { this.sfx?.playTechComplete(); this.playNarrator('narrator_tech_complete'); }
  private stinger(kind: 'age' | 'victory' | 'defeat'): void {
    if (this.ctx?.state === 'running' && this.inForeground && !this.preferences.muted &&
        this.preferences.musicEnabled && this.preferences.musicVolume > 0) this.music?.playStinger(kind);
  }
  playAgeUpHorn(): void { this.stinger('age'); }
  playVictoryFanfare(won: boolean): void {
    this.stinger(won ? 'victory' : 'defeat');
    this.playNarrator(won ? 'narrator_victory' : 'narrator_defeat');
  }
}

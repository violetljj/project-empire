import type { SeasonId } from '@empire/contracts';
import { airNoise, fieldTexture, surf, toAudioBuffer, type SoundscapeBank, type StereoPcm } from './soundscape-pcm.js';

export interface SceneAmbienceMix { water: number; town: number; fire: number; battle: number }

type Layer = keyof SceneAmbienceMix;
const LAYERS = ['water', 'town', 'fire', 'battle'] as const;
const TRIM: SceneAmbienceMix = { water: .14, town: .079, fire: .12, battle: .13 };
type SceneLoop = { source: AudioBufferSourceNode; gain: GainNode; target: number; release: () => void };

function disconnectOnEnd(source: AudioScheduledSourceNode, ...nodes: AudioNode[]): () => void {
  const release = () => {
    source.onended = null;
    source.disconnect();
    for (const node of nodes) node.disconnect();
  };
  source.onended = release;
  return release;
}

// Band centre, resonance, gust depth/rate and trim against the native canopy.
const WEATHER = {
  spring: { hz: 3300, q: .55, depth: 190, rate: .19, trim: .86 },
  autumn: { hz: 1250, q: .78, depth: 450, rate: .105, trim: .70 },
  winter: { hz: 640, q: 3.7, depth: 185, rate: .072, trim: .69 },
} as const;

/** A quiet, stereo outdoor bed on the effects fader. Birds and weather share its combat duck. */
export class AmbienceBed {
  private leaves?: AudioBuffer;
  private pink?: AudioBuffer;
  private season?: SeasonId;
  private wind?: { source: AudioBufferSourceNode; swell: OscillatorNode; gain: GainNode; target: number; release: () => void };
  private weather?: { source: AudioBufferSourceNode; filter: BiquadFilterNode; gust: OscillatorNode; depth: GainNode; trim: GainNode; release: () => void };
  private birdTimer?: number;
  private combat = 0;
  private nature?: number;
  private mix: SceneAmbienceMix = { water: 0, town: 0, fire: 0, battle: 0 };
  private readonly loops = new Map<Layer, SceneLoop>();
  private readonly textures = new Map<Layer, AudioBuffer>();
  private readonly activeBirds = new Set<() => void>();
  private readonly fading = new Set<() => void>();

  constructor(private readonly ctx: BaseAudioContext, private readonly out: AudioNode, private readonly bank?: Partial<SoundscapeBank>) {}

  private buffer(name: keyof SoundscapeBank, fallback: () => StereoPcm): AudioBuffer {
    const pcm = this.bank?.[name] ?? fallback();
    if (this.bank) delete this.bank[name];
    return toAudioBuffer(this.ctx, pcm);
  }

  start(): void {
    if (this.wind || this.ctx.state === 'closed') return;
    for (const finish of this.fading) finish();
    const t = this.ctx.currentTime;
    this.leaves ??= this.buffer('leaves', () => airNoise());
    const wind = this.ctx.createBufferSource();
    wind.buffer = this.leaves;
    wind.loop = true;
    const highpass = this.ctx.createBiquadFilter(), canopy = this.ctx.createBiquadFilter();
    highpass.type = 'highpass';
    highpass.frequency.value = 140;
    canopy.type = 'lowpass';
    canopy.frequency.value = 910;
    canopy.Q.value = .45;
    const swell = this.ctx.createOscillator(), depth = this.ctx.createGain();
    swell.frequency.value = .061;
    depth.gain.value = 320;
    swell.connect(depth).connect(canopy.frequency);
    const gain = this.ctx.createGain();
    gain.gain.value = 0;
    wind.connect(highpass).connect(canopy).connect(gain).connect(this.out);
    this.wind = { source: wind, swell, gain, target: -1, release: disconnectOnEnd(wind, highpass, canopy, swell, depth, gain) };
    wind.start(t, Math.random() * this.leaves.duration);
    swell.start(t);
    this.balance(1.25);
    this.updateWeather();
    this.updateScene();
    this.scheduleBird();
  }

  setSeasonAmbience(season?: SeasonId): void {
    if (this.season === season) return;
    this.season = season;
    this.updateWeather();
    this.updateScene();
  }

  /** nature is the visible river/forest/field density. Without a camera the seasonal bed stands alone. */
  setSceneAmbience(mix: SceneAmbienceMix, nature?: number): void {
    for (const layer of LAYERS) this.mix[layer] = Math.min(1, Math.max(0, mix[layer]));
    this.nature = nature === undefined ? undefined : Math.min(1, Math.max(0, nature));
    this.balance(1.15);
    this.updateScene();
  }

  private updateScene(): void {
    if (!this.wind) return;
    const now = this.ctx.currentTime;
    for (const layer of LAYERS) {
      let weight = this.mix[layer];
      if (layer === 'water' && this.season === 'winter') weight = 0;
      // The legacy intensity includes isolated hits. The regional weight already measures local forces.
      if (layer === 'battle' && this.nature === undefined) weight = Math.max(0, (weight - .30) / .70);
      const target = weight * TRIM[layer];
      let loop = this.loops.get(layer);
      if (!loop && target > 0) {
        let buffer = this.textures.get(layer);
        if (!buffer) {
          buffer = this.buffer(layer, () => layer === 'water' ? this.waterTexture() : fieldTexture(layer));
          this.textures.set(layer, buffer);
        }
        const source = this.ctx.createBufferSource(), gain = this.ctx.createGain();
        source.buffer = buffer;
        source.loop = true;
        gain.gain.value = 0;
        source.connect(gain).connect(this.out);
        const release = disconnectOnEnd(source, gain);
        source.start(now);
        loop = { source, gain, target: 0, release };
        this.loops.set(layer, loop);
      }
      if (loop && target !== loop.target) {
        loop.gain.gain.setTargetAtTime(target, now, layer === 'fire' ? .26 : 1.15);
        loop.target = target;
      }
    }
  }

  private waterTexture() {
    this.pink ??= this.buffer('pink', () => airNoise(true));
    return surf(this.pink.getChannelData(0), this.pink.getChannelData(1), this.pink.sampleRate);
  }

  private updateWeather(): void {
    if (!this.wind) return;
    const profile = this.season && this.season !== 'summer' ? WEATHER[this.season] : undefined;
    const t = this.ctx.currentTime;
    if (!profile) {
      this.weather?.trim.gain.setTargetAtTime(0, t, .65);
      return;
    }
    if (!this.weather) {
      this.pink ??= this.buffer('pink', () => airNoise(true));
      const source = this.ctx.createBufferSource(), filter = this.ctx.createBiquadFilter();
      const gust = this.ctx.createOscillator(), depth = this.ctx.createGain(), trim = this.ctx.createGain();
      source.buffer = this.pink;
      source.loop = true;
      filter.type = 'bandpass';
      filter.frequency.value = profile.hz;
      depth.gain.value = profile.depth;
      gust.frequency.value = profile.rate;
      trim.gain.value = 0;
      source.connect(filter).connect(trim).connect(this.wind.gain);
      gust.connect(depth).connect(filter.frequency);
      const release = disconnectOnEnd(source, filter, trim, gust, depth);
      source.start(t);
      gust.start(t);
      this.weather = { source, filter, gust, depth, trim, release };
    }
    const { filter, gust, depth, trim } = this.weather;
    filter.frequency.setTargetAtTime(profile.hz, t, .55);
    filter.Q.setTargetAtTime(profile.q, t, .55);
    gust.frequency.setTargetAtTime(profile.rate, t, .65);
    depth.gain.setTargetAtTime(profile.depth, t, .65);
    trim.gain.setTargetAtTime(profile.trim, t, .65);
  }

  private retire(source: AudioScheduledSourceNode, end: number, release: () => void, modulation?: OscillatorNode): void {
    const finish = () => {
      this.fading.delete(cut);
      release();
    };
    const cut = () => {
      // Bring the original scheduled stops forward when the next bed starts during the fade.
      source.stop(this.ctx.currentTime);
      modulation?.stop(this.ctx.currentTime);
      finish();
    };
    source.stop(end);
    modulation?.stop(end);
    if (end <= this.ctx.currentTime) finish();
    else {
      this.fading.add(cut);
      source.onended = finish;
    }
  }

  stop(immediate = false): void {
    if (this.birdTimer !== undefined) window.clearTimeout(this.birdTimer);
    this.birdTimer = undefined;
    if (immediate || this.ctx.state !== 'running') for (const finish of this.fading) finish();
    if (!this.wind) return;
    const { source, swell, gain, release } = this.wind;
    this.wind = undefined;
    const t = this.ctx.currentTime;
    const end = t + (!immediate && this.ctx.state === 'running' ? .16 : 0);
    gain.gain.setTargetAtTime(0, t, .022);
    this.retire(source, end, release, swell);
    for (const loop of this.loops.values()) {
      loop.gain.gain.setTargetAtTime(0, t, .022);
      this.retire(loop.source, end, loop.release);
    }
    this.loops.clear();
    for (const stopBird of this.activeBirds) stopBird();
    if (this.weather) {
      this.retire(this.weather.source, end, this.weather.release, this.weather.gust);
      this.weather = undefined;
    }
  }

  setCombatIntensity(level: number): void {
    if (level === this.combat) return;
    this.combat = level;
    this.balance(level < .15 ? 2.1 : .48);
  }

  private balance(seconds: number): void {
    if (!this.wind) return;
    const target = this.nature === undefined
      ? (this.combat > .55 ? .007 : this.combat >= .15 ? .019 : .043)
      : .058 * this.nature * (1 - .8 * this.mix.battle);
    if (target === this.wind.target) return;
    this.wind.gain.gain.setTargetAtTime(target, this.ctx.currentTime, seconds);
    this.wind.target = target;
  }

  private scheduleBird(): void {
    this.birdTimer = window.setTimeout(() => {
      if (!this.wind) return;
      const peacefulHabitat = this.nature === undefined ? this.combat < .15 : this.nature > .2 && this.mix.battle < .18;
      if (this.ctx.state === 'running' && peacefulHabitat && this.season !== 'winter') this.bird(this.wind.gain);
      this.scheduleBird();
    }, (12 + Math.random() * 21) * 1000);
  }

  private bird(out: AudioNode): void {
    const t = this.ctx.currentTime + .018;
    const variant = Math.floor(Math.random() * 3);
    const pitch = [2800, 1850, 850][variant]! * (.92 + Math.random() * .18);
    const count = variant === 1 ? 2 : 1;
    const position = (Math.random() < .5 ? -1 : 1) * (.35 + Math.random() * .4);
    for (let i = 0; i < count; i++) {
      const start = t + i * .205, end = start + [.09, .15, .44][variant]!;
      const chirp = this.ctx.createOscillator(), level = this.ctx.createGain();
      const pan = this.ctx.createStereoPanner();
      pan.pan.value = position;
      pan.connect(out);
      chirp.type = variant === 0 ? 'triangle' : 'sine';
      const hz = pitch * (i ? .88 : 1);
      chirp.frequency.setValueAtTime(hz, start);
      chirp.frequency.exponentialRampToValueAtTime(hz * (variant === 2 ? 1.02 : 1.16), start + .034);
      chirp.frequency.exponentialRampToValueAtTime(hz * (variant === 0 ? 1.35 : .83), end);
      level.gain.setValueAtTime(.0001, start);
      level.gain.exponentialRampToValueAtTime(variant === 2 ? .062 : i ? .105 : .16, start + .029);
      level.gain.exponentialRampToValueAtTime(.0001, end);
      chirp.connect(level).connect(pan);
      const release = () => {
        chirp.onended = null;
        chirp.disconnect(); level.disconnect(); pan.disconnect();
        this.activeBirds.delete(stopBird);
      };
      const stopBird = () => {
        try { chirp.stop(); } catch { /* The scheduled chirp may already have ended. */ }
        release();
      };
      this.activeBirds.add(stopBird);
      chirp.onended = release;
      chirp.start(start);
      chirp.stop(end + .004);
    }
  }
}

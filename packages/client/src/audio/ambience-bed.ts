import type { SeasonId } from '@empire/contracts';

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

// Three quiet field textures. Render the little transients into circular stereo buffers
// once, so a fire needs neither a JS timer nor a fresh audio node for each ember.
function fieldTexture(ctx: BaseAudioContext, layer: 'town' | 'fire' | 'battle'): AudioBuffer {
  const rate = 12000, length = rate * (layer === 'fire' ? 7 : 11);
  const buffer = ctx.createBuffer(2, length, rate);
  const left = buffer.getChannelData(0), right = buffer.getChannelData(1);
  const strike = (time: number, hz: number, life: number, gain: number, noise: number, pan: number) => {
    const offset = Math.round(time * rate);
    const n = Math.round(life * rate);
    const l = gain * Math.sqrt((1 - pan) / 2), r = gain * Math.sqrt((1 + pan) / 2);
    for (let i = 0; i < n; i++) {
      const j = (offset + i) % length, phase = i / n;
      const body = Math.sin(2 * Math.PI * hz * i / rate) * (1 - noise);
      const env = Math.min(1, i / 12) * Math.exp(-6 * phase) * (1 - phase);
      const sample = (body + noise * (2 * Math.random() - 1)) * env;
      left[j] = left[j]! + l * sample;
      right[j] = right[j]! + r * sample;
    }
  };
  for (let t = .2; t < length / rate;) {
    const pan = Math.random() * 1.5 - .75;
    if (layer === 'town') {
      // Low, overlapping vowel resonances carry a market murmur behind pairs of mallet taps.
      const voice = 145 + Math.random() * 135;
      strike(t, voice, .72, .15, .28, pan);
      strike(t + .05, voice * 2.7, .55, .065, .32, pan);
      if (Math.random() < .3) {
        strike(t + .06, 440, .08, .28, .34, -pan);
        strike(t + .31, 385, .10, .20, .34, -pan);
      }
      t += .16 + Math.random() * .56;
    } else if (layer === 'fire') {
      strike(t, 180 + Math.random() * 400, .015 + Math.random() * .09, .18 + Math.random() * .49, .91, pan);
      strike(t + .04, 440, .19, .10, .98, pan);
      t += .025 + Math.random() * .16;
    } else {
      // Uneven three-beat hoof rolls and far-off steel with a quieter reflected tail.
      const hoof = 65 + Math.random() * 32;
      [0, .13, .30].forEach((dt, i) => strike(t + dt, hoof + i * 4, .24, .64 - i * .10, .055, pan));
      const steel = 690 + Math.random() * 260;
      strike(t + .42, steel, .32, .15, .16, -pan);
      strike(t + .54, steel, .45, .055, .04, pan);
      t += .74 + Math.random() * .69;
    }
  }
  return buffer;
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
  private wind?: { source: AudioBufferSourceNode; swell: OscillatorNode; gain: GainNode; release: () => void };
  private weather?: { source: AudioBufferSourceNode; filter: BiquadFilterNode; gust: OscillatorNode; depth: GainNode; trim: GainNode; release: () => void };
  private birdTimer?: number;
  private combat = 0;
  private mix: SceneAmbienceMix = { water: 0, town: 0, fire: 0, battle: 0 };
  private readonly loops = new Map<Layer, SceneLoop>();
  private readonly textures = new Map<Layer, AudioBuffer>();
  private readonly activeBirds = new Set<() => void>();

  constructor(private readonly ctx: BaseAudioContext, private readonly out: AudioNode) {}

  private airNoise(pink = false): AudioBuffer {
    // Independent air on the two sides. Crossfade the unused tail into the head
    // so the canopy can loop without a pulse or a click at the splice.
    const rate = 16000, length = 4 * rate, overlap = rate / 8;
    const buffer = this.ctx.createBuffer(2, length, rate);
    for (let side = 0; side < 2; side++) {
      const samples = buffer.getChannelData(side);
      let air = 0, slow = 0, mid = 0, fast = 0;
      for (let i = 0; i < length + overlap; i++) {
        const white = Math.random() * 2 - 1;
        if (pink) {
          // Three poles span the octave bands of rain and moving air.
          slow = .99765 * slow + .099046 * white;
          mid = .963 * mid + .2965164 * white;
          fast = .57 * fast + 1.0526913 * white;
          air = (slow + mid + fast + .1848 * white) * .18;
        } else air += .43 * (white - air);
        if (i < length) samples[i] = air;
        else {
          const head = i - length, blend = head / overlap;
          samples[head] = samples[head]! * Math.sqrt(blend) + air * Math.sqrt(1 - blend);
        }
      }
    }
    return buffer;
  }

  start(): void {
    if (this.wind || this.ctx.state === 'closed') return;
    const t = this.ctx.currentTime;
    this.leaves ??= this.airNoise();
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
    this.wind = { source: wind, swell, gain, release: disconnectOnEnd(wind, highpass, canopy, swell, depth, gain) };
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

  setSceneAmbience(mix: SceneAmbienceMix): void {
    for (const layer of LAYERS) this.mix[layer] = Math.min(1, Math.max(0, mix[layer]));
    this.updateScene();
  }

  private updateScene(): void {
    if (!this.wind) return;
    const now = this.ctx.currentTime;
    for (const layer of LAYERS) {
      let weight = this.mix[layer];
      if (layer === 'water' && this.season === 'winter') weight = 0;
      if (layer === 'battle') weight = Math.max(0, (weight - .30) / .70);
      const target = weight * TRIM[layer];
      let loop = this.loops.get(layer);
      if (!loop && target > 0) {
        let buffer = this.textures.get(layer);
        if (!buffer) {
          buffer = layer === 'water' ? this.surf() : fieldTexture(this.ctx, layer);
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
        loop.gain.gain.setTargetAtTime(target, now, layer === 'fire' ? .26 : .54);
        loop.target = target;
      }
    }
  }

  private surf(): AudioBuffer {
    const pink = this.pink ??= this.airNoise(true);
    const surf = this.ctx.createBuffer(2, pink.length, pink.sampleRate);
    for (let side = 0; side < 2; side++) {
      const noise = pink.getChannelData(side), samples = surf.getChannelData(side);
      let bass = 0, mid = 0;
      // Warm the filters with the previous cycle so the loop closes on its own waveform.
      for (let i = -128; i < samples.length; i++) {
        const sample = noise[(i + samples.length) % samples.length]!;
        bass += .076 * (sample - bass);
        mid += .45 * (sample - mid);
        if (i < 0) continue;
        const swell = .5 + .5 * Math.sin(i * 2 * Math.PI / samples.length + side * .22);
        samples[i] = bass * (.34 + .65 * swell) + (sample - mid) * (.045 + .42 * swell ** 3);
      }
    }
    return surf;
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
      this.pink ??= this.airNoise(true);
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

  stop(): void {
    if (this.birdTimer !== undefined) window.clearTimeout(this.birdTimer);
    this.birdTimer = undefined;
    if (!this.wind) return;
    const { source, swell, gain, release } = this.wind;
    this.wind = undefined;
    const t = this.ctx.currentTime;
    const end = t + (this.ctx.state === 'running' ? .16 : 0);
    gain.gain.setTargetAtTime(0, t, .022);
    source.stop(end);
    swell.stop(end);
    if (end === t) release();
    for (const loop of this.loops.values()) {
      loop.gain.gain.setTargetAtTime(0, t, .022);
      loop.source.stop(end);
      if (end === t) loop.release();
    }
    this.loops.clear();
    for (const stopBird of this.activeBirds) stopBird();
    if (this.weather) {
      this.weather.source.stop(end);
      this.weather.gust.stop(end);
      if (end === t) this.weather.release();
      this.weather = undefined;
    }
  }

  setCombatIntensity(level: number): void {
    if (level === this.combat) return;
    this.combat = level;
    this.balance(level < .15 ? 2.1 : .48);
  }

  private balance(seconds: number): void {
    const gain = this.combat > .55 ? .007 : this.combat >= .15 ? .019 : .043;
    this.wind?.gain.gain.setTargetAtTime(gain, this.ctx.currentTime, seconds);
  }

  private scheduleBird(): void {
    this.birdTimer = window.setTimeout(() => {
      if (!this.wind) return;
      if (this.ctx.state === 'running' && this.combat < .15 && this.season !== 'winter') this.bird(this.wind.gain);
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
      const stopBird = () => { chirp.stop(); release(); };
      this.activeBirds.add(stopBird);
      chirp.onended = release;
      chirp.start(start);
      chirp.stop(end + .004);
    }
  }
}

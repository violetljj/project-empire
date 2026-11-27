import type { SeasonId } from '@empire/contracts';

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
  private wind?: { source: AudioBufferSourceNode; swell: OscillatorNode; gain: GainNode };
  private weather?: { source: AudioBufferSourceNode; filter: BiquadFilterNode; gust: OscillatorNode; depth: GainNode; trim: GainNode };
  private birdTimer?: number;
  private combat = 0;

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
    this.wind = { source: wind, swell, gain };
    wind.onended = () => {
      wind.disconnect(); highpass.disconnect(); canopy.disconnect();
      swell.disconnect(); depth.disconnect(); gain.disconnect();
    };
    wind.start(t, Math.random() * this.leaves.duration);
    swell.start(t);
    this.balance(1.25);
    this.updateWeather();
    this.scheduleBird();
  }

  setSeasonAmbience(season?: SeasonId): void {
    if (this.season === season) return;
    this.season = season;
    this.updateWeather();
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
      source.onended = () => {
        source.disconnect(); filter.disconnect(); trim.disconnect(); gust.disconnect(); depth.disconnect();
      };
      source.start(t);
      gust.start(t);
      this.weather = { source, filter, gust, depth, trim };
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
    const { source, swell, gain } = this.wind;
    this.wind = undefined;
    const t = this.ctx.currentTime;
    const end = t + (this.ctx.state === 'running' ? .16 : 0);
    gain.gain.setTargetAtTime(0, t, .022);
    if (end === t) gain.disconnect();
    source.stop(end);
    swell.stop(end);
    if (this.weather) {
      this.weather.source.stop(end);
      this.weather.gust.stop(end);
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
    const pitch = 1680 + Math.random() * 480;
    const pan = this.ctx.createStereoPanner();
    pan.pan.value = (Math.random() < .5 ? -1 : 1) * (.35 + Math.random() * .4);
    pan.connect(out);
    for (let i = 0; i < 2; i++) {
      const start = t + i * .205, end = start + .12 + i * .045;
      const chirp = this.ctx.createOscillator(), level = this.ctx.createGain();
      const hz = pitch * (i ? .88 : 1);
      chirp.frequency.setValueAtTime(hz, start);
      chirp.frequency.exponentialRampToValueAtTime(hz * 1.16, start + .034);
      chirp.frequency.exponentialRampToValueAtTime(hz * .87, end);
      level.gain.setValueAtTime(.0001, start);
      level.gain.exponentialRampToValueAtTime(i ? .105 : .16, start + .029);
      level.gain.exponentialRampToValueAtTime(.0001, end);
      chirp.connect(level).connect(pan);
      chirp.onended = () => { chirp.disconnect(); level.disconnect(); if (i === 1) pan.disconnect(); };
      chirp.start(start);
      chirp.stop(end + .004);
    }
  }
}

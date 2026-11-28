type Mode = readonly [frequencyRatio: number, amplitude: number, decay: number];

// Modal frequencies and independent ring times distinguish hollow timber, a thin
// steel edge and bronze. The bell's split second mode gives a slow audible beat.
const WOOD: readonly Mode[] = [[1, 1, 0.13], [2.68, 0.39, 0.072], [5.16, 0.21, 0.034]];
export const STEEL: readonly Mode[] = [[1, 1, 0.24], [1.54, 0.53, 0.15], [2.71, 0.19, 0.07]];
export const BELL: readonly Mode[] = [
  [1, 0.88, 3.4], [2, 0.63, 2.7], [2.012, 0.22, 2.5],
  [2.4, 0.58, 2.05], [3, 0.37, 1.5], [4.18, 0.22, 0.88], [5.43, 0.1, 0.47],
];
// A unit-amplitude input spans three soft-knee widths at maximum drive.
const IMPACT_CURVE = Float32Array.from({ length: 513 }, (_, i) => Math.tanh((i - 256) * 3 / 256));
const VOWEL_FORMANTS = [[440, 590, 1], [1240, 940, 0.48]] as const;
export const MAX_FOLEY_SOURCES = 48;
const FIELD_CUE = /^(?:hit-|release-|work-|unit-fall|bridge-step|deposit|matchlock|cannon-blast|greek_fire|water_hit|raft_blast|petard|tree-fall|building-collapse)/;

function variation(): number {
  return 0.94 + Math.random() * 0.12;
}

/** One placement per gesture keeps the harmonics of a hoof, blade or bell together. */
export class FoleyVoices {
  private gesture?: { pan: StereoPannerNode; gain: number; sources: number; limit: number };
  private readonly active = new Map<() => void, number>();
  private readonly noise: AudioBuffer;
  private readonly hornWave: PeriodicWave;
  private readonly nextCue = new Map<string, number>();

  constructor(private readonly ctx: BaseAudioContext, private readonly output: AudioNode) {
    this.noise = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * 1.25), ctx.sampleRate);
    const samples = this.noise.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
    const harmonics = new Float32Array([0, 1, 0.59, 0.42, 0.26, 0.22, 0.12, 0.07, 0.035]);
    this.hornWave = ctx.createPeriodicWave(new Float32Array(harmonics.length), harmonics);
  }

  get pressure(): number { return this.active.size; }

  protected cue(key: string, interval: number, play: (time: number, pitch: number) => void,
                pan = (Math.random() - 0.5) * 0.32, gain = 1): void {
    const now = this.ctx.currentTime;
    if (gain <= 0 || now < (this.nextCue.get(key) ?? 0)) return;
    this.nextCue.set(key, now + interval);
    // onended runs on the main thread and may lag behind the audio clock during a battle.
    for (const [release, end] of this.active) if (end <= now) release();
    const limit = FIELD_CUE.test(key) ? MAX_FOLEY_SOURCES - 12 : MAX_FOLEY_SOURCES;
    if (this.active.size >= limit) return;
    const placement = this.ctx.createStereoPanner();
    placement.pan.value = Math.max(-1, Math.min(1, pan));
    placement.connect(this.output);
    const gesture = { pan: placement, gain: Math.min(1, gain), sources: 0, limit };
    this.gesture = gesture;
    try {
      play(now + 0.004, variation());
    } finally {
      this.gesture = undefined;
      if (!gesture.sources) placement.disconnect();
    }
  }

  private envelope(source: AudioScheduledSourceNode, time: number, life: number, level: number,
                   attack = 0.003, input?: AudioNode, hold = 0, output = input): void {
    const gesture = this.gesture!;
    gesture.sources++;
    level *= gesture.gain;
    const amp = this.ctx.createGain();
    amp.gain.setValueAtTime(0, time);
    amp.gain.linearRampToValueAtTime(level, time + attack);
    if (hold) amp.gain.setValueAtTime(level, time + attack + hold);
    amp.gain.exponentialRampToValueAtTime(level * 0.001, time + life - 0.002);
    amp.gain.linearRampToValueAtTime(0, time + life);
    if (input && output) {
      source.connect(input);
      output.connect(amp);
    } else source.connect(amp);
    amp.connect(gesture.pan);
    const release = () => {
      if (!this.active.delete(release)) return;
      source.onended = null;
      source.disconnect();
      input?.disconnect();
      if (output !== input) output?.disconnect();
      amp.disconnect();
      if (--gesture.sources === 0) gesture.pan.disconnect();
    };
    this.active.set(release, time + life + .006);
    source.onended = release;
  }

  // Check before allocating: each source owns up to three DSP nodes and shares one gesture panner.
  private hasRoom(): boolean { return this.gesture !== undefined && this.active.size < this.gesture.limit; }

  tone(time: number, hz: number, life: number, level: number, endHz = hz): void {
    if (!this.hasRoom()) return;
    const osc = this.ctx.createOscillator();
    osc.frequency.setValueAtTime(hz, time);
    if (endHz !== hz) osc.frequency.exponentialRampToValueAtTime(endHz, time + life * 0.8);
    this.envelope(osc, time, life, level);
    osc.start(time);
    osc.stop(time + life + 0.006);
  }

  impact(time: number, hz: number, endHz: number, life: number, level: number, drive = 2): void {
    if (!this.hasRoom()) return;
    const core = this.ctx.createOscillator();
    core.frequency.setValueAtTime(hz, time);
    core.frequency.exponentialRampToValueAtTime(endHz, time + life * 0.65);
    const input = this.ctx.createGain();
    input.gain.value = Math.max(0, Math.min(3, drive)) / 3;
    const knee = this.ctx.createWaveShaper();
    knee.curve = IMPACT_CURVE;
    knee.oversample = '2x';
    input.connect(knee);
    this.envelope(core, time, life, Math.min(0.24, level), 0.002, input, 0, knee);
    core.start(time);
    core.stop(time + life + 0.006);
  }

  chantVoice(time: number, hz: number, life: number, level: number): void {
    for (const [open, closed, strength] of VOWEL_FORMANTS) {
      if (!this.hasRoom()) return;
      const throat = this.ctx.createOscillator();
      throat.type = 'sawtooth';
      throat.frequency.setValueAtTime(hz * 0.992, time);
      throat.frequency.exponentialRampToValueAtTime(hz, time + 0.16);
      throat.frequency.exponentialRampToValueAtTime(hz * 0.997, time + life);
      const mouth = this.ctx.createBiquadFilter();
      mouth.type = 'bandpass';
      mouth.Q.value = 2.6;
      mouth.frequency.setValueAtTime(open, time);
      mouth.frequency.exponentialRampToValueAtTime(closed, time + life * 0.8);
      this.envelope(throat, time, life, level * strength, 0.14, mouth, life * 0.46);
      throat.start(time);
      throat.stop(time + life + 0.006);
    }
  }

  modes(time: number, base: number, level: number, modes: readonly Mode[]): void {
    for (const [ratio, amplitude, decay] of modes) this.tone(time, base * ratio, decay, amplitude * level);
  }

  friction(time: number, life: number, startHz: number, endHz: number, level: number,
                   type: BiquadFilterType = 'bandpass', attack = 0.003): void {
    if (!this.hasRoom()) return;
    const src = this.ctx.createBufferSource();
    src.buffer = this.noise;
    const filter = this.ctx.createBiquadFilter();
    filter.type = type;
    filter.Q.value = 0.85;
    const drift = variation();
    filter.frequency.setValueAtTime(startHz * drift, time);
    filter.frequency.exponentialRampToValueAtTime(endHz * drift, time + life);
    this.envelope(src, time, life, level, attack, filter);
    // Each scrape takes a different section of the one shared noise recording.
    src.start(time, Math.random() * (this.noise.duration - life), life);
  }

  timber(time: number, hz: number, level: number): void {
    this.modes(time, hz, level, WOOD);
    this.friction(time, 0.035, 1780, 630, level * 0.8);
  }

  pluck(time: number, hz: number, level: number, life = 0.4): void {
    this.tone(time, hz * 1.012, life, level, hz);
    this.tone(time, hz * 2, life * 0.475, level * 0.41);
    this.tone(time, hz * 3.01, life * 0.23, level * 0.24);
    this.friction(time, 0.019, 2300, 1100, level * 0.4);
  }

  horn(time: number, hz: number, life: number, level: number): void {
    if (!this.hasRoom()) return;
    const reed = this.ctx.createOscillator();
    reed.setPeriodicWave(this.hornWave);
    reed.frequency.setValueAtTime(hz * 0.97, time);
    reed.frequency.exponentialRampToValueAtTime(hz, time + 0.065);
    const bell = this.ctx.createBiquadFilter();
    bell.type = 'lowpass';
    bell.Q.value = 0.6;
    bell.frequency.setValueAtTime(510, time);
    bell.frequency.exponentialRampToValueAtTime(1580, time + life * 0.35);
    bell.frequency.exponentialRampToValueAtTime(640, time + life);
    this.envelope(reed, time, life, level, 0.07, bell, life * 0.34);
    this.friction(time, 0.11, 940, 550, level * 0.26, 'bandpass', 0.022);
    reed.start(time);
    reed.stop(time + life + 0.006);
  }
}

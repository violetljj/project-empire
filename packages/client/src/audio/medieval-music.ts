// D Dorian: D E F G A B C. The raised sixth comes through in the G-major answers.
const BEAT = 60 / 76;
const STEP = BEAT / 2;
const VOICINGS = [
  [50, 57, 62, 65], [43, 55, 59, 62], [48, 55, 60, 64], [50, 57, 62, 65],
  [53, 57, 60, 65], [45, 55, 60, 64], [43, 55, 59, 62], [50, 57, 62, 65],
] as const;
const ARPEGGIOS = [[0, 2, 1, 3, 1, 2, 3, 1], [0, 1, 3, 2, 1, 3, 2, 1]] as const;
// Eighth-note onset, MIDI pitch, length in eighths. The rests leave room for the lute.
const FLUTE_VERSES = [
  [[0, 69, 2.6], [3, 71, .8], [4, 72, 1.8], [6, 67, 1.5], [8, 69, 2], [11, 65, 1], [12, 62, 3.2]],
  [[1, 67, 1.6], [3, 69, .8], [4, 71, 2.4], [7, 69, .7], [8, 65, 2.6], [11, 64, .8], [12, 62, 3.2]],
] as const;
type Stinger = 'age' | 'victory' | 'defeat';
const FANFARES = {
  age:     [[0, 57, 50, .38], [.39, 62, 53, .4], [.84, 69, 62, 1.14]],
  victory: [[0, 62, 50, .35], [.37, 65, 57, .35], [.74, 69, 62, .58], [1.36, 74, 66, 1.55]],
  defeat:  [[0, 62, 50, .78], [.83, 60, 48, .7], [1.6, 57, 50, 1.6]],
} as const;
const hz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);

export class MedievalMusic {
  private readonly fade: GainNode;
  private readonly duck: GainNode;
  private readonly peace: GainNode;
  private readonly battle: GainNode;
  private readonly breath: AudioBuffer;
  private readonly strings = new Map<number, AudioBuffer>();
  private readonly playing = new Set<AudioScheduledSourceNode>();
  private timer?: number;
  private next = 0;
  private pulse = 0;
  private level = 0;
  private releaseAt = -Infinity;
  private mix = 0;
  private readonly nextStinger = new Map<Stinger, number>();

  constructor(private readonly ctx: AudioContext, musicOut: AudioNode, private readonly stingerOut: AudioNode) {
    this.peace = ctx.createGain();
    this.battle = ctx.createGain();
    this.duck = ctx.createGain();
    this.fade = ctx.createGain();
    this.battle.gain.value = this.fade.gain.value = 0;
    this.peace.connect(this.duck);
    this.battle.connect(this.duck);
    this.duck.connect(this.fade).connect(musicOut);

    this.breath = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * .43), ctx.sampleRate);
    const noise = this.breath.getChannelData(0);
    for (let i = 0; i < noise.length; i++) noise[i] = 2 * Math.random() - 1;
  }

  start(): void {
    if (this.timer !== undefined || this.ctx.state !== 'running') return;
    this.next = this.ctx.currentTime + .045;
    this.mix = 0;
    this.fade.gain.setTargetAtTime(1, this.ctx.currentTime, .42);
    this.schedule();
    this.timer = window.setInterval(() => this.schedule(), 80);
  }

  stop(): void {
    if (this.timer === undefined) return;
    window.clearInterval(this.timer);
    this.timer = undefined;
    const now = this.ctx.currentTime;
    this.fade.gain.setTargetAtTime(0, now, .014);
    for (const source of this.playing) source.stop(now + .08);
    this.playing.clear();
    // Restart on a downbeat rather than resume a half-finished cadence.
    this.pulse = Math.ceil(this.pulse / 8) * 8;
  }

  setCombatIntensity(level: number): void {
    // The session reports changes, so an unchanged positive level can represent a long battle.
    if (level > 0) {
      this.level = Math.min(1, level);
      this.releaseAt = Infinity;
    } else if (this.releaseAt === Infinity) {
      this.releaseAt = performance.now() / 1000 + 8;
    }
  }

  playStinger(kind: Stinger): void {
    if (this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + .012;
    if (t < (this.nextStinger.get(kind) ?? 0)) return;
    const phrase = FANFARES[kind];
    const last = phrase[phrase.length - 1]!;
    this.nextStinger.set(kind, t + (kind === 'age' ? .6 : last[0] + last[3]));
    this.duck.gain.cancelScheduledValues(t);
    this.duck.gain.setTargetAtTime(.32, t, .045);
    this.duck.gain.setTargetAtTime(1, t + last[0] + last[3] - .15, .45);
    for (const [offset, melody, harmony, duration] of phrase) {
      this.horn(this.stingerOut, t + offset, melody, duration, .14, .2);
      this.horn(this.stingerOut, t + offset + .017, harmony, duration, .103, -.26);
    }
    this.bow(this.stingerOut, t, 38, last[0] + last[3], .13, -.15);
  }

  private schedule(): void {
    const now = this.ctx.currentTime;
    if (this.ctx.state !== 'running') return;
    if (this.next < now) {
      // Background throttling or a long frame: skip missed notes instead of firing them together.
      const skipped = Math.ceil((now - this.next) / STEP);
      this.pulse += skipped;
      this.next += skipped * STEP;
    }
    while (this.next < now + .22) {
      const target = performance.now() / 1000 < this.releaseAt ? this.level : 0;
      this.mix += (target - this.mix) * (target > this.mix ? .47 : .18);
      this.battle.gain.setTargetAtTime(this.mix, this.next, .19);
      this.peace.gain.setTargetAtTime(1 - .57 * this.mix, this.next, .31);
      this.barStep(this.pulse++, this.next);
      this.next += STEP;
    }
  }

  private barStep(pulse: number, t: number): void {
    const bar = Math.floor(pulse / 8);
    const slot = pulse % 8;
    const chord = VOICINGS[bar % VOICINGS.length]!;
    const verse = Math.floor(bar / VOICINGS.length);
    const pattern = ARPEGGIOS[(verse + Math.floor(bar / 4)) % 2]!;
    if (slot !== 7 || bar % 2 === 0) {
      const pitch = chord[pattern[slot]!]!;
      // Delayed weak notes give the phrase a hand-plucked lilt.
      this.pluck(t + (slot % 2 ? .018 : 0), pitch, slot === 0 ? .29 : .2, -.32 + (slot % 3) * .12);
    }
    if (slot === 0) {
      this.bow(this.peace, t, chord[0] - 12, 4 * BEAT + .16, .126, -.22);
      this.bow(this.peace, t + .07, chord[1] - 12, 4 * BEAT, .061, .23);
    }
    if (bar % 4 >= 2) {
      const melody = FLUTE_VERSES[(verse + Math.floor(bar / 4)) % 2]!;
      for (const [onset, pitch, length] of melody) {
        if (onset === (bar % 2) * 8 + slot) this.flute(t + .024, pitch, length * STEP);
      }
    }
    if (this.mix < .012) return;
    if (slot === 0 || slot === 4 || slot === 6 || (slot === 3 && bar % 2 === 1)) {
      this.drum(t, slot === 0 || slot === 4);
    }
    if (slot === 0 && bar % 2 === 0) this.horn(this.battle, t, chord[0], BEAT * 2.8, .135, .1);
    const ostinato = chord[slot % 4 === 3 ? 1 : 0];
    this.bow(this.battle, t, ostinato, .17, .08, -.08);
    if (slot % 4 === 3 && this.mix > .4) this.bow(this.battle, t + STEP / 2, ostinato + 7, .12, .06, .12);
  }

  private filter(type: BiquadFilterType, cutoff: number, q = .7): BiquadFilterNode {
    const node = this.ctx.createBiquadFilter();
    node.type = type;
    node.frequency.value = cutoff;
    node.Q.value = q;
    return node;
  }

  private oscillator(type: OscillatorType, frequency: number, cents = 0): OscillatorNode {
    const osc = this.ctx.createOscillator();
    osc.type = type;
    osc.frequency.value = frequency;
    osc.detune.value = cents;
    return osc;
  }

  private noise(): AudioBufferSourceNode {
    const source = this.ctx.createBufferSource();
    source.buffer = this.breath;
    source.loop = true;
    return source;
  }

  private voice(source: AudioScheduledSourceNode, out: AudioNode, t: number, duration: number,
                peak: number, attack: number, release: number, pan: number, filter?: BiquadFilterNode): void {
    const env = this.ctx.createGain();
    const panner = this.ctx.createStereoPanner();
    panner.pan.value = pan;
    const end = t + duration;
    env.gain.setValueAtTime(0, t);
    env.gain.linearRampToValueAtTime(peak, t + attack);
    env.gain.linearRampToValueAtTime(peak * .78, Math.max(t + attack, end - release));
    env.gain.exponentialRampToValueAtTime(.0001, end);
    if (filter) source.connect(filter).connect(env);
    else source.connect(env);
    env.connect(panner).connect(out);
    if (out !== this.stingerOut) this.playing.add(source);
    source.onended = () => {
      this.playing.delete(source);
      source.disconnect();
      filter?.disconnect();
      env.disconnect();
      panner.disconnect();
    };
    source.start(t);
    source.stop(end + .006);
  }

  private pluck(t: number, midi: number, gain: number, pan: number): void {
    let buffer = this.strings.get(midi);
    if (!buffer) {
      // Karplus–Strong string with an off-centre triangular displacement and pick scrape.
      const rate = this.ctx.sampleRate;
      const period = Math.max(2, Math.round(rate / hz(midi) + .5));
      const ring = new Float32Array(period);
      for (let i = 0; i < period; i++) {
        const phase = i / period;
        const displacement = phase < .22 ? phase / .22 : (1 - phase) / .78;
        ring[i] = (displacement - .5) * 1.45 + (Math.random() - .5) * .35;
      }
      buffer = this.ctx.createBuffer(1, Math.ceil(rate * 1.65), rate);
      const wave = buffer.getChannelData(0);
      let read = 0;
      for (let i = 0; i < wave.length; i++) {
        const following = (read + 1) % period;
        wave[i] = ring[read]!;
        ring[read] = .494 * (wave[i]! + ring[following]!);
        read = following;
      }
      this.strings.set(midi, buffer);
    }
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.detune.value = (Math.random() - .5) * 5;
    this.voice(source, this.peace, t, 1.64, gain, .003, .13, pan);
  }

  private bow(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number): void {
    const f = hz(midi);
    const attack = Math.min(.42, duration * .22);
    this.voice(this.oscillator('sawtooth', f, -3.5), out, t, duration, gain * .48, attack,
      duration * .27, pan, this.filter('lowpass', Math.min(930, f * 5.5)));
    this.voice(this.oscillator('triangle', f, 3), out, t, duration, gain * .62, attack,
      duration * .26, pan + .1, this.filter('lowpass', 760));
  }

  private flute(t: number, midi: number, duration: number): void {
    const f = hz(midi);
    const pipe = this.oscillator('sine', f);
    const vibrato = this.oscillator('sine', 5.1);
    const depth = this.ctx.createGain();
    depth.gain.setValueAtTime(0, t);
    depth.gain.linearRampToValueAtTime(9, t + duration * .54);
    vibrato.connect(depth).connect(pipe.detune);
    vibrato.onended = () => { vibrato.disconnect(); depth.disconnect(); };
    vibrato.start(t);
    vibrato.stop(t + duration);
    this.voice(pipe, this.peace, t, duration, .115, .055, duration * .26, .32);
    this.voice(this.oscillator('sine', f * 2), this.peace, t, duration * .93, .017, .065, duration * .2, .31);
    this.voice(this.noise(), this.peace, t, duration, .035, .025, duration * .4, .29, this.filter('bandpass', 1760, 1.1));
  }

  private horn(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number): void {
    const f = hz(midi);
    const bell = this.filter('lowpass', 420);
    bell.frequency.setValueAtTime(f * 2.3, t);
    bell.frequency.exponentialRampToValueAtTime(f * 6, t + duration * .32);
    bell.frequency.exponentialRampToValueAtTime(f * 3, t + duration);
    const lip = this.oscillator('sawtooth', f);
    lip.detune.setValueAtTime(-18, t);
    lip.detune.linearRampToValueAtTime(-1, t + .12);
    this.voice(lip, out, t, duration, gain, .08, duration * .23, pan, bell);
    this.voice(this.oscillator('triangle', f, 4), out, t, duration, gain * .5, .09, duration * .3, pan + .08);
  }

  private drum(t: number, downbeat: boolean): void {
    const membrane = this.oscillator('sine', 94);
    membrane.frequency.setValueAtTime(downbeat ? 126 : 180, t);
    membrane.frequency.exponentialRampToValueAtTime(downbeat ? 62 : 99, t + .14);
    this.voice(membrane, this.battle, t, downbeat ? .48 : .24, downbeat ? .37 : .2, .004,
      downbeat ? .45 : .21, downbeat ? -.1 : .26);
    this.voice(this.noise(), this.battle, t, .105, downbeat ? .15 : .21, .002, .098, .1,
      this.filter('bandpass', downbeat ? 370 : 1420, .8));
  }
}

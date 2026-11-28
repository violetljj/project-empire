import type { Plucked, PulseColor } from './civ-motifs.js';

const hz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);
const strings = {
  lute:   { pick: .20, loss: .994, air: .12, tail: 1.65 },
  zither: { pick: .10, loss: .997, air: .16, tail: 2.10 },
  oud:    { pick: .28, loss: .990, air: .09, tail: 1.24 },
  harp:   { pick: .33, loss: .997, air: .05, tail: 2.22 },
} as const;

interface Voice { gain: AudioParam; end: number }

export function hold(param: AudioParam, t: number): void {
  if (typeof param.cancelAndHoldAtTime === 'function') param.cancelAndHoldAtTime(t);
  else {
    const level = param.value;
    param.cancelScheduledValues(t);
    param.setValueAtTime(level, t);
  }
}

export class ScoreVoices {
  private readonly breath: AudioBuffer;
  private readonly picked = new Map<string, AudioBuffer>();
  private readonly vowels = new Map<number, PeriodicWave>();
  private readonly score = new Map<AudioScheduledSourceNode, Voice>();

  constructor(private readonly ctx: BaseAudioContext, private readonly stingerOut: AudioNode) {
    this.breath = ctx.createBuffer(1, Math.ceil(.51 * ctx.sampleRate), ctx.sampleRate);
    const data = this.breath.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  }

  release(t: number, tail: number): void {
    for (const [source, { gain, end }] of this.score) {
      if (end <= t + tail) continue;
      hold(gain, t);
      gain.linearRampToValueAtTime(0, t + tail);
      source.stop(t + tail + .004);
    }
  }

  private filter(type: BiquadFilterType, frequency: number, q = .7): BiquadFilterNode {
    const filter = this.ctx.createBiquadFilter();
    filter.type = type;
    filter.frequency.value = frequency;
    filter.Q.value = q;
    return filter;
  }

  private osc(type: OscillatorType, frequency: number, cents = 0): OscillatorNode {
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
    env.gain.value = 0;
    env.gain.setValueAtTime(0, t);
    env.gain.linearRampToValueAtTime(peak, t + attack);
    env.gain.linearRampToValueAtTime(peak * .77, Math.max(t + attack, end - release));
    env.gain.exponentialRampToValueAtTime(.00002, end);
    if (filter) source.connect(filter).connect(env);
    else source.connect(env);
    env.connect(panner).connect(out);
    if (out !== this.stingerOut) this.score.set(source, { gain: env.gain, end });
    source.onended = () => {
      this.score.delete(source);
      source.disconnect(); filter?.disconnect(); env.disconnect(); panner.disconnect();
    };
    source.start(t);
    source.stop(end + .006);
  }

  // Three string lengths per instrument. Resampling within one register keeps
  // pick attacks recognisable without building a new large buffer for every note.
  private string(kind: Exclude<Plucked, 'marimba'>, midi: number): AudioBufferSourceNode {
    const base = Math.max(50, Math.min(74, 62 + 12 * Math.round((midi - 62) / 12)));
    const key = kind + base;
    const tone = strings[kind];
    let buffer = this.picked.get(key);
    if (!buffer) {
      const rate = this.ctx.sampleRate;
      buffer = this.ctx.createBuffer(1, Math.ceil(rate * tone.tail), rate);
      const wave = buffer.getChannelData(0);
      const period = Math.max(2, Math.round(rate / hz(base) + .5));
      const ring = new Float32Array(period);
      for (let i = 0; i < period; i++) {
        const u = i / period;
        const triangle = u < tone.pick ? u / tone.pick : (1 - u) / (1 - tone.pick);
        ring[i] = (triangle - .5) * 1.45 + tone.air * (Math.random() - .5);
      }
      let index = 0;
      for (let i = 0; i < wave.length; i++) {
        const next = (index + 1) % period;
        wave[i] = ring[index]!;
        ring[index] = tone.loss * .5 * (ring[index]! + ring[next]!);
        index = next;
      }
      this.picked.set(key, buffer);
    }
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.playbackRate.value = hz(midi) / hz(base);
    return source;
  }

  pluck(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number, kind: Plucked): void {
    if (kind === 'marimba') {
      this.voice(this.osc('sine', hz(midi)), out, t, duration, gain * .8, .006, duration * .94, pan);
      this.voice(this.osc('sine', hz(midi) * 3.98), out, t, .14, gain * .16, .002, .13, pan);
      return;
    }
    const source = this.string(kind, midi);
    const available = source.buffer!.duration / source.playbackRate.value;
    const length = Math.min(duration, available * .98);
    this.voice(source, out, t, length, gain, .004, length * .50, pan);
  }

  bow(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number, fiddle = false): void {
    const f = hz(midi);
    const attack = Math.min(.34, duration * .20);
    this.voice(this.osc('sawtooth', f, -3), out, t, duration, gain * .60, attack, duration * .23, pan,
      this.filter('lowpass', Math.min(fiddle ? 1500 : 960, f * (fiddle ? 8 : 5.8))));
    this.voice(this.osc('triangle', f, 3), out, t, duration, gain * .48, attack, duration * .29, pan + .09);
  }

  flute(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number, airy = false): void {
    const f = hz(midi);
    const pipe = this.osc('sine', f);
    const vibrato = this.osc('sine', airy ? 4.6 : 5.2);
    const depth = this.ctx.createGain();
    depth.gain.setValueAtTime(0, t);
    depth.gain.linearRampToValueAtTime(airy ? 12 : 7, t + duration * .64);
    vibrato.connect(depth).connect(pipe.detune);
    if (out !== this.stingerOut) this.score.set(vibrato, { gain: depth.gain, end: t + duration });
    vibrato.onended = () => { this.score.delete(vibrato); vibrato.disconnect(); depth.disconnect(); };
    vibrato.start(t); vibrato.stop(t + duration);
    this.voice(pipe, out, t, duration, gain, .052, duration * .25, pan);
    this.voice(this.osc('sine', f * 2), out, t, duration * .92, gain * .12, .055, duration * .22, pan);
    this.voice(this.noise(), out, t, duration, gain * (airy ? .55 : .26), .03, duration * .37, pan,
      this.filter('bandpass', airy ? 1660 : 1270, 1.05));
  }

  chant(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number): void {
    const f = hz(midi);
    let wave = this.vowels.get(midi);
    if (!wave) {
      const partials = new Float32Array(25);
      for (let i = 1; i < partials.length; i++) {
        const formant = (centre: number, width: number) => Math.exp(-.5 * ((i * f - centre) / width) ** 2);
        partials[i] = (.42 + 2.2 * formant(480, 105) + 1.7 * formant(970, 150)) / i;
      }
      wave = this.ctx.createPeriodicWave(new Float32Array(partials.length), partials);
      this.vowels.set(midi, wave);
    }
    const throat = this.osc('sine', f, pan * 7);
    throat.setPeriodicWave(wave);
    this.voice(throat, out, t, duration, gain, duration * .19, duration * .33, pan);
  }

  horn(out: AudioNode, t: number, midi: number, duration: number, gain: number, pan: number, open = false): void {
    const f = hz(midi);
    const bell = this.filter('lowpass', f * 2);
    bell.frequency.setValueAtTime(f * 2.1, t);
    bell.frequency.exponentialRampToValueAtTime(f * (open ? 6.5 : 4.4), t + duration * .33);
    bell.frequency.exponentialRampToValueAtTime(f * 2.8, t + duration);
    const lip = this.osc('sawtooth', f);
    lip.detune.setValueAtTime(open ? -24 : -13, t);
    lip.detune.linearRampToValueAtTime(0, t + .10);
    this.voice(lip, out, t, duration, gain, .085, duration * .25, pan, bell);
    this.voice(this.osc('triangle', f, 4), out, t, duration, gain * .40, .1, duration * .30, pan + .08);
  }

  bell(out: AudioNode, t: number, midi: number, gain: number): void {
    for (const [ratio, level, tail] of [[1, .7, 1.3], [2.72, .23, .62], [4.16, .1, .31]] as const) {
      this.voice(this.osc('sine', hz(midi) * ratio), out, t, tail, gain * level, .003, tail * .94, .38);
    }
  }

  drum(out: AudioNode, t: number, kind: PulseColor, heavy: boolean, gain: number, pan: number): void {
    const low = kind === 'taiko' || kind === 'hide';
    const hoof = kind === 'hooves';
    const f = heavy ? (low ? 50 : 67) : kind === 'clay' ? 152 : 108;
    const duration = hoof ? .12 : heavy ? .55 : .22;
    const skin = this.osc('sine', f);
    skin.frequency.setValueAtTime(f * (kind === 'clay' ? 2.65 : 1.8), t);
    skin.frequency.exponentialRampToValueAtTime(f, t + duration * .33);
    this.voice(skin, out, t, duration, gain, .005, duration * .93, pan);
    const cutoff = hoof ? 680 : kind === 'frame' ? 2100 : heavy ? 390 : 1430;
    this.voice(this.noise(), out, t, .095, gain * .50, .002, .087, pan, this.filter('bandpass', cutoff));
  }
}

/** A quiet, stereo outdoor bed on the effects fader. Birds and wind share its fade. */
export class AmbienceBed {
  private leaves?: AudioBuffer;
  private wind?: { source: AudioBufferSourceNode; swell: OscillatorNode; gain: GainNode };
  private birdTimer?: number;
  private combat = 0;

  constructor(private readonly ctx: BaseAudioContext, private readonly out: AudioNode) {}

  private leafNoise(): AudioBuffer {
    // Independent air on the two sides. Crossfade the unused tail into the head
    // so the canopy can loop without a pulse or a click at the splice.
    const rate = 16000, length = 4 * rate, overlap = rate / 8;
    const buffer = this.ctx.createBuffer(2, length, rate);
    for (let side = 0; side < 2; side++) {
      const samples = buffer.getChannelData(side);
      let air = 0;
      for (let i = 0; i < length + overlap; i++) {
        air += .43 * (Math.random() * 2 - 1 - air);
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
    this.leaves ??= this.leafNoise();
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
    this.scheduleBird();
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
      if (this.ctx.state === 'running' && this.combat < .15) this.bird(this.wind.gain);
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

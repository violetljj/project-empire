type Mode = readonly [frequencyRatio: number, amplitude: number, decay: number];
type Work = 'wood' | 'mine' | 'food' | 'build';
type Hit = 'sword' | 'arrow' | 'siege';

// Modal frequencies and independent ring times distinguish hollow timber, a thin
// steel edge and bronze. The bell's split second mode gives a slow audible beat.
const WOOD: readonly Mode[] = [[1, 1, 0.13], [2.68, 0.39, 0.072], [5.16, 0.21, 0.034]];
const STEEL: readonly Mode[] = [[1, 1, 0.24], [1.54, 0.53, 0.15], [2.71, 0.19, 0.07]];
const BELL: readonly Mode[] = [
  [1, 0.88, 3.4], [2, 0.63, 2.7], [2.012, 0.22, 2.5],
  [2.4, 0.58, 2.05], [3, 0.37, 1.5], [4.18, 0.22, 0.88], [5.43, 0.1, 0.47],
];

function variation(): number {
  return 0.94 + Math.random() * 0.12;
}

export class FoleySynth {
  private readonly noise: AudioBuffer;
  private readonly hornWave: PeriodicWave;
  private readonly nextCue = new Map<string, number>();

  constructor(private readonly ctx: AudioContext, private readonly output: AudioNode) {
    this.noise = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * 1.25), ctx.sampleRate);
    const samples = this.noise.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
    const harmonics = new Float32Array([0, 1, 0.59, 0.42, 0.26, 0.22, 0.12, 0.07, 0.035]);
    this.hornWave = ctx.createPeriodicWave(new Float32Array(harmonics.length), harmonics);
  }

  private cue(key: string, interval: number, play: (time: number, pitch: number) => void): void {
    const now = this.ctx.currentTime;
    if (now < (this.nextCue.get(key) ?? 0)) return;
    this.nextCue.set(key, now + interval);
    play(now + 0.004, variation());
  }

  private envelope(source: AudioScheduledSourceNode, time: number, life: number, level: number,
                   attack = 0.003, filter?: BiquadFilterNode, hold = 0): void {
    const amp = this.ctx.createGain();
    amp.gain.setValueAtTime(0, time);
    amp.gain.linearRampToValueAtTime(level, time + attack);
    if (hold) amp.gain.setValueAtTime(level, time + attack + hold);
    amp.gain.exponentialRampToValueAtTime(level * 0.001, time + life);
    if (filter) source.connect(filter).connect(amp);
    else source.connect(amp);
    amp.connect(this.output);
    source.onended = () => {
      source.disconnect();
      filter?.disconnect();
      amp.disconnect();
    };
  }

  private tone(time: number, hz: number, life: number, level: number, endHz = hz): void {
    const osc = this.ctx.createOscillator();
    osc.frequency.setValueAtTime(hz, time);
    if (endHz !== hz) osc.frequency.exponentialRampToValueAtTime(endHz, time + life * 0.8);
    this.envelope(osc, time, life, level);
    osc.start(time);
    osc.stop(time + life + 0.006);
  }

  private modes(time: number, base: number, level: number, modes: readonly Mode[]): void {
    for (const [ratio, amplitude, decay] of modes) this.tone(time, base * ratio, decay, amplitude * level);
  }

  private friction(time: number, life: number, startHz: number, endHz: number, level: number,
                   type: BiquadFilterType = 'bandpass', attack = 0.003): void {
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

  private timber(time: number, hz: number, level: number): void {
    this.modes(time, hz, level, WOOD);
    this.friction(time, 0.035, 1780, 630, level * 0.8);
  }

  private pluck(time: number, hz: number, level: number): void {
    this.tone(time, hz * 1.012, 0.4, level, hz);
    this.tone(time, hz * 2, 0.19, level * 0.41);
    this.tone(time, hz * 3.01, 0.092, level * 0.24);
    this.friction(time, 0.019, 2300, 1100, level * 0.4);
  }

  private horn(time: number, hz: number, life: number, level: number): void {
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

  playWorkTick(kind: Work): void {
    this.cue(`work-${kind}`, 0.44, (t, p) => {
      switch (kind) {
        case 'wood':
          this.timber(t, 164 * p, 0.095);
          this.friction(t + 0.013, 0.069, 3400, 1260, 0.095);
          this.friction(t + 0.049, 0.033, 4300, 2170, 0.041);
          break;
        case 'mine':
          this.modes(t, 1090 * p, 0.051, STEEL);
          this.tone(t, 121 * p, 0.077, 0.064);
          this.friction(t + 0.038, 0.115, 1770, 530, 0.087);
          this.friction(t + 0.106, 0.041, 2940, 1620, 0.045);
          break;
        case 'build':
          this.timber(t, 133 * p, 0.105);
          this.tone(t, 882 * p, 0.094, 0.033);
          this.timber(t + 0.125, 183 * p, 0.064);
          break;
        case 'food':
          this.friction(t, 0.17, 1360, 3300, 0.13, 'bandpass', 0.046);
          this.friction(t + 0.093, 0.139, 2850, 870, 0.096, 'bandpass', 0.039);
          break;
      }
    });
  }

  playCombatHit(kind: Hit): void {
    this.cue(`hit-${kind}`, kind === 'siege' ? 0.30 : 0.11, (t, p) => {
      switch (kind) {
        case 'sword':
          this.friction(t, 0.086, 4650, 1930, 0.18);
          this.modes(t + 0.011, 808 * p, 0.064, STEEL);
          this.tone(t + 0.02, 605 * p, 0.136, 0.045, 584 * p);
          break;
        case 'arrow':
          this.pluck(t, 342 * p, 0.043);
          this.friction(t + 0.012, 0.093, 3650, 1270, 0.13, 'bandpass', 0.013);
          this.tone(t + 0.096, 151 * p, 0.116, 0.094, 73 * p);
          this.friction(t + 0.097, 0.075, 1250, 410, 0.21, 'lowpass');
          break;
        case 'siege':
          this.tone(t, 112 * p, 0.69, 0.19, 41 * p);
          this.friction(t, 0.65, 780, 90, 0.5, 'lowpass');
          this.timber(t + 0.08, 110 * p, 0.073);
          this.friction(t + 0.18, 0.34, 1820, 430, 0.14);
          break;
      }
    });
  }

  playCannonBlast(): void {
    this.cue('cannon-blast', 0.32, (t, p) => {
      this.friction(t, 0.085, 5100, 1300, 0.27);
      this.tone(t, 102 * p, 0.72, 0.28, 37 * p);
      this.friction(t + 0.012, 0.83, 2100, 95, 0.52, 'lowpass', 0.009);
      this.tone(t + 0.085, 62 * p, 0.48, 0.085, 42 * p);
    });
  }

  playPetardBlast(): void {
    this.cue('petard', 0.20, (t, pitch) => {
      this.friction(t, 0.085, 3600, 580, 0.42, 'lowpass');
      this.tone(t, 122 * pitch, 0.50, 0.31, 45 * pitch);
      this.friction(t + 0.02, 1.10, 1400, 70, 0.64, 'lowpass', 0.008);
      this.tone(t + 0.06, 68 * pitch, 0.91, 0.18, 38 * pitch);
      this.timber(t + 0.19, 172 * pitch, 0.072);
      this.timber(t + 0.32, 121 * pitch, 0.042);
    });
  }

  playMatchlock(): void {
    this.cue('matchlock', 0.055, (t, pitch) => {
      this.friction(t, 0.055, 6800, 2100, 0.55, 'highpass', 0.001);
      this.tone(t + 0.002, 360 * pitch, 0.092, 0.17, 102 * pitch);
      this.friction(t + 0.009, 0.18, 3100, 380, 0.36, 'lowpass');
    });
  }

  playRoyalEdictHorn(): void {
    this.cue('royal-edict', 1.3, (t, p) => {
      const root = 196 * p;
      this.horn(t, root, 1.2, 0.17);
      this.horn(t + 0.11, root * 1.5, 1.05, 0.14);
    });
  }

  playTownBell(): void {
    this.cue('town-bell', 0.79, (t, p) => {
      this.modes(t, 185 * p, 0.15, BELL);
      this.friction(t, 0.062, 2300, 530, 0.12);
    });
  }

  playGateToggle(): void {
    this.cue('gate', 0.36, (t, p) => {
      this.friction(t, 0.54, 280, 740, 0.39, 'lowpass', 0.075);
      for (let i = 0; i < 4; i++) {
        this.tone(t + 0.061 * i, (210 + i * 21) * p, 0.102, 0.044, (171 + i * 13) * p);
      }
      this.timber(t + 0.44, 103 * p, 0.12);
      this.modes(t + 0.459, 390 * p, 0.085, STEEL);
    });
  }

  playTributeCoins(): void {
    this.cue('coins', 0.33, (t, p) => {
      const count = 3 + Math.floor(Math.random() * 3);
      for (let i = 0; i < count; i++) {
        const strike = t + i * 0.06 + Math.random() * 0.026;
        const hz = (1370 + 95 * (i % 3)) * p;
        this.tone(strike, hz, 0.19, 0.045);
        this.tone(strike, hz * 2.31, 0.082, 0.021);
        this.friction(strike, 0.024, 3770, 2220, 0.07);
      }
    });
  }

  playDiplomacyHorn(stance: 'ally' | 'neutral' | 'enemy'): void {
    this.cue(`diplomacy-${stance}`, 0.97, (t, p) => {
      if (stance === 'ally') {
        this.pluck(t, 293.66 * p, 0.084);
        this.pluck(t + 0.14, 369.99 * p, 0.078);
        this.horn(t + 0.22, 220 * p, 0.85, 0.14);
      } else if (stance === 'neutral') {
        this.modes(t, 247 * p, 0.085, BELL);
      } else {
        this.horn(t, 146.83 * p, 0.48, 0.15);
        this.horn(t + 0.42, 110 * p, 0.99, 0.16);
      }
    });
  }

  playMapFlare(): void {
    this.cue('flare', 0.25, (t, p) => {
      this.friction(t, 0.14, 2970, 1770, 0.068, 'bandpass', 0.015);
      this.tone(t, 950 * p, 0.115, 0.07, 1230 * p);
      this.tone(t + 0.126, 1450 * p, 0.19, 0.067, 1340 * p);
      this.tone(t + 0.127, 2900 * p, 0.097, 0.012);
    });
  }

  playSelectUnit(): void {
    this.cue('select-unit', 0.08, (t, p) => this.pluck(t, 390 * p, 0.068));
  }

  playSelectBuilding(): void {
    this.cue('select-building', 0.1, (t, p) => this.timber(t, 206 * p, 0.083));
  }

  playOrderMove(): void {
    this.cue('move', 0.095, (t, p) => {
      this.timber(t, 260 * p, 0.053);
      this.pluck(t + 0.046, 367 * p, 0.051);
    });
  }

  playOrderGather(): void {
    this.cue('gather', 0.12, (t, p) => {
      this.friction(t, 0.075, 2460, 1050, 0.094);
      this.pluck(t + 0.03, 296 * p, 0.066);
    });
  }

  playOrderAttack(): void {
    this.cue('attack', 0.16, (t, p) => {
      this.timber(t, 141 * p, 0.09);
      this.modes(t + 0.035, 595 * p, 0.047, STEEL);
    });
  }

  playBuildPlace(): void {
    this.cue('place', 0.18, (t, p) => {
      this.timber(t, 115 * p, 0.10);
      this.friction(t + 0.026, 0.13, 1080, 360, 0.15, 'lowpass');
    });
  }

  playBuildComplete(): void {
    this.cue('complete', 0.34, (t, p) => {
      this.timber(t, 218 * p, 0.076);
      this.pluck(t + 0.08, 330 * p, 0.078);
      this.modes(t + 0.17, 440 * p, 0.055, STEEL);
    });
  }

  playTrainComplete(): void {
    this.cue('trained', 0.33, (t, p) => {
      this.pluck(t, 294 * p, 0.065);
      this.horn(t + 0.079, 220 * p, 0.36, 0.093);
    });
  }

  playDepositResource(): void {
    this.cue('deposit', 0.21, (t, p) => {
      this.timber(t, 172 * p, 0.067);
      this.modes(t + 0.049, 718 * p, 0.037, STEEL);
    });
  }

  playError(): void {
    this.cue('error', 0.21, (t, p) => {
      this.timber(t, 220 * p, 0.066);
      this.timber(t + 0.094, 147 * p, 0.068);
    });
  }
}

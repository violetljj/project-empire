export interface AudioPreferences {
  musicVolume: number;
  sfxVolume: number;
  musicEnabled: boolean;
  muted: boolean;
}

const storageKey = 'empire.audio';
const defaults: AudioPreferences = { musicVolume: 0.45, sfxVolume: 0.75, musicEnabled: true, muted: false };

export function volume(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.min(1, value)) : fallback;
}

export function readAudioPreferences(): AudioPreferences {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) ?? 'null') as Partial<AudioPreferences> | null;
    return {
      musicVolume: volume(saved?.musicVolume, defaults.musicVolume),
      sfxVolume: volume(saved?.sfxVolume, defaults.sfxVolume),
      musicEnabled: typeof saved?.musicEnabled === 'boolean' ? saved.musicEnabled : defaults.musicEnabled,
      muted: typeof saved?.muted === 'boolean' ? saved.muted : defaults.muted,
    };
  } catch {
    return { ...defaults };
  }
}

export function writeAudioPreferences(settings: AudioPreferences): void {
  try { localStorage.setItem(storageKey, JSON.stringify(settings)); }
  catch { /* When storage is unavailable the live mix still follows the controls. */ }
}

function hallImpulse(ctx: BaseAudioContext): AudioBuffer {
  const rate = ctx.sampleRate;
  const length = Math.round(rate * 1.6);
  const impulse = ctx.createBuffer(2, length, rate);
  const predelay = Math.round(rate * 0.022);
  const decay = Math.exp(-Math.log(1000) / (length - predelay)); // -60 dB at the end of the hall
  for (let side = 0; side < 2; side++) {
    const out = impulse.getChannelData(side);
    let low = 0;
    let envelope = 1;
    for (let i = predelay; i < length; i++) {
      // Progressive high-frequency absorption in the late reflections.
      const time = (i - predelay) / (length - predelay);
      const cutoff = 5300 - 4150 * time;
      const pole = 1 - Math.exp(-2 * Math.PI * cutoff / rate);
      low += pole * (Math.random() * 2 - 1 - low);
      out[i] = low * envelope * Math.min(1, (i - predelay) / (0.015 * rate));
      envelope *= decay;
    }
    // The two walls reflect at slightly different distances.
    for (const [delay, gain] of [[0.012, 0.8], [0.029, -0.56], [0.047, 0.39]] as const) {
      out[Math.round((delay + side * 0.003) * rate)]! += gain;
    }
  }
  return impulse;
}

export class ReverbBus {
  readonly sfxInput: GainNode;
  readonly musicInput: GainNode;
  private readonly sfxGain: GainNode;
  private readonly musicGain: GainNode;
  private readonly master: GainNode;

  constructor(private readonly ctx: BaseAudioContext, settings: AudioPreferences) {
    this.master = ctx.createGain();
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -8;
    limiter.knee.value = 3;
    limiter.ratio.value = 20;
    limiter.attack.value = 0.002;
    limiter.release.value = 0.16;
    this.master.connect(limiter).connect(ctx.destination);

    const impulse = hallImpulse(ctx);
    this.sfxGain = ctx.createGain();
    this.musicGain = ctx.createGain();
    this.sfxInput = this.channel(this.sfxGain, impulse, 0.19);
    this.musicInput = this.channel(this.musicGain, impulse, 0.27);
    this.master.gain.value = settings.muted ? 0 : 0.82;
    this.sfxGain.gain.value = settings.sfxVolume;
    this.musicGain.gain.value = settings.musicEnabled ? settings.musicVolume : 0;
  }

  private channel(level: GainNode, impulse: AudioBuffer, wetLevel: number): GainNode {
    const input = this.ctx.createGain();
    const hall = this.ctx.createConvolver();
    hall.buffer = impulse;
    const wet = this.ctx.createGain();
    wet.gain.value = wetLevel;
    input.connect(hall).connect(wet).connect(level);
    input.connect(level);
    level.connect(this.master);
    return input;
  }

  apply(settings: AudioPreferences): void {
    const now = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(settings.muted ? 0 : 0.82, now, 0.012);
    this.sfxGain.gain.setTargetAtTime(settings.sfxVolume, now, 0.02);
    this.musicGain.gain.setTargetAtTime(settings.musicEnabled ? settings.musicVolume : 0, now, 0.045);
  }
}
